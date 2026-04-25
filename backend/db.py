"""
db.py — SQLite database setup and helpers.
Creates tables for query history and support tickets.
"""

import sqlite3
from datetime import datetime

DB_PATH = "data/sqlite.db"


def get_connection():
    """Return a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return rows as dicts
    return conn


def init_db():
    """Create tables if they don't already exist."""
    conn = get_connection()
    cur = conn.cursor()

    # Table: stores every query + answer
    cur.execute("""
        CREATE TABLE IF NOT EXISTS queries (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            question  TEXT    NOT NULL,
            answer    TEXT    NOT NULL,
            sources   TEXT,           -- comma-separated URLs
            confident INTEGER DEFAULT 1,  -- 1 = confident, 0 = low confidence
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Table: support tickets (auto-created on low confidence, or manual)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            question   TEXT NOT NULL,
            reason     TEXT,
            status     TEXT DEFAULT 'open',   -- open | closed
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()


def save_query(question: str, answer: str, sources: list, confident: bool) -> int:
    """Insert a query record and return its new ID."""
    conn = get_connection()
    cur = conn.cursor()
    sources_str = ", ".join(sources) if sources else ""
    cur.execute(
        "INSERT INTO queries (question, answer, sources, confident) VALUES (?, ?, ?, ?)",
        (question, answer, sources_str, 1 if confident else 0)
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    return row_id


def get_all_queries() -> list:
    """Return all query records, newest first."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM queries ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_ticket(question: str, reason: str) -> int:
    """Create a new support ticket and return its ID."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO tickets (question, reason) VALUES (?, ?)",
        (question, reason)
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    return row_id


def get_all_tickets() -> list:
    """Return all tickets, newest first."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM tickets ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
