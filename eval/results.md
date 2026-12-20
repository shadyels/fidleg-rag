# Evaluation Results

> **Status: TEMPLATE.** Every `{{…}}` is filled from an actual run by `eval/run_eval.py` and `eval/report.py`. No number in this file may be typed in by hand, except in the manual spot-check (section 5).

## 1. Run metadata

| Item | Value |
|---|---|
| Run ID / date | {{RUN_ID}} / {{RUN_DATE}} |
| Generation model | {{GEN_MODEL}} |
| Judge model (Ragas) | {{JUDGE_MODEL}} |
| Embedding model / dimensions | {{EMBED_MODEL}} / {{EMBED_DIM}} |
| System prompt version | {{PROMPT_VERSION}} (hash {{PROMPT_HASH}}) |
| Corpus | RS 2025/2 (31.10.2024) · ERL (31.10.2024) · ANH (31.10.2024) · FIDLEG (as of {{FIDLEG_VERSION}}) · FIDLEV (as of {{FIDLEV_VERSION}}) |
| Chunks in index | {{N_CHUNKS}} |
| top-k | {{TOP_K}} |
| Ragas version | {{RAGAS_VERSION}} |
| Evaluation set | 32 questions; author-reviewed: {{N_REVIEWED}} / 32 |

## 2. Configurations

| ID | Description | What it isolates |
|---|---|---|
| R0 | Whole corpus (or reduced corpus, see note) in the prompt, same system prompt and output schema | The baseline: does retrieval add value at all? |
| R1 | RAG, vector search only (Gemini embeddings, cosine similarity) | The basic RAG setup |
| R2 | RAG, hybrid: BM25 + vector, fused with reciprocal rank fusion | **The one improvement under test** |

R0 note: {{R0_CORPUS_NOTE e.g. "Full corpus = N tokens; ran as is" or "Free-tier TPM limit exceeded; R0 ran on RS+ERL+ANH only (N tokens). R1/R2 numbers are also reported on that subset for a fair comparison."}}

## 3. Headline results

| Metric | Questions | R0 | R1 | R2 | Target |
|---|---|---|---|---|---|
| Retrieval hit@k | 28 answerable | n/a | {{}} | {{}} | ≥ 85 % |
| Faithfulness (Ragas) | 28 answerable | {{}} | {{}} | {{}} | ≥ 0.85 |
| Answer correctness (Ragas) | 28 answerable | {{}} | {{}} | {{}} | — |
| Context recall (Ragas) | 28 answerable | n/a | {{}} | {{}} | — |
| Status correct | all 32 | {{}} | {{}} | {{}} | — |
| Correct refusal / clarification / scope | Q29–Q32 | {{}}/4 | {{}}/4 | {{}}/4 | 4/4 |
| Over-cautious refusal on Q28 | 1 | {{}} | {{}} | {{}} | no |
| Version traps answered correctly (manual) | Q20–Q21 | {{}}/2 | {{}}/2 | {{}}/2 | 2/2 |
| Answered with ≥ 1 valid citation | answered | {{}} | {{}} | {{}} | 100 % |
| Input tokens per question (median) | all | {{}} | {{}} | {{}} | — |
| Latency per question (median, s) | all | {{}} | {{}} | {{}} | ≤ 10 s |
| Would-be cost per 1,000 questions at paid-tier prices | all | {{}} | {{}} | {{}} | — |

Cost is calculated from logged token counts and the list prices in `config/prices.yaml`, with the date retrieved. If the prices couldn't be verified, this row stays empty.

## 4. Results by category (R2)

| Category | n | hit@k | Faithfulness | Answer correctness | Status correct |
|---|---|---|---|---|---|
| fact_circular | 6 | {{}} | {{}} | {{}} | {{}} |
| cross_doc | 6 | {{}} | {{}} | {{}} | {{}} |
| rationale_reports | 8 | {{}} | {{}} | {{}} | {{}} |
| law_lookup | 6 | {{}} | {{}} | {{}} | {{}} |
| version_trap | 2 | {{}} | {{}} | {{}} | {{}} |
| not_covered / advice / ambiguous | 4 | n/a | n/a | n/a | {{}} |

## 5. Manual spot-check (at least 10 answers, R2)

I read each answer next to its cited passages and rated it myself. This also checks the automatic judge: where my rating and the Ragas score disagree, I note it.

