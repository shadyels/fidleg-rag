"""Retrieval (spec §6): dense, BM25 and hybrid (RRF), all with the same signature.

Why one signature: R1 and R2 must differ only in the retrieval function (CLAUDE.md), so the
evaluation passes `dense` or `hybrid` and nothing else changes.
"""
import re
from dataclasses import dataclass

import numpy as np

from src.config import Settings
from src.index import embed_texts, tokenize
from src.ingest.chunk import Chunk


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float
    rank: int  # 1-based


def _top(scores: np.ndarray, k: int, index: dict) -> list[ScoredChunk]:
    # stable sort: equal scores keep document order, so runs are reproducible
    order = np.argsort(-scores, kind="stable")[:k]
    return [ScoredChunk(index["chunks"][i], float(scores[i]), r) for r, i in enumerate(order, 1)]


def embed_query(q: str, settings: Settings, dim: int) -> np.ndarray:
    """Query vector through the same disk cache as the chunks (task type RETRIEVAL_QUERY)."""
    return embed_texts([q], settings, "RETRIEVAL_QUERY", dim)[0]


def _dense(q: str, k: int, index: dict, settings: Settings) -> list[ScoredChunk]:
    """Cosine similarity: both sides are L2-normalised, so it is one matrix-vector product.
    The size comes from the manifest, so a 3072-dim index (sensitivity check) works unchanged."""
    return _top(index["embeddings"] @ embed_query(q, settings, index["manifest"]["dimension"]), k, index)


def dense(q: str, k: int, index: dict, settings: Settings) -> list[ScoredChunk]:
    """R1: dense retrieval, then the passages the question names by number go first."""
    return with_named(q, _dense(q, k, index, settings), k, index)


def bm25(q: str, k: int, index: dict, settings: Settings) -> list[ScoredChunk]:
    """Keyword scores with the same tokeniser the index was built with."""
    return _top(index["bm25"].get_scores(tokenize(q)), k, index)


def rrf(rankings: list[list[str]], k: int) -> dict[str, float]:
    """Reciprocal rank fusion: score = Σ 1/(k + rank) over the rankings an item appears in.
    Uses ranks only, so BM25 and cosine scores need no common scale."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return scores


def hybrid(q: str, k: int, index: dict, settings: Settings) -> list[ScoredChunk]:
    """R2: top-N candidates from dense and from BM25, fused with RRF, top k returned; then the
    passages the question names by number go first, as in dense()."""
    p = settings.params["retrieval"]
    n = p["candidates_per_retriever"]
    lists = [_dense(q, n, index, settings), bm25(q, n, index, settings)]
    by_id = {s.chunk.chunk_id: s.chunk for hits in lists for s in hits}
    fused = rrf([[s.chunk.chunk_id for s in hits] for hits in lists], p["rrf_k"])
    best = sorted(fused.items(), key=lambda kv: -kv[1])[:k]
    return with_named(q, [ScoredChunk(by_id[cid], score, r) for r, (cid, score) in enumerate(best, 1)], k, index)


# Lookup by number (owner decisions 2026-12-20, docs/05_roadmap.md). Search can't be trusted to find
# "Rz 24": "rz" is in over 100 chunks, so BM25 ranked RS:Rz24 only 36th for Q21. When a question
# names a passage, we know which one it means. "Rz N" is the FINAL circular only (BR-03): the
# reports' draft numbers still arrive through retrieval, so the answer can point out the difference.
LOOKUP_MAX = 6  # at most 6 looked-up chunks: at least half of the sources still come from retrieval
_NUMS = r"\d+[a-z]?(?:\s*(?:[-–]|bis)\s*\d+)?(?:\s*(?:,|und|sowie)\s*\d+[a-z]?(?:\s*(?:[-–]|bis)\s*\d+)?)*"
_RZ = re.compile(rf"\b(?:randziffern?|rz\.?)\s*({_NUMS})", re.I)
_ART = re.compile(rf"\b(?:artikel|art\.?)\s*({_NUMS})", re.I)  # a number must follow: "die Art seiner …" is no article
_ANHANG = re.compile(rf"\banhang\s*({_NUMS})", re.I)
_LAWS = {"FIDLEG": re.compile(r"fidleg|finanzdienstleistungsgesetz", re.I),
         "FIDLEV": re.compile(r"fidlev|finanzdienstleistungsverordnung", re.I)}


def _numbers(group: str) -> list[str]:
    """'8, 9–11 und 26' → ['8', '9', '10', '11', '26']."""
    out = []
    for a, b in re.findall(r"(\d+[a-z]?)(?:\s*(?:[-–]|bis)\s*(\d+))?", group):
        out += [str(n) for n in range(int(a), int(b) + 1)] if b and a.isdigit() else [a]
    return out


def named_refs(q: str) -> list[str]:
    """ref_keys the question names: RS:Rz24, FIDLEG:Art8, FIDLEV:Anhang1. An article or annex goes
    to the law the question names, or to both laws if it names none."""
    named = [law for law, pattern in _LAWS.items() if pattern.search(q)]
    # ponytail: both laws named → every article is looked up in both; pair each with its nearest law if that misleads
    laws = named if len(named) == 1 else list(_LAWS)
    refs = [f"RS:Rz{n}" for m in _RZ.finditer(q) for n in _numbers(m.group(1))]
    refs += [f"{law}:{kind}{n}" for kind, pattern in (("Art", _ART), ("Anhang", _ANHANG))
             for m in pattern.finditer(q) for n in _numbers(m.group(1)) for law in laws]
    return refs


def with_named(q: str, hits: list[ScoredChunk], k: int, index: dict) -> list[ScoredChunk]:
    """Named chunks first (at most LOOKUP_MAX), then the retrieved ones; still k in total, so the
    lowest-ranked retrieved chunks drop out. A looked-up chunk keeps its retrieval score if it was
    retrieved, else 0.0. Refs not in the index (e.g. Rz 99) are ignored."""
    by_ref: dict[str, list[Chunk]] = {}
    for c in index["chunks"]:
        by_ref.setdefault(c.ref_key, []).append(c)
    pinned = list({c.chunk_id: c for r in named_refs(q) for c in by_ref.get(r, [])}.values())[:LOOKUP_MAX]
    if not pinned:
        return hits
    ids = {c.chunk_id for c in pinned}
    score = {h.chunk.chunk_id: h.score for h in hits}
    chunks = (pinned + [h.chunk for h in hits if h.chunk.chunk_id not in ids])[:k]
    return [ScoredChunk(c, score.get(c.chunk_id, 0.0), r) for r, c in enumerate(chunks, 1)]
