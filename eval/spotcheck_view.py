"""The manual spot-check (results.md §5) as one readable page: each answer next to the judge's
faithfulness verdicts and the passages the judge was given. Stored data only: no API calls.
`python -m eval.spotcheck_view --run <run_id> [--config R2] [Q06 Q09 …]` → eval/runs/<run_id>/spotcheck_<config>.md

Why: the faithfulness score is the mean of the judge's 0/1 verdicts on the answer's statements.
Checking the judge means reading those verdicts, and Ragas keeps them only in its disk cache.
"""
import argparse
import json
import re
import sys

from eval.metrics import judge_cache_dir
from eval.report import load_run
from eval.run_eval import load_questions
from src.config import ROOT
from src.index import load_index


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w{4,}", text.lower()))


def _share(statements: list, answer: str) -> float:
    """Share of the statements' words that occur in the answer."""
    w = _words(" ".join(s.statement for s in statements))
    return len(w & _words(answer)) / max(1, len(w))


def find_verdicts(answer: str, score: float | None, outputs: list, rivals: list[str] = ()) -> list | None:
    """The cached statement list that belongs to this answer, or None if it can't be told apart.
    The Ragas cache key is a hash of the prompt, so it can't be looked up by question. Instead: the
    mean of the verdicts must equal the stored score exactly; the statements, which the judge
    extracted from the answer, must share at least half their words with it; and they must fit it
    better than any rival (another stored answer to the same question, e.g. R1's). Without
    the last two rules R2's Q07 showed R1's verdicts, or those of an unrelated question."""
    if score is None:
        return None
    same = [o.statements for o in outputs if o.statements
            and abs(sum(s.verdict for s in o.statements) / len(o.statements) - score) < 1e-9]
    for st in sorted(same, key=lambda st: -_share(st, answer)):
        mine = _share(st, answer)
        # ponytail: word overlap, not a key lookup; a tie can't be told apart, so it shows nothing
        if mine >= 0.5 and all(mine > _share(st, r) for r in rivals):
            return st
    return None


def cached_verdicts(judge_model: str) -> list:
    """Every faithfulness verdict list the judge returned (NLIStatementOutput in Ragas 0.4.4)."""
    from ragas.cache import DiskCacheBackend  # the backend judge_llm wrote with
    cache = DiskCacheBackend(str(judge_cache_dir(judge_model))).cache
    return [v for v in (cache[k] for k in cache.iterkeys()) if type(v).__name__ == "NLIStatementOutput"]


def page(row: dict, expected: str, verdicts: list | None, by_ref: dict[str, list], only_cited: bool) -> list[str]:
    """One question: answer, verdicts, then the passages the judge saw (spec §9: R1/R2 all supplied
    ones, cited open and the rest folded; R0 only the cited ones, not the whole corpus). A section with several chunks is shown whole:
    the run stores ref_keys, not chunk ids."""
    g, s = row["gen"], row["ragas"]
    out = [f"## {row['id']} ({row['category']})", "",
           f"Status **{g['status']}** · faithfulness **{s['faithfulness']}** · answer correctness "
           f"**{s['answer_correctness']}** · context recall **{s['context_recall']}**", "",
           f"**Question:** {row['question']}", "", f"**Expected:** {expected}", "", f"**Answer:** {g['answer']}", ""]
    if verdicts is None:
        out.append("**Judge verdicts:** not shown. Either there is no faithfulness score (not an answerable "
                   "question, or a judge error), or the verdicts for this answer can't be told apart in the cache.")
    else:
        out.append(f"**Judge verdicts** ({sum(v.verdict for v in verdicts)} of {len(verdicts)} supported):")
        out += [f"- {'✅' if v.verdict else '❌'} {v.statement}\n  - *judge:* {v.reason}" for v in verdicts]
    cited = set(re.findall(r"S\d+", " ".join(g["citations"])))
    out += ["", "**Passages supplied** (S-number, ref_key):"]
    for ref in dict.fromkeys(g["sources"]):
        nums = [f"S{i}" for i, r in enumerate(g["sources"], 1) if r == ref]
        if only_cited and not cited & set(nums):
            continue
        text = "\n\n".join(f"*{c.heading}* ({c.numbering})\n\n{c.text}" for c in by_ref.get(ref, []))
        label = f"{', '.join(nums)} · {ref}"
        out.append(f"\n> **{label} (cited)**\n>\n> " + text.replace("\n", "\n> ") if cited & set(nums)
                   else f"\n<details><summary>{label}</summary>\n\n{text}\n\n</details>")
    return out + ["", "---", ""]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True, help="run id, a folder name under eval/runs/")
    ap.add_argument("--config", default="R2", help="R0, R1 or R2 (§5 uses R2)")
    ap.add_argument("ids", nargs="*", help="question ids; default all")
    a = ap.parse_args()
    meta, runs = load_run(a.run)
    outputs = cached_verdicts(meta["judge_model"])
    expected = {q["id"]: q["expected_answer_de"] for q in load_questions()}
    rivals: dict[str, set[str]] = {}  # every stored answer per question, all runs and configs
    for f in (ROOT / "eval" / "runs").glob("*/R*.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            rivals.setdefault(r["id"], set()).add(r["gen"]["answer"])
    by_ref: dict[str, list] = {}
    for c in load_index()["chunks"]:
        by_ref.setdefault(c.ref_key, []).append(c)
    lines = [f"# Spot-check view: run {a.run}, {a.config}, judge {meta['judge_model']}", ""]
    for row in runs[a.config]:
        if not a.ids or row["id"] in a.ids:
            ans = row["gen"]["answer"]
            found = find_verdicts(ans, row["ragas"]["faithfulness"], outputs, list(rivals[row["id"]] - {ans}))
            lines += page(row, expected[row["id"]], found, by_ref, only_cited=a.config == "R0")
    path = ROOT / "eval" / "runs" / a.run / f"spotcheck_{a.config}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
