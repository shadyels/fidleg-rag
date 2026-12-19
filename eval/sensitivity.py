"""Sensitivity check, retrieval only (spec §9a): top_k × embedding size × retriever → sensitivity.csv.
`python -m eval.sensitivity`

No generation calls. The cost is one corpus re-embedding at 3072 dims, written to data/index_3072/
(git-ignored, never deployed), plus one query embedding per answerable question and size. Everything
is disk-cached, so a re-run is free. The script reports which combinations pass the decision rule;
the choice is the owner's (CLAUDE.md) and is recorded in eval/results.md §8.
"""
import csv
import logging
import sys
from datetime import datetime, timezone
from statistics import mean

from eval.metrics import hit_at_k, source_recall
from src.config import ROOT, load_settings
from src.index import INDEX_DIR, build_index, embed_texts, load_index
from src.retrieve import dense, hybrid

RETRIEVERS = {"dense": dense, "hybrid": hybrid}


def load_questions() -> list[dict]:
    """Answerable questions only (Q01–Q28): the others have no expected sources."""
    with open(ROOT / "eval" / "eval_set.csv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["expected_behavior"] == "answer"]


def index_for(dim: int, base: dict, settings) -> dict:
    """The committed index if the size matches; otherwise build data/index_<dim>/ once, from the
    same chunks, so the only difference is the embedding size."""
    if dim == base["manifest"]["dimension"]:
        return base
    out = ROOT / "data" / f"index_{dim}"
    if not (out / "manifest.json").exists():
        build_index(base["chunks"], settings, out_dir=out, dim=dim)
    return load_index(out)


def changes(row: dict, default: dict) -> tuple[list[str], list[str]]:
    """(newly missed, newly hit) question IDs compared with the default combination."""
    missed = [q for q, hit in default["hits"].items() if hit and not row["hits"][q]]
    gained = [q for q, hit in default["hits"].items() if not hit and row["hits"][q]]
    return missed, gained


def passes_rule(row: dict, default: dict, traps: set[str], p: dict) -> bool:
    """Spec §9a rule 2: enough gain in hit@k OR source_recall@k, and no new miss on a version trap.
    The small epsilon keeps a gain of exactly 0.05 from failing on float rounding."""
    gain_hits = sum(row["hits"].values()) - sum(default["hits"].values())
    gain_recall = row["source_recall"] - default["source_recall"]
    new_trap_miss = set(changes(row, default)[0]) & traps
    enough = gain_hits >= p["min_hit_gain_questions"] or gain_recall >= p["min_source_recall_gain"] - 1e-9
    return enough and not new_trap_miss


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    p = settings.params["sensitivity"]
    default_k = settings.params["retrieval"]["top_k"]
    default_dim = settings.params["embeddings"]["output_dimensionality"]
    questions = load_questions()
    traps = {q["id"] for q in questions if q["category"] == "version_trap"}
    base = load_index(INDEX_DIR)

    rows = []
    for dim in p["output_dimensionalities"]:
        index = index_for(dim, base, settings)
        # one batched call per 20 questions; the per-question retrieval below then hits the cache
        embed_texts([q["question_de"] for q in questions], settings, "RETRIEVAL_QUERY", dim)
        for name in p["retrievers"]:
            for k in p["top_k_values"]:
                hits, recalls = {}, []
                for q in questions:
                    keys = [s.chunk.ref_key for s in RETRIEVERS[name](q["question_de"], k, index, settings)]
                    expected = q["expected_sources"].split(";")
                    hits[q["id"]] = hit_at_k(keys, expected)
                    recalls.append(source_recall(keys, expected))
                rows.append({"retriever": name, "dim": dim, "top_k": k, "hits": hits,
                             "source_recall": mean(recalls)})

    defaults = {r["retriever"]: r for r in rows if r["dim"] == default_dim and r["top_k"] == default_k}
    run_dir = ROOT / "eval" / "runs" / datetime.now(timezone.utc).strftime("sens-%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True)
    n = len(questions)
    print(f"\n| Retriever | Embedding size | top_k | hit@k | source_recall@k | Newly missed vs. default "
          f"| Newly hit vs. default |\n|---|---|---|---|---|---|---|")
    with open(run_dir / "sensitivity.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["retriever", "dim", "top_k", "hits", "n", "source_recall", "newly_missed",
                    "newly_hit", "passes_rule"])
        for r in rows:
            d = defaults[r["retriever"]]
            missed, gained = changes(r, d)
            is_default = r is d
            # the rule is about hybrid only (spec §9a); dense rows are for comparison
            ok = r["retriever"] == "hybrid" and not is_default and passes_rule(r, d, traps, p)
            w.writerow([r["retriever"], r["dim"], r["top_k"], sum(r["hits"].values()), n,
                        f"{r['source_recall']:.3f}", ";".join(missed), ";".join(gained), ok])
            k_cell = f"{r['top_k']} *(default)*" if is_default else str(r["top_k"])
            mg = ("—", "—") if is_default else (", ".join(missed) or "none", ", ".join(gained) or "none")
            print(f"| {r['retriever']} | {r['dim']} | {k_cell} | {sum(r['hits'].values())}/{n} "
                  f"| {r['source_recall']:.3f} | {mg[0]} | {mg[1]} |")
    passing = [f"hybrid {r['dim']}/k={r['top_k']}" for r in rows
               if r["retriever"] == "hybrid" and r is not defaults["hybrid"]
               and passes_rule(r, defaults["hybrid"], traps, p)]
    print(f"\nPasses the decision rule: {', '.join(passing) or 'none (defaults stay)'}")
    print(f"Written: {run_dir / 'sensitivity.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
