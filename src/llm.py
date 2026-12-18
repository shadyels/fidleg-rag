"""Gemini client wrapper: one client, rate limiting, retries with backoff (spec §8).

Why here and not in each caller: the free tier punishes bursts (HTTP 429). Every API call
(embeddings now, generation in M2) goes through call_with_retry so the limit is enforced once.
"""
import logging
import random
import time
from typing import Callable, TypeVar

from google import genai
from google.genai import errors

from src.config import Settings

log = logging.getLogger(__name__)
T = TypeVar("T")
_client: genai.Client | None = None
_last_call = 0.0


def client(settings: Settings) -> genai.Client:
    """The single shared client. The key is passed in, never logged."""
    global _client
    if _client is None:
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set: copy .env.example to .env and fill it in.")
        _client = genai.Client(api_key=settings.google_api_key)
    return _client


def call_with_retry(fn: Callable[[], T], params: dict, what: str) -> T:
    """Run fn() at most once per min_seconds_between_calls; retry HTTP 429 and 5xx with
    exponential backoff plus jitter, up to max_retries attempts. Other errors raise at once."""
    global _last_call
    rl = params["rate_limit"]
    for attempt in range(1, rl["max_retries"] + 1):
        wait = rl["min_seconds_between_calls"] - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        try:
            return fn()
        except errors.APIError as e:
            retryable = e.code == 429 or e.code >= 500
            if not retryable or attempt == rl["max_retries"]:
                raise
            delay = min(60, 2 ** attempt) + random.uniform(0, 1)
            log.warning("%s: HTTP %s, retry %d/%d in %.1f s", what, e.code, attempt, rl["max_retries"] - 1, delay)
            time.sleep(delay)
    raise AssertionError("unreachable")
