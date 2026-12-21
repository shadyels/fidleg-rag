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

## ✅ M3: Streamlit app — `feat/m3-app`, [PR #4](https://github.com/shadyels/fidleg-rag/pull/4)
- [x] `cited_ids()` extracted from `validate()` in `src/generate.py`, reused by the app
- [x] `src/app.py` per spec §10: disclaimer, example buttons (Q04, Q18, Q20 from `eval_set.csv`), status badge (label + icon), `[S#]` as doc + locator labels, Quellen expander (cited passages only, page, Stand, draft badge, link), sidebar; R2 path (hybrid → generate)
- [x] Fedlex notice (Art. 49 Abs. 1 Bst. c PublV) next to the disclaimer; source texts shown apart from the answer
- [x] `.streamlit/config.toml` (colours only) + `tests/test_app.py` (helpers, Quellen selection, ask() contract, AppTest empty state)
- [x] Gate: runs locally, screenshot checked: Q04 `Beantwortet`, 2 Quellen incl. draft badge, cache hit; missing key shows the setup hint; `pytest -q` 51 passed, `pytest -m api` 2 passed

## ✅ Model switch before M3b — `feat/gen-thinking-level`, [PR #5](https://github.com/shadyels/fidleg-rag/pull/5)
Owner decisions 2026-12-19, made before M3b froze the parameters.
- [x] `GEN_MODEL=gemini-helium`. Why: `gemini-3.6-flash` generation took 99–201 s per call, and Google names Helium as its upgrade. Old 3.6 cache entries deleted.
- [x] `GEN_THINKING_LEVEL` (`.env`), passed as `ThinkingConfig(thinking_level=…)` and **part of the cache key**. Probe on the R2 path, Q04/Q18/Q20:
  - `low`: all three correct, 3.0–5.0 s.
  - `high`: correct, 12–19 s (Q20 not run: HTTP 503).
  - → **`low`**, the lowest level that passes. The probe has only three questions; M4 is the real test.