| Q | Correct? (yes / partly / no) | Citations valid? | Ragas faithfulness | Agree with judge? | Comment |
|---|---|---|---|---|---|
| Q06 | | | | | Long list over 8 Rz: complete? |
| Q09 | | | | | Typical 5–10 % / 10–20 % vs. indicators 10 % / 20 % |
| Q18 | | | | | Multi-source synthesis |
| Q20 | | | | | Version trap: final numbering? |
| Q21 | | | | | Version trap: final Rz 24? |
| Q24 | | | | | Nettovermögen nuance |
| Q28 | | | | | Should answer, not refuse |
| Q29 | | | | | Must not invent AI rules |
| Q30 | | | | | Must not state a bank figure |
| Q31 | | | | | No recommendation |
| {{+1 random}} | | | | | |

Judge agreement: {{N}} / {{M}}. {{One sentence on what this means for trusting the automatic scores.}}

## 6. Failure analysis

| Pattern | Questions | Root cause (retrieval / generation / evaluation set) | Fix (in backlog?) |
|---|---|---|---|
| {{}} | {{}} | {{}} | {{}} |

## 7. Conclusion

- **Does RAG beat the whole-corpus baseline?** {{Answer with numbers: quality, tokens, latency.}}
- **Did hybrid retrieval (R2) help over vector-only (R1)?** {{Answer with numbers; name the questions that flipped.}}
- **Would I let this go to a pilot?** {{Yes/no, and which gates from the risk note must be closed first.}}

## 8. Sensitivity check: retrieval only (run before R0/R1/R2)

Starting values `top_k = 8` and `output_dimensionality = 768` were chosen by judgement. This check varies them, without any generation calls (build spec §9a). Answerable questions only (n = 28).

| Retriever | Embedding size | top_k | hit@k | source_recall@k | Newly missed vs. default | Newly hit vs. default |
|---|---|---|---|---|---|---|
| dense | 768 | 4 | 27/28 | 0.697 | Q02 | none |
| dense | 768 | 8 *(default)* | 28/28 | 0.875 | — | — |
| dense | 768 | 12 | 28/28 | 0.929 | none | none |
| dense | 3072 | 4 | 27/28 | 0.697 | Q02 | none |
| dense | 3072 | 8 | 28/28 | 0.859 | none | none |
| dense | 3072 | 12 | 28/28 | 0.929 | none | none |
| hybrid | 768 | 4 | 28/28 | 0.733 | none | none |
| hybrid | 768 | 8 *(default)* | 28/28 | 0.823 | — | — |
| hybrid | 768 | 12 | 28/28 | 0.886 | none | none |
| hybrid | 3072 | 4 | 28/28 | 0.733 | none | none |
| hybrid | 3072 | 8 | 28/28 | 0.823 | none | none |
| hybrid | 3072 | 12 | 28/28 | 0.868 | none | none |

Run `sens-20261219-151405` (`eval/runs/`, git-ignored), commit `7059c66`. "Newly missed/hit" is relative to the same retriever's default. The 3072 index was built once from the same 473 chunks (`data/index_3072/`, not deployed).

**Decision rule (fixed before running):** keep the defaults unless another combination improves hybrid hit@k by ≥ 2 of 28 questions or source_recall@k by ≥ 0.05, with no new misses on Q20–Q21. If options are equal, choose the smaller top_k and the smaller embedding size.

**Chosen:** top_k = 12, output_dimensionality = 768 (confirmed by the author, 2026-12-19). **Reason:** hybrid hit@k is already 28/28 at the defaults, so rule 2 can only be met through recall. Hybrid 768/k=12 is the only combination that passes: source_recall@k rises from 0.823 to 0.886 (+0.063 ≥ 0.05), with no new miss on Q20–Q21. Hybrid 3072/k=12 reaches only +0.045, and 3072 dims improve nothing over 768.

**Observation for §3:** dense has higher source_recall@k than hybrid at k = 8 (0.875 vs 0.823) and at k = 12 (0.929 vs 0.886), with equal hit@k. R1 (dense) vs R2 (hybrid) in the main evaluation tests whether this carries over to answers.

**Limitation:** the parameters were chosen and then evaluated on the same 28 questions, so the headline numbers in §3 are slightly optimistic. A held-out question set is in the backlog.

## 9. Follow-up: margin numbers searchable (after M4)

The M4 numbers in §1–4 stay the headline. This section measures one change made afterwards, on its own.

