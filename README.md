# 🧠 AI Customer Support Knowledge Assistant

A locally-runnable RAG-powered support system with a FastAPI backend, SQLite ticketing, and a Streamlit UI.

---

## Architecture

```mermaid
flowchart LR
    A[Documentation URL] --> B[Firecrawl]
    B --> C[FastEmbed Embeddings]
    C --> D[Qdrant Vector DB]
    E[User Query] --> F[FastAPI Backend]
    F --> D
    D --> G[Relevant Docs]
    G --> H[Ollama LLM]
    H --> I[Answer]
    H --> J[Confidence Check]
    J -->|Low confidence| K[Auto Ticket - SQLite]
    I --> L[gTTS Audio]
    I --> L
    K --> M[Streamlit UI]
    L --> M
```

---

## Project Structure

```
/backend
    main.py          ← FastAPI app (all routes)
    rag_service.py   ← Crawl / embed / retrieve / answer pipeline
    ticket_service.py← Ticket helpers
    db.py            ← SQLite setup and queries

/frontend
    streamlit_app.py ← UI (calls FastAPI over HTTP)

/data
    sqlite.db        ← Auto-created on first run

requirements.txt
README.md
```

---

## Quickstart

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Start Ollama (local LLM)
```bash
ollama pull llama3.2
ollama serve
```

### 3. Start the FastAPI backend
```bash
uvicorn backend.main:app --reload
```

### 4. Start the Streamlit frontend
```bash
streamlit run frontend/streamlit_app.py
```

### 5. Open the UI
Navigate to `http://localhost:8501`, fill in your Qdrant URL, API key, Firecrawl key, and documentation URL, then click **Initialize System**.

---

## API Reference

| Method | Endpoint      | Description                            |
|--------|---------------|----------------------------------------|
| POST   | `/initialize` | Crawl docs and build vector index      |
| POST   | `/ask`        | RAG query with confidence check        |
| GET    | `/history`    | All past queries and answers           |
| POST   | `/ticket`     | Manually create a support ticket       |
| GET    | `/tickets`    | All support tickets                    |
| GET    | `/health`     | Backend health + init status           |

Interactive docs: `http://localhost:8000/docs`

---

## How Confidence Works

Every answer goes through two checks:

1. **Vector similarity score** — if the top retrieved document has a cosine similarity below `0.45`, the match is considered weak.
2. **LLM hedging detection** — if the answer contains phrases like *"I don't know"*, *"not mentioned"*, *"not confident"*, it's flagged.

When either check fails:
- The answer is replaced with a safe fallback message (no hallucination).
- A support ticket is automatically created in SQLite.
- The UI shows a red **⚠ Low Confidence** badge.

---

## How I Used AI During Development

### AI helped with:
- Structuring the FastAPI routes and request/response schemas
- Improving the system prompt to prevent hallucination
- Debugging Firecrawl's async job-polling behaviour
- Designing the confidence-check heuristics

### I modified:
- The confidence threshold (tuned from test queries)
- The fallback message wording for better UX
- The prompt structure to enforce source-grounded answers

### I verified:
- Correctness by running test queries against known documentation
- That low-confidence queries never returned fabricated answers
- That auto-tickets were created in SQLite when expected

### I rejected AI suggestions that:
- Introduced external paid APIs (kept everything local)
- Added unnecessary complexity (e.g. async queues for a demo project)
- Generated answers not grounded in the retrieved documentation

---

## Environment Variables (optional)

Create a `.env` file if you prefer not to enter keys in the UI:

```
QDRANT_URL=https://xxx.qdrant.io:6333
QDRANT_API_KEY=your_key
FIRECRAWL_API_KEY=your_key
BACKEND_URL=http://localhost:8000
```
