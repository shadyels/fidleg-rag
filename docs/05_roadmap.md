# Roadmap: build progress

Implementation of [04_build_spec.md](04_build_spec.md) §13. One branch and one PR per phase, each branch cut from `main` after the previous PR is merged; the owner merges, nothing is pushed to `main` directly. A step is ticked when it is committed; a phase is ticked when its PR is merged.

Status: ✅ merged · 🔄 in progress · ⏳ not started · 🛑 owner checkpoint

## ✅ Phase 0: housekeeping + Step 0 — `feat/scaffolding`, [PR #1](https://github.com/shadyels/fidleg-rag/pull/1)
- [x] Scaffolding docs committed as-is
- [x] `.env.example`, `.gitignore` (raw data, caches, 3072 index, eval runs)
- [x] venv (Python 3.13.5), both requirements files installed and pinned
- [x] `src/config.py`, `src/check_models.py`
- [x] 🛑 Owner runs `python -m src.check_models` and confirms the model IDs (gemini-3.6-flash, gemini-3.5-flash-lite, gemini-embedding-001; all OK)

## ✅ M1: ingest → index — `feat/m1-ingest`, [PR #2](https://github.com/shadyels/fidleg-rag/pull/2)
- [x] `src/ingest/download.py`: sources.yaml → `data/raw/`, rejects HTML
- [x] `parse_rs.py` + `tests/test_parse_rs.py`: Rz 1–31 exactly once, bullet context lines, cover chunk, headers/footers stripped
- [x] `parse_report.py` + `tests/test_parse_reports.py`: numbered sections, TOC skipped, `numbering="draft"`
- [x] `parse_akn.py` + `tests/test_parse_akn.py`: articles, no `authorialNote`, `Anhang<n>`, version date checked
- [x] `chunk.py`: Chunk dataclass, ~400/50 token split, chunk IDs
- [x] `src/index.py` + `src/ingest/__main__.py` + retry helper in `src/llm.py`: cached embeddings, L2-normalised, BM25, manifest
- [x] `data/index/` built (473 chunks, 768 dims) and committed in M2: owner decision after checking Art. 5 URG, Fedlex (Art. 49 PublV) and FINMA terms; see README "Sources and rights"
- [x] `tests/test_eval_keys.py`: every `expected_sources` key resolves
- [x] Gate: `pytest -q` green (32 passed), chunk counts printed: RS 32, ERL 47, ANH 54, FIDLEG 103, FIDLEV 237 = 473

## ✅ M2: retrieval + generation — `feat/m2-generate`, [PR #3](https://github.com/shadyels/fidleg-rag/pull/3)
- [x] `src/retrieve.py` (`dense`, `bm25`, `hybrid` with RRF k=60) + `tests/test_retrieve.py`
- [x] `src/llm.py`: disk cache, rate limit, backoff on 429/5xx, per-call token/latency log
- [x] `src/generate.py`: prompt + `<sources>` block, JSON output, citation validation, R0 = all chunks as sources + `tests/test_generate.py` (R0 token check + fallback in M4)
- [x] Gate: Q04 and Q18 `answered` from the CLI, all citations valid; re-run is a cache hit with no API call; `pytest -m api` 2 passed

## 🔄 M3: Streamlit app — `feat/m3-app`, [PR #4](https://github.com/shadyels/fidleg-rag/pull/4)
- [x] `cited_ids()` extracted from `validate()` in `src/generate.py`, reused by the app
- [x] `src/app.py` per spec §10: disclaimer, example buttons (Q04, Q18, Q20 from `eval_set.csv`), status badge (label + icon), `[S#]` as doc + locator labels, Quellen expander (cited passages only, page, Stand, draft badge, link), sidebar; R2 path (hybrid → generate)
- [x] Fedlex notice (Art. 49 Abs. 1 Bst. c PublV) next to the disclaimer; source texts shown apart from the answer
- [x] `.streamlit/config.toml` (colours only) + `tests/test_app.py` (helpers, Quellen selection, ask() contract, AppTest empty state)
- [x] Gate: runs locally, screenshot checked: Q04 `Beantwortet`, 2 Quellen incl. draft badge, cache hit; missing key shows the setup hint; `pytest -q` 51 passed, `pytest -m api` 2 passed