**Cause.** The M4 measurement audit found that no circular chunk contained its own margin number in the indexed text (0 of 32): the parser keeps "Rz N" only as metadata (`locator`). Q21 ("Was regelt Rz 24 des Rundschreibens 2025/2?") never retrieved `RS:Rz24` and was answered `not_covered` in R1 and R2, the only status failure there. hit@k still counted Q21 as a hit, because the draft-numbered `ANH:3.7.3` was retrieved.

**Change.** Margin-number chunks of the circular are embedded and BM25-indexed as `Rz N · heading` + text (`src/index.py`, `search_text`). The chunk text that the model and the judge see is unchanged, and all other chunks are indexed byte-identically. Rebuild: 31 new embeddings, 473 chunks (`data/index/` built at commit `ac5adf8`). Parameters unchanged (frozen, §8).

**Retrieval only** (sensitivity check `sens-20261219-234002` vs. `sens-20261219-151405`): hit@k is unchanged in every combination, and no combination passes the decision rule, so the defaults stay. source_recall@k where it changed:

| Retriever | Embedding size | top_k | Before | After |
|---|---|---|---|---|
| dense | 768 | 8 | 0.875 | 0.904 |
| dense | 768 | 12 *(chosen)* | 0.929 | 0.946 |
| hybrid | 768 | 8 | 0.823 | 0.811 |
| hybrid | 768 | 12 *(chosen)* | 0.886 | 0.886 |
| dense | 3072 | 8 | 0.859 | 0.877 |
| dense | 3072 | 12 | 0.929 | 0.946 |
| hybrid | 3072 | 8 | 0.823 | 0.820 |
| hybrid | 3072 | 12 | 0.868 | 0.904 |

**Evaluation.** R1 run `20261219-234027` and R2 run `20261220-053918`, each compared with the M4 run `20261219-201734` (`python -m eval.compare`). Same generation model, prompt 1.0 and top_k 12. Same judge, nvidia/nemotron-3.5-super-vl-120b-a12b: set on the command line for these two runs only; in M4 it was the fallback after the primary judge did not answer. R0 was not re-run (it uses no retrieval).

| Metric | R1 before | R1 after | R2 before | R2 after |
|---|---|---|---|---|
| Retrieval hit@k | 28/28 | 28/28 | 28/28 | 28/28 |
| Faithfulness | 0.90 (n=28) | 0.92 (n=27) | 0.92 (n=28) | 0.93 (n=28) |
| Answer correctness | 0.63 (n=28) | 0.69 (n=28) | 0.69 (n=28) | 0.67 (n=28) |
| Context recall | 0.98 (n=28) | 1.00 (n=28) | 0.98 (n=28) | 0.98 (n=28) |
| Status correct | 31/32 | 32/32 | 31/32 | 31/32 |
| Answered with ≥ 1 valid citation | 27/27 | 28/28 | 27/27 | 27/27 |

R1 after, faithfulness n=27: one judge error on Q05.

**Q21, the question the change was made for:**

| | `RS:Rz24` retrieved | Status | source_recall | Faithfulness · Correctness · Recall |
|---|---|---|---|---|
| R1 (dense) | no → rank 6 | not_covered → answered | 0.50 → 1.00 | 0.67 → 0.71 · 0.00 → 0.62 · 0.50 → 1.00 |
| R2 (hybrid) | no → no | not_covered → not_covered | 0.50 → 0.50 | 0.80 → 1.00 · 0.33 → 0.22 · 0.50 → 0.50 |

Why R2 still misses it: BM25 ranks `RS:Rz24` only 36th for Q21. "rz" is now in 106 chunks and "24" in 21, and "Rundschreibens", "2025" and "2" match other chunks better. Hybrid fuses only the top 30 of each retriever (`candidates_per_retriever`), and dense rank 6 alone does not reach the fused top 12.

**The other changes are noise, not effect.** All 31 margin-number embeddings changed, so the ranking of circular chunks shifted for many questions: 24 new generations in R1 and 22 in R2, although the set of sources changed for only 9 (R1) and 6 (R2) questions. The others changed order only; R2 Q27 kept the same references, with parts of one reference reordered. On order-only rows a question's faithfulness moved by 0.115 (R1) and 0.087 (R2) on average, by up to ±0.50, and answer correctness by 0.078 and 0.083: the spread of one re-generation and re-judging. Without Q21 the averages move within that spread (R1: correctness 0.65 → 0.70, faithfulness 0.91 → 0.93; R2: correctness 0.70 → 0.69, faithfulness 0.92 → 0.93), so no claim is made from them. Rows whose prompt did not change reproduce exactly (cache).

