# FIDLEG Conduct-Rules Assistant

**A retrieval-augmented (RAG) assistant that answers German questions about Swiss conduct rules for financial service providers, citing the exact margin number (Rz) or article. Its quality is measured against an evaluation set and against a "paste everything into the prompt" baseline.**

> [Live demo]({{DEMO_URL}}) · [Demo video]({{VIDEO_URL}}) ·
> ⚠️ Unofficial demo. Not legal advice. Answers may be wrong; always check the cited source.

![Screenshot]({{SCREENSHOT_PATH}})

---

## The problem

Client advisors and compliance staff at Swiss banks and asset managers regularly need quick, reliable answers to questions such as *"How do we have to disclose retrocessions for a discretionary mandate?"* or *"Which margin numbers have a transition period?"*. The answers are spread across five official sources totalling about 53,000 words:

| Source | Publisher | Version used | Role |
|---|---|---|---|
| Circular 2025/2 "Verhaltenspflichten nach FIDLEG/FIDLEV" | FINMA | 31.10.2024, in force 1.1.2025 | The binding supervisory practice (31 margin numbers) |
| Explanatory report (Erläuterungen) | FINMA | 31.10.2024 | The *why* behind each margin number |
| Consultation report (Anhörungsbericht) | FINMA | 31.10.2024 | Industry objections and FINMA's answers |
| FIDLEG (SR 950.1) | Swiss Confederation | Version in force from 1.10.2026 | The law |
| FIDLEV (SR 950.11) | Swiss Confederation | Version in force from 1.1.2022 | The ordinance |

Searching by keyword is slow, and a generic chatbot will make up rules. Errors in this area are costly, because they turn into findings in on-site inspections.

## What the assistant does

- Answers questions in German, using **only** the five sources above
- Cites every statement (e.g. `[RS 2025/2, Rz 29]`, `[Art. 26 FIDLEG]`) and shows the cited passages beside the answer
- Says **"not covered"** instead of guessing, **asks for clarification** when a question is too vague, and **does not give individual investment advice**
- Knows that the explanatory and consultation reports partly use the **draft numbering** of the circular, and gives precedence to the final circular

Full functional concept: [`docs/01_fachkonzept.md`](docs/01_fachkonzept.md) · User stories: [`docs/02_user_stories.md`](docs/02_user_stories.md)

## How it works

```
5 official sources ──► parse & chunk by Rz / article / section ──► embed (Gemini) ──► index
                                                                                    │
question ──► hybrid retrieval (BM25 + vector) ──► top-k passages ──► Gemini + system prompt ──► answer + citations + status
         └─► "Rz 24", "Art. 8" looked up ──────┘ (named passages go first)
```

Stack: Python · Google Gemini API for generation and embeddings · NumPy + BM25 index (no database) · Streamlit · Ragas with an NVIDIA-hosted judge model for evaluation.
<!-- M6: add which Gemini tier the live demo uses (free or paid), once decided. -->
System prompt: [`prompts/system_prompt.md`](prompts/system_prompt.md)

## Results

Evaluated on **32 curated German questions** ([`eval/eval_set.csv`](eval/eval_set.csv)). They cover single-document facts, questions that need several sources, the *why* behind rules, law lookups, two version traps, questions the corpus doesn't answer, a request for investment advice, and a vague question.

| Configuration | Retrieval hit@k | Faithfulness | Answer correctness | Refusal / clarification correct | Version traps (manual) | Tokens per question | Latency (median) | Cost per 1,000 questions |
|---|---|---|---|---|---|---|---|---|
| R0: whole corpus in the prompt (baseline) | n/a | 0.93 | 0.64 | 4/4 | 2/2 | 117,412 | 4.5 s | $181.17 |
| R1: RAG, vector search only | 28/28 | 0.90 | 0.63 | 4/4 | 1/2 | 3,882 | 2.9 s | $10.31 |
| R2: RAG, hybrid (BM25 + vector) | 28/28 | 0.92 | 0.69 | 4/4 | 1/2 | 4,184 | 3.0 s | $11.31 |

Run `20261219-201734`, graded by NVIDIA Nemotron Super-VL through Ragas. Faithfulness and answer correctness are means over the 28 answerable questions; tokens are median input tokens per question; cost is generation only, at Google's list prices. I also rated 10 of the R2 answers by hand and checked the judge's verdicts on them (`eval/results.md` §5).

