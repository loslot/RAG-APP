"""
Embeddings with Ollama `bge-m3`.

EMBEDDING = a list of numbers (a vector, 1024 numbers for bge-m3) that
represents the MEANING of a text. Texts with similar meaning get vectors that
point in similar directions — even across languages: "Capital of Cambodia"
and "រាជធានីនៃប្រទេសកម្ពុជា" end up close together. That's why we picked a
multilingual model.
"""

from .config import get_settings
from .ollama_client import explain_ollama_error, get_ollama


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed many texts. Sent in batches so huge documents don't time out."""
    s = get_settings()
    client = get_ollama()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), s.embed_batch_size):
        batch = texts[start : start + s.embed_batch_size]
        try:
            response = client.embed(
                model=s.embed_model, input=batch, keep_alive=s.ollama_keep_alive
            )
        except Exception as exc:
            raise explain_ollama_error(exc, s.embed_model) from exc
        vectors.extend(list(v) for v in response.embeddings)
    return vectors


def warmup() -> None:
    """Load the embedding model into memory now (first load takes seconds)."""
    embed_texts(["warm-up"])


def embed_query(text: str) -> list[float]:
    """Embed a single question."""
    return embed_texts([text])[0]
