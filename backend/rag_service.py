"""
rag_service.py — Core RAG pipeline.
Handles: crawling, embedding, storing, retrieving, and answering.
Kept close to the original logic but cleaned up and backend-ready.
"""

import os
import time
import uuid
import tempfile
from typing import List, Dict, Tuple

from firecrawl import Firecrawl
from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams
from fastembed import TextEmbedding
from ollama import chat
from gtts import gTTS

COLLECTION_NAME = "docs_embeddings"

# ------------------------------------------------------------------
# Qdrant + Embedding setup
# ------------------------------------------------------------------

def setup_qdrant(qdrant_url: str, qdrant_api_key: str) -> Tuple[QdrantClient, TextEmbedding]:
    """Connect to Qdrant and create collection if needed."""
    client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key)
    embedding_model = TextEmbedding()

    # Determine vector size from a test embed
    test_vec = list(embedding_model.embed(["test"]))[0]
    dim = len(test_vec)

    try:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE)
        )
    except Exception as e:
        if "already exists" not in str(e):
            raise e  # Only swallow "already exists" errors

    return client, embedding_model


# ------------------------------------------------------------------
# Crawling
# ------------------------------------------------------------------

def crawl_documentation(firecrawl_api_key: str, url: str, limit: int = 5) -> List[Dict]:
    """Crawl a documentation URL and return a list of page dicts."""
    firecrawl = Firecrawl(api_key=firecrawl_api_key)
    job = firecrawl.crawl(url=url, limit=limit)

    # Handle already-completed vs async jobs
    if hasattr(job, "status") and job.status == "completed":
        result = job
    else:
        job_id = job.get("id") if isinstance(job, dict) else getattr(job, "id", None)
        if not job_id:
            raise ValueError(f"Could not get crawl job ID from: {job}")

        while True:
            result = firecrawl.get_crawl_status(job_id)
            status = result.get("status") if isinstance(result, dict) else getattr(result, "status", None)
            if status == "completed":
                break
            elif status == "failed":
                raise RuntimeError(f"Crawl failed: {result}")
            time.sleep(2)

    # Extract page content
    data = result.get("data", []) if isinstance(result, dict) else getattr(result, "data", [])
    if data is None:
        data = getattr(result, "results", None) or getattr(result, "pages", None) or []

    pages = []
    for page in data:
        if isinstance(page, dict):
            content = page.get("markdown") or page.get("html", "")
            metadata = page.get("metadata", {})
            source_url = metadata.get("sourceURL") or page.get("url", url)
        else:
            content = getattr(page, "markdown", None) or getattr(page, "html", "")
            metadata = getattr(page, "metadata", {})
            source_url = (metadata.get("sourceURL") if isinstance(metadata, dict) else None) or getattr(page, "url", url)

        if content:
            pages.append({"content": content, "url": source_url, "metadata": metadata if isinstance(metadata, dict) else {}})

    return pages


# ------------------------------------------------------------------
# Embedding + Storage
# ------------------------------------------------------------------

def store_embeddings(client: QdrantClient, embedding_model: TextEmbedding, pages: List[Dict]):
    """Embed page content and upsert into Qdrant."""
    for page in pages:
        vec = list(embedding_model.embed([page["content"]]))[0]
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                models.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vec.tolist(),
                    payload={
                        "content": page["content"],
                        "url": page["url"],
                        **page["metadata"]
                    }
                )
            ]
        )


# ------------------------------------------------------------------
# Retrieval
# ------------------------------------------------------------------

def retrieve_relevant_docs(query: str, client: QdrantClient, embedding_model: TextEmbedding, top_k: int = 3):
    """Vector search in Qdrant; returns scored points."""
    query_vec = list(embedding_model.embed([query]))[0]
    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vec.tolist(),
        limit=top_k,
        with_payload=True
    )
    return response.points if hasattr(response, "points") else []


# ------------------------------------------------------------------
# Confidence check
# ------------------------------------------------------------------

LOW_CONFIDENCE_THRESHOLD = 0.45  # Cosine similarity below this → weak match

LOW_CONFIDENCE_PHRASES = [
    "i don't know",
    "i'm not sure",
    "i cannot find",
    "not mentioned",
    "not available",
    "no information",
    "unclear",
    "not confident",
]


def is_low_confidence(results, answer: str) -> bool:
    """
    Return True if:
    - No results found, OR
    - Top result score is below threshold, OR
    - LLM answer contains hedging phrases
    """
    if not results:
        return True

    top_score = results[0].score if hasattr(results[0], "score") else 0
    if top_score < LOW_CONFIDENCE_THRESHOLD:
        return True

    answer_lower = answer.lower()
    if any(phrase in answer_lower for phrase in LOW_CONFIDENCE_PHRASES):
        return True

    return False


# ------------------------------------------------------------------
# Main query processor
# ------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a customer support assistant. "
    "Answer ONLY using the provided documentation. "
    "If the answer is not present, say you are not confident. "
    "Keep answers simple and helpful. "
    "Mention sources when possible."
)


def process_query(query: str, client: QdrantClient, embedding_model: TextEmbedding) -> Dict:
    """
    Full RAG pipeline:
    1. Retrieve relevant docs
    2. Build context prompt
    3. Ask Ollama LLM
    4. Check confidence
    5. Generate voice via gTTS
    Returns a structured result dict.
    """
    results = retrieve_relevant_docs(query, client, embedding_model)

    # Build context from retrieved docs
    context_parts = []
    sources = []
    for r in results:
        payload = r.payload or {}
        url = payload.get("url", "unknown source")
        content = payload.get("content", "")
        context_parts.append(f"Source: {url}\n{content}")
        if url not in sources:
            sources.append(url)

    context = "\n\n".join(context_parts)
    user_prompt = f"Documentation:\n{context}\n\nQuestion: {query}"

    # Call local LLM via Ollama
    response = chat(
        model="llama3.2:latest",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ]
    )
    answer = response["message"]["content"]

    # Confidence check
    confident = not is_low_confidence(results, answer)

    # If low confidence, override answer with safe fallback
    if not confident:
        answer = "I'm not confident based on the available documentation. A support ticket has been created for you."

    # Generate audio with gTTS
    tts = gTTS(text=answer, lang="en")
    audio_path = os.path.join(tempfile.gettempdir(), f"response_{uuid.uuid4()}.mp3")
    tts.save(audio_path)

    return {
        "answer": answer,
        "sources": sources,
        "confident": confident,
        "audio_path": audio_path,
    }
