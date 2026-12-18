import csv
from collections import Counter

import pytest

from eval.metrics import key_matches
from src.config import ROOT, load_settings
from src.ingest.chunk import build_chunks

pytestmark = pytest.mark.skipif(not (ROOT / "data" / "raw" / "RS.pdf").exists(),
                                reason="run `python -m src.ingest.download` first")


@pytest.fixture(scope="module")
def chunks():
    return build_chunks(load_settings().params)


def test_every_expected_source_resolves(chunks):
    ref_keys = {c.ref_key for c in chunks}
    rows = csv.DictReader((ROOT / "eval" / "eval_set.csv").open(encoding="utf-8"))
    missing = [(r["id"], key) for r in rows for key in filter(None, r["expected_sources"].split(";"))
               if not any(key_matches(rk, key) for rk in ref_keys)]
    assert not missing


def test_chunk_ids_unique(chunks):
    dupes = [cid for cid, n in Counter(c.chunk_id for c in chunks).items() if n > 1]
    assert not dupes


def test_report_chunks_are_draft_numbering(chunks):
    assert {c.numbering for c in chunks if c.doc_id in ("ERL", "ANH")} == {"draft"}
    assert {c.numbering for c in chunks if c.doc_id not in ("ERL", "ANH")} == {"final"}


def test_key_matching_rule():
    assert key_matches("ERL:4.3.1.3", "ERL:4.3.1")
    assert not key_matches("ERL:4.3.10", "ERL:4.3.1")
    assert not key_matches("RS:Rz10", "RS:Rz1")
