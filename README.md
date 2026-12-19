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
```

Stack: Python · Google Gemini API for generation and embeddings · NumPy + BM25 index (no database) · Streamlit · Ragas with an NVIDIA-hosted judge model for evaluation.
<!-- M6: add which Gemini tier the live demo uses (free or paid), once decided. -->
System prompt: [`prompts/system_prompt.md`](prompts/system_prompt.md)

## Results

Evaluated on **32 curated German questions** ([`eval/eval_set.csv`](eval/eval_set.csv)). They cover single-document facts, questions that need several sources, the *why* behind rules, law lookups, two version traps, questions the corpus doesn't answer, a request for investment advice, and a vague question.

| Configuration | Retrieval hit@k | Faithfulness | Answer correctness | Correct behaviour on refusal / clarification questions | Tokens per question | Latency (median) |
|---|---|---|---|---|---|---|
| R0: whole corpus in the prompt (baseline) | n/a | {{R0_FAITH}} | {{R0_CORR}} | {{R0_BEHAV}} | {{R0_TOK}} | {{R0_LAT}} |
| R1: RAG, vector search only | {{R1_HIT}} | {{R1_FAITH}} | {{R1_CORR}} | {{R1_BEHAV}} | {{R1_TOK}} | {{R1_LAT}} |
| R2: RAG, hybrid (BM25 + vector) | {{R2_HIT}} | {{R2_FAITH}} | {{R2_CORR}} | {{R2_BEHAV}} | {{R2_TOK}} | {{R2_LAT}} |

**Why RAG and not just a long prompt?** {{ONE_OR_TWO_SENTENCES_FROM_RESULTS}}

**What still goes wrong:** {{TOP_3_FAILURE_PATTERNS}}

**About the parameters:** chunk size, top-k and embedding size started as judgement calls, not tuned values. Top-k and embedding size were then checked in a retrieval-only sensitivity test and frozen before the runs above, using a decision rule written down in advance. Because they were chosen on the same 28 questions, the scores above are slightly optimistic.

Details, a manual spot-check and the method: [`eval/results.md`](eval/results.md)

## How it was built
Wrote the functional concept, user stories, risk note, evaluation set and system prompt first, and made every decision at a checkpoint. One branch and one pull request per milestone. Full decision log with the measured numbers: [`docs/05_roadmap.md`](docs/05_roadmap.md).

- **Verify, don't assume.** Model IDs were checked on the actual key before any code used them. The first generation model took 99–201 s per answer, so I switched to its successor and picked the lowest thinking level that still answered three test questions correctly.
- **A judge from another model family.** Grading with the generator's own model invites self-preference bias. The judge (NVIDIA Nemotron Ultra) was chosen by a one-call probe on a version-trap question: it had to accept the answer with the final margin numbers and reject the one with the draft numbers. A second candidate timed out. NVIDIA's terms allow evaluation use only, so it grades and never answers users.
- **A fallback judge, switched per run, never per call.** The judge's hosted endpoint can be unavailable: Ultra was down the whole afternoon of the evaluation. A fallback judge (NVIDIA Nemotron Super-VL 120B, `JUDGE_FALLBACK_MODEL`) passed the same version-trap probe. At the start of each run, one tiny test call decides which judge grades the whole run, so R0, R1 and R2 are never scored by two different models. The run metadata and the results table name the judge that was used.
- **Parameters frozen before seeing answers.** top-k and embedding size were checked in a retrieval-only test with a decision rule written down in advance, then frozen for all three configurations.
- **Measure before paying.** A free token count put the "whole corpus in the prompt" baseline at 117,131 tokens per question, which gave a cost estimate before a cent was spent. The cheap configurations ran first, so the limited credit bought complete results. Estimated cost $6.45; Google's bill $6.71.
- **Review before spending.** Two automated code reviews of the evaluation code, run before the paid run, found three bugs: a NaN score from the judge would have turned table averages into `nan`; the judge cache would have mixed up verdicts from different judge models; and the baseline's call spacing would have exceeded the per-minute token limit.
- **Every model call is cached.** A re-run of the evaluation costs nothing. When the judge's endpoint went down, generation went ahead anyway, and the judge scores are added later by a re-run that makes no new generation calls.
- **What it cost.** One evaluation run ≈ $6.70, of which the whole-corpus baseline alone ≈ $5.80 (87 %). A question on the deployed RAG path ≈ $0.01.

<!-- M6: (1) the M4 judge run started 2026-12-19 on the fallback (Super-VL) because Ultra was down; once results.md is
         filled, say in the judge bullets which judge graded the reported run (results.md §1 shows it);
     (2) add one line on whether the cheap RAG path matched the baseline's accuracy (from results.md §3);
     (3) re-check the cost bullet against config/prices.yaml once the official prices are filled in. -->

## From demo to production in a bank

This demo deliberately uses a free cloud API and public documents only. To run it at a Swiss bank, I would address the points FINMA lists in its Guidance 08/2024 on AI governance:

| FINMA 08/2024 topic | In this demo | Needed for production |
|---|---|---|
| Governance & responsibilities | One owner (me) | Named business owner, model owner and compliance sign-off |
| Inventory & risk classification | Classified in [`docs/03_risk_and_compliance.md`](docs/03_risk_and_compliance.md) | Entry in the bank's AI inventory; classification under the bank's own criteria |
| Data quality | Official sources, version dates recorded | Automated monitoring of source updates (new circular versions, law amendments) |
| Tests & ongoing monitoring | Evaluation set, baseline comparison, thresholds | Regression tests before every change; production feedback loop; monitoring of answers users ignore or correct |
| Documentation | This repository | Documentation to the bank's model-risk standard |
| Explainability | Every answer shows its sources | Same, plus answer logs that can be audited |
| Independent review | — | Review by a second line or model validation |

The biggest blocker is data: on the free tier, Google uses the data you send to improve its products, which is fine for public documents but not for client data. Production would need an enterprise contract or a self-hosted model, plus an outsourcing and data-protection assessment.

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
prompts/system_prompt.md   ← the system prompt (a design artefact, versioned)
eval/                      ← evaluation set, results, method
data/sources.yaml          ← source URLs and versions (raw files are downloaded, not committed)
data/index/                ← the built index: chunk texts, embeddings, BM25, manifest
src/                       ← ingestion, retrieval, generation, app
tests/                     ← unit tests
```

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your Gemini API key from Google AI Studio
python -m src.ingest            # download, parse, chunk, embed
streamlit run src/app.py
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

Shadi El Sangedt · [GitHub](https://github.com/shadyels) · {{LINKEDIN_URL}}
