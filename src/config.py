"""Load secrets/model IDs (.env or Streamlit secrets) and parameters (settings.yaml) into one object.

Why split: secrets and model IDs change per machine/deployment; parameters are part of the
evaluated design and are frozen after the sensitivity check (build spec §9a).
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"  # OpenAI-compatible; the judge always runs here


@dataclass(frozen=True)
class Settings:
    google_api_key: str = field(repr=False)  # repr=False: never shows up in logs or tracebacks
    nvidia_api_key: str = field(repr=False)  # evaluation judge only; not needed on Streamlit Cloud
    gen_model: str
    judge_model: str
    judge_fallback_model: str  # "" = no fallback; used for a whole run if JUDGE_MODEL doesn't answer
    embed_model: str
    gen_thinking_level: str  # minimal|low|medium|high|xhigh; "" = the model's default
    params: dict  # the parsed config/settings.yaml, sections as in the file


def _secret(name: str) -> str:
    """Environment / .env first; on Streamlit Cloud fall back to st.secrets."""
    value = os.getenv(name, "")
    if value:
        return value
    try:
        import streamlit as st
        return str(st.secrets.get(name, ""))
    except Exception:  # no streamlit, or no secrets.toml: both mean "not set"
        return ""


def load_settings(settings_file: Path = ROOT / "config" / "settings.yaml") -> Settings:
    """Build Settings. A missing API key is allowed here (unit tests run offline);
    callers that need the API check it themselves."""
    load_dotenv(ROOT / ".env")
    return Settings(
        google_api_key=_secret("GOOGLE_API_KEY"),
        nvidia_api_key=_secret("NVIDIA_API_KEY"),
        gen_model=_secret("GEN_MODEL"),
        judge_model=_secret("JUDGE_MODEL"),
        judge_fallback_model=_secret("JUDGE_FALLBACK_MODEL"),
        embed_model=_secret("EMBED_MODEL"),
        gen_thinking_level=_secret("GEN_THINKING_LEVEL"),
        params=yaml.safe_load(settings_file.read_text(encoding="utf-8")),
    )
