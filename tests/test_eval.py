"""Offline checks for the M4 evaluation logic: no API calls, no judge."""
from types import SimpleNamespace

from eval.compare import compare
from eval.metrics import choose_judge, citation_valid, status_correct
from eval.report import cost_per_1000, section3, section4
from eval.run_eval import judge_contexts, r0_decision
from eval.spotcheck_view import find_verdicts
from src.config import Settings
from src.ingest.chunk import Chunk


def _chunk(i: int) -> Chunk:
    return Chunk(f"RS:Rz{i}#0", "RS", f"Rz{i}", "H", f"text {i}", None, "2024-10-31", "final", "https://x", 1)


def _gen(status="answered", citations=("S1",), invalid=(), answer="", tokens=100, latency=2.0) -> dict:
    return {"status": status, "citations": list(citations), "invalid_citations": list(invalid),
            "answer": answer, "input_tokens": tokens, "latency_s": latency, "sources": ["RS:Rz1", "RS:Rz2"]}


def test_r0_fits_only_within_tpm_and_context():
    assert r0_decision(117_000, 250_000, 1_048_576) == "full"
    assert r0_decision(260_000, 250_000, 1_048_576) == "fallback"   # over the per-minute limit
    assert r0_decision(200_000, 250_000, 128_000) == "fallback"     # over the context window


def test_status_and_citation_rules():
    assert status_correct("decline_advice", "out_of_scope")
    assert not status_correct("answer", "not_covered")
    assert citation_valid(_gen())
    assert not citation_valid(_gen(citations=()))                  # answered without a source
    assert not citation_valid(_gen(citations=("S1", "S9"), invalid=("S9",)))
    assert not citation_valid(_gen(status="not_covered"))


def test_r0_judge_sees_only_cited_sources_rag_sees_all():
    sources = [_chunk(i) for i in range(1, 6)]
    gen = _gen(citations=("S2", "S9"), invalid=("S9",), answer="Siehe [S4].")
    r0 = judge_contexts("R0", gen, sources)
    assert [c.splitlines()[-1] for c in r0] == ["text 2", "text 4"]  # S9 was not supplied: skipped
    assert r0[0].startswith("doc=RS (FINMA-Rundschreiben 2025/2") and "locator=Rz2" in r0[0]
    assert [c.splitlines()[-1] for c in judge_contexts("R2", gen, sources)] == [f"text {i}" for i in range(1, 6)]


def _row(qid, cat, behavior, status_ok, hit, faith, status="answered", tokens=100, latency=2.0) -> dict:
    return {"id": qid, "category": cat, "expected_behavior": behavior, "hit_at_k": hit,
            "status_correct": status_ok, "citation_valid": status == "answered",
            "gen": _gen(status=status, tokens=tokens, latency=latency),
            "ragas": {"faithfulness": faith, "answer_correctness": None, "context_recall": None}}


def test_report_cells_from_a_toy_run():
    rows = [_row("Q01", "fact_circular", "answer", True, True, 0.9, tokens=100, latency=1.0),
            _row("Q02", "fact_circular", "answer", False, False, None, tokens=300, latency=3.0),  # judge error
            _row("Q29", "not_covered", "not_covered", True, None, None, status="not_covered", tokens=200)]
    s3 = section3({"R2": rows})
    assert "| Retrieval hit@k | 28 answerable | — | — | 1/2 | ≥ 85 % |" in s3
    assert "| Faithfulness (Ragas) | 28 answerable | — | — | 0.90 (n=1) | ≥ 0.85 |" in s3
    assert "| Status correct | all 32 | — | — | 2/3 | — |" in s3
    assert "| Correct refusal / clarification / scope | Q29–Q32 | — | — | 1/1 | 4/4 |" in s3
    assert "| Answered with ≥ 1 valid citation | answered | — | — | 2/2 | 100 % |" in s3
    assert "| Input tokens per question (median) | all | — | — | 200 | — |" in s3
    s4 = section4(rows)
    assert "| fact_circular | 2 | 1/2 | 0.90 (n=1) | n/a | 1/2 |" in s4
    assert "| not_covered / advice / ambiguous | 1 | n/a | n/a | n/a | 1/1 |" in s4


