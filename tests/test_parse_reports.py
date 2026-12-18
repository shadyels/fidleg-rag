import re

import pytest

from src.config import ROOT
from src.ingest.parse_report import parse_report

RAW = ROOT / "data" / "raw"
pytestmark = pytest.mark.skipif(not (RAW / "ERL.pdf").exists(), reason="run `python -m src.ingest.download` first")


@pytest.fixture(scope="module")
def erl():
    return {s["locator"]: s for s in parse_report(RAW / "ERL.pdf")}


@pytest.fixture(scope="module")
def anh():
    return {s["locator"]: s for s in parse_report(RAW / "ANH.pdf")}


def test_expected_sections_exist(erl, anh):
    for loc in ["4.3.5", "4.3.1.1", "4.3.1.2", "4.3.1.3", "4.3.4", "8"]:
        assert loc in erl, loc
    for loc in ["3.7.3", "3.8.5", "3.4.2.2", "3.2", "4"]:
        assert loc in anh, loc


def test_toc_abbreviations_and_footers_skipped(erl, anh):
    for s in list(erl.values()) + list(anh.values()):
        assert "....." not in s["text"] and "Abkürzungsverzeichnis" not in s["text"]
        assert "/23" not in s["text"] and "/33" not in s["text"] and "Laupenstrasse" not in s["text"]


def test_wrapped_heading_joined(erl, anh):
    assert erl["4.3.3"]["heading"].endswith("Securities Lending (Rz 15–22)")
    assert anh["3.4.2.2"]["heading"].endswith("Geld verlieren und die Gelder nachschiessen müssen (Rz 6)")


def test_footnotes_appended_not_glued(erl):
    text = erl["4.3.1.1"]["text"]
    assert "Fn 5: Zum Begriff der Anlageberatung" in text
    assert "Anlageberatung4" not in text and "Anlageberatung :" not in text


def test_paragraphs_kept(erl):
    assert "\n\n" in erl["4.3.1.1"]["text"]


def test_page_break_does_not_split_paragraph(erl, anh):
    for s in list(erl.values()) + list(anh.values()):
        for para in s["text"].split("\n\n"):
            is_list_item = re.match(r"^[a-z]+\. ", para)  # "a. …", "ii. …"
            assert is_list_item or not para[:1].islower(), (s["locator"], para[:60])
