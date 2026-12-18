"""Download the five sources listed in data/sources.yaml to data/raw/.

Why the content check: FINMA and Fedlex return an HTML error/consent page with HTTP 200 when a
URL breaks. Parsing that as a PDF or XML would fail later and less clearly, so fail here.
"""
from pathlib import Path

import requests
import yaml

from src.config import ROOT

RAW_DIR = ROOT / "data" / "raw"
EXT = {"pdf": "pdf", "akn_xml": "xml"}
MAGIC = {"pdf": b"%PDF", "akn_xml": b"<?xml"}


def load_sources() -> list[dict]:
    return yaml.safe_load((ROOT / "data" / "sources.yaml").read_text(encoding="utf-8"))["sources"]


def raw_path(src: dict) -> Path:
    return RAW_DIR / f"{src['doc_id']}.{EXT[src['format']]}"


def download_all(force: bool = False) -> None:
    """Download each source once; skip files already on disk unless force=True."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for src in load_sources():
        path = raw_path(src)
        if path.exists() and not force:
            continue
        r = requests.get(src["download_url"], timeout=60)
        r.raise_for_status()
        if not r.content.lstrip().startswith(MAGIC[src["format"]]):
            raise ValueError(
                f"{src['doc_id']}: expected {src['format']}, got "
                f"{r.headers.get('content-type')!r} (starts {r.content[:40]!r})"
            )
        path.write_bytes(r.content)
        print(f"downloaded {src['doc_id']}: {len(r.content) / 1024:.0f} KiB → {path.relative_to(ROOT)}")


if __name__ == "__main__":
    download_all()
