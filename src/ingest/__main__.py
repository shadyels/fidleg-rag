"""`python -m src.ingest`: download → parse → chunk → embed → write data/index/."""
import logging
import sys
from collections import Counter

from src.config import load_settings
from src.index import build_index
from src.ingest.chunk import build_chunks
from src.ingest.download import download_all


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    download_all()
    chunks = build_chunks(settings.params)
    for doc_id, n in Counter(c.doc_id for c in chunks).items():
        print(f"{doc_id:7} {n:4} chunks")
    print(f"total   {len(chunks):4} chunks")
    if not settings.google_api_key:
        print("GOOGLE_API_KEY is not set: chunks built, index not written (embedding needs the API).")
        return 1
    manifest = build_index(chunks, settings)
    print(f"index written: {manifest['embed_model']}, {manifest['dimension']} dims, {manifest['chunk_count']} chunks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
