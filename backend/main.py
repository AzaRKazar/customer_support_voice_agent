"""
main.py — FastAPI backend for the AI Customer Support Knowledge Assistant.

Endpoints:
  POST /initialize  — Crawl docs, embed, store in Qdrant
  POST /ask         — RAG query with confidence check
  GET  /history     — Past queries
  POST /ticket      — Manually create a ticket
  GET  /tickets     — All tickets

Run with:
  uvicorn backend.main:app --reload
"""

import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.db import init_db, save_query, get_all_queries
from backend.rag_service import setup_qdrant, crawl_documentation, store_embeddings, process_query
from backend.ticket_service import open_ticket, list_tickets

# ------------------------------------------------------------------
# App state — holds Qdrant client + embedding model after /initialize
# ------------------------------------------------------------------
app_state = {
    "client": None,
    "embedding_model": None,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise the SQLite database on startup."""
    os.makedirs("data", exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="AI Customer Support Knowledge Assistant",
    version="2.0.0",
    lifespan=lifespan
)

# Allow Streamlit frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------
# Request / Response schemas
# ------------------------------------------------------------------

class InitializeRequest(BaseModel):
    doc_url: str
    qdrant_url: str
    qdrant_api_key: str
    firecrawl_api_key: str
    limit: Optional[int] = 5


class AskRequest(BaseModel):
    question: str


class TicketRequest(BaseModel):
    question: str
    reason: Optional[str] = "Manually submitted"


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------

@app.post("/initialize", summary="Crawl docs and build vector index")
def initialize(req: InitializeRequest):
    """
    1. Connect to Qdrant
    2. Crawl the documentation URL via Firecrawl
    3. Embed each page and store in Qdrant
    """
    try:
        client, embedding_model = setup_qdrant(req.qdrant_url, req.qdrant_api_key)
        pages = crawl_documentation(req.firecrawl_api_key, req.doc_url, limit=req.limit)
        store_embeddings(client, embedding_model, pages)

        # Persist client/model so subsequent /ask calls can use them
        app_state["client"] = client
        app_state["embedding_model"] = embedding_model

        return {"status": "success", "pages_indexed": len(pages)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ask", summary="Ask a question using the RAG pipeline")
def ask(req: AskRequest):
    """
    Runs the full RAG pipeline:
    - Retrieves relevant docs from Qdrant
    - Generates an answer with Ollama
    - Checks confidence
    - Auto-creates a ticket if confidence is low
    - Saves query to history
    - Returns answer + sources + audio path + confidence flag
    """
    if not app_state["client"]:
        raise HTTPException(status_code=400, detail="System not initialised. Call POST /initialize first.")

    result = process_query(req.question, app_state["client"], app_state["embedding_model"])

    # Persist to history
    save_query(
        question=req.question,
        answer=result["answer"],
        sources=result["sources"],
        confident=result["confident"]
    )

    # Auto-ticket on low confidence
    if not result["confident"]:
        open_ticket(
            question=req.question,
            reason="Low confidence — no strong match found in documentation."
        )

    return {
        "answer": result["answer"],
        "sources": result["sources"],
        "confident": result["confident"],
        "audio_path": result["audio_path"],
    }


@app.get("/history", summary="Get query history")
def history():
    """Return all past questions and answers, newest first."""
    return get_all_queries()


@app.post("/ticket", summary="Manually create a support ticket")
def create_ticket_endpoint(req: TicketRequest):
    """Create a support ticket manually (e.g. user clicks 'I need help')."""
    ticket = open_ticket(question=req.question, reason=req.reason)
    return ticket


@app.get("/tickets", summary="Get all support tickets")
def tickets():
    """Return all support tickets."""
    return list_tickets()


@app.get("/health")
def health():
    return {"status": "ok", "initialized": app_state["client"] is not None}
