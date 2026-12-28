from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors

from src import llm

PARAMS = {"rate_limit": {"requests_per_minute": 5, "min_seconds_between_calls": 0, "max_retries": 3}}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm, "_calls", {})  # each test starts with empty rate-limit windows


def _failing(codes):
    """A fake API call that raises APIError with the given codes, then returns 'ok'."""
    codes = list(codes)

    def call():
        if codes:
            raise errors.APIError(codes.pop(0), {"error": {"message": "x", "status": "X"}})
        return "ok"
    return call


def test_retries_429_and_5xx_then_succeeds():
    assert llm.call_with_retry(_failing([429, 503]), PARAMS, "test") == "ok"


def test_gives_up_after_max_retries():
    with pytest.raises(errors.APIError):
        llm.call_with_retry(_failing([429, 429, 429]), PARAMS, "test")


def test_does_not_retry_client_errors():
    call = _failing([400])
    with pytest.raises(errors.APIError):
        llm.call_with_retry(call, PARAMS, "test")


@pytest.mark.parametrize("error", [httpx2.ConnectError, httpx2.ReadTimeout, httpx2.RemoteProtocolError])
def test_retries_connection_errors(error):
    outcomes = [error("x"), "ok"]

    def call():
        out = outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out
    assert llm.call_with_retry(call, PARAMS, "test") == "ok"


def _fake_clock(monkeypatch) -> tuple[list[float], list[float]]:
    """A clock that only moves when the test moves it or when the code sleeps."""
    clock, sleeps = [1000.0], []
    monkeypatch.setattr(llm.time, "monotonic", lambda: clock[0])

    def sleep(s):
        sleeps.append(s)
        clock[0] += s
    monkeypatch.setattr(llm.time, "sleep", sleep)
    return clock, sleeps


def test_window_is_per_model(monkeypatch):
    """5 calls to a model within 60 s go out at once; the 6th waits until the oldest is 60 s old.
    Another model has its own window: embedding the query never delays generation."""
    clock, sleeps = _fake_clock(monkeypatch)
    for _ in range(5):  # at 1000, 1001, ..., 1004
        llm.call_with_retry(lambda: "ok", PARAMS, "test", model="a")
        clock[0] += 1
    llm.call_with_retry(lambda: "ok", PARAMS, "test", model="b")
    assert sleeps == []
    llm.call_with_retry(lambda: "ok", PARAMS, "test", model="a")  # at 1005: oldest is 5 s old
    assert sleeps == [pytest.approx(55)]
    clock[0] += 1  # at 1061: the second call (1001) is now 60 s old, so the 7th goes out at once
    llm.call_with_retry(lambda: "ok", PARAMS, "test", model="a")
    assert sleeps == [pytest.approx(55)]


def test_every_retry_uses_a_rate_limit_slot(monkeypatch):
    """The retry wraps the rate limit, not the other way round: with room for 1 call per 60 s, the
    second attempt waits for the backoff and then for the rest of the window."""
    clock, sleeps = _fake_clock(monkeypatch)
    params = {"rate_limit": {**PARAMS["rate_limit"], "requests_per_minute": 1}}
    llm.call_with_retry(_failing([429]), params, "test", model="a")
    backoff, slot = sleeps
    assert 2 <= backoff <= 3
    assert backoff + slot == pytest.approx(60)


def test_min_gap_still_applies(monkeypatch):
    """R0 spaces whole-corpus prompts by the TPM limit through min_seconds_between_calls
    (eval/run_eval.py), on top of the window."""
    clock, sleeps = _fake_clock(monkeypatch)
    params = {"rate_limit": {**PARAMS["rate_limit"], "min_seconds_between_calls": 13}}
    llm.call_with_retry(lambda: "ok", params, "test", model="a")
    clock[0] += 1
    llm.call_with_retry(lambda: "ok", params, "test", model="a")
    assert sleeps == [pytest.approx(12)]


def test_generate_json_second_call_is_cache_hit(tmp_path, monkeypatch):
    calls = []
    usage = SimpleNamespace(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=None)

    def fake_generate(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(text='{"status": "answered"}', usage_metadata=usage)

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))
    monkeypatch.setattr(llm, "client", lambda settings: fake)
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    settings = SimpleNamespace(gen_model="m", gen_thinking_level="low",
                               params={**PARAMS, "generation": {"temperature": 0.0}})
    first = llm.generate_json(settings, "sys", "user", "1.0", {"type": "object"})
    second = llm.generate_json(settings, "sys", "user", "1.0", {"type": "object"})
    assert len(calls) == 1
    assert (first["cache_hit"], second["cache_hit"]) == (False, True)
    assert second["text"] == first["text"] and second["input_tokens"] == 100
    assert calls[0]["config"].thinking_config.thinking_level == "LOW"

    # another thinking level is another request: it must not reuse the cached answer
    third = llm.generate_json(SimpleNamespace(**{**vars(settings), "gen_thinking_level": "high"}),
                              "sys", "user", "1.0", {"type": "object"})
    assert len(calls) == 2 and third["cache_hit"] is False
