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
