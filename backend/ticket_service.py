"""
ticket_service.py — Simple wrapper around ticket DB operations.
Keeps the FastAPI routes clean by centralising ticket logic here.
"""

from backend.db import create_ticket, get_all_tickets


def open_ticket(question: str, reason: str) -> dict:
    """Create a ticket and return its details."""
    ticket_id = create_ticket(question, reason)
    return {"id": ticket_id, "question": question, "reason": reason, "status": "open"}


def list_tickets() -> list:
    """Return all tickets."""
    return get_all_tickets()