**Why RAG and not just a long prompt?** Hybrid RAG (R2) scored about the same as the whole corpus in the prompt (faithfulness 0.92 vs. 0.93, answer correctness 0.69 vs. 0.64) with 28 times fewer input tokens per question, which makes generation 16 times cheaper ($11.31 vs. $181.17 per 1,000 questions at list prices) and faster (3.0 s vs. 4.5 s median). The baseline did get one more question right, in status (32/32 vs. 31/32) and as a version trap (2/2 vs. 1/2): Q21, below.

**What still goes wrong:**
1. **Exact references, in the reported run.** "Was regelt Rz 24 …?" was answered "not covered" by both RAG configurations, because no circular passage contained its own margin number in the indexed text. Fixed afterwards and measured separately: passages a question names by number are now looked up directly (32/32 in R1 and R2, [`eval/results.md`](eval/results.md) §10).
2. **The judge is sometimes too strict.** In the manual spot-check, it rejected correct statements in two answers: in Q18 it read "the instruments the law covers" as "all instruments", and in Q24 it marked an answer that gives a percentage *or* a range as if it had to give both. Faithfulness scores are therefore more likely too low than too high.
3. **The automatic correctness score is coarse.** Ragas' answer correctness counts true statements that are not in the reference answer as errors, so a correct, more detailed answer can score 0.44. That is why it sits well below faithfulness; the manual spot-check is the check on it.

**About the parameters:** chunk size, top-k and embedding size started as judgement calls, not tuned values. Top-k and embedding size were then checked in a retrieval-only sensitivity test and frozen before the runs above, using a decision rule written down in advance. Because they were chosen on the same 28 questions, the scores above are slightly optimistic.

Details, a manual spot-check and the method: [`eval/results.md`](eval/results.md)

## How it was built
I wrote the functional concept, user stories, risk note, evaluation set and system prompt first, and made every decision at a checkpoint. One branch and one pull request per milestone. Full decision log with the measured numbers: [`docs/05_roadmap.md`](docs/05_roadmap.md).

- **Verify, don't assume.** Model IDs were checked on the actual key before any code used them. The first generation model took 99–201 s per answer, so I switched to its successor and picked the lowest thinking level that still answered three test questions correctly.
- **A judge from another model family.** Grading with the generator's own model invites self-preference bias. The primary judge (NVIDIA Nemotron Ultra) was chosen by a one-call probe on a version-trap question: it had to accept the answer with the final margin numbers and reject the one with the draft numbers. A second candidate timed out. NVIDIA's terms allow evaluation use only, so it grades and never answers users.
- **A fallback judge, switched per run, never per call.** The judge's hosted endpoint can be unavailable: Ultra was down the whole afternoon of the evaluation. A fallback judge (NVIDIA Nemotron Super-VL 120B, `JUDGE_FALLBACK_MODEL`) passed the same version-trap probe. At the start of each run, one tiny test call decides which judge grades the whole run, so R0, R1 and R2 are never scored by two different models. The run metadata and the results table name the judge that was used. Ultra was still down when the reported run started, so Super-VL graded all of it.
- **Read the judge, not just its scores.** The first judge run was stopped at R0 22/32: the judge's verdicts rejected correct citations because "das Rundschreiben wird nicht genannt". It had been given the bare passage text without the source line the generator saw. Fixed before any number was reported ([`eval/results.md`](eval/results.md) §6).
- **A found weakness, measured and fixed separately.** An audit of the stored results showed that no circular passage contained its own margin number in the indexed text, so "Was regelt Rz 24 …?" was answered "not covered". The reported numbers stay as measured; two follow-ups (the margin number made searchable, then passages named by number looked up directly) are measured on their own in `eval/results.md` §9 and §10.
- **Parameters frozen before seeing answers.** top-k and embedding size were checked in a retrieval-only test with a decision rule written down in advance, then frozen for all three configurations.
- **Measure before paying.** A free token count put the "whole corpus in the prompt" baseline at 117,131 tokens per question, which gave a cost estimate before a cent was spent. The cheap configurations ran first, so the limited credit bought complete results.
- **Review before spending.** Two automated code reviews of the evaluation code, run before the paid run, led to four fixes: a NaN score from the judge would have turned table averages into `nan`; the judge cache would have mixed up verdicts from different judge models; the baseline's call spacing would have exceeded the per-minute token limit; and the report would have read configurations that never finished.
- **Every model call is cached.** A re-run of the evaluation costs nothing. When the judge's endpoint went down, generation went ahead anyway, and the judge scores are added later by a re-run that makes no new generation calls.
- **What it cost.** From the logged tokens at Google's list prices, generation for the reported run cost $6.49, of which the whole-corpus baseline alone $5.80 (89 %). Google's bill for the evaluation: $6.71. A question on the RAG path ≈ $0.011 for generation ($11.31 per 1,000).

