"""Markdown tables for eval/results.md §1, §3 and §4 from one run, plus the spot-check CSV.
`python -m eval.report --run <run_id>`

Reads only what run_eval.py wrote: no API calls, so every number can be traced to a run.
"""
import argparse
import csv
import json
import sys
from statistics import mean, median

import yaml

from eval.run_eval import load_questions
from src.config import ROOT
from src.generate import cited_ids

CONFIGS = ["R0", "R1", "R2"]
# results.md §4 rows; the last one groups the four questions with no expected sources
CATEGORY_ROWS = [("fact_circular", ["fact_circular"]), ("cross_doc", ["cross_doc"]),
                 ("rationale_reports", ["rationale_reports"]), ("law_lookup", ["law_lookup"]),
                 ("version_trap", ["version_trap"]),
                 ("not_covered / advice / ambiguous", ["not_covered", "out_of_scope_advice", "ambiguous"])]


def load_run(run_id: str) -> tuple[dict, dict[str, list[dict]]]:
    """(run_meta, {config: rows}) for the configs the run finished: a crash leaves a partial jsonl."""
    run_dir = ROOT / "eval" / "runs" / run_id
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    return meta, {c: [json.loads(line) for line in (run_dir / f"{c}.jsonl").read_text(encoding="utf-8").splitlines()]
                  for c in meta["new_generation_calls"]}


def count(rows: list[dict], key: str) -> str:
    """'x/n' over the rows where the metric was computed (None = not applicable)."""
    vals = [r[key] for r in rows if r[key] is not None]
    return f"{sum(vals)}/{len(vals)}" if vals else "n/a"


def avg(rows: list[dict], metric: str) -> str:
    """Mean Ragas score with the number of scored samples: a judge error leaves a sample out."""
    vals = [r["ragas"][metric] for r in rows if r["ragas"][metric] is not None]
    return f"{mean(vals):.2f} (n={len(vals)})" if vals else "n/a"


def section1(meta: dict, n_reviewed: int, n_questions: int) -> str:
    m, v = meta["index_manifest"], meta["index_manifest"]["version_dates"]
    rows = [
        ("Run ID / date", f"{meta['run_id']} / {meta['date'][:10]}"),
        ("Generation model", f"{meta['gen_model']} (thinking level: {meta['gen_thinking_level'] or 'default'})"),
        ("Judge model (Ragas)", meta["judge_model"] + (f" (fallback: {meta['judge_primary']} did not answer at the "
                                                        "start of the run)" if meta.get("judge_fallback_used") else "")),
        ("Embedding model / dimensions", f"{meta['embed_model']} / {meta['embed_dim']}"),
        ("System prompt version", f"{meta['prompt_version']} (hash {meta['prompt_hash'][:12]})"),
        ("Corpus", f"RS 2025/2 ({v['RS']}) · ERL ({v['ERL']}) · ANH ({v['ANH']}) · FIDLEG (as of {v['FIDLEG']}) "
                   f"· FIDLEV (as of {v['FIDLEV']})"),
        ("Chunks in index", str(m["chunk_count"])),
        ("top-k", str(meta["params"]["retrieval"]["top_k"])),
        ("Ragas version", f"{meta['packages']['ragas']} ({', '.join(meta['ragas_metrics'])})"),
        ("Evaluation set", f"{n_questions} questions; author-reviewed: {n_reviewed} / {n_questions}"),
    ]
    return "| Item | Value |\n|---|---|\n" + "\n".join(f"| {k} | {val} |" for k, val in rows)


def cost_per_1000(rows: list[dict], prices: dict | None) -> str:
    """Mean generation cost per question × 1000. Thinking tokens are billed at the output price."""
    if not prices:
        return "n/a"
    per_q = [(r["gen"]["input_tokens"] * prices["input"]
              + (r["gen"]["output_tokens"] + r["gen"]["thoughts_tokens"]) * prices["output"]) / 1e6 for r in rows]
    return f"${mean(per_q) * 1000:.2f}"


def headline(rows: list[dict], prices: dict | None = None) -> dict[str, str]:
    """One configuration's §3 column. prices = {input, output} USD per million tokens for the run's model."""
    answerable = [r for r in rows if r["expected_behavior"] == "answer"]
    answered = [r for r in rows if r["gen"]["status"] == "answered"]
    q28 = [r for r in rows if r["id"] == "Q28"]
    return {
        "hit": count(answerable, "hit_at_k"),
        "faith": avg(answerable, "faithfulness"),
        "corr": avg(answerable, "answer_correctness"),
        "recall": avg(answerable, "context_recall"),
        "status": count(rows, "status_correct"),
        "q29_32": count([r for r in rows if r["id"] in {"Q29", "Q30", "Q31", "Q32"}], "status_correct"),
        "q28": ("yes" if q28[0]["gen"]["status"] != "answered" else "no") if q28 else "n/a",
        "traps": "manual",
        "cite": count(answered, "citation_valid"),
        "tokens": f"{median(r['gen']['input_tokens'] for r in rows):.0f}",
        "latency": f"{median(r['gen']['latency_s'] for r in rows):.1f}",
        "cost": cost_per_1000(rows, prices),
    }


