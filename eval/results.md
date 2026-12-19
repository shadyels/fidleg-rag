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

## Appendix: how to reproduce

```bash
python -m eval.sensitivity                # retrieval-only check (§8), run first
python -m eval.run_eval --config all      # writes eval/runs/<run_id>/
python -m eval.report --run <run_id>      # prints the tables above as markdown
```
