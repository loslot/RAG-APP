import io
import json

import pytest
from fastapi.testclient import TestClient

KHMER = "រាជធានីរបស់ប្រទេសកម្ពុជាគឺរាជធានីភ្នំពេញ។ ស្រូវគឺជាដំណាំសំខាន់។\n"
ENGLISH = "The capital of Cambodia is Phnom Penh. Rice is the main crop.\n"


@pytest.fixture
def client(app_env):
    from app.main import app

    with TestClient(app) as c:
        yield c


def upload(client, name, content: bytes, wait=True):
    r = client.post(
        f"/upload?wait={str(wait).lower()}",
        files=[("files", (name, io.BytesIO(content), "application/octet-stream"))],
    )
    assert r.status_code == 200, r.text
    return r.json()[0]


def test_upload_list_delete(client):
    res = upload(client, "khmer.txt", (KHMER * 30).encode())
    doc = res["document"]
    assert doc["status"] == "ready", doc
    assert doc["num_chunks"] >= 2
    assert client.get("/documents").json()[0]["file_name"] == "khmer.txt"

    # same file again -> duplicate, not indexed twice
    assert upload(client, "copy.txt", (KHMER * 30).encode())["duplicate"] is True

    assert client.delete(f"/documents/{doc['id']}").status_code == 200
    assert client.get("/documents").json() == []
    assert client.delete(f"/documents/{doc['id']}").status_code == 404
    from app.vectorstore import count_chunks
    assert count_chunks() == 0


def test_upload_errors(client):
    assert "Unsupported" in upload(client, "virus.exe", b"x")["error"]
    assert upload(client, "empty.txt", b"")["error"] == "File is empty."
    bad = upload(client, "latin1.txt", "caf\xe9".encode("latin-1"))["document"]
    assert bad["status"] == "error" and "UTF-8" in bad["error"]


