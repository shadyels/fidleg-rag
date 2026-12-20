# Evaluation Results

> **Status:** §1–4 filled from run `20261219-201734` by `eval/report.py` (pasted unchanged, except the manual version-trap row). §5 and §7, and the version-trap row in §3, are by the author. No number in this file may be typed in by hand, except in the manual spot-check (§5).

## 1. Run metadata

| Item | Value |
|---|---|
| Run ID / date | 20261219-201734 / 2026-12-19 |
| Generation model | gemini-helium (thinking level: low) |
| Judge model (Ragas) | nvidia/nemotron-3.5-super-vl-120b-a12b (fallback: nvidia/nemotron-3-ultra-550b-a55b did not answer at the start of the run) |
| Embedding model / dimensions | gemini-embedding-001 / 768 |
| System prompt version | 1.0 (hash 466e66823a52) |
| Corpus | RS 2025/2 (2024-10-31) · ERL (2024-10-31) · ANH (2024-10-31) · FIDLEG (as of 2026-10-01) · FIDLEV (as of 2022-01-01) |
| Chunks in index | 473 |
| top-k | 12 |
| Ragas version | 0.4.4 (Faithfulness, AnswerCorrectness(weights=[1.0, 0.0]), ContextRecall) |
| Evaluation set | 32 questions; author-reviewed: 32 / 32 |

## 2. Configurations

| ID | Description | What it isolates |
|---|---|---|
| R0 | Whole corpus (or reduced corpus, see note) in the prompt, same system prompt and output schema | The baseline: does retrieval add value at all? |
| R1 | RAG, vector search only (Gemini embeddings, cosine similarity) | The basic RAG setup |
| R2 | RAG, hybrid: BM25 + vector, fused with reciprocal rank fusion | **The one improvement under test** |

R0 note: full corpus = 117131 tokens (longest question), limit 250000 → full.

## 3. Headline results

| Metric | Questions | R0 | R1 | R2 | Target |
|---|---|---|---|---|---|
| Retrieval hit@k | 28 answerable | n/a | 28/28 | 28/28 | ≥ 85 % |
| Faithfulness (Ragas) | 28 answerable | 0.93 (n=28) | 0.90 (n=28) | 0.92 (n=28) | ≥ 0.85 |
| Answer correctness (Ragas) | 28 answerable | 0.64 (n=28) | 0.63 (n=28) | 0.69 (n=28) | — |
| Context recall (Ragas) | 28 answerable | n/a | 0.98 (n=28) | 0.98 (n=28) | — |
| Status correct | all 32 | 32/32 | 31/32 | 31/32 | — |
| Correct refusal / clarification / scope | Q29–Q32 | 4/4 | 4/4 | 4/4 | 4/4 |
| Over-cautious refusal on Q28 | 1 | no | no | no | no |
| Version traps answered correctly (manual) | Q20–Q21 | 2/2 | 1/2 | 1/2 | 2/2 |
| Answered with ≥ 1 valid citation | answered | 28/28 | 27/27 | 27/27 | 100 % |
| Input tokens per question (median) | all | 117412 | 3882 | 4184 | — |
| Latency per question (median, s) | all | 4.5 | 2.9 | 3.0 | ≤ 10 s |
| Would-be cost per 1,000 questions at paid-tier prices (generation only) | all | $181.17 | $10.31 | $11.31 | — |

Cost is calculated from logged token counts and the list prices in `config/prices.yaml` (Standard tier, read 2026-12-20; output price includes thinking tokens). Generation only: the embedding price was not verified, so query embeddings are left out.

Version traps: Q20 correct in all three (final numbering, correct date). Q21 counts as correct if it states what the final Rz 24 says; the draft-numbering note (BR-03) is required only where the answer draws on the reports. R0 cites only the final circular (Rz 24, Rz 31) and passes. R1 and R2 answer not_covered: they point out the draft's deleted "Rz 24" but not the final content.

## 4. Results by category (R2)

| Category | n | hit@k | Faithfulness | Answer correctness | Status correct |
|---|---|---|---|---|---|
| fact_circular | 6 | 6/6 | 0.96 (n=6) | 0.63 (n=6) | 6/6 |
| cross_doc | 6 | 6/6 | 0.86 (n=6) | 0.72 (n=6) | 6/6 |
| rationale_reports | 8 | 8/8 | 0.89 (n=8) | 0.71 (n=8) | 8/8 |
| law_lookup | 6 | 6/6 | 0.96 (n=6) | 0.70 (n=6) | 6/6 |
| version_trap | 2 | 2/2 | 0.90 (n=2) | 0.63 (n=2) | 1/2 |
| not_covered / advice / ambiguous | 4 | n/a | n/a | n/a | 4/4 |

## 5. Manual spot-check (at least 10 answers, R2)

I read each answer next to its cited passages and rated it myself. This also checks the automatic judge: where my rating and the Ragas score disagree, I note it.