- [x] Rate limit for the Helium free tier (5 RPM, 20 RPD): 13 s between calls, 3 attempts (spec §8 said 4 s and 6 attempts).
  - Changed 2026-12-21 (owner decision, PR #14): a 60 s sliding window per model, 5 calls (`requests_per_minute`), instead of the fixed 13 s gap. Profile of 3 fresh answers (medians): generation 3.78 s, query embedding 0.34 s, everything else < 0.01 s; total 4.12 s.
- [x] M2 gate re-run on Helium `low`: Q04, Q18 and Q20 `answered`, all citations valid, cache hits.
- [x] Judge (option A): `nvidia/nemotron-3-ultra-550b-a55b` passed a one-call probe. It graded the Q20 version trap correctly, honoured the JSON schema, and took 37 s.
  - `moonshotai/kimi-k3.1-pro` timed out (300 s).
  - NVIDIA trial terms allow internal testing and evaluation only (§1.2, §1.4), so NVIDIA can be the judge but not the app's generator.
  - Implementation is an M4 task (see below).

## ✅ M3b: sensitivity check — `feat/m3b-sensitivity`, [PR #6](https://github.com/shadyels/fidleg-rag/pull/6)
- [x] `eval/sensitivity.py`: 12 combinations, hit@k, source_recall@k, newly missed/hit vs. default. Decision rule 2 is a tested function. `hit_at_k`/`source_recall` are in `eval/metrics.py` for M4. About 28 embedding calls, no generation.
- [x] 🛑 Table and §9a rule shown to the owner. Hybrid hit@k was 28/28 everywhere except k=4, so the rule decided on recall alone. Only hybrid 768/k=12 passes (+0.063 recall).
- [x] Owner confirmed: **`top_k = 12`, `output_dimensionality = 768`, frozen for R0/R1/R2**. `data/index/` stays as it is, because the embedding size didn't change.
- [x] `eval/results.md` §8 filled, including one observation for M4: dense beats hybrid on source_recall.
- Note: the cached k=8 answers (Q04, Q18, Q20) no longer match. The app's example buttons and `pytest -m api` will each make one live Helium call per question the first time.

## ✅ M4: full evaluation — `feat/m4-eval`, [PR #7](https://github.com/shadyels/fidleg-rag/pull/7)
Owner decisions 2026-12-19: generation on the paid Gemini tier; judge `nvidia/nemotron-3-ultra-550b-a55b` ("Ultra") through Ragas 0.4.4; `eval.r0_max_input_tokens: 250000` (free-tier TPM from AI Studio), set before any results.

- [x] M4a judge wiring:
  - `NVIDIA_API_KEY` in `Settings` (`repr=False`); `check_models` sends the judge check to NVIDIA; `openai==3.74.1` pinned.
  - `eval/metrics.py`: `status_correct`, `citation_valid`, `judge_llm` (Ragas `llm_factory` on NVIDIA's OpenAI-compatible endpoint), `ragas_scores` (Faithfulness, AnswerCorrectness with weights [1, 0] = factual part only, so no embeddings; ContextRecall). A judge error or NaN is stored as `None` plus its text, and the run goes on.
  - Wiring checked on `nvidia/nemotron-3.5-lightning-30b-a3b`, because Ultra was down. At `max_tokens=4096` its reasoning ran out before the JSON on all three metrics; at 16384 the Q20 sample scored faithfulness 0.67, answer correctness 0.86, context recall 1.00 in 448 s. This checks the wiring only: Lightning is not the judge.
- [x] M4b `eval/run_eval.py`: R0 token check and spec §7 decision, one jsonl per config, `run_meta.json`.
  - The Gemini Developer API rejects `system_instruction` in `count_tokens` (Vertex only), so the system prompt is counted as a second content part.
  - R0 check: 117,131 tokens (all 473 chunks + longest question + system prompt) ≤ min(TPM 250,000, context 1,048,576) → **full corpus, no fallback**.
- [x] M4c `eval/report.py`: results.md §1, §3, §4 + `spotcheck_R2.csv`. `tests/test_eval.py` offline; `pytest -q` 58 passed.
- [x] Two reviews before the paid run (bugs/spec, over-engineering). Fixed:
  - Ragas returns NaN, not an error, when the judge extracts no statements: one NaN would have turned a table average into `nan`.
  - R0 spacing of 60·tokens/TPM = 28 s lets three 117k prompts (351k tokens) into one minute. Now whole prompts per minute + 1 s = 31 s.
  - Ragas' cache key holds the prompt but not the model: one cache folder per judge model, so verdicts can't mix.
  - `report.py` reads only configs that finished (listed in `run_meta.json`).
- [x] Generation, paid, owner OK. Order R1 → R2 → R0, so the limited credit buys complete configs first. The judge was down, so its calls are recorded as errors; the judge re-run takes every answer from the cache.

  | Config | New Gemini calls | Input tokens | Output tokens | Thinking tokens | Est. cost | Run folder |
  |---|---|---|---|---|---|---|
  | R1 | 32 | 122,875 | 7,697 | 11,737 | $0.33 | `20261219-163937` |
  | R2 | 29 (3 cached) | 133,080 | 7,662 | 13,963 | $0.33 | `20261219-164731` |
  | R0 | 32 | 3,757,134 | 7,870 | 13,716 | $5.80 | `20261219-165353` |

  - Estimate at the plan's prices ($1.50/M input, $7.50/M output incl. thinking; **not verified** against Google's pricing page). Google's balance: **$6.71** spent of $10, vs. $6.45 estimated.
  - 0 parse errors, 0 invalid citations in all three configs.
  - Observation for M5: **Q21** (version trap) came back `not_covered` in R1 and R2; R0 answered it. Not analysed yet.
  - `eval/runs/20261219-171836/`: a partial R0 run (24 rows, all cache hits, no `run_meta.json`) of unknown origin. Not used; can be deleted.
  - Generation answers are only in `data/cache/llm/` (96 files, git-ignored). Deleting it means paying again for a re-run: keep a copy.
- [x] Fallback judge (owner decision, 2026-12-19, after Ultra returned HTTP 400 "DEGRADED function cannot be invoked" all afternoon; `nemotron-3.5-lightning` on the same key returned 200, so it was NVIDIA's deployment, not our quota; NVIDIA free tier: 40 requests/min, per the owner):
  - Ultra stays `JUDGE_MODEL`. New `JUDGE_FALLBACK_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b`; empty = no fallback.
  - Chosen **once per run**, never per call, so R0/R1/R2 share one judge: `choose_judge` makes one tiny call to `JUDGE_MODEL` at the start; if it fails, the fallback grades the whole run. `run_meta.json` records `judge_model`, `judge_primary`, `judge_fallback_used`; report §1 labels a fallback.
  - Why Super-VL: it passed the Q20 selection probe (a=true, b=false, right reason, 13 s). `nemotron-3.5-lightning` passed too (31 s, more reasoning tokens). Results in the `eval/judge_probe.py` docstring.
  - M4a gate on Super-VL (one Ragas sample, Q20, Rz31 as the only context): faithfulness 0.33, answer correctness 1.00, context recall 0.50, no errors, 170 s.
- [x] First judge run `20261219-182852` (started 19:28, fallback judge) **stopped and discarded** at R0 22/32, owner decision. Cause: the judge got the bare chunk text without the source line the generator saw (`doc=RS | locator=Rz31 …`), so a correct "Rz 31 des FINMA-Rundschreibens 2025/2" was marked unsupported. Super-VL's cached verdicts showed it: in the gate sample, 4 of 6 statements were rejected only because "das Rundschreiben wird nicht genannt". The gate had passed because it only checked that three scores came back; `tests/test_eval.py` asserted the bare text.
  - Fix `d781f83`: each judge context starts with the generator's source line plus the document title from `data/sources.yaml` (spec §9 line added); judge `max_tokens` 16384 → 32768 (Super-VL ran out once, Q06). Gate sample with the header: faithfulness 0.33 → 1.00, context recall 0.50 → 1.00.
  - Generation unaffected (judge input only): 0 new Gemini calls.
- [x] Judge run `20261219-201734` (**the M4 result**), 21:17–00:08 on the fallback Super-VL (Ultra still down at the start): 96/96 rows scored, 0 judge errors, 0 new generation calls (all three configs from the Gemini cache), commit `d781f83`.
- [x] Measurement audit (2026-12-19, after the judge bug; every metric recomputed independently from stored data, no API calls): source quotes in their expected chunks 28/28 (negative control 2/28, both shared sources); all 47 expected keys in the index; embedding rows aligned 473/473; dense and RRF rankings reproduced 32/32 each; the six 768-dim sensitivity rows reproduced; hit@k, status, citation fields 0 mismatches in 96 rows; R0 citation mapping 28/28 (vs. 17 and 15 when shifted by one); R1/R2 identical except retrieval; report §3 cells match. Two design findings:
  - **Finding 1, measured:** RS chunks don't contain their own margin number in the indexed text (0 of 32): the parser drops the Rz line, which survives only as `locator`, not embedded or indexed. Q21 ("Was regelt Rz 24 …?") never retrieves `RS:Rz24` in R1/R2 and is answered `not_covered`, the only status failure there (31/32). hit@k counted it as a hit, because the draft-numbered `ANH:3.7.3` was retrieved. **Owner decision: M4 stays as is; fix as a labelled follow-up (below).**
  - **Finding 2, not measured:** the generator gets no chunk heading (spec §7 template), while retrieval indexes `heading + text`. No result is attributable to it; a fix would change every prompt (≈ $6.45 full re-run). Backlog only.
- [x] `python -m eval.report --run 20261219-201734` → §1/§3/§4 tables + `spotcheck_R2.csv`; gate: 0 new generation calls everywhere, `pytest -q` 59 passed, secret greps clean.

  | | R0 | R1 | R2 |
  |---|---|---|---|
  | hit@k | n/a | 28/28 | 28/28 |
  | Faithfulness | 0.93 | 0.90 | 0.92 |
  | Answer correctness | 0.64 | 0.63 | 0.69 |
  | Context recall | n/a | 0.98 | 0.98 |
  | Status correct | 32/32 | 31/32 (Q21) | 31/32 (Q21) |
  | Valid citations | 28/28 | 27/27 | 27/27 |
  | Input tokens / latency (median) | 117,412 / 4.5 s | 3,882 / 2.9 s | 4,184 / 3.0 s |

  - **Reading answer correctness (for M5/M6):** Ragas' factual F1 counts true statements that are not in the reference answer as false positives. Q01 (correct): 2 reference facts matched, 5 extra true statements from the consultation report → 2 / (2 + ½·5) = 0.44. The metric scores "matches the reference and adds nothing", not "is correct"; that is why it sits well below faithfulness. Check it against the owner's "correct?" column in the M5 spot-check.
- [x] Push `feat/m4-eval`, PR #7 (owner merges).

## ✅ Follow-up: margin numbers searchable — `fix/rz-searchable`, [PR #8](https://github.com/shadyels/fidleg-rag/pull/8) (owner decision 2026-12-19)
**When:** right after PR #7 (M4) is merged, so the M4 numbers are fixed in git before the fix; it can run during the M5 spot-check (M5 stays on M4's R2 run). **Must be done before the M6 deploy**: the demo ships `data/index/`, and users ask by Rz number.
- [x] `src/index.py`: embed and BM25-index `Rz N · heading + text` for RS chunks (locator in the *search* text only). `Chunk.text` stays unchanged, so generation prompts and R0 (≈ $5.80) are not affected.
- [x] Test: every RS margin-number chunk in the *committed* BM25 index contains "rz" and its own number (fails if the index isn't rebuilt).
- [x] `python -m src.ingest` (only the 32 RS chunks need new embeddings), then `python -m eval.sensitivity` (parameters stay frozen; record the effect on hit@k and source_recall).
  - Ingest: 31 new embeddings (the cover is unchanged), 473 chunks, `chunks.parquet` byte-identical. Sensitivity `sens-20261219-234002`: hit@k unchanged everywhere, no combination passes the rule; source_recall at 768/k=12: dense 0.929 → 0.946, hybrid 0.886 → 0.886.
- [x] `python -m eval.run_eval --config R1` and `--config R2`: only questions whose sources change make new Gemini calls (at most ≈ $0.66); judge only on changed rows.
  - Runs `20261219-234027` (R1) and `20261220-053918` (R2), judge Super-VL set on the command line (owner, 2026-12-20). New generations: 24 (R1) and 22 (R2), not a handful: every margin-number embedding moved, so circular chunks were reordered for many questions; the sources themselves changed for only 9 and 6. About 6 h (R1) and 4.5 h (R2).
- [x] Before/after per changed question (Q21 at least) for results.md: §9, from `python -m eval.compare`.
  - **Result:** R1 Q21 `not_covered` → answered (`RS:Rz24` at rank 6), status 31/32 → 32/32. R2 Q21 still `not_covered`: BM25 ranks `RS:Rz24` 36th, outside the 30 candidates RRF fuses. Other score changes are within re-generation noise (§9). The app uses R2, so the gap stays until follow-up 2.

## ✅ Follow-up 2: look up passages named by number — `fix/rz-lookup`, [PR #9](https://github.com/shadyels/fidleg-rag/pull/9) (owner decision 2026-12-20)
**Why:** searchable text fixed Q21 for dense retrieval (R1: `RS:Rz24` at rank 6, answered) but not for hybrid (R2: still `not_covered`). BM25 ranks `RS:Rz24` only 36th for Q21: "rz" is in 106 chunks, "24" in 21, and "Rundschreibens", "2025", "2" match other chunks better. Hybrid fuses only the top 30 per retriever, and dense rank 6 alone doesn't reach the fused top 12. The app uses the hybrid path, so the demo would still miss "Was regelt Rz 24?". Ranking can't be trusted with an exact reference; a named passage is looked up instead.

Owner decisions (2026-12-20):
- A passage the question names goes to rank 1 (also when it was already retrieved); the lowest-ranked retrieved chunks drop out, so top-k stays 12. At most 6 looked-up chunks per question.
- Forms: "Rz 24", "Rz24", "Rz. 24", "Randziffer(n)", ranges and lists ("Rz 8, 9–11 und 26"); "Art. N" / "Artikel N"; "Anhang N"; law names FIDLEG/FIDLEV and the full German names.
- "Rz N" means the **final** circular only (BR-03). The reports' draft numbers still arrive through normal retrieval, so the answer can point out the difference.
- An article or annex without a law name is looked up in **both** laws; if both laws are named, every article is looked up in both.

**Finding: an article number alone is ambiguous.** FIDLEG and FIDLEV both number their articles from 1, so "Art. 8" names two different provisions. The lookup doesn't choose: it hands both to the model, labelled `doc=FIDLEG` / `doc=FIDLEV`, and the system prompt's `clarification_needed` rule decides. The prompt has no rule for this case specifically, and no question in the evaluation set tests it (only Q21 names a passage), so it was probed:
- Probe (2026-12-20, one call, R2 path, prompt 1.0), "Was regelt Art. 8?": sources `FIDLEG:Art8` at rank 1 and `FIDLEV:Art8` at rank 2. Status `clarification_needed`: "Meinen Sie Art. 8 FIDLEG oder Art. 8 FIDLEV?", with the two options "Art. 8 FIDLEG (Informationspflichten der Finanzdienstleister, Basisinformationsblatt, Prospekt, Werbung)" and "Art. 8 FIDLEV (Information über die Kosten)". Both descriptions match the article texts.
- Without the lookup both articles were already retrieved (ranks 6 and 7): article chunks carry their number in the heading ("Art. 8 Inhalt und Form der Information"), circular chunks didn't. For articles the lookup mainly secures and orders; for margin numbers it is what finds them.
- No prompt change: the probe showed the intended behaviour. One probe is not a measurement; an evaluation question for it would be the owner's to add.

- [x] `src/retrieve.py`: `named_refs` + `with_named`, applied in `dense()` and `hybrid()` (R1 and R2 still differ only in the retrieval function); tests incl. "die Art seiner Anlageberatung" (Q05) → no lookup. In the evaluation set only Q21 names a passage (checked offline): every other row stays identical.
- [x] `python -m eval.run_eval --config R1` and `--config R2` (judge Super-VL, as in follow-up 1): only Q21 changes.
  - Runs `20261220-101824` (R1) and `20261220-102600` (R2): one new generation each (Q21), every other row a cache hit; about 7 and 3.5 min.
- [x] Before/after for Q21 in results.md: §10.
  - **Result:** R2 Q21 `not_covered` → answered (`RS:Rz24` at rank 1), status 31/32 → 32/32, source_recall 0.50 → 1.00; R1 stays answered (rank 6 → 1). Both answers match the text of Rz 24. **Open for the owner (M5, manual version-trap check):** neither answer mentions that the consultation report's "Rz 24 … wird gestrichen" refers to the draft, although `ANH:3.7.3` is among the sources (R1 rank 5, R2 rank 4). Q21's expected answer has that note; BR-03 asks for it where the reports use draft numbering.
  - **Owner decision (M5, 2026-12-20):** Q21 counts as correct if it states what the final Rz 24 says; the draft note is required only where the answer draws on the reports. Both answers cite only `RS:Rz24` and `RS:Rz31` (as R0 did in M4), so they count as correct. M4 version traps: R0 2/2, R1 1/2, R2 1/2 (results.md §3).

## 🔄 M5/M6 prep: write-up — `feat/m6-writeup`
- [x] Tell the evaluation story in `eval/results.md` §6 and the README "How it was built": the evaluation caught a retrieval gap (Finding 1), here is the cause, here is the before and after. A found and documented weakness, with M4's numbers kept as the headline and the fix shown separately. Also the judge-context bug: found by reading the judge's verdicts, fixed before any number was reported.
- [x] `eval/results.md` §1–4 and README data placeholders filled from the run only (`eval.report --run 20261219-201734`, pasted unchanged; the manual version-trap row, §5 and §7 stay for the owner)
- [x] `config/prices.yaml` from the official page (aistudio.google.com/docs/pricing, read 2026-12-20): `gemini-helium` Standard $1.50/M input, $7.50/M output incl. thinking; embeddings left out (price not verified), so the §3 cost is generation only.
  - Per 1,000 questions: R0 $181.17, R1 $10.31, R2 $11.31. All 96 rows of the run: $6.49 (R0 $5.80); the $6.45 above counted R2's 29 new calls only. Google's bill: $6.71.
- [ ] `git grep -i "AIza"` empty (only the check command itself matches); DoD checklist in CLAUDE.md checked (open: deployment, §5/§7)
- [ ] 🛑 Deployment (public repo + Streamlit Cloud) decided by the owner
- [x] README "How it was built" + corrected Stack line (committed in `7734005`): its `<!-- M6: … -->` notes resolved (judge outcome, R0 vs. R2 accuracy, cost); the demo key tier note waits for the deployment decision

Notes for the deployment decision (2026-12-19):
- The demo needs only the committed `data/index/` and `GOOGLE_API_KEY` as a Streamlit secret. `data/cache/` and `eval/runs/` are git-ignored and not deployed.
- On Streamlit Cloud every question, including the example buttons, makes live calls: one query embedding + one Helium answer on the R2 path, about $0.011 per question at the plan's prices (R2: $0.33 / 29 calls).
- Billing on: anyone with the URL spends the credit. Billing off: Helium's 20 requests/day, then the demo fails. Options: a separate Google project for the demo with its own small credit; or commit the three example answers from `data/cache/llm/` (Q04, Q18, Q20 on the R2 path) so the buttons are free and instant.
- The README's production section says "on the free tier, Google uses the data you send". Check that against the tier the demo key actually uses.
- Optional: commit the final evaluation run folder (a few hundred KB) so every number in `results.md` can be traced.
