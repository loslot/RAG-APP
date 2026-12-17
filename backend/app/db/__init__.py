"""
Small SQLite database for app data that is NOT vectors:
- documents:      what was uploaded + processing status
- projects:       folders that group conversations
- conversations:  chat sessions, can be pinned / put in a project
- messages:       questions/answers inside a conversation
"""

from .connection import connect, init_db, now_iso
from .conversations import (
    add_message,
    create_conversation,
    delete_conversation,
    get_conversation,
    get_messages,
    list_conversations,
    search_conversations,
    update_conversation,
)
from .documents import (
    create_document,
    delete_document,
    find_document_by_hash,
    get_document,
    list_documents,
    update_document,
)
from .projects import (
    create_project,
    delete_project,
    get_project,
    list_projects,
    update_project,
)

__all__ = [
    "add_message",
    "connect",
    "create_conversation",
    "create_document",
    "create_project",
    "delete_conversation",
    "delete_document",
    "delete_project",
    "find_document_by_hash",
    "get_conversation",
    "get_document",
    "get_messages",
    "get_project",
    "init_db",
    "list_conversations",
    "list_documents",
    "list_projects",
    "now_iso",
    "search_conversations",
    "update_conversation",
    "update_document",
    "update_project",
]