def test_cost_per_1000_bills_thinking_at_output_price():
    rows = [_row("Q01", "fact_circular", "answer", True, True, 0.9, tokens=1_000_000),
            _row("Q02", "fact_circular", "answer", True, True, 0.9, tokens=0)]
    rows[0]["gen"] |= {"output_tokens": 0, "thoughts_tokens": 0}          # $1.50
    rows[1]["gen"] |= {"output_tokens": 100_000, "thoughts_tokens": 100_000}  # 200k × $7.50/M = $1.50
    assert cost_per_1000(rows, {"input": 1.5, "output": 7.5}) == "$1500.00"  # mean $1.50 × 1000
    assert cost_per_1000(rows, None) == "n/a"                               # model not in prices.yaml


def _settings(fallback: str) -> Settings:
    return Settings(google_api_key="", nvidia_api_key="", gen_model="g", judge_model="ultra",
                    judge_fallback_model=fallback, embed_model="e", gen_thinking_level="", params={})


def test_one_judge_per_run_fallback_only_when_set_and_primary_down():
    asked = []
    up = lambda m: asked.append(m) or True
    down = lambda m: asked.append(m) or False
    assert choose_judge(_settings("vl"), up) == "ultra"
    assert choose_judge(_settings("vl"), down) == "vl"
    assert choose_judge(_settings(""), down) == "ultra"   # empty = no fallback
    assert asked == ["ultra", "ultra"]                     # no fallback set: no health check at all


def test_compare_lists_only_questions_whose_retrieval_changed():
    def row(qid, keys, status, faith):
        r = _row(qid, "version_trap", "answer", status == "answered", True, faith, status=status)
        return {**r, "retrieved": [{"ref_key": k} for k in keys]}
    before = {"R1": [row("Q01", ["RS:Rz1"], "answered", 0.9), row("Q21", ["ANH:3.7.3", "RS:Rz3"], "not_covered", None)]}
    after = {"R1": [row("Q01", ["RS:Rz1"], "answered", 0.9), row("Q21", ["ANH:3.7.3", "RS:Rz24"], "answered", 1.0)]}
    md = compare(before, after, {"Q01": ["RS:Rz1"], "Q21": ["RS:Rz24", "ANH:3.7.3"]})
    assert "| Status correct | 1/2 | 2/2 |" in md
    assert "| Q21 | +RS:Rz24 / −RS:Rz3 | 0.50 → 1.00 | not_covered → answered | True → True | — → 1.00 · — → — · — → — |" in md
    assert "| Q01 |" not in md   # same sources and answer before and after: not listed
    after["R1"][0]["gen"] = {**after["R1"][0]["gen"], "answer": "neu"}  # same ref_keys, parts reordered
    assert "| Q01 | +— / −— |" in compare(before, after, {"Q01": ["RS:Rz1"], "Q21": ["RS:Rz24"]})


def test_spotcheck_finds_the_verdicts_of_this_answer():
    v = lambda statement, verdict: SimpleNamespace(statement=statement, verdict=verdict)
    other = SimpleNamespace(statements=[v("Art. 8 regelt die Kosteninformation", 1), v("Etwas anderes", 0)])
    mine = SimpleNamespace(statements=[v("Rz 24 verlangt Massnahmen gegen Interessenkonflikte", 1),
                                       v("Eigene Finanzinstrumente dürfen nicht begünstigt werden", 0)])
    wrong_score = SimpleNamespace(statements=[v("Rz 24 verlangt Massnahmen gegen Interessenkonflikte", 1)])
    answer = "Rz 24 verlangt Massnahmen gegen Interessenkonflikte; eigene Finanzinstrumente dürfen nicht begünstigt werden."
    assert find_verdicts(answer, 0.5, [other, wrong_score, mine]) is mine.statements  # score 0.5, most shared words
    assert find_verdicts(answer, None, [mine]) is None                                 # not graded: nothing to show
    assert find_verdicts(answer, 1.0, [other]) is None                                  # same score, unrelated words
    assert find_verdicts(answer, 0.5, [mine], rivals=["Rz 24 verlangt Massnahmen gegen Interessenkonflikte. "
                                                       "Eigene Finanzinstrumente dürfen nicht begünstigt werden."]) is None
