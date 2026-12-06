"""
ChromaDB vector store.

A VECTOR DATABASE stores (vector, text, metadata) rows and can quickly find
the rows whose vectors are most similar to a query vector.

COSINE SIMILARITY measures the angle between two vectors:
   1.0 = same direction (same meaning), 0 = unrelated.
Chroma returns cosine DISTANCE = 1 - similarity, so we convert it back.

TOP-K = "give me the k most similar chunks" (k=5 by default).
"""

from dataclasses import dataclass
from functools import lru_cache

import chromadb
from chromadb.config import Settings as ChromaSettings

from .chunker import Chunk
from .config import get_settings

COLLECTION_NAME = "documents"


@dataclass
class SearchHit:
    id: str
    text: str
    metadata: dict
    score: float  # cosine similarity, higher = more relevant


@lru_cache
def get_collection() -> chromadb.Collection:
    s = get_settings()
    s.chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(
        path=str(s.chroma_dir),
        settings=ChromaSettings(anonymized_telemetry=False),
    )
    # We pass our own vectors, so no embedding_function is needed.
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},  # use cosine distance
        embedding_function=None,
    )


def add_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> None:
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")
    if not chunks:
        return
    collection = get_collection()
    # Chroma limits how many rows one call may add, so add in batches.
    batch = 1000
    for i in range(0, len(chunks), batch):
        part = chunks[i : i + batch]
        collection.add(
            ids=[f"{c.metadata['doc_id']}:{c.metadata['chunk_index']}" for c in part],
            documents=[c.text for c in part],
            metadatas=[c.metadata for c in part],
            embeddings=embeddings[i : i + batch],
        )


def search(query_embedding: list[float], top_k: int, doc_ids: list[str] | None = None) -> list[SearchHit]:
    """Most similar chunks. `doc_ids`: only search these documents (None = all)."""
    collection = get_collection()
    total = collection.count()
    if total == 0:
        return []
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total),
        where={"doc_id": {"$in": doc_ids}} if doc_ids else None,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for id_, text, meta, dist in zip(
        result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        hits.append(SearchHit(id=id_, text=text, metadata=dict(meta), score=round(1 - dist, 4)))
    return hits


def delete_document(doc_id: str) -> None:
    """Remove every chunk belonging to one document."""
    get_collection().delete(where={"doc_id": doc_id})


def count_chunks(doc_id: str | None = None) -> int:
    collection = get_collection()
    if doc_id is None:
        return collection.count()
    return len(collection.get(where={"doc_id": doc_id}, include=[])["ids"])
