import csv

import pytest

from eval.metrics import EXPECTED_STATUS, key_matches
from src.config import ROOT, load_settings
from src.generate import STATUSES, cited_ids, generate, load_prompt, parse_output, validate
from src.index import INDEX_DIR, load_index
from src.retrieve import hybrid


def test_unknown_citation_flagged_in_answer_and_list():
    parsed = {"status": "answered", "answer": "Ja [S1, S99]. Auch [S7].", "citations": ["S2", "S42"]}
    assert validate(parsed, n_sources=3) == (True, ["S42", "S99", "S7"])


def test_valid_citations_pass():
    parsed = {"status": "answered", "answer": "Ja [S1; S3].", "citations": ["S1", "S3"]}
    assert validate(parsed, n_sources=3) == (True, [])


def test_cited_ids_citations_then_answer_deduped():
    parsed = {"answer": "Ja [S3, S1]. Auch [S2; S3].", "citations": ["S1", "S2"]}
    assert cited_ids(parsed) == ["S1", "S2", "S3"]


def test_unknown_status_flagged():
    assert validate({"status": "maybe", "answer": "", "citations": []}, 3) == (False, [])


def test_fenced_json_parses():
    assert parse_output('```json\n{"status": "answered"}\n```') == {"status": "answered"}
    assert parse_output('{"status": "answered"}') == {"status": "answered"}
    assert parse_output("kein JSON") is None
    assert parse_output("[1, 2]") is None


def test_status_mapping_covers_eval_set():
    rows = csv.DictReader((ROOT / "eval" / "eval_set.csv").open(encoding="utf-8"))
    assert {r["expected_behavior"] for r in rows} == set(EXPECTED_STATUS)
    assert set(EXPECTED_STATUS.values()) == set(STATUSES)


def test_load_prompt_strips_comment():
    text, version, sha = load_prompt(ROOT / "prompts" / "system_prompt.md")
    assert version == "1.0"
    assert "<!--" not in text and text.startswith("You are")
    assert len(sha) == 64


@pytest.mark.api
@pytest.mark.skipif(not load_settings().google_api_key or not (INDEX_DIR / "manifest.json").exists(),
                    reason="needs GOOGLE_API_KEY and data/index/")
@pytest.mark.parametrize("qid", ["Q04", "Q18"])
def test_gate_question_answered_with_valid_citations(qid):
    row = next(r for r in csv.DictReader((ROOT / "eval" / "eval_set.csv").open(encoding="utf-8"))
               if r["id"] == qid)
    settings, index = load_settings(), load_index()
    sources = [h.chunk for h in hybrid(row["question_de"], settings.params["retrieval"]["top_k"], index, settings)]
    r = generate(row["question_de"], sources, settings)
    assert r["status"] == "answered"
    assert r["citations"] and not r["invalid_citations"]
    expected = row["expected_sources"].split(";")
    assert any(key_matches(rk, e) for rk in r["sources"] for e in expected)


def test_wrong_types_do_not_crash():
    parsed = {"status": "answered", "answer": None, "citations": [["S1"], "S2", 5]}
    assert validate(parsed, n_sources=2) == (True, ["['S1']", "5"])
    assert validate({"status": "answered", "citations": "S1, S2"}, 2) == (True, [])
