"""
streamlit_app.py — Frontend for the AI Customer Support Knowledge Assistant.
Calls the FastAPI backend for all heavy lifting.

Run with:
  streamlit run frontend/streamlit_app.py
"""

import os
import requests
import streamlit as st

BACKEND = os.getenv("BACKEND_URL", "http://localhost:8000")

# ------------------------------------------------------------------
# Page config
# ------------------------------------------------------------------
st.set_page_config(
    page_title="Support Knowledge Assistant",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ------------------------------------------------------------------
# Custom CSS — clean dark-professional look
# ------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;600&display=swap');

html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
}

h1, h2, h3 {
    font-family: 'IBM Plex Mono', monospace;
    letter-spacing: -0.5px;
}

.stApp {
    background: #0d0f14;
    color: #e2e8f0;
}

section[data-testid="stSidebar"] {
    background: #111520;
    border-right: 1px solid #1e2535;
}

.stButton > button {
    background: #2563eb;
    color: white;
    border: none;
    border-radius: 6px;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 13px;
    padding: 0.5rem 1.25rem;
    transition: background 0.2s;
}
.stButton > button:hover { background: #1d4ed8; }

.stTextInput > div > input, .stTextArea textarea {
    background: #161b27;
    border: 1px solid #2a3347;
    color: #e2e8f0;
    border-radius: 6px;
}

/* Confidence badges */
.badge-confident {
    display: inline-block;
    background: #064e3b;
    color: #6ee7b7;
    border: 1px solid #059669;
    padding: 2px 10px;
    border-radius: 4px;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 12px;
}
.badge-low {
    display: inline-block;
    background: #7f1d1d;
    color: #fca5a5;
    border: 1px solid #dc2626;
    padding: 2px 10px;
    border-radius: 4px;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 12px;
}

/* Answer card */
.answer-card {
    background: #161b27;
    border: 1px solid #2a3347;
    border-left: 3px solid #2563eb;
    border-radius: 8px;
    padding: 1rem 1.25rem;
    margin: 0.5rem 0;
}

/* History item */
.history-item {
    background: #111520;
    border: 1px solid #1e2535;
    border-radius: 6px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
}

/* Ticket card */
.ticket-open {
    background: #1c1008;
    border: 1px solid #92400e;
    border-radius: 6px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
}
.ticket-closed {
    background: #0a1a0a;
    border: 1px solid #166534;
    border-radius: 6px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
    opacity: 0.7;
}

.mono { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: #94a3b8; }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------
# Session state
# ------------------------------------------------------------------
if "initialized" not in st.session_state:
    st.session_state.initialized = False


# ------------------------------------------------------------------
# Sidebar — Configuration & Initialise
# ------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🧠 Knowledge Assistant")
    st.markdown("<span class='mono'>v2.0 · FastAPI + RAG</span>", unsafe_allow_html=True)
    st.divider()

    st.markdown("### ⚙️ Configuration")
    qdrant_url    = st.text_input("Qdrant URL",         placeholder="https://xxx.qdrant.io:6333")
    qdrant_key    = st.text_input("Qdrant API Key",     type="password")
    firecrawl_key = st.text_input("Firecrawl API Key",  type="password")
    doc_url       = st.text_input("Documentation URL",  placeholder="https://docs.yourproduct.com")
    crawl_limit   = st.slider("Max pages to crawl", 1, 20, 5)

    st.divider()

    if st.button("🚀 Initialize System", type="primary", use_container_width=True):
        if all([qdrant_url, qdrant_key, firecrawl_key, doc_url]):
            with st.spinner("Crawling and indexing documentation…"):
                try:
                    r = requests.post(f"{BACKEND}/initialize", json={
                        "doc_url": doc_url,
                        "qdrant_url": qdrant_url,
                        "qdrant_api_key": qdrant_key,
                        "firecrawl_api_key": firecrawl_key,
                        "limit": crawl_limit,
                    }, timeout=300)
                    data = r.json()
                    if r.ok:
                        st.success(f"✅ Indexed {data['pages_indexed']} pages")
                        st.session_state.initialized = True
                    else:
                        st.error(data.get("detail", "Unknown error"))
                except Exception as e:
                    st.error(f"Backend unreachable: {e}")
        else:
            st.warning("Fill in all fields first.")

    # Health check
    try:
        h = requests.get(f"{BACKEND}/health", timeout=3).json()
        if h.get("initialized"):
            st.session_state.initialized = True
            st.success("Backend connected ✓")
        else:
            st.info("Backend up — not yet initialized")
    except Exception:
        st.error("⚠️ Backend offline")

    st.divider()
    # Simulate low-confidence query button
    if st.button("🎲 Simulate low-confidence query", use_container_width=True):
        st.session_state["simulate_lc"] = True


# ------------------------------------------------------------------
# Main layout — three columns
# ------------------------------------------------------------------
col_ask, col_tickets = st.columns([3, 2], gap="large")


# ========================
# LEFT — Ask a Question
# ========================
with col_ask:
    st.markdown("## Ask a Question")

    question = st.text_input(
        "Your question",
        placeholder="e.g. How do I authenticate API requests?",
        disabled=not st.session_state.initialized,
        label_visibility="collapsed"
    )

    # Handle simulated low-confidence query
    if st.session_state.pop("simulate_lc", False):
        question = "xkzqq blorb flim flam nonsense query for low confidence test"
        st.info(f"Simulating: *{question}*")

    ask_col1, ask_col2 = st.columns([2, 1])
    with ask_col1:
        ask_btn = st.button("🔍 Ask", type="primary", disabled=not st.session_state.initialized)
    with ask_col2:
        manual_ticket_btn = st.button("🎫 Open Ticket", disabled=not question)

    # Manual ticket creation
    if manual_ticket_btn and question:
        r = requests.post(f"{BACKEND}/ticket", json={"question": question, "reason": "User requested help"})
        if r.ok:
            st.success("Ticket created.")

    # RAG query
    if ask_btn and question:
        with st.spinner("Thinking…"):
            try:
                r = requests.post(f"{BACKEND}/ask", json={"question": question}, timeout=180)
                data = r.json()
            except Exception as e:
                st.error(f"Error: {e}")
                data = None

        if data:
            confident = data.get("confident", True)
            badge = "<span class='badge-confident'>✓ Confident</span>" if confident else "<span class='badge-low'>⚠ Low Confidence</span>"
            st.markdown(f"**Confidence:** {badge}", unsafe_allow_html=True)

            st.markdown(f"<div class='answer-card'>{data['answer']}</div>", unsafe_allow_html=True)

            # Audio player
            audio_path = data.get("audio_path")
            if audio_path and os.path.exists(audio_path):
                st.markdown("**🔊 Voice Response**")
                with open(audio_path, "rb") as f:
                    st.audio(f.read(), format="audio/mp3")

            # Sources
            sources = data.get("sources", [])
            if sources:
                st.markdown("**📚 Sources**")
                for s in sources:
                    st.markdown(f"<span class='mono'>→ {s}</span>", unsafe_allow_html=True)

            if not confident:
                st.warning("A support ticket was automatically created for this query.")

    # Query History
    st.divider()
    st.markdown("### 📜 Query History")

    if st.session_state.initialized:
        try:
            history = requests.get(f"{BACKEND}/history", timeout=10).json()
            if history:
                for item in history[:10]:  # Show last 10
                    confident = bool(item.get("confident", 1))
                    badge = "✓" if confident else "⚠"
                    color = "#6ee7b7" if confident else "#fca5a5"
                    st.markdown(
                        f"""<div class='history-item'>
                            <span style='color:{color};font-family:IBM Plex Mono,monospace;font-size:11px;'>{badge}</span>
                            <strong> {item['question'][:80]}</strong><br>
                            <span class='mono'>{item['answer'][:120]}…</span><br>
                            <span class='mono' style='color:#475569;'>{item['created_at']}</span>
                        </div>""",
                        unsafe_allow_html=True
                    )
            else:
                st.markdown("<span class='mono'>No queries yet.</span>", unsafe_allow_html=True)
        except Exception:
            st.markdown("<span class='mono'>Could not load history.</span>", unsafe_allow_html=True)
    else:
        st.markdown("<span class='mono'>Initialize the system to see history.</span>", unsafe_allow_html=True)


# ========================
# RIGHT — Tickets
# ========================
with col_tickets:
    st.markdown("## 🎫 Support Tickets")

    if st.session_state.initialized:
        try:
            tickets = requests.get(f"{BACKEND}/tickets", timeout=10).json()
            open_count   = sum(1 for t in tickets if t["status"] == "open")
            closed_count = len(tickets) - open_count

            m1, m2 = st.columns(2)
            m1.metric("Open",   open_count)
            m2.metric("Closed", closed_count)

            st.divider()

            if tickets:
                for t in tickets:
                    is_open = t["status"] == "open"
                    css_class = "ticket-open" if is_open else "ticket-closed"
                    icon = "🔴" if is_open else "🟢"
                    st.markdown(
                        f"""<div class='{css_class}'>
                            {icon} <strong>#{t['id']}</strong> — {t['question'][:70]}<br>
                            <span class='mono'>Reason: {t['reason'] or '—'}</span><br>
                            <span class='mono' style='color:#475569;'>{t['created_at']} · {t['status'].upper()}</span>
                        </div>""",
                        unsafe_allow_html=True
                    )
            else:
                st.markdown("<span class='mono'>No tickets yet.</span>", unsafe_allow_html=True)

        except Exception:
            st.markdown("<span class='mono'>Could not load tickets.</span>", unsafe_allow_html=True)
    else:
        st.markdown(
            "<div class='answer-card'><span class='mono'>Initialize the system using the sidebar to get started.</span></div>",
            unsafe_allow_html=True
        )

    # Architecture quick-reference
    st.divider()
    st.markdown("### 🏗️ Architecture")
    st.markdown("""
```
User Query
    ↓
FastAPI /ask
    ↓
Qdrant (vector search)
    ↓
Ollama LLM (llama3.2)
    ↓
Confidence Check
    ├─ High → Answer + Audio
    └─ Low  → Safe message + Ticket
```
""")
