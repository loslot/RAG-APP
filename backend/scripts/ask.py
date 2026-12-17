"""
Phase 3 test: chat with your indexed documents in the terminal.

    python -m scripts.ask                      # interactive, keeps history
    python -m scripts.ask "What is RAG?"       # one question

Index files first with scripts.index_files (or the /upload endpoint).
"""

import sys

from app import agent, db
from app.llm import LLMError
from app.ollama_client import OllamaUnavailable


def answer(question: str, conv_id: str | None) -> str | None:
    print("\n🤖 ", end="", flush=True)
    started_text = False
    try:
        for event in agent.ask_stream(question, conv_id):
            if event["type"] == "meta":
                conv_id = event["conversation_id"]
            elif event["type"] == "step":
                step = event["step"]
                if step.get("node") in ("tool_call", "reason") and not started_text:
                    print(f"[{step['stage']}] {step['detail']}\n   ", end="", flush=True)
            elif event["type"] == "token":
                started_text = True
                print(event["text"], end="", flush=True)
            elif event["type"] == "done":
                print("\n")
                for s in event["sources"]:
                    loc = s.get("url") or s["location"]
                    print(f"   📎 [{s['n']}] {s['file_name']} — {loc} (score {s['score']:.2f})")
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
