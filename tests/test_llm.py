from types import SimpleNamespace

import pytest
from google.genai import errors

from src import llm

PARAMS = {"rate_limit": {"min_seconds_between_calls": 0, "max_retries": 3}}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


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


def test_spacing_is_per_model(monkeypatch):
    """An embedding call must not delay the generation call after it: only a repeat call to
    the same model waits out min_seconds_between_calls."""
    clock, sleeps = [1000.0], []
    monkeypatch.setattr(llm.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(llm, "_last_call", {})
    params = {"rate_limit": {"min_seconds_between_calls": 13, "max_retries": 3}}
    llm.call_with_retry(lambda: "ok", params, "test", model="a")
    llm.call_with_retry(lambda: "ok", params, "test", model="b")
    assert sleeps == []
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
