import numpy as np
import pytest

from src import retrieve
from src.config import load_settings
from src.index import l2_normalize, load_index, save_index
from src.retrieve import hybrid, named_refs, rrf
from tests.test_index import _chunk


def test_rrf_ordering():
    # "b" is 2nd and 1st → highest; "a" is 1st in one list only; "d" 3rd in one list only
    scores = rrf([["a", "b", "c"], ["b", "c", "d"]], k=60)
    assert sorted(scores, key=lambda x: -scores[x]) == ["b", "c", "a", "d"]
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)


def test_hybrid_returns_k_unique_chunks(tmp_path, monkeypatch):
    texts = ["Retrozessionen offenlegen", "Kosten und Gebühren", "Retrozessionen: Bandbreite der Retrozessionen",
             "Risikoaufklärung", "Angemessenheit prüfen"]
    emb = l2_normalize(np.random.default_rng(0).normal(size=(5, 8)))
    save_index([_chunk(i, t) for i, t in enumerate(texts, 1)], emb, tmp_path, {"dimension": 8})
    index = load_index(tmp_path)
    monkeypatch.setattr(retrieve, "embed_query", lambda q, s, dim: emb[2])  # no API call
    hits = hybrid("Retrozessionen", 3, index, load_settings())
    ids = [h.chunk.chunk_id for h in hits]
    assert len(ids) == 3 == len(set(ids))
    assert [h.rank for h in hits] == [1, 2, 3]
    assert ids[0] == "RS:Rz3#0"  # top in dense (it is the query vector) and in BM25


def test_named_refs_reads_margin_numbers_articles_and_annexes():
    assert named_refs("Was regelt Rz 24 des Rundschreibens 2025/2?") == ["RS:Rz24"]  # Q21; "2025/2" is no Rz
    assert named_refs("rz24 und Rz. 25") == ["RS:Rz24", "RS:Rz25"]
    assert named_refs("Randziffern 8, 9–11 und 26") == ["RS:Rz8", "RS:Rz9", "RS:Rz10", "RS:Rz11", "RS:Rz26"]
    assert named_refs("Was gilt nach Art. 8 FIDLEG?") == ["FIDLEG:Art8"]
    assert named_refs("Artikel 12 der Finanzdienstleistungsverordnung") == ["FIDLEV:Art12"]
    assert named_refs("Was steht in Art. 8?") == ["FIDLEG:Art8", "FIDLEV:Art8"]  # no law named: both
    assert named_refs("Anhang 1 FIDLEV") == ["FIDLEV:Anhang1"]
    assert named_refs("die Art seiner Anlageberatung") == []  # Q05: "Art" the German word, no number


def test_named_chunks_go_first_and_k_stays():
    index = load_index()  # the committed index: no API call
    hits = [retrieve.ScoredChunk(c, 0.5, r) for r, c in enumerate(index["chunks"][100:112], 1)]
    out = retrieve.with_named("Was regelt Rz 24?", hits, 12, index)
    assert [h.chunk.ref_key for h in out][0] == "RS:Rz24" and len(out) == 12
    assert [h.chunk.chunk_id for h in out[1:]] == [h.chunk.chunk_id for h in hits[:11]]  # the 12th drops out
    assert [h.rank for h in out] == list(range(1, 13))
    capped = retrieve.with_named("Rz 1–20", hits, 12, index)
    assert [h.chunk.ref_key for h in capped[:7]] == [f"RS:Rz{i}" for i in range(1, 7)] + [hits[0].chunk.ref_key]
    assert retrieve.with_named("Retrozessionen", hits, 12, index) == hits  # nothing named: unchanged