## 🔄 Model switch before M3b — `feat/gen-thinking-level`, [PR #5](https://github.com/shadyels/fidleg-rag/pull/5)
Owner decisions 2026-12-19, made before M3b froze the parameters.
- [x] `GEN_MODEL=gemini-helium`. Why: `gemini-3.6-flash` generation took 99–201 s per call, and Google names Helium as its upgrade. Old 3.6 cache entries deleted.
- [x] `GEN_THINKING_LEVEL` (`.env`), passed as `ThinkingConfig(thinking_level=…)` and **part of the cache key**. Probe on the R2 path, Q04/Q18/Q20:
  - `low`: all three correct, 3.0–5.0 s.
  - `high`: correct, 12–19 s (Q20 not run: HTTP 503).
  - → **`low`**, the lowest level that passes. The probe has only three questions; M4 is the real test.
- [x] Rate limit for the Helium free tier (5 RPM, 20 RPD): 13 s between calls, 3 attempts (spec §8 said 4 s and 6 attempts).
- [x] M2 gate re-run on Helium `low`: Q04, Q18 and Q20 `answered`, all citations valid, cache hits.
- [x] Judge (option A): `nvidia/nemotron-3-ultra-550b-a55b` passed a one-call probe. It graded the Q20 version trap correctly, honoured the JSON schema, and took 37 s.
  - `moonshotai/kimi-k3.1-pro` timed out (300 s).
  - NVIDIA trial terms allow internal testing and evaluation only (§1.2, §1.4), so NVIDIA can be the judge but not the app's generator.
  - Implementation is an M4 task (see below).

## 🔄 M3b: sensitivity check — `feat/m3b-sensitivity`, [PR #6](https://github.com/shadyels/fidleg-rag/pull/6)
- [x] `eval/sensitivity.py`: 12 combinations, hit@k, source_recall@k, newly missed/hit vs. default. Decision rule 2 is a tested function. `hit_at_k`/`source_recall` are in `eval/metrics.py` for M4. About 28 embedding calls, no generation.
- [x] 🛑 Table and §9a rule shown to the owner. Hybrid hit@k was 28/28 everywhere except k=4, so the rule decided on recall alone. Only hybrid 768/k=12 passes (+0.063 recall).
- [x] Owner confirmed: **`top_k = 12`, `output_dimensionality = 768`, frozen for R0/R1/R2**. `data/index/` stays as it is, because the embedding size didn't change.
- [x] `eval/results.md` §8 filled, including one observation for M4: dense beats hybrid on source_recall.
- Note: the cached k=8 answers (Q04, Q18, Q20) no longer match. The app's example buttons and `pytest -m api` will each make one live Helium call per question the first time.

## ⏳ M4: full evaluation — `feat/m4-eval`
- [ ] NVIDIA judge, decided in the model switch above:
  - `JUDGE_MODEL=nvidia/nemotron-3-ultra-550b-a55b` in `.env`. The judge always goes to NVIDIA, so no provider variable.
  - `NVIDIA_API_KEY` is already in the owner's `.env`. It is only needed for the evaluation, not on Streamlit Cloud.
- [ ] NVIDIA judge client:
  - `requests` POST to `https://integrate.api.nvidia.com/v1/chat/completions` (OpenAI-compatible), with `response_format` set to `json_schema`.
  - Disk-cached and rate-limited like `src/llm.py`, with an explicit timeout (`requests` waits forever by default).
  - No new dependency: `requests` is already pinned in `requirements-eval.txt`.
- [ ] `src/check_models.py` sends the `JUDGE_MODEL` test call to NVIDIA. `.env.example` gets the new `JUDGE_MODEL` and `NVIDIA_API_KEY`.
- [ ] Ragas with this judge: check Ragas 0.4.4's support for OpenAI-compatible models. If it doesn't work, use the custom judge (spec §9) and label it in the results.
- [ ] Optional: report judge–human agreement from the M5 spot-check next to the judge scores, because the judge and generator are different models.
- [ ] Budget: 96 Helium generation calls at 20 RPD means a run over several days. The run is resumable through the disk cache.
- [ ] `eval/metrics.py`: hit@k, status, citation validity, Ragas wrapper (or labelled custom judge)
- [ ] `eval/run_eval.py`: R0 token check + fallback rule, jsonl + run_meta.json
- [ ] `eval/report.py`: tables §1, §3, §4 + spot-check CSV
- [ ] Gate: `run_eval --config all` completed; re-run makes 0 new generation calls

## ⏳ M5/M6 prep: write-up — `feat/m6-writeup`
- [ ] `eval/results.md` §1–4 and README data placeholders filled from the run only
- [ ] `config/prices.yaml` from the official page (or left null)
- [ ] `git grep -i "AIza"` empty; DoD checklist in CLAUDE.md checked
- [ ] 🛑 Deployment (public repo + Streamlit Cloud) decided by the owner
