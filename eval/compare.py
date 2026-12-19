"""Before → after for one change, from stored runs only: no API calls.
`python -m eval.compare <before_run> <after_run> [<after_run> …]`

Written for the margin-number follow-up (results.md §9): the §3 cells per configuration, then every
question whose retrieved sources changed. A configuration is compared when both sides finished it.
"""
import json
import sys

from eval.metrics import source_recall
from eval.report import headline
from eval.run_eval import load_questions
from src.config import ROOT

CELLS = [("hit", "hit@k"), ("faith", "Faithfulness"), ("corr", "Answer correctness"),
         ("recall", "Context recall"), ("status", "Status correct"), ("cite", "Valid citation")]
RAGAS = ["faithfulness", "answer_correctness", "context_recall"]


def load_run(run_id: str) -> dict[str, list[dict]]:
    """{config: rows} for the configs the run finished (a crash leaves a partial jsonl, see report.py)."""
    run_dir = ROOT / "eval" / "runs" / run_id
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    return {c: [json.loads(line) for line in (run_dir / f"{c}.jsonl").read_text(encoding="utf-8").splitlines()]
            for c in meta["new_generation_calls"]}


def _score(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def compare(before: dict[str, list[dict]], after: dict[str, list[dict]], expected: dict[str, list[str]]) -> str:
    """Markdown: aggregate cells, then one line per question whose retrieved ref_key list changed."""
    out = []
    for config in [c for c in after if c in before]:
        hb, ha = headline(before[config]), headline(after[config])
        out += [f"### {config}", "", "| Metric | Before | After |", "|---|---|---|"]
        out += [f"| {label} | {hb[k]} | {ha[k]} |" for k, label in CELLS]
        out += ["", "| Question | Sources + / − | source_recall | Status | hit@k | Faith · Corr · Recall |",
                "|---|---|---|---|---|---|"]
        old = {r["id"]: r for r in before[config]}
        for a in after[config]:
            b = old[a["id"]]
            rb, ra = [r["ref_key"] for r in b["retrieved"]], [r["ref_key"] for r in a["retrieved"]]
            if rb == ra:
                continue
            exp = expected[a["id"]]
            recall = f"{source_recall(rb, exp):.2f} → {source_recall(ra, exp):.2f}" if exp else "n/a"
            diff = f"+{', '.join(sorted(set(ra) - set(rb))) or '—'} / −{', '.join(sorted(set(rb) - set(ra))) or '—'}"
            scores = " · ".join(f"{_score(b['ragas'][m])} → {_score(a['ragas'][m])}" for m in RAGAS)
            out.append(f"| {a['id']} | {diff} | {recall} | {b['gen']['status']} → {a['gen']['status']} "
                       f"| {b['hit_at_k']} → {a['hit_at_k']} | {scores} |")
        out.append("")
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    after = {c: rows for run in sys.argv[2:] for c, rows in load_run(run).items()}
    expected = {q["id"]: [s for s in q["expected_sources"].split(";") if s] for q in load_questions()}
    print(compare(load_run(sys.argv[1]), after, expected))
    return 0


if __name__ == "__main__":
    sys.exit(main())
