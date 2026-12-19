# Risk & Compliance Note: FIDLEG Conduct-Rules Assistant

Related: [Functional concept](01_fachkonzept.md) · [Evaluation results](../eval/results.md)

## 1. Classification

FINMA Guidance 08/2024 asks institutions to judge the materiality of an AI application and how likely its risks are to materialise. It notes that risk tends to be higher when AI is used to comply with supervisory law, or when clients or staff are strongly affected by its output.

| Dimension | Assessment for this use case |
|---|---|
| Purpose | Knowledge aid for staff on supervisory duties, so it **touches compliance with financial market law** (raises materiality) |
| Who is affected | Internal users only; clients are affected indirectly through advisor behaviour |
| Autonomy | None: the human reads, checks the source and decides |
| Data | Public official texts only, no personal data |
| **Proposed class** | **Medium**: compliance-relevant, but advisory and human-in-the-loop, with no client data |

## 2. Risks and mitigations

| # | Risk | Effect | Mitigation in this project | Residual risk / needed in production |
|---|---|---|---|---|
| R1 | **Hallucination**: the answer states a rule that isn't in the sources | Wrong advice to clients, inspection findings | Answers only from retrieved passages; mandatory citations; `not_covered` status; faithfulness measured | Medium. Production: hard threshold in regression tests; monitoring of answers users flag |
| R2 | **Wrong or invented citation** | Users trust a source that doesn't say this | Citations limited to passages actually supplied; automatic check | Low |
| R3 | **Outdated or mixed versions** (draft vs. final numbering; law amendments) | Citing Rz numbers that mean something else | Version dates on every chunk; draft-numbering flag; rule BR-03; two trap questions | Medium. Production: automatic detection of new versions on Fedlex/FINMA and re-indexing |
| R4 | **Over-reliance / automation bias**: users stop checking sources | Errors spread unnoticed | Sources shown by default; disclaimer; short answers that point to the text | Medium. Production: training; spot checks by compliance |
| R5 | **Scope creep into investment advice** | The tool effectively gives regulated advice | Rule BR-04, `out_of_scope` status, test question Q31 | Low. Production: usage guidelines |
| R6 | **Data protection and confidentiality** | Client data leaves the bank | Demo processes no client data. Note: on the free tier, Google uses submitted data to improve its products | **Blocker for production.** Needs an enterprise contract or a self-hosted model, plus an outsourcing and data-protection assessment; users must be stopped from entering client data |
| R7 | **Third-party dependency**: the model is changed, deprecated or rate-limited | Answers change silently; outages | Model IDs pinned in config and logged per run; evaluation re-run on every model change | Example: Google shut down `gemini-2.0-flash` on 1 June 2026. Production: change process with regression tests; fallback model |
| R8 | **Prompt injection** via document content | The model follows instructions hidden in text | Corpus limited to official sources; system prompt treats passages as data | Low for this corpus; higher once user uploads are allowed |
| R9 | **Evaluation bias**: same model family as generator and judge; one author wrote the evaluation set | Quality overestimated | Manual spot-check of ≥ 10 answers; judge from another model family than the generator (NVIDIA Nemotron Ultra, fallback Nemotron Super-VL, chosen once per run); judge model configurable | Production: independent review (second line / model validation) |

## 3. Mapping to FINMA Guidance 08/2024

| FINMA topic | How this project addresses it |
|---|---|
| Governance | Owner and decision log in this repository; in a bank, roles for business owner, model owner and compliance |
| Inventory & risk classification | Section 1 above |
| Data quality | Official sources only, version dates, structure-aware parsing checked by unit tests |
| Tests & ongoing monitoring | Evaluation set with predefined expectations from a domain expert, comparison with a simpler benchmark (whole-corpus prompt), thresholds, logging of tokens and latency |
| Documentation | Purpose, data, model choice, performance measures, assumptions, limits and fallback are documented in the functional concept, the build spec and the results |
| Explainability | Every answer shows its sources; status codes make refusals traceable |
| Independent review | Not possible in a solo project, so it is stated as a gap (R9) |

## Sources

- FINMA, Guidance 08/2024 "Governance und Risikomanagement beim Einsatz Künstlicher Intelligenz", 18.12.2024, https://www.finma.ch/de/news/2024/12/20241218-mm-finma-am-08-24/
- Google, Gemini API pricing (free tier "used to improve our products"; shutdown of gemini-2.0-flash on 1.6.2026), retrieved 18.12.2026, https://ai.google.dev/gemini-api/docs/pricing