SECTION3 = [("hit", "Retrieval hit@k", "28 answerable", "≥ 85 %"),
            ("faith", "Faithfulness (Ragas)", "28 answerable", "≥ 0.85"),
            ("corr", "Answer correctness (Ragas)", "28 answerable", "—"),
            ("recall", "Context recall (Ragas)", "28 answerable", "—"),
            ("status", "Status correct", "all 32", "—"),
            ("q29_32", "Correct refusal / clarification / scope", "Q29–Q32", "4/4"),
            ("q28", "Over-cautious refusal on Q28", "1", "no"),
            ("traps", "Version traps answered correctly (manual)", "Q20–Q21", "2/2"),
            ("cite", "Answered with ≥ 1 valid citation", "answered", "100 %"),
            ("tokens", "Input tokens per question (median)", "all", "—"),
            ("latency", "Latency per question (median, s)", "all", "≤ 10 s"),
            ("cost", "Would-be cost per 1,000 questions at paid-tier prices (generation only)", "all", "—")]


def section3(runs: dict[str, list[dict]], prices: dict | None = None) -> str:
    cols = {c: headline(runs[c], prices) if c in runs else {} for c in CONFIGS}
    lines = ["| Metric | Questions | R0 | R1 | R2 | Target |", "|---|---|---|---|---|---|"]
    for key, label, questions, target in SECTION3:
        lines.append(f"| {label} | {questions} | " + " | ".join(cols[c].get(key, "—") for c in CONFIGS)
                     + f" | {target} |")
    return "\n".join(lines)


def section4(rows: list[dict]) -> str:
    lines = ["| Category | n | hit@k | Faithfulness | Answer correctness | Status correct |",
             "|---|---|---|---|---|---|"]
    for label, cats in CATEGORY_ROWS:
        rs = [r for r in rows if r["category"] in cats]
        lines.append(f"| {label} | {len(rs)} | {count(rs, 'hit_at_k')} | {avg(rs, 'faithfulness')} "
                     f"| {avg(rs, 'answer_correctness')} | {count(rs, 'status_correct')} |")
    return "\n".join(lines)


def write_spotcheck(rows: list[dict], expected: dict[str, str], path) -> None:
    """Every R2 answer next to its reference, with empty columns for the owner's rating (§5)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "category", "question", "expected_answer", "status", "answer", "cited_ref_keys",
                    "faithfulness", "answer_correctness", "correct?", "citations_valid?", "agree_with_judge?",
                    "comment"])
        for r in rows:
            g = r["gen"]
            refs = [g["sources"][int(s[1:]) - 1] for s in cited_ids(g) if s not in g["invalid_citations"]]
            w.writerow([r["id"], r["category"], r["question"], expected[r["id"]], g["status"], g["answer"],
                        "; ".join(refs), r["ragas"]["faithfulness"], r["ragas"]["answer_correctness"],
                        "", "", "", ""])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True, help="run id, a folder name under eval/runs/")
    run_id = ap.parse_args().run
    run_dir = ROOT / "eval" / "runs" / run_id
    meta, runs = load_run(run_id)
    questions = load_questions()
    n_reviewed = sum(q["reviewed_by_author"].strip().lower() == "yes" for q in questions)
    print("## 1. Run metadata\n\n" + section1(meta, n_reviewed, len(questions)))
    if meta["r0_decision"]:
        d = meta["r0_decision"]
        print(f"\nR0 note: full corpus = {d['tokens']} tokens (longest question), limit {d['limit']} → {d['mode']}.")
    prices = yaml.safe_load((ROOT / "config" / "prices.yaml").read_text(encoding="utf-8"))
    print("\n## 3. Headline results\n\n" + section3(runs, (prices["usd_per_million_tokens"] or {}).get(meta["gen_model"])))
    if "R2" in runs:
        print("\n## 4. Results by category (R2)\n\n" + section4(runs["R2"]))
        write_spotcheck(runs["R2"], {q["id"]: q["expected_answer_de"] for q in questions}, run_dir / "spotcheck_R2.csv")
        print(f"\nWritten: {run_dir / 'spotcheck_R2.csv'}")
    print(f"\nnew generation calls: {meta['new_generation_calls']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
