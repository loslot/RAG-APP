"""
Test setup. Tests must not need a running Ollama, so we replace:
- the embedding model with a fake one (character-trigram hashing), and
- the LLM with a fake that echoes a cited answer.
Each test gets its own empty data folder.
"""

import hashlib
import math
import os
import re

import pytest

os.environ["DATA_DIR"] = "/nonexistent-placeholder"  # overridden per test below


def fake_embed(texts: list[str]) -> list[list[float]]:
    """Similar texts share trigrams -> similar vectors. Good enough for tests."""
    vectors = []
    for text in texts:
        v = [0.0] * 256
        t = re.sub(r"\s+", " ", text.lower())
        for i in range(len(t) - 2):
            h = int(hashlib.md5(t[i : i + 3].encode()).hexdigest(), 16)
            v[h % 256] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        vectors.append([x / norm for x in v])
    return vectors


class FakeLLM:
    name, model = "fake", "fake"

    def __init__(self) -> None:
        self.calls: list[tuple[str, list]] = []

    def generate(self, system, messages):
        self.calls.append((system, messages))
        return "<think>hmm</think>Phnom Penh is the capital [1]."

    def stream(self, system, messages):
        self.calls.append((system, messages))
        yield from ["Phnom ", "Penh is ", "the capital [1]."]


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Fresh settings + data dir + fakes for every test."""
    from app import config, embeddings, ingest, llm, rag, vectorstore

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MIN_SCORE", "0.0")
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("WARMUP", "false")
    monkeypatch.setenv("OLLAMA_MANAGE", "false")
    monkeypatch.setenv("AGENT_WEB_SEARCH", "false")
    config.get_settings.cache_clear()
    vectorstore.get_collection.cache_clear()

    fake_llm = FakeLLM()
    monkeypatch.setattr(rag, "embed_texts", fake_embed)
    monkeypatch.setattr(ingest, "embed_texts", fake_embed)
    monkeypatch.setattr(rag, "get_llm", lambda: fake_llm)

    from app import db
    config.get_settings().uploads_dir.mkdir(parents=True, exist_ok=True)
    db.init_db()
    yield fake_llm
    config.get_settings.cache_clear()
    vectorstore.get_collection.cache_clear()
