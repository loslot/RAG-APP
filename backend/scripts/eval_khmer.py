"""
Khmer answer test: ask a fixed list of questions and save the answers + timings
to a Markdown report, so models and prompt changes can be compared fairly.

    python -m scripts.eval_khmer                                  # model from .env / UI settings
    python -m scripts.eval_khmer --models gemma3:4b,qwen3:4b-instruct-2507-q4_K_M
    python -m scripts.eval_khmer --questions my_questions.txt

Nothing is written to the chat history. Reports go to data/eval/.
Ollama only. Each model is unloaded after its run, to free RAM for the next one.
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from app import rag
from app.config import get_settings
from app.llm import LLMError, OllamaProvider, get_llm, strip_think
from app.ollama_client import get_ollama

DEFAULT_QUESTIONS = Path(__file__).with_name("khmer_questions.txt")


def read_questions(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [q.strip() for q in lines if q.strip() and not q.lstrip().startswith("#")]


def make_provider(model: str | None):
    if not model:
        return get_llm()
    provider = OllamaProvider()
    provider.model = model
    provider.think = False  # comparisons use non-thinking runs (gemma3 can't think at all)
    provider.options["num_predict"] = get_settings().llm_max_tokens
    return provider


def run_model(provider, questions: list[str]) -> list[dict]:
    results = []
    for i, question in enumerate(questions, 1):
        print(f"  [{i}/{len(questions)}] {question[:50]}", flush=True)
        search_text, lang = rag.choose_language(question)
        hits = rag.retrieve(search_text, [], get_settings().top_k)
        start = time.perf_counter()
        if not hits:
            raw = answer = rag.IDK[lang]
        else:
            system, messages = rag.build_messages(question, hits, [], lang)
            try:
                raw = strip_think(provider.generate(system, messages))
            except LLMError as exc:
                raw = f"ERROR: {exc}"
            answer = rag.finish_answer(raw, lang)
        results.append({
            "question": question,
            "seconds": time.perf_counter() - start,
            "raw": raw,
            "answer": answer,
            "sources": [f"{h.metadata.get('file_name')} ({h.metadata.get('location')}, {h.score:.2f})" for h in hits],
        })
    return results


def unload(model: str) -> None:
    try:
        get_ollama().generate(model=model, prompt="", keep_alive=0)
    except Exception:
        pass


def write_report(runs: dict[str, list[dict]], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = out_dir / f"khmer_eval_{stamp}.md"
    s = get_settings()
    lines = [f"# Khmer answer test — {stamp}", "",
             f"temperature={s.llm_temperature}, top_k={s.top_k}, context_token_budget={s.context_token_budget}", "",
             "## Summary", ""]
    for model, results in runs.items():
        total = sum(r["seconds"] for r in results)
        cleaned = sum(r["raw"] != r["answer"] for r in results)
        lines.append(f"- **{model}**: {total:.0f} s total, {total / len(results):.1f} s per question, "
                     f"cleanup changed {cleaned}/{len(results)} answers")
    questions = [r["question"] for r in next(iter(runs.values()))]
    for i, question in enumerate(questions):
        lines += ["", "---", "", f"## {i + 1}. {question}"]
        for model, results in runs.items():
            r = results[i]
            lines += ["", f"### {model} — {r['seconds']:.1f} s", "", r["answer"]]
            if r["raw"] != r["answer"]:
                lines += ["", "<details><summary>Before cleanup</summary>", "", r["raw"], "", "</details>"]
            if r["sources"]:
                lines += ["", "Sources: " + "; ".join(r["sources"])]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", help="comma-separated Ollama models to compare (default: current model)")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    args = parser.parse_args()

    questions = read_questions(args.questions)
    models = [m.strip() for m in args.models.split(",")] if args.models else [None]
    runs: dict[str, list[dict]] = {}
    for model in models:
        provider = make_provider(model)
        name = f"{provider.name}: {provider.model}"
        print(f"\n== {name} ==")
        runs[name] = run_model(provider, questions)
        if len(models) > 1:
            unload(provider.model)

    path = write_report(runs, get_settings().data_dir / "eval")
    print(f"\nReport: {path}")


if __name__ == "__main__":
    main()
