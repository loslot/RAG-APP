"""
Phase 1 test: load files -> chunk them -> print what we got.

Run from the backend/ folder:
    python -m scripts.test_phase1 samples/sample_khmer.txt samples/sample_english.pdf
    python -m scripts.test_phase1 samples/sample_khmer.txt --chunk-size 200 --overlap 40
"""

import argparse
import sys
import uuid

from app.chunker import RecursiveCharacterSplitter, chunk_document
from app.config import get_settings
from app.loaders import LoaderError, load_document


def main() -> int:
    # Make sure Khmer prints correctly even if the terminal isn't set to UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")

    settings = get_settings()
    parser = argparse.ArgumentParser(description="Load + chunk documents.")
    parser.add_argument("files", nargs="+", help="Paths to .pdf / .txt / .md files")
    parser.add_argument("--chunk-size", type=int, default=settings.chunk_size)
    parser.add_argument("--overlap", type=int, default=settings.chunk_overlap)
    parser.add_argument("--show", type=int, default=3, help="How many chunks to print per file")
    args = parser.parse_args()

    splitter = RecursiveCharacterSplitter(args.chunk_size, args.overlap)
    print(f"chunk_size={args.chunk_size}  overlap={args.overlap}\n")

    exit_code = 0
    for path in args.files:
        try:
            doc = load_document(path)
        except LoaderError as exc:
            print(f"❌ {exc}\n")
            exit_code = 1
            continue

        chunks = chunk_document(doc, splitter, doc_id=uuid.uuid4().hex)
        lengths = [len(c.text) for c in chunks]
        print("=" * 70)
        print(f"📄 {doc.file_name}  type={doc.file_type}  pages={len(doc.pages)}  chars={doc.total_chars}")
        print(f"   {len(chunks)} chunks | min={min(lengths)} max={max(lengths)} "
              f"avg={sum(lengths) // len(lengths)} characters")
        print("=" * 70)

        for chunk in chunks[: args.show]:
            m = chunk.metadata
            print(f"\n--- chunk {m['chunk_index']} | page {m['page']} | {len(chunk.text)} chars ---")
            print(chunk.text)
        if len(chunks) > args.show:
            print(f"\n... ({len(chunks) - args.show} more chunks)")
        print("\nmetadata of first chunk:", chunks[0].metadata, "\n")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
