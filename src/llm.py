"""Gemini client wrapper: one client, rate limiting, retries with backoff (spec §8).

Why here and not in each caller: the free tier punishes bursts (HTTP 429). Every API call
(embeddings and generation) goes through call_with_retry so the limit is enforced once.
The free tier limits each model separately (e.g. 5 requests per minute), so each model has its
own 60 s sliding window: up to requests_per_minute calls go out at once, the next one waits until
the oldest of them is 60 s old. Embedding the query never delays the generation call after it, and
a second question shortly after the first does not wait unless the window is full.
"""
import collections
import hashlib
import json
import logging
import time
from typing import Callable, TypeVar

import httpx2  # the HTTP library google-genai uses: connection errors arrive as its exceptions
from google import genai
from google.genai import errors, types
from tenacity import RetryCallState, Retrying, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from src.config import ROOT, Settings

log = logging.getLogger(__name__)
T = TypeVar("T")
CACHE_DIR = ROOT / "data" / "cache" / "llm"
_client: genai.Client | None = None
# ponytail: per process, no lock. A race between two users may let one call too many through the
# window; the 429 backoff below handles that. Upgrade: one threading.Lock per model if concurrent
# users matter. The window is our count, not Google's: if theirs differs, a burst may still 429.
_calls: dict[str, collections.deque[float]] = {}  # model → times of its last requests_per_minute calls


def client(settings: Settings) -> genai.Client:
    """The single shared client. The key is passed in, never logged."""
    global _client
    if _client is None:
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set: copy .env.example to .env and fill it in.")
        _client = genai.Client(api_key=settings.google_api_key)
    return _client


def _wait_for_slot(model: str, rl: dict, what: str) -> None:
    """Block until the model's 60 s window has room and the last call is at least
    min_seconds_between_calls old, then take the slot."""
    calls = _calls.setdefault(model, collections.deque(maxlen=rl["requests_per_minute"]))
    now = time.monotonic()
    wait = calls[0] + 60 - now if len(calls) == calls.maxlen else 0.0  # window full: oldest must age out
    if calls:
        wait = max(wait, calls[-1] + rl["min_seconds_between_calls"] - now)
    if wait > 0:
        log.info("%s: rate limit, waiting %.1f s", what, wait)
        time.sleep(wait)
    calls.append(time.monotonic())  # a full deque drops its oldest entry


def _retryable(e: BaseException) -> bool:
    """Worth another try: rate limit, server error, or a connection that failed, timed out or dropped.
    Anything else (wrong key, wrong model ID, bad request) fails the same way every time."""
    if isinstance(e, errors.APIError):
        return e.code == 429 or e.code >= 500
    return isinstance(e, (httpx2.TimeoutException, httpx2.NetworkError, httpx2.RemoteProtocolError))


def call_with_retry(fn: Callable[[], T], params: dict, what: str, model: str = "") -> T:
    """Run fn() at most requests_per_minute times per 60 s for the same model, and at least
    min_seconds_between_calls apart (0 in settings; R0 raises it to stay under the TPM limit).
    Retry what _retryable() allows with exponential backoff plus jitter, up to max_retries attempts;
    then the original error is raised. tenacity here, not the SDK's own retry option: that one
    retries inside fn(), where attempts would skip the rate limit and backoff would count as latency."""
    rl = params["rate_limit"]

    def attempt() -> T:
        _wait_for_slot(model, rl, what)  # inside the retry: every attempt uses a slot
        return fn()

    def log_retry(state: RetryCallState) -> None:
        e = state.outcome.exception()
        reason = f"HTTP {e.code}" if isinstance(e, errors.APIError) else type(e).__name__
        log.warning("%s: %s, retry %d/%d in %.1f s", what, reason, state.attempt_number,
                    rl["max_retries"] - 1, state.next_action.sleep)

    return Retrying(stop=stop_after_attempt(rl["max_retries"]),
                    wait=wait_exponential_jitter(initial=2, max=60, jitter=1),
                    retry=retry_if_exception(_retryable), before_sleep=log_retry, reraise=True)(attempt)


def generate_json(settings: Settings, system: str, user: str, prompt_version: str, schema: dict) -> dict:
    """One JSON-mode generation call, disk-cached (spec §8, EN-01): the same request twice makes
    one API call. The cache keeps the original token counts and latency so re-runs still report them.
    Returns {text, input_tokens, output_tokens, thoughts_tokens, latency_s, cache_hit}."""
    temperature = settings.params["generation"]["temperature"]
    level = settings.gen_thinking_level  # in the key: another level must never reuse a cached answer
    request = {"model": settings.gen_model, "prompt_version": prompt_version, "system": system,
               "user": user, "temperature": temperature, "schema": schema, "thinking_level": level}
    key = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        out = {**json.loads(path.read_text(encoding="utf-8")), "cache_hit": True}
    else:
        def call():
            start = time.monotonic()  # timed here so the rate-limit wait is not counted as latency
            r = client(settings).models.generate_content(
                model=settings.gen_model, contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system, temperature=temperature,
                    response_mime_type="application/json", response_json_schema=schema,
                    thinking_config=types.ThinkingConfig(thinking_level=level) if level else None))
            return r, time.monotonic() - start

        r, latency = call_with_retry(call, settings.params, f"generate {settings.gen_model}",
                                     model=settings.gen_model)
        u = r.usage_metadata
        out = {"text": r.text or "", "input_tokens": u.prompt_token_count or 0,
               "output_tokens": u.candidates_token_count or 0,
               "thoughts_tokens": u.thoughts_token_count or 0, "latency_s": round(latency, 2)}
        if out["text"]:  # an empty (e.g. blocked) response is not cached, so a re-run retries it
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")  # write then rename: an interrupted run leaves no corrupt entry
            tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        out["cache_hit"] = False
    log.info("%s: in=%d out=%d thoughts=%d latency=%.2fs cache_hit=%s", settings.gen_model,
             out["input_tokens"], out["output_tokens"], out["thoughts_tokens"], out["latency_s"], out["cache_hit"])
    return out
