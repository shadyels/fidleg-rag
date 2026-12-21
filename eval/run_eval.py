"""Full evaluation (spec §9): R0, R1, R2 over all 32 questions → eval/runs/<run_id>/.
`python -m eval.run_eval --config all` (or R0 | R1 | R2), `--count-only` for the R0 token check alone.

R1 and R2 differ only in the retrieval function (dense vs. hybrid). R0 sends every chunk, in index
(document) order, through the same generate(). Generation and judge calls are disk-cached, so a
re-run after a crash costs nothing for the questions already done; the latest complete run is used.
"""
import argparse
import csv
import dataclasses
import json
import logging
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version

from eval.metrics import choose_judge, citation_valid, hit_at_k, judge_llm, ragas_scores, status_correct
from src.config import ROOT, Settings, load_settings
from src.generate import cited_ids, format_sources, generate, load_prompt
from src.index import load_index
from src.ingest.chunk import Chunk
from src.ingest.download import load_sources
from src.llm import call_with_retry, client
from src.retrieve import dense, hybrid


RETRIEVERS = {"R1": dense, "R2": hybrid}
PRICE_IN_USD_PER_M = 1.50  # GEN_MODEL Standard input price, for the R0 check before the run; the §3 cost (generation only) uses config/prices.yaml
PACKAGES = ["google-genai", "ragas", "openai", "instructor", "rank-bm25"]
RAGAS_METRICS = ["Faithfulness", "AnswerCorrectness(weights=[1.0, 0.0])", "ContextRecall"]
TITLES = {s["doc_id"]: s["title"] for s in load_sources()}