## From demo to production in a bank

This demo deliberately uses a public cloud API and public documents only. To run it at a Swiss bank, I would address the points FINMA lists in its Guidance 08/2024 on AI governance:

| FINMA 08/2024 topic | In this demo | Needed for production |
|---|---|---|
| Governance & responsibilities | One owner (me) | Named business owner, model owner and compliance sign-off |
| Inventory & risk classification | Classified in [`docs/03_risk_and_compliance.md`](docs/03_risk_and_compliance.md) | Entry in the bank's AI inventory; classification under the bank's own criteria |
| Data quality | Official sources, version dates recorded | Automated monitoring of source updates (new circular versions, law amendments) |
| Tests & ongoing monitoring | Evaluation set, baseline comparison, thresholds | Regression tests before every change; production feedback loop; monitoring of answers users ignore or correct |
| Documentation | This repository | Documentation to the bank's model-risk standard |
| Explainability | Every answer shows its sources | Same, plus answer logs that can be audited |
| Independent review | — | Review by a second line or model validation |

The biggest blocker is data. On Gemini's free tier, Google uses the data you send to improve its products; on the paid tier, which the evaluation ran on, it does not. Even so, a public cloud API is fine for public documents but not for client data. Production would need an enterprise contract or a self-hosted model, plus an outsourcing and data-protection assessment.

## Backlog

- Local embeddings and a self-hosted model for a fully in-house setup
- Automatic re-indexing when FINMA or Fedlex publish a new version
- Add the FIDLEG dispatch (Botschaft) and FINMA annual-report passages
- A re-ranking step and retrieval filtered by document type
- User feedback (👍/👎) stored and reviewed weekly
- A held-out question set, so that parameters are tuned and tested on different questions
- Sensitivity check for chunk size and overlap (needs re-chunking and re-embedding)

## Repository structure

```
README.md                  ← you are here
CLAUDE.md                  ← build instructions for the coding agent
docs/                      ← functional concept, user stories, risk note, build spec
docs/05_roadmap.md         ← build log: every decision with its measured numbers
prompts/system_prompt.md   ← the system prompt (a design artefact, versioned)
eval/                      ← evaluation set, results, method
data/sources.yaml          ← source URLs and versions (raw files are downloaded, not committed)
data/index/                ← the built index: chunk texts, embeddings, BM25, manifest
src/                       ← ingestion, retrieval, generation, app
tests/                     ← unit tests
```

## Run it locally

The index is committed, so the app needs only the runtime requirements and a Gemini key:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add GOOGLE_API_KEY from Google AI Studio
streamlit run src/app.py
```

Rebuilding the index or re-running the evaluation also needs `requirements-eval.txt`; the evaluation's judge needs `NVIDIA_API_KEY` in `.env`:

```bash
pip install -r requirements.txt -r requirements-eval.txt
python -m src.ingest            # download, parse, chunk, embed
python -m eval.sensitivity      # retrieval-only check of top-k and embedding size
python -m eval.run_eval --config all
```

## Sources and rights

The corpus is five official German texts, listed with versions and URLs in `data/sources.yaml`. The committed index (`data/index/chunks.parquet`) contains their text, split into passages.

- **Copyright:** under Art. 5 of the Swiss Copyright Act (URG, SR 231.1), acts, ordinances and other official enactments (para. 1 let. a) and reports issued by authorities (para. 1 let. c) are not protected by copyright. This covers FIDLEG, FIDLEV, FINMA Circular 2025/2 and its two FINMA reports.
- **Fedlex texts (FIDLEG, FIDLEV):** reused under Art. 49 of the Publication Ordinance (PublV, SR 170.512.1). Dies ist keine amtliche Veröffentlichung. Massgebend ist allein die Veröffentlichung durch die Bundeskanzlei. The wording is unchanged; footnotes are omitted and the text is split into passages for retrieval.
- **FINMA texts:** the authoritative versions are the PDFs on finma.ch (links in `data/sources.yaml`). Page headers and footers are removed during parsing.

This is a portfolio project, not an official publication, and not legal advice.

## Author

Shadi El Sangedy · [GitHub](https://github.com/shadyels) · {{LINKEDIN_URL}}
