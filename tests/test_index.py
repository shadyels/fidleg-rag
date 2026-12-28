from types import SimpleNamespace

import numpy as np
import pytest

from src import index
from src.index import l2_normalize, load_index, save_index, search_text, tokenize
from src.ingest.chunk import Chunk


def _chunk(i: int, text: str) -> Chunk:
    return Chunk(f"RS:Rz{i}#0", "RS", f"Rz{i}", "Heading", text, 3, "2024-10-31", "final", "https://x", 5)


def test_tokenize_rules():
    assert tokenize("Rz 29: Straße, Retrozessionen (10 %)") == ["rz", "29", "strasse", "retrozessionen", "10"]
    assert tokenize("Ｒｚ") == ["rz"]  # NFKC folds full-width letters


def test_l2_normalize():
    m = l2_normalize(np.array([[3.0, 4.0], [0.0, 2.0]]))
    assert np.allclose(np.linalg.norm(m, axis=1), 1.0)


def test_interrupted_embedding_write_leaves_no_cache_entry(tmp_path, monkeypatch):
    """A half-written file under the final name would be loaded as a cache hit on the next run."""
    result = SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0])])
    monkeypatch.setattr(index, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(index, "call_with_retry", lambda *args, **kwargs: result)
    settings = SimpleNamespace(embed_model="m", params={"embeddings": {"batch_size": 20}})
    real_save = np.save

    def interrupted(path, array):
        path.write_bytes(b"half")
        raise KeyboardInterrupt
    monkeypatch.setattr(np, "save", interrupted)
    with pytest.raises(KeyboardInterrupt):
        index.embed_texts(["a"], settings, "RETRIEVAL_QUERY", 2)
    assert not index._cache_path("m", 2, "RETRIEVAL_QUERY", "a").exists()

    monkeypatch.setattr(np, "save", real_save)
    assert np.allclose(index.embed_texts(["a"], settings, "RETRIEVAL_QUERY", 2), [[0.6, 0.8]])


def test_save_load_roundtrip(tmp_path):
    # 3 chunks: with only 2, BM25Okapi's IDF for a term in 1 of 2 docs is log(1) = 0
    chunks = [_chunk(1, "Erster Text"), _chunk(2, "Zweiter Text"), _chunk(3, "Dritter Text")]
    emb = l2_normalize(np.random.default_rng(0).normal(size=(3, 8)))
    save_index(chunks, emb, tmp_path, {"embed_model": "test", "dimension": 8})
    loaded = load_index(tmp_path)
    assert [c.chunk_id for c in loaded["chunks"]] == ["RS:Rz1#0", "RS:Rz2#0", "RS:Rz3#0"]
    assert np.allclose(loaded["embeddings"], emb)
    assert loaded["bm25"].get_scores(["zweiter"]).argmax() == 1
    assert loaded["manifest"]["chunks_per_doc"] == {"RS": 3}


def test_search_text_prefixes_only_rs_margin_numbers():
    other = Chunk("FIDLEG:Art8#0", "FIDLEG", "Art8", "Art. 8", "Text", None, "2024-01-01", "final", "https://x", 1)
    assert search_text(other) == "Art. 8\nText"
    assert search_text(_chunk(24, "Text")) == "Rz 24 · Heading\nText"


def test_committed_index_makes_margin_numbers_searchable():
    # Q21 asks "Was regelt Rz 24 …?": the shipped BM25 index must hold "rz" and the number for each Rz chunk
    index = load_index()
    rz = [(i, c) for i, c in enumerate(index["chunks"]) if c.doc_id == "RS" and c.locator.startswith("Rz")]
    assert len(rz) == 31
    for i, c in rz:
        assert {"rz", c.locator[2:]} <= index["bm25"].doc_freqs[i].keys(), c.chunk_id
