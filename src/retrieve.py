"""Retrieval (spec §6): dense, BM25 and hybrid (RRF), all with the same signature.

Why one signature: R1 and R2 must differ only in the retrieval function (CLAUDE.md), so the
evaluation passes `dense` or `hybrid` and nothing else changes.
"""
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


def dense(q: str, k: int, index: dict, settings: Settings) -> list[ScoredChunk]:
    """Cosine similarity: both sides are L2-normalised, so it is one matrix-vector product.
    The size comes from the manifest, so a 3072-dim index (sensitivity check) works unchanged."""
    return _top(index["embeddings"] @ embed_query(q, settings, index["manifest"]["dimension"]), k, index)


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
    """Top-N candidates from dense and from BM25, fused with RRF, top k returned."""
    p = settings.params["retrieval"]
    n = p["candidates_per_retriever"]
    lists = [dense(q, n, index, settings), bm25(q, n, index, settings)]
    by_id = {s.chunk.chunk_id: s.chunk for hits in lists for s in hits}
    fused = rrf([[s.chunk.chunk_id for s in hits] for hits in lists], p["rrf_k"])
    best = sorted(fused.items(), key=lambda kv: -kv[1])[:k]
    return [ScoredChunk(by_id[cid], score, r) for r, (cid, score) in enumerate(best, 1)]