def load_questions() -> list[dict]:
    """All 32 rows (eval/sensitivity.py keeps only the answerable ones)."""
    with open(ROOT / "eval" / "eval_set.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def r0_decision(tokens: int, tpm: int, context: int) -> str:
    """Spec §7: the whole corpus fits if one prompt is within both the per-minute token limit
    and the model's context window."""
    return "full" if tokens <= min(tpm, context) else "fallback"


def r0_token_check(chunks: list[Chunk], questions: list[dict], settings: Settings) -> dict:
    """Count the largest R0 prompt (all chunks + longest question + system prompt) with the free
    count_tokens endpoint, before any generation call. The Developer API rejects system_instruction
    in count_tokens (Vertex only), so the system prompt is counted as a second content part: the
    gap to the real request is the role framing, a few tokens."""
    system, _, _ = load_prompt(ROOT / settings.params["generation"]["prompt_file"])
    longest = max((q["question_de"] for q in questions), key=len)
    c = client(settings)
    tokens = call_with_retry(lambda: c.models.count_tokens(
        model=settings.gen_model, contents=[system, format_sources(chunks, longest)]),
        settings.params, "count_tokens", model=settings.gen_model).total_tokens
    context = call_with_retry(lambda: c.models.get(model=settings.gen_model), settings.params,
                              "models.get", model=settings.gen_model).input_token_limit
    tpm = settings.params["eval"]["r0_max_input_tokens"]
    return {"tokens": tokens, "tpm": tpm, "context": context, "limit": min(tpm, context),
            "mode": r0_decision(tokens, tpm, context)}


def judge_contexts(config: str, gen: dict, sources: list[Chunk]) -> list[str]:
    """Spec §9: R1/R2 give the judge every supplied source; R0 only the cited ones, otherwise
    every judge call would carry the whole corpus. Citations outside S1..Sn are skipped.
    Each text keeps the source line the generator saw, plus the document's title: without it the
    judge marks a correct "Rz 31 des FINMA-Rundschreibens 2025/2" as unsupported (owner, 2026-12-19)."""
    if config == "R0":
        sources = [sources[int(s[1:]) - 1] for s in cited_ids(gen) if s not in gen["invalid_citations"]]
    return [f"doc={c.doc_id} ({TITLES[c.doc_id]}) | locator={c.locator} | version={c.version_date} | "
            f"numbering={c.numbering}\n{c.text}" for c in sources]


def run_config(config: str, questions: list[dict], index: dict, settings: Settings, llm, out) -> int:
    """One configuration, one JSON line per question. Returns the number of new generation calls."""
    top_k = settings.params["retrieval"]["top_k"]
    new_calls = 0
    for n, q in enumerate(questions, 1):
        hits = RETRIEVERS[config](q["question_de"], top_k, index, settings) if config != "R0" else []
        sources = [h.chunk for h in hits] if config != "R0" else index["chunks"]
        gen = generate(q["question_de"], sources, settings)
        new_calls += not gen["cache_hit"]
        answerable = q["expected_behavior"] == "answer"
        row = {
            "id": q["id"], "category": q["category"], "expected_behavior": q["expected_behavior"],
            "question": q["question_de"],
            "retrieved": [{"ref_key": h.chunk.ref_key, "rank": h.rank, "score": h.score} for h in hits],
            "gen": gen,
            "hit_at_k": hit_at_k([h.chunk.ref_key for h in hits], q["expected_sources"].split(";"))
            if answerable and config != "R0" else None,
            "status_correct": status_correct(q["expected_behavior"], gen["status"]),
            "citation_valid": citation_valid(gen),
            "ragas": {"faithfulness": None, "answer_correctness": None, "context_recall": None},
            "judge_errors": [],
        }
        if answerable:
            row["ragas"], row["judge_errors"] = ragas_scores(
                llm, q["question_de"], gen["answer"], judge_contexts(config, gen, sources),
                q["expected_answer_de"], recall=config != "R0")
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
        out.flush()  # an interrupted run keeps every finished line
        print(f"{config} {n:2}/{len(questions)} {q['id']}: status={gen['status']} "
              f"cache_hit={gen['cache_hit']} ragas={row['ragas']} errors={len(row['judge_errors'])}", flush=True)
    return new_calls


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", choices=["R0", "R1", "R2", "all"], default="all")
    ap.add_argument("--count-only", action="store_true", help="R0 token check and cost estimate, no generation")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    configs = settings.params["eval"]["configs"] if args.config == "all" else [args.config]
    questions, index = load_questions(), load_index()

    r0 = r0_token_check(index["chunks"], questions, settings) if "R0" in configs or args.count_only else None
    if r0:
        print(f"R0: {r0['tokens']} tokens (longest question) · limit {r0['limit']} = min(TPM {r0['tpm']}, "
              f"context {r0['context']}) → {r0['mode']}")
        print(f"R0 input cost estimate: {r0['tokens']} × {len(questions)} × ${PRICE_IN_USD_PER_M}/M = "
              f"${r0['tokens'] * len(questions) * PRICE_IN_USD_PER_M / 1e6:.2f} (output and thinking tokens not included)")
        if r0["mode"] == "fallback":
            # ponytail: the fallback exits and asks the owner; spec §7 then needs R1/R2 on the RS+ERL+ANH subset too.
            print("R0 exceeds the limit: spec §7 fallback (RS+ERL+ANH for R0, R1 and R2) needs the owner's decision.")
            return 1
    if args.count_only:
        return 0

    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = ROOT / "eval" / "runs" / run_id
    run_dir.mkdir(parents=True)
    _, prompt_version, prompt_hash = load_prompt(ROOT / settings.params["generation"]["prompt_file"])
    judge = choose_judge(settings)
    print(f"Judge: {judge}" + (f" (fallback: {settings.judge_model} did not answer)" if judge != settings.judge_model else ""))
    meta = {
        "run_id": run_id, "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip(),
        "gen_model": settings.gen_model, "judge_model": judge,
        "judge_primary": settings.judge_model, "judge_fallback_used": judge != settings.judge_model, "embed_model": settings.embed_model,
        "gen_thinking_level": settings.gen_thinking_level, "embed_dim": index["manifest"]["dimension"],
        "prompt_version": prompt_version, "prompt_hash": prompt_hash, "params": settings.params,
        "index_manifest": index["manifest"], "packages": {p: version(p) for p in PACKAGES},
        "r0_decision": r0, "ragas_metrics": RAGAS_METRICS, "configs": configs, "new_generation_calls": {},
    }
    llm = judge_llm(settings, judge)
    for config in configs:
        # R0: at most tpm // tokens whole prompts per minute (+1 s margin), else a 60 s window can
        # hold one prompt too many and 429. The cache key ignores rate_limit, so answers stay cached.
        rl = settings.params["rate_limit"]
        gap = max(rl["min_seconds_between_calls"], 60 / max(1, r0["tpm"] // r0["tokens"]) + 1) if r0 else 0
        s = dataclasses.replace(settings, params={**settings.params, "rate_limit": {
            **rl, "min_seconds_between_calls": gap}}) if config == "R0" else settings
        with open(run_dir / f"{config}.jsonl", "w", encoding="utf-8") as out:
            meta["new_generation_calls"][config] = run_config(config, questions, index, s, llm, out)
        (run_dir / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nnew generation calls: {meta['new_generation_calls']}\nWritten: {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