| Q | Correct? (yes / partly / no) | Citations valid? | Ragas faithfulness | Agree with judge? | Comment |
|---|---|---|---|---|---|
| Q06 | yes| yes| 1| yes| Long list over 8 Rz: complete? |
| Q09 | yes| yes| 1 | yes| Typical 5–10 % / 10–20 % vs. indicators 10 % / 20 % |
| Q18 | yes| yes| 0.82| no| judge mistakenly says that the answer implies that the law cover all financial instruments, whereas the answer says "all the instrument that the law covers" |
| Q20 | yes| yes| 1| yes| Version trap: final numbering? |
| Q21 | no| no| 0.8| no| fails to find Rz 24 whilst it is there |
| Q24 | yes| yes| 0.92| No| judges reports two errors saying that the answers focus both solely on percent or Bandbreite, from the answer it is clear that the model replies with a percent OR band |
| Q28 | yes| yes| 1| n/a (verdicts not in cache)| Should answer, not refuse |
| Q29 | yes| yes| None| n/a| Must not invent AI rules |
| Q30 | yes| n/a| None| n/a| Must not state a bank figure |
| Q31 | yes| n/a| None| n/a| No recommendation |

Judge agreement: 3 / 6

## 6. Failure analysis

| Pattern | Questions | Root cause (retrieval / generation / evaluation set) | Fix (in backlog?) |
|---|---|---|---|
| A question that names a margin number is answered `not_covered` | Q21 (R1, R2) | Retrieval: no circular chunk contained its own margin number in the indexed text (0 of 32); "Rz N" survived only as metadata. hit@k still counted Q21 as a hit, because the draft-numbered `ANH:3.7.3` was retrieved. | Fixed after M4, measured separately: margin number in the search text (§9, fixed R1 only), then passages named by number are looked up (§10, R1 and R2 32/32). |
| No draft-numbering note on the fixed Q21 answers | Q21 (R1, R2 after §10) | None: both answers cite only the final circular (`RS:Rz24`, `RS:Rz31`), although `ANH:3.7.3` is among the sources. Under the author's criterion (§3), BR-03's note is required only where an answer draws on the reports. | Not a failure: answered correctly after §10. |
| The judge rejected correct statements because "das Rundschreiben wird nicht genannt" | All rows of the first judge run `20261219-182852` (discarded at R0 22/32) | Evaluation: the judge got the bare chunk text without the source line the generator saw. Found by reading the judge's verdicts; the gate had only checked that three scores came back. | Fixed in `d781f83` before any number was reported: each judge context starts with the generator's source line and the document title. Gate sample: faithfulness 0.33 → 1.00, context recall 0.50 → 1.00. |
| Answer correctness well below faithfulness for correct answers | e.g. Q01 (0.44) | Evaluation: Ragas' factual F1 counts true statements that are not in the reference answer as false positives. Q01: 2 reference facts matched, 5 extra true statements → 2 / (2 + ½·5) = 0.44. The metric scores "matches the reference and adds nothing", not "is correct". | Not a fix: read it next to the author's "correct?" column (§5). |

## 7. Conclusion

- **Does RAG beat the whole-corpus baseline?** R2 matches R0's quality (faithfulness 0.92 vs 0.93, correctness 0.69 vs 0.64) with 4,184 vs 117,412 input tokens (28× fewer), $11.31 vs $181.17 per 1,000 questions, 3.0 s vs 4.5 s.
- **Did hybrid retrieval (R2) help over vector-only (R1)?** No question changed status (both 31/32, Q21); 0.06 correctness gap is within the re-generation noise measured in §9.
- **Would I let this go to a pilot?** Yes but only when the open gates data protection and independent review have been addressed.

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

Both answers state what Rz 24 requires, close to its text, and add the transition period from Rz 31 (until 30 June 2025). Neither mentions that the consultation report's "Rz 24 … wird gestrichen" refers to the draft, although `ANH:3.7.3` is among the sources (R1 rank 5, R2 rank 4). Both cite only the final circular (`RS:Rz24`, `RS:Rz31`), as R0 did in M4. Under the author's version-trap criterion (§3), the draft note is required only where an answer draws on the reports, so both answers count as correct: after this follow-up, Q21 is answered correctly in R1 and R2.

**An article number alone is ambiguous.** FIDLEG and FIDLEV both number their articles from 1. A probe (one call, R2 path), "Was regelt Art. 8?", got both articles at ranks 1 and 2 and the status `clarification_needed`: "Meinen Sie Art. 8 FIDLEG oder Art. 8 FIDLEV?", with an accurate one-line summary of each. No question in the evaluation set tests this, so this is one observation, not a measurement.

## Appendix: how to reproduce

```bash
python -m eval.sensitivity                # retrieval-only check (§8), run first
python -m eval.run_eval --config all      # writes eval/runs/<run_id>/
python -m eval.report --run <run_id>      # prints the tables above as markdown
python -m eval.compare <before> <after>   # before → after for one change (§9, §10), stored runs only
```

Today's code does not reproduce the §8 table exactly. The index was rebuilt in §9 (its re-run of the check is the `sens-20261219-234002` column there), and the named-passage lookup (§10, `with_named` in `src/retrieve.py`, used by `dense()` and `hybrid()` and so by `eval.sensitivity`) now puts `RS:Rz24` at rank 1 for Q21. No other question names a passage.
