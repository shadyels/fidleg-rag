import pytest

from src.config import ROOT
from src.ingest.download import load_sources
from src.ingest.parse_akn import parse_akn

RAW = ROOT / "data" / "raw"
pytestmark = pytest.mark.skipif(not (RAW / "FIDLEG.xml").exists(), reason="run `python -m src.ingest.download` first")
EXPECTED_DATE = {s["doc_id"]: s["version_date"] for s in load_sources()}


@pytest.fixture(scope="module")
def fidleg():
    return parse_akn(RAW / "FIDLEG.xml")


@pytest.fixture(scope="module")
def fidlev():
    return parse_akn(RAW / "FIDLEV.xml")


def test_known_articles(fidleg, fidlev):
    leg = {s["locator"]: s for s in fidleg[0]}
    lev = {s["locator"]: s for s in fidlev[0]}
    assert "Entschädigungen" in leg["Art26"]["text"]
    assert leg["Art26"]["heading"] == "Art. 26 Entschädigungen durch Dritte"
    assert "Umschichten" in lev["Art27"]["text"]
    assert len([loc for loc in leg if loc.startswith("Art")]) == 96


def test_no_footnote_text(fidleg, fidlev):
    for s in fidleg[0] + fidlev[0]:
        assert "Fassung gemäss" not in s["text"] and "Fassung gemäss" not in s["heading"]
        assert "AS 20" not in s["heading"]
    assert {s["locator"]: s for s in fidleg[0]}["Art50"]["heading"].startswith("Art. 50 ")


def test_annexes(fidlev):
    lev = {s["locator"]: s for s in fidlev[0]}
    assert "Anhang9" in lev and "Basisinformationsblatt" in lev["Anhang9"]["heading"]
    assert "jolux" not in lev["Anhang9"]["text"]  # metadata not indexed


def test_version_dates_match_sources(fidleg, fidlev):
    assert fidleg[1] == EXPECTED_DATE["FIDLEG"]
    assert fidlev[1] == EXPECTED_DATE["FIDLEV"]


def test_every_section_has_text_and_paragraphs_split(fidleg):
    assert all(s["text"] for s in fidleg[0])
    assert {s["locator"]: s for s in fidleg[0]}["Art26"]["text"].count("\n\n") == 2  # Abs. 1–3


def test_list_items_not_glued(fidleg):
    text = {s["locator"]: s for s in fidleg[0]}["Art26"]["text"]
    assert "wenn sie: a. die Kundinnen" in text and "oder b. die Entschädigung" in text