def test_ask_with_sources_and_history(client, app_env):
    upload(client, "en.txt", ENGLISH.encode())
    upload(client, "km.txt", KHMER.encode())

    r = client.post("/ask", json={"question": "What is the capital of Cambodia?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] == "Phnom Penh is the capital [1]."  # <think> stripped
    assert body["sources"][0]["n"] == 1
    assert body["sources"][0]["location"] == "page 1"

    # follow-up in the same conversation sends history to the LLM
    conv = body["conversation_id"]
    r = client.post("/ask", json={"question": "តើស្រូវជាអ្វី?", "conversation_id": conv})
    system, messages = app_env.calls[-1]
    assert messages[0]["content"] == "What is the capital of Cambodia?"
    assert "Answer in Khmer" in messages[-1]["content"]

    detail = client.get(f"/conversations/{conv}").json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"] * 2
    assert client.delete(f"/conversations/{conv}").status_code == 200


def test_ask_without_documents_says_idk(client, app_env):
    r = client.post("/ask", json={"question": "តើរាជធានីកម្ពុជាគឺអ្វី?"})
    assert r.json()["answer"] == "ខ្ញុំមិនដឹងទេ ដោយផ្អែកលើឯកសាររបស់អ្នក។"
    assert r.json()["sources"] == []
    assert app_env.calls == []  # LLM was not called


def test_ask_stream(client):
    upload(client, "en.txt", ENGLISH.encode())
    r = client.post("/ask/stream", json={"question": "capital of Cambodia?"})
    events = [json.loads(line) for line in r.text.splitlines()]
    assert events[0]["type"] == "meta"
    assert "".join(e["text"] for e in events if e["type"] == "token") == "Phnom Penh is the capital [1]."
    assert events[-1]["type"] == "done" and events[-1]["sources"]


def test_ask_validation(client):
    assert client.post("/ask", json={"question": ""}).status_code == 422
    r = client.post("/ask", json={"question": "hi", "conversation_id": "nope"})
    assert r.status_code == 404


def test_model_settings_update_and_reset(client, monkeypatch):
    from app import ollama_client

    # Don't talk to a real Ollama server.
    class NoOllama:
        def list(self):
            raise ConnectionError("offline")

    monkeypatch.setattr(ollama_client, "get_ollama", lambda: NoOllama())

    r = client.get("/settings/model")
    assert r.status_code == 200
    body = r.json()
    default_top_k = body["defaults"]["top_k"]
    assert body["ollama_error"]  # listed as an error, not a crash
    assert body["values"]["ollama_model"] in body["ollama_models"]

    r = client.put("/settings/model", json={"top_k": 3, "llm_temperature": 0.5})
    assert r.status_code == 200, r.text
    assert r.json()["values"]["top_k"] == 3
    assert r.json()["values"]["llm_temperature"] == 0.5
    # Used by the app from now on, and saved to disk.
    from app.config import get_settings
    assert get_settings().top_k == 3
    assert (get_settings().data_dir / "model_settings.json").is_file()

    # Bad values are rejected and nothing changes.
    assert client.put("/settings/model", json={"llm_temperature": 5}).status_code == 422
    assert client.put("/settings/model", json={"llm_provider": "gpt"}).status_code == 422
    assert get_settings().top_k == 3

    r = client.delete("/settings/model")
    assert r.status_code == 200
    assert r.json()["values"]["top_k"] == default_top_k
    assert not (get_settings().data_dir / "model_settings.json").exists()


def _ask(client, question, **extra):
    r = client.post("/ask", json={"question": question, **extra})
    assert r.status_code == 200, r.text
    return r.json()["conversation_id"]


def test_rename_pin_and_search(client):
    upload(client, "khmer.txt", (KHMER * 30).encode())
    conv = _ask(client, "What is the capital?")

    r = client.patch(f"/conversations/{conv}", json={"title": "  My capital chat  "})
    assert r.json()["title"] == "My capital chat"
    assert client.patch(f"/conversations/{conv}", json={"title": ""}).status_code == 422
    assert client.patch(f"/conversations/{conv}", json={"pinned": True}).json()["pinned"] is True
    assert client.get("/conversations").json()[0]["pinned"] is True
    assert client.patch("/conversations/nope", json={"pinned": True}).status_code == 404

    # Search finds title and message text (incl. the answer), case-insensitive.
    assert [c["id"] for c in client.get("/search", params={"q": "CAPITAL CHAT"}).json()] == [conv]
    hit = client.get("/search", params={"q": "phnom penh"}).json()
    assert hit and hit[0]["id"] == conv and "Phnom Penh" in hit[0]["snippet"]
    # LIKE wildcards are treated as normal characters.
    assert client.get("/search", params={"q": "%"}).json() == []


def test_projects(client):
    r = client.post("/projects", json={"name": "Thesis", "description": "Rice yield"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert client.post("/projects", json={"name": ""}).status_code == 422

    # New chat directly inside the project, and move another one in.
    in_project = _ask(client, "hello", project_id=pid)
    other = _ask(client, "another question")
    assert client.patch(f"/conversations/{other}", json={"project_id": pid}).json()["project_id"] == pid
    assert client.get("/projects").json()[0]["conversation_count"] == 2
    assert {c["id"] for c in client.get("/conversations", params={"project_id": pid}).json()} == {in_project, other}

    # Remove from project with null; unknown project is rejected.
    assert client.patch(f"/conversations/{other}", json={"project_id": None}).json()["project_id"] is None
    assert client.patch(f"/conversations/{other}", json={"project_id": "nope"}).status_code == 404
    assert client.post("/ask", json={"question": "x", "project_id": "nope"}).status_code == 404

    assert client.patch(f"/projects/{pid}", json={"name": "Thesis 2"}).json()["name"] == "Thesis 2"
    # Deleting a project keeps its conversations.
    assert client.delete(f"/projects/{pid}").status_code == 200
    assert client.get(f"/conversations/{in_project}").json()["project_id"] is None


def test_migrates_old_database(app_env):
    """An app.db from before projects/pins gets the new columns, data kept."""
    import sqlite3

    from app import db
    from app.config import get_settings

    path = get_settings().sqlite_path
    path.unlink()
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
    conn.execute("INSERT INTO conversations VALUES ('c1', 'Old chat', 't', 't')")
    conn.commit()
    conn.close()

    db.init_db()
    conv = db.get_conversation("c1")
    assert conv["title"] == "Old chat" and conv["pinned"] is False and conv["project_id"] is None


def test_ask_only_selected_sources(client, app_env):
    khmer = upload(client, "khmer.txt", (KHMER * 30).encode())["document"]["id"]
    other = upload(client, "other.txt", ("Rice grows in paddy fields. " * 40).encode())["document"]["id"]

    from app import rag

    def files_searched(doc_ids):
        hits = rag.retrieve("Phnom Penh capital", [], 5, doc_ids)
        return {h.metadata["doc_id"] for h in hits}

    assert files_searched([other]) == {other}  # khmer.txt matches better, but is not selected
    assert khmer in files_searched(None)  # all sources

    r = client.post("/ask", json={"question": "What is the capital?", "doc_ids": [khmer]})
    assert r.status_code == 200 and r.json()["sources"][0]["doc_id"] == khmer
    assert client.post("/ask", json={"question": "x", "doc_ids": []}).status_code == 400
    assert client.post("/ask/stream", json={"question": "x", "doc_ids": []}).status_code == 400


def test_answer_lang_reaches_prompt(client, app_env):
    upload(client, "khmer.txt", (KHMER * 30).encode())
    client.post("/ask", json={"question": "What is the capital?", "answer_lang": "km"})
    _, messages = app_env.calls[-1]
    assert "Answer in Khmer" in messages[-1]["content"]
    assert client.post("/ask", json={"question": "x", "answer_lang": "fr"}).status_code == 422


def test_config_and_agent_endpoints(client):
    cfg = client.get("/config").json()
    assert set(cfg) == {
        "supported_extensions",
        "max_upload_mb",
        "llm_provider",
        "agent_enabled",
        "agent_web_search",
        "agent_tools",
    }
    assert cfg["agent_enabled"] is True
    assert cfg["agent_web_search"] is False  # disabled in conftest.py
    assert set(cfg["agent_tools"]) == {"rag_search", "calculator", "code_analyzer"}
    assert client.post("/retrieve", json={"query": "capital"}).status_code == 404


def test_ask_agent_modes_and_persisted_steps(client, app_env, monkeypatch):
    upload(client, "en.txt", ENGLISH.encode())

    # 1. Explicit RAG mode skips ReAct and records agent_mode="rag"
    r_rag = client.post("/ask", json={"question": "What is the capital?", "agent_mode": "rag"})
    assert r_rag.status_code == 200
    body_rag = r_rag.json()
    assert body_rag["agent_mode"] == "rag"
    assert any(step["node"] == "retrieve" for step in body_rag["agent_steps"])

    # 2. Explicit Agent mode runs ReAct loop and persists agent_mode & agent_steps
    decisions = iter(
        [
            '{"thought": "Check docs via rag_search", "tool": "rag_search", "arguments": {"query": "capital Cambodia", "broaden": false}}',
            '{"thought": "Enough evidence", "action": "answer"}',
            "<think>ok</think>Phnom Penh is the capital [1].",
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(decisions))

    r_agent = client.post("/ask", json={"question": "What is the capital?", "agent_mode": "agent"})
    assert r_agent.status_code == 200
    body_agent = r_agent.json()
    assert body_agent["agent_mode"] == "agent"
    assert body_agent["answer"] == "Phnom Penh is the capital [1]."
    assert any(step["node"] == "tool_call" and step["tool"] == "rag_search" for step in body_agent["agent_steps"])

    conv = client.get(f"/conversations/{body_agent['conversation_id']}").json()
    assistant_msg = conv["messages"][-1]
    assert assistant_msg["agent_mode"] == "agent"
    assert len(assistant_msg["agent_steps"]) == len(body_agent["agent_steps"])

    # 3. Streaming agent mode emits step events before token/done events
    stream_decisions = iter(
        [
            '{"thought": "Calculate 6 * 7", "tool": "calculator", "arguments": {"expression": "6 * 7"}}',
            '{"thought": "Got 42", "action": "answer"}',
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(stream_decisions))
    monkeypatch.setattr(app_env, "stream", lambda s, m: iter(["The answer is ", "42 [2]."]))

    r_stream = client.post(
        "/ask/stream",
        json={"question": "Calculate 6 * 7", "agent_mode": "agent"},
    )
    assert r_stream.status_code == 200
    events = [json.loads(line) for line in r_stream.text.splitlines()]
    assert events[0]["type"] == "meta"
    assert any(e["type"] == "step" and e["step"].get("tool") == "calculator" for e in events)
    assert "".join(e["text"] for e in events if e["type"] == "token") == "The answer is 42 [2]."
    assert events[-1]["type"] == "done"
    assert events[-1]["agent_mode"] == "agent"
    assert events[-1]["sources"][0]["source_type"] == "tool"

