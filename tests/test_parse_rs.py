from collections import Counter

import pytest

from src.config import ROOT
from src.ingest.parse_rs import parse_rs

PDF = ROOT / "data" / "raw" / "RS.pdf"
pytestmark = pytest.mark.skipif(not PDF.exists(), reason="run `python -m src.ingest.download` first")


@pytest.fixture(scope="module")
def sections():
    return parse_rs(PDF)


@pytest.fixture(scope="module")
def by_loc(sections):
    return {s["locator"]: s for s in sections}


def test_rz_1_to_31_exactly_once(sections):
    counts = Counter(s["locator"] for s in sections if s["locator"] != "cover")
    assert counts == Counter(f"Rz{n}" for n in range(1, 32))


def test_known_rz_contents(by_loc):
    assert "30. Juni 2025" in by_loc["Rz31"]["text"]
    assert "10 %" in by_loc["Rz10"]["text"]
    assert "20 %" in by_loc["Rz11"]["text"]
    assert by_loc["Rz30"]["text"].endswith("kostenlos offen.")
    assert "Negativsaldo" in by_loc["Rz8"]["text"]  # unnumbered sub-bullets stay with Rz 8


def test_no_headers_footers_or_headings_in_text(sections):
    for s in sections:
        assert "Laupenstrasse" not in s["text"]
        assert "/6" not in s["text"]
        assert "Interessenkonflikte\n" not in s["text"]


def test_bullets_get_lead_in_context(by_loc):
    assert by_loc["Rz16"]["text"].startswith("Kontext: Rz 15 – ")
    assert by_loc["Rz10"]["text"].startswith("Kontext: Rz 9 – ")
    assert not by_loc["Rz15"]["text"].startswith("Kontext")


def test_headings_and_pages(by_loc):
    assert by_loc["Rz29"]["heading"] == "E. Entschädigungen durch Dritte / Retrozessionen"
    assert by_loc["Rz16"]["heading"] == "C. Verwendung von Finanzinstrumenten von Kundinnen und Kunden / Securities Lending"
    assert by_loc["Rz4"]["heading"] == "a) Information über die Art der Finanzdienstleistung"
    assert by_loc["Rz1"]["page"] == 3 and by_loc["Rz31"]["page"] == 6


def test_cover(by_loc):
    cover = by_loc["cover"]["text"]
    assert "31. Oktober 2024" in cover and "1. Januar 2025" in cover and "FINMAG Art. 7" in cover
    assert "Adressaten" not in cover
