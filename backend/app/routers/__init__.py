"""FastAPI route registration."""

from fastapi import APIRouter

from . import chat, conversations, documents, projects, settings, status

api_router = APIRouter()
api_router.include_router(status.router)
api_router.include_router(settings.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(conversations.router)
api_router.include_router(projects.router)
