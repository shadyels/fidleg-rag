"""App tests, offline: helpers are imported directly; the UI runs once through AppTest with no question."""
from streamlit.testing.v1 import AppTest

from src.app import cite_labels, cited_sources, pretty_locator, swiss_date
from src.config import ROOT
from src.ingest.chunk import Chunk

SHORTS = {"RS": "RS 2025/2", "FIDLEG": "FIDLEG"}


def _sources():
    return [Chunk(f"{d}:{loc}#0", d, loc, "H", "text", None, "2024-10-31", "final", "https://x", 1)
            for d, loc in [("RS", "Rz29"), ("FIDLEG", "Art26")]]


def test_cite_labels_group_gives_one_badge_per_id():
    out = cite_labels("Offenlegen [S1, S2] und fertig.", _sources(), SHORTS)
    assert out == "Offenlegen :gray-badge[RS 2025/2 · Rz 29] :gray-badge[FIDLEG · Art. 26] und fertig."


def test_cite_labels_unknown_id_is_red_badge():
    assert ":red-badge[S9 ?]" in cite_labels("Falsch [S9].", _sources(), SHORTS)


def test_pretty_locator():
    cases = {"Rz29": "Rz 29", "Art26": "Art. 26", "Anhang9": "Anhang 9", "cover": "Deckblatt", "4.3.5": "4.3.5"}
    assert {k: pretty_locator(k) for k in cases} == cases


def test_swiss_date():
    assert swiss_date("2026-10-01") == "1.10.2026"
    assert swiss_date("2024-10-31") == "31.10.2024"


def test_app_renders_without_question():
    at = AppTest.from_file(str(ROOT / "src" / "app.py"), default_timeout=30).run()
    assert not at.exception
    captions = " ".join(c.value for c in at.caption)
    assert "Kein Rechtsrat. Prüfen Sie die zitierte Quelle." in captions
    assert "Dies ist keine amtliche Veröffentlichung" in captions
    sidebar = " ".join(m.value for m in at.sidebar.markdown)
    for date in ["31.10.2024", "1.10.2026", "1.1.2022"]:
        assert date in sidebar
    assert len(at.button) == 4  # submit + three example questions


def test_empty_question_does_not_ask():
    at = AppTest.from_file(str(ROOT / "src" / "app.py"), default_timeout=30).run()
    at.button[0].click().run()  # submit with an empty text area: must not call the API
    assert not at.exception and not at.error and not at.warning


def test_cited_sources_skips_invalid_and_keeps_order():
    chunks = _sources()
    res = {"citations": ["S2", "S1", "S2", "S9", "Rz29"], "answer": "Text [S1] [S9].",
           "invalid_citations": ["S9", "Rz29"]}  # as validate() would report them
    assert cited_sources(res, chunks) == [chunks[1], chunks[0]]
