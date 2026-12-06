"""
Phase 3 test: chat with your indexed documents in the terminal.

    python -m scripts.ask                      # interactive, keeps history
    python -m scripts.ask "What is RAG?"       # one question

Index files first with scripts.index_files (or the /upload endpoint).
"""

import sys

from app import db, rag
from app.llm import LLMError
from app.ollama_client import OllamaUnavailable


def answer(question: str, conv_id: str | None) -> str | None:
    print("\n🤖 ", end="", flush=True)
    try:
        for event in rag.ask_stream(question, conv_id):
            if event["type"] == "meta":
                conv_id = event["conversation_id"]
            elif event["type"] == "token":
                print(event["text"], end="", flush=True)
            elif event["type"] == "done":
                print("\n")
                for s in event["sources"]:
                    print(f"   📎 [{s['n']}] {s['file_name']} — {s['location']} (score {s['score']:.2f})")
    except (LLMError, OllamaUnavailable) as exc:
        print(f"\n❌ {exc}")
    print()
    return conv_id


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db.init_db()
    if len(sys.argv) > 1:
        answer(" ".join(sys.argv[1:]), None)
        return
    print("Ask about your documents (Khmer or English). Empty line = quit.")
    conv_id = None
    while question := input("🧑 ").strip():
        conv_id = answer(question, conv_id)


if __name__ == "__main__":
    main()
