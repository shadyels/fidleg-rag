"""Evaluation metrics (spec §9): source-key matching, hit@k, status, citation validity and the
Ragas judge scores. Ragas and openai are imported inside the judge functions, so the offline tests
and the sensitivity check don't need them."""
import asyncio
import math
from pathlib import Path
from typing import Callable

from src.config import NVIDIA_BASE_URL, ROOT, Settings

# One event loop for every judge call: Ragas' sync score() makes a new loop per call, and the
# AsyncOpenAI connection pool breaks when its loop is closed under it ("Event loop is closed").
_LOOP = asyncio.new_event_loop()


def key_matches(ref_key: str, expected: str) -> bool:
    """Matching rule from eval/README.md: same doc and same locator, or, for report section
    numbers, a sub-section of the expected one ("ERL:4.3.1.3" matches "ERL:4.3.1").
    The "." guard keeps "4.3.10" from matching "4.3.1" and "Rz10" from matching "Rz1"."""
    return ref_key == expected or ref_key.startswith(expected + ".")


def hit_at_k(retrieved: list[str], expected: list[str]) -> bool:
    """Spec §9: at least one expected source key is among the retrieved ref_keys."""
    return any(key_matches(r, e) for r in retrieved for e in expected)


def source_recall(retrieved: list[str], expected: list[str]) -> float:
    """Spec §9a: share of the expected keys that were retrieved. Shows whether list questions
    (e.g. Q06 with 8 margin numbers) get everything they need, which hit@k cannot."""
    return sum(any(key_matches(r, e) for r in retrieved) for e in expected) / len(expected)


# eval_set.csv expected_behavior → the status the model should return (spec §9, status_correct)
EXPECTED_STATUS = {"answer": "answered", "not_covered": "not_covered",
                   "decline_advice": "out_of_scope", "clarify": "clarification_needed"}


def status_correct(expected_behavior: str, status: str | None) -> bool:
    """Spec §9: the returned status is the one eval_set.csv expects."""
    return EXPECTED_STATUS[expected_behavior] == status


def citation_valid(gen: dict) -> bool:
    """Spec §9: answered, at least one citation, and none pointing outside the supplied sources."""
    return gen["status"] == "answered" and bool(gen["citations"]) and not gen["invalid_citations"]


def _answers(model: str, api_key: str) -> bool:
    """One tiny call (the check_models test call): does this judge answer right now?"""
    from src.check_models import check_judge
    try:
        check_judge(model, api_key)
        return True
    except Exception:  # HTTP error, timeout, missing key: all mean "not usable now"
        return False


def choose_judge(settings: Settings, is_up: Callable[[str], bool] | None = None) -> str:
    """One judge per run, so R0, R1 and R2 are graded by the same model: JUDGE_MODEL if it answers
    a tiny call now; otherwise JUDGE_FALLBACK_MODEL if one is set; otherwise JUDGE_MODEL anyway, and
    its failures are recorded per sample. The fallback itself is not pre-checked: if it fails too,
    the per-sample errors show it the same way."""
    is_up = is_up or (lambda m: _answers(m, settings.nvidia_api_key))
    if not settings.judge_fallback_model or is_up(settings.judge_model):
        return settings.judge_model
    return settings.judge_fallback_model


def judge_llm(settings: Settings, model: str):
    """The Ragas judge on NVIDIA's OpenAI-compatible endpoint, disk-cached (a re-run makes no judge
    calls). One cache folder per judge model: Ragas' cache key holds the prompt but not the model,
    so a shared folder would serve one judge's verdicts as another's. max_tokens is high because reasoning tokens count against it:
    at 4096, nemotron-3.5-lightning ran out before the JSON on all three metrics (M4a probe); at 16384,
    nemotron-3.5-super-vl ran out once (Q06, answer correctness)."""
    from openai import AsyncOpenAI
    from ragas.cache import DiskCacheBackend
    from ragas.llms import llm_factory
    if not settings.nvidia_api_key:
        raise RuntimeError("NVIDIA_API_KEY is not set in .env (needed for the evaluation judge).")
    # ponytail: no explicit rate limit: sequential calls stay far below NVIDIA's 40 requests/min (owner, 2026-12-19),
    # and the openai client backs off on 429. Add spacing if NVIDIA 429s.
    client = AsyncOpenAI(base_url=NVIDIA_BASE_URL, api_key=settings.nvidia_api_key, timeout=300, max_retries=3)
    return llm_factory(model, client=client, max_tokens=32768,
                       cache=DiskCacheBackend(str(judge_cache_dir(model))))


def judge_cache_dir(model: str) -> Path:
    """One folder per judge model (see judge_llm). Also read by eval/spotcheck_view.py."""
    return ROOT / "data" / "cache" / "ragas" / model.replace("/", "_")


def ragas_scores(llm, question: str, answer: str, contexts: list[str], reference: str,
                 recall: bool) -> tuple[dict, list[str]]:
    """(scores, errors). Faithfulness, answer correctness and, if `recall`, context recall (R0 has
    no retrieval, so none). AnswerCorrectness weights [1, 0] = the factual part only, so no
    embeddings are needed. A judge error becomes None plus its text and the run goes on: one
    failing sample must not stop a 5-hour run or retry in a loop."""
    from ragas.metrics.collections import AnswerCorrectness, ContextRecall, Faithfulness
    jobs = {"faithfulness": (Faithfulness(llm=llm), dict(user_input=question, response=answer, retrieved_contexts=contexts)),
            "answer_correctness": (AnswerCorrectness(llm=llm, weights=[1.0, 0.0]),
                                   dict(user_input=question, response=answer, reference=reference)),
            "context_recall": (ContextRecall(llm=llm), dict(user_input=question, retrieved_contexts=contexts, reference=reference))}
    if not recall:
        del jobs["context_recall"]
    scores, errors = dict.fromkeys(["faithfulness", "answer_correctness", "context_recall"]), []
    for name, (metric, kwargs) in jobs.items():
        try:
            value = float(_LOOP.run_until_complete(metric.ascore(**kwargs)).value)
            if math.isnan(value):  # Ragas returns NaN, not an error, when the judge finds no statements
                errors.append(f"{name}: judge returned NaN")
            else:
                scores[name] = value
        except Exception as e:  # judge/HTTP/parse error of any kind: record it, keep the run going
            errors.append(f"{name}: {type(e).__name__}: {str(e)[:300]}")
    return scores, errors
