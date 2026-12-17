"""Request/response shapes for the API (FastAPI shows these in /docs)."""

from typing import Literal

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: str
    file_name: str
    file_type: str
    size_bytes: int
    status: Literal["processing", "ready", "error"]
    error: str | None = None
    num_pages: int
    num_chunks: int
    upload_date: str


class UploadResult(BaseModel):
    file_name: str
    document: DocumentOut | None = None
    duplicate: bool = False  # True = same file was already uploaded
    error: str | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000, examples=["What is RAG?"])
    conversation_id: str | None = Field(
        default=None, description="Continue a conversation. Omit to start a new one."
    )
    top_k: int | None = Field(default=None, ge=1, le=50)
    project_id: str | None = Field(
        default=None, description="Put a NEW conversation in this project."
    )
    answer_lang: Literal["auto", "en", "km"] = Field(
        default="auto",
        description="Answer language. auto = same as the question. "
        "An explicit request in the question ('answer in Khmer') always wins.",
    )
    doc_ids: list[str] | None = Field(
        default=None,
        max_length=500,
        description="Only search these documents. Omit (null) to search all documents.",
    )
    agent_mode: Literal["auto", "rag", "agent"] = Field(
        default="auto",
        description="auto = fast RAG first, ReAct agent if insufficient; rag = pure RAG; agent = always ReAct.",
    )
    web_search: bool | None = Field(
        default=None,
        description="Allow external web search tool fallback. Omit to use server default.",
    )


class SourceOut(BaseModel):
    n: int
    doc_id: str = ""
    file_name: str
    page: int = 0
    location: str
    start_sec: float = -1.0
    score: float
    snippet: str
    source_type: Literal["document", "web", "tool"] = "document"
    url: str | None = None
    title: str | None = None


class AgentStepOut(BaseModel):
    node: str = "react"
    stage: str
    mode: Literal["rag", "agent", "web"] = "agent"
    detail: str
    tool: str | None = None
    query: str | None = None
    urls: list[dict[str, str]] = []


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]
    conversation_id: str | None
    agent_mode: Literal["rag", "agent", "web"] = "rag"
    agent_steps: list[AgentStepOut] = []


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    pinned: bool = False
    project_id: str | None = None


class ConversationUpdate(BaseModel):
    """Send only what changes. project_id: null = remove from its project."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    pinned: bool | None = None
    project_id: str | None = None


class SearchResult(ConversationOut):
    snippet: str  # text around the match ("" if only the title matched)


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    created_at: str
    updated_at: str
    conversation_count: int


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=1000)


class MessageOut(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    sources: list[SourceOut] = []
    created_at: str
    agent_mode: Literal["rag", "agent", "web"] = "rag"
    agent_steps: list[AgentStepOut] = []


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


# ---------------- Model settings (Settings dialog) ----------------

class ModelSettings(BaseModel):
    llm_provider: Literal["ollama", "claude"]
    ollama_model: str
    claude_model: str
    llm_temperature: float
    llm_max_tokens: int
    top_k: int
    context_token_budget: int


class ModelSettingsUpdate(BaseModel):
    """Only the fields you send are changed."""

    llm_provider: Literal["ollama", "claude"] | None = None
    ollama_model: str | None = Field(default=None, min_length=1, max_length=200)
    claude_model: str | None = Field(default=None, min_length=1, max_length=200)
    llm_temperature: float | None = Field(default=None, ge=0.0, le=1.0)
    llm_max_tokens: int | None = Field(default=None, ge=64, le=8192)
    top_k: int | None = Field(default=None, ge=1, le=20)
    context_token_budget: int | None = Field(default=None, ge=300, le=6000)


class ModelSettingsOut(BaseModel):
    values: ModelSettings
    defaults: ModelSettings  # from .env / built-in defaults, for "Reset"
    ollama_models: list[str]  # installed chat models (embedding models left out)
    claude_models: list[str]
    has_claude_key: bool
    ollama_error: str | None = None