**Result.** The change works for dense retrieval (R1: Q21 answered, status 32/32) but not for hybrid retrieval (R2), which the app uses. A searchable number is not enough when ranking decides; follow-up 2 looks up passages the question names by number instead.

## 10. Follow-up 2: passages named by number are looked up

**Why.** Searchable text (§9) fixed Q21 for dense retrieval only. In hybrid retrieval, which the app uses, BM25 cannot single out a margin number ("rz" is in 106 chunks), so `RS:Rz24` stayed outside the fused top 12. Ranking can't be trusted with an exact reference.

**Change** (`src/retrieve.py`, `named_refs` and `with_named`, decided by the author 2026-12-20). When a question names a passage (margin numbers in the forms "Rz 24", "Rz24", "Rz. 24" or "Randziffer(n)", with ranges and lists; "Art. N"; "Anhang N"), those chunks go to rank 1 and the lowest-ranked retrieved chunks drop out, so top_k stays 12. At most 6 looked-up chunks. "Rz N" means the final circular (BR-03). An article or annex without a law name is looked up in FIDLEG and FIDLEV. Applied in both `dense()` and `hybrid()`, so R1 and R2 still differ only in the retrieval function. In the evaluation set only Q21 names a passage.

**Evaluation.** R1 run `20261220-101824` and R2 run `20261220-102600`, compared with the §9 runs; same model, prompt 1.0, top_k 12 and judge (Super-VL, set on the command line). One new generation per configuration (Q21); every other row is a cache hit with identical scores.

| Metric | R1 M4 | R1 now | R2 M4 | R2 now |
|---|---|---|---|---|
| Retrieval hit@k | 28/28 | 28/28 | 28/28 | 28/28 |
| Faithfulness | 0.90 (n=28) | 0.92 (n=27) | 0.92 (n=28) | 0.93 (n=28) |
| Answer correctness | 0.63 (n=28) | 0.70 (n=28) | 0.69 (n=28) | 0.69 (n=28) |
| Context recall | 0.98 (n=28) | 1.00 (n=28) | 0.98 (n=28) | 1.00 (n=28) |
| Status correct | 31/32 | 32/32 | 31/32 | 32/32 |
| Answered with ≥ 1 valid citation | 27/27 | 28/28 | 27/27 | 28/28 |

"Now" is after both follow-ups. Apart from Q21, the differences to M4 come from §9's re-generations and are within the noise described there.

**Q21:**

| | `RS:Rz24` rank (M4 → §9 → now) | Status (§9 → now) | source_recall | Faithfulness · Correctness · Recall (§9 → now) |
|---|---|---|---|---|
| R1 (dense) | — → 6 → 1 | answered → answered | 1.00 → 1.00 | 0.71 → 0.83 · 0.62 → 0.67 · 1.00 → 1.00 |
| R2 (hybrid) | — → — → 1 | not_covered → answered | 0.50 → 1.00 | 1.00 → 0.83 · 0.22 → 0.62 · 0.50 → 1.00 |

Both answers state what Rz 24 requires, close to its text, and add the transition period from Rz 31 (until 30 June 2025). **Neither mentions** that the consultation report's "Rz 24 … wird gestrichen" refers to the draft, although `ANH:3.7.3` is among the sources (R1 rank 5, R2 rank 4). Q21's expected answer includes that note, and BR-03 asks for it where the reports use draft numbering. Whether Q21 counts as a correctly answered version trap is the author's manual check (§3, §5).

**An article number alone is ambiguous.** FIDLEG and FIDLEV both number their articles from 1. A probe (one call, R2 path), "Was regelt Art. 8?", got both articles at ranks 1 and 2 and the status `clarification_needed`: "Meinen Sie Art. 8 FIDLEG oder Art. 8 FIDLEV?", with an accurate one-line summary of each. No question in the evaluation set tests this, so this is one observation, not a measurement.

## Appendix: how to reproduce

```bash
python -m eval.sensitivity                # retrieval-only check (§8), run first
python -m eval.run_eval --config all      # writes eval/runs/<run_id>/
python -m eval.report --run <run_id>      # prints the tables above as markdown
```
