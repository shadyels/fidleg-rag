"""Embeddings (disk-cached), BM25, and saving/loading data/index/ (spec §5).

No vector database: ~500 chunks fit in one NumPy array, and cosine similarity of
L2-normalised vectors is a single matrix product.
"""
import hashlib
import json
import pickle
import re
import subprocess
import unicodedata
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from google.genai import types
from rank_bm25 import BM25Okapi

from src.config import ROOT, Settings
from src.ingest.chunk import Chunk
from src.llm import call_with_retry, client

INDEX_DIR = ROOT / "data" / "index"
CACHE_DIR = ROOT / "data" / "cache" / "embeddings"


def tokenize(text: str) -> list[str]:
    """BM25 tokens: NFKC, lowercase, ß→ss, split on non-word characters, numbers kept, no stemming."""
    text = unicodedata.normalize("NFKC", text).lower().replace("ß", "ss")
    return re.findall(r"\w+", text)


def search_text(c: Chunk) -> str:
    """The text that BM25 and the embeddings see. The circular's parser keeps a margin number only in
    `locator`, so "Was regelt Rz 24?" could not find RS:Rz24: put it back in front, as "Rz 24" with a
    space so it tokenises the way users type it. Other chunks keep `heading\ntext` unchanged, so their
    cached embeddings stay valid."""
    prefix = f"Rz {c.locator[2:]} · " if c.doc_id == "RS" and c.locator.startswith("Rz") else ""
    return prefix + c.heading + "\n" + c.text


def l2_normalize(m: np.ndarray) -> np.ndarray:
    """Unit-length rows, so a dot product is the cosine similarity. Sizes below 3072 are not
    normalised by the API."""
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _cache_path(model: str, dim: int, task_type: str, text: str) -> Path:
    # task_type is part of the key: the same text embeds differently as document and as query
    key = hashlib.sha256(f"{model}|{dim}|{task_type}|{text}".encode()).hexdigest()
    return CACHE_DIR / f"{key}.npy"


def embed_texts(texts: list[str], settings: Settings, task_type: str, dim: int) -> np.ndarray:
    """Embed texts (RETRIEVAL_DOCUMENT or RETRIEVAL_QUERY); cached texts cost no API call."""
    paths = [_cache_path(settings.embed_model, dim, task_type, t) for t in texts]
    todo = [i for i, p in enumerate(paths) if not p.exists()]
    batch_size = settings.params["embeddings"]["batch_size"]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        result = call_with_retry(
            lambda: client(settings).models.embed_content(
                model=settings.embed_model, contents=[texts[i] for i in batch],
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=dim)),
            settings.params, f"embed {len(batch)} texts", model=settings.embed_model)
        for i, emb in zip(batch, result.embeddings):
            tmp = paths[i].with_suffix(".tmp.npy")  # write then rename: an interrupted run leaves no corrupt entry
            np.save(tmp, np.array(emb.values, dtype=np.float32))
            tmp.replace(paths[i])
    return l2_normalize(np.stack([np.load(p) for p in paths]))


def save_index(chunks: list[Chunk], embeddings: np.ndarray, out_dir: Path, info: dict) -> dict:
    """Write chunks.parquet, embeddings.npy, bm25.pkl and manifest.json; return the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([asdict(c) for c in chunks]).to_parquet(out_dir / "chunks.parquet", index=False)
    np.save(out_dir / "embeddings.npy", embeddings.astype(np.float32))
    bm25 = BM25Okapi([tokenize(search_text(c)) for c in chunks])
    (out_dir / "bm25.pkl").write_bytes(pickle.dumps(bm25))
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT)
    manifest = {
        **info,
        "chunk_count": len(chunks),
        "chunks_per_doc": dict(Counter(c.doc_id for c in chunks)),
        "version_dates": {c.doc_id: c.version_date for c in chunks},
        "n_tokens_method": "approximation: len(text) / 4",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git.stdout.strip() or "unknown",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def build_index(chunks: list[Chunk], settings: Settings, out_dir: Path = INDEX_DIR, dim: int | None = None) -> dict:
    """Embed the search text of every chunk and save the index (dim defaults to settings.yaml)."""
    dim = dim or settings.params["embeddings"]["output_dimensionality"]
    emb = embed_texts([search_text(c) for c in chunks], settings, "RETRIEVAL_DOCUMENT", dim)
    info = {"embed_model": settings.embed_model, "dimension": dim, "chunking": settings.params["chunking"]}
    return save_index(chunks, emb, out_dir, info)


def load_index(index_dir: Path = INDEX_DIR) -> dict:
    """Load what save_index wrote: {chunks, embeddings, bm25, manifest}. Never calls the API."""
    rows = pd.read_parquet(index_dir / "chunks.parquet").to_dict("records")
    chunks = [Chunk(**{**r, "page": None if pd.isna(r["page"]) else int(r["page"])}) for r in rows]
    return {
        "chunks": chunks,
        "embeddings": np.load(index_dir / "embeddings.npy"),
        "bm25": pickle.loads((index_dir / "bm25.pkl").read_bytes()),  # our own file, built by save_index
        "manifest": json.loads((index_dir / "manifest.json").read_text(encoding="utf-8")),
    }
