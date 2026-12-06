"""
Phase 2 test: index files into Chroma, then run a similarity search.

    python -m scripts.index_files samples/sample_khmer.txt samples/sample_english.txt
    python -m scripts.index_files --search "What is the capital of Cambodia?"
    python -m scripts.index_files --search "តើរាជធានីរបស់កម្ពុជាគឺអ្វី?"
"""

import argparse
import sys
from pathlib import Path

from app import db, ingest
from app.embeddings import embed_query
from app.ollama_client import OllamaUnavailable
from app.vectorstore import count_chunks, search


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--search", help="Question to search for")
    parser.add_argument("-k", type=int, default=3)
    args = parser.parse_args()
    db.init_db()

    for name in args.files:
        path = Path(name)
        with path.open("rb") as f:
            tmp, size, sha = ingest.save_stream(f, 10**10)
        if (existing := db.find_document_by_hash(sha)) is not None:
            tmp.unlink()
            print(f"⏭  {path.name} already indexed ({existing['num_chunks']} chunks)")
            continue
        record = db.create_document(path.name, path.suffix.lstrip("."), size, sha)
        stored = ingest.store_file(tmp, record["id"], path.name)
        ingest.process_document(record["id"], stored, path.name)
        record = db.get_document(record["id"])
        if record["status"] == "ready":
            print(f"✅ {path.name}: {record['num_chunks']} chunks stored")
        else:
            print(f"❌ {path.name}: {record['error']}")

    print(f"\nTotal chunks in Chroma: {count_chunks()}")

    if args.search:
        try:
            vector = embed_query(args.search)
        except OllamaUnavailable as exc:
            print(f"❌ {exc}")
            return 1
        print(f"\nQuery vector has {len(vector)} dimensions. First 5: {[round(v, 3) for v in vector[:5]]}")
        print(f"Top {args.k} results for: {args.search}\n")
        for hit in search(vector, args.k):
            m = hit.metadata
            print(f"score={hit.score:.3f} | {m['file_name']} ({m['location']})")
            print("   " + hit.text[:150].replace("\n", " ") + "...\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
