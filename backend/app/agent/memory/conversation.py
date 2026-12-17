"""Conversation history loader reusing db and rag history trimming."""

from ... import db
from ...rag.retrieval import trim_history


def load_conversation_history(
    conversation_id: str, turns: int, token_budget: int
) -> list[dict]:
    """Load recent Q&A pairs for `conversation_id` within `token_budget`."""
    if not turns or not conversation_id:
        return []
    raw = db.get_messages(conversation_id, limit=turns * 2)
    return trim_history(raw, token_budget)
