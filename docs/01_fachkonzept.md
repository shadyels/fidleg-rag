# Functional Concept (Fachkonzept): FIDLEG Conduct-Rules Assistant

| | |
|---|---|
| Version | 1.0 (portfolio project) |
| Author | Shadi El Sangedy |
| Status | Ready to build |
| Related | [User stories](02_user_stories.md) · [Risk & compliance note](03_risk_and_compliance.md) · [Build spec](04_build_spec.md) · [Evaluation set](../eval/eval_set.csv) |

## 1. Context

Since 1 January 2025, FINMA Circular 2025/2 sets out how FINMA applies the conduct rules of FIDLEG/FIDLEV in its supervision: client information, appropriateness and suitability checks, securities lending, conflicts of interest and retrocessions. According to FINMA's explanatory report, the circular responds to shortcomings found in on-site inspections. Front-office and compliance staff therefore need to know these rules precisely, but the relevant text is spread across five documents, and two of them partly use the circular's draft numbering.

## 2. Objective and value

**Objective:** an internal assistant that answers questions about FIDLEG conduct duties in seconds, with a verifiable source for every statement.

| Value driver | Hypothesis (validated through the evaluation and, in a real setting, a pilot) |
|---|---|
| Time | Less time spent searching across five documents for each question |
| Quality | Fewer misinterpretations, because every answer points to the binding text |
| Consistency | The same question gets the same answer, regardless of who asks |
| Auditability | Answers and their sources can be traced |

## 3. Users and roles

| Role | Need | Typical question |
|---|---|---|
| Client advisor (primary user) | A quick, reliable answer before or after a client meeting | "Do I have to tell the client that my advice is transaction-based?" |
| Compliance officer | Interpretation with source references, rationale and version awareness | "Why did FINMA introduce Rz 4, and what did the industry object to?" |
| Product owner / business engineer | Measurable quality, transparent limits | "How often does the assistant refuse correctly?" |

## 4. Scope

**In scope**
- Questions in German about the five sources (circular 2025/2, explanatory report, consultation report, FIDLEG, FIDLEV)
- Answers with source references, plus display of the cited passages
- Detection of questions the sources don't cover, of vague questions, and of requests for investment advice
- An evaluation pipeline with a baseline comparison

**Out of scope**
- Individual investment advice or recommendations for specific clients
- Client data of any kind (no personal data is processed)
- Other regulation (e.g. FINMA Guidance 08/2024 on AI, anti-money-laundering, FinfraG) and court decisions
- Automatic updates when sources change (backlog)
- Multilingual answers (backlog)

## 5. User flow (target state)

1. The user types a question in German.
2. The system retrieves the most relevant passages (hybrid search: keywords and meaning).
3. The model answers **only** from these passages and sets a status: `answered`, `not_covered`, `clarification_needed` or `out_of_scope`.
4. The user sees the answer, the status and the cited passages (document, Rz/article/section, version date, link to the source).
5. The user verifies the statement in the source and uses it.

## 6. Business rules

| ID | Rule | Rationale | Tested by |
|---|---|---|---|
| BR-01 | Every factual statement carries at least one source reference to a passage that was actually retrieved. | Traceability; no unsourced statements | Citation check, faithfulness |
| BR-02 | If the retrieved passages don't support an answer, the status is `not_covered` and no content answer is given. | Better no answer than a wrong one | Q29–Q30 |
| BR-03 | The final circular takes precedence over the explanatory and consultation reports. Where the reports use draft numbering, the answer follows the final numbering and points out the difference. | The consultation report itself says its Rz references follow the consultation version | Q20–Q21 (version traps) |
| BR-04 | No individual investment recommendation ("should my client…?"). The system may explain the regulatory duties instead. | Investment advice is a regulated financial service; the tool is a knowledge aid, not an advisor | Q31 |
| BR-05 | If a question is too vague, the system asks a clarifying question instead of guessing. | Avoids plausible-sounding but irrelevant answers | Q32 |
| BR-06 | Answers are in German; source citations use the original designation (Rz, Art., Abs., section). | Matches how users work | Manual spot-check |
| BR-07 | Each source shows its version date (e.g. "FIDLEG, as of 1.10.2026"). | Rules change; users must see which version applies | UI acceptance test |
| BR-08 | Every answer carries a disclaimer: not legal advice; check the source. | Expectation management, liability | UI acceptance test |

## 7. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Ingestion: download the five sources from their official URLs (`data/sources.yaml`) and record the version date | Must |
| FR-02 | Chunking by structure: circular → per Rz; law/ordinance → per article (long articles per paragraph); reports → per numbered section, max ~400 tokens | Must |
| FR-03 | Every chunk carries metadata: `doc_id`, `locator` (e.g. `Rz29`, `Art26`, `4.3.5`), title, page, version date, source URL, and for the reports `numbering: draft` | Must |
| FR-04 | Retrieval: configurable vector search (R1) or hybrid BM25 + vector search with rank fusion (R2), top-k configurable | Must |
| FR-05 | Generation with a versioned system prompt and structured output (`status`, `answer`, `citations[]`) | Must |
| FR-06 | Baseline R0: whole corpus in the prompt, same prompt and output schema | Must |
| FR-07 | Web UI: question box, answer with status badge, expandable source passages with link, version dates, disclaimer | Must |
| FR-08 | Evaluation runner for R0, R1 and R2 with automatic metrics, cached model responses, rate-limit handling | Must |
| FR-09 | Logging of token usage and latency per question | Should |
| FR-10 | Feedback buttons (👍/👎) in the UI, logged locally | Could |

## 8. Data

| Document | `doc_id` | Format | Size (words) | Notes |
|---|---|---|---|---|
| FINMA Circular 2025/2 | `RS` | PDF, 6 pages | ~1,200 | Margin numbers 1–31; each number appears **after** its paragraph in the extracted text |
| Explanatory report | `ERL` | PDF, 23 pages | ~6,500 | Headings refer to draft numbering (e.g. "Rz 25–29" for retrocessions; final: Rz 26–30) |
| Consultation report | `ANH` | PDF, 33 pages | ~7,500 | States explicitly that its Rz references follow the consultation version |
| FIDLEG (SR 950.1) | `FIDLEG` | Akoma Ntoso XML (Fedlex) | ~9,000 | 96 articles; version in force from 1.10.2026 |
| FIDLEV (SR 950.11) | `FIDLEV` | Akoma Ntoso XML (Fedlex) | ~29,400 | 112 articles plus 11 annexes; version in force from 1.1.2022 |

No personal data. All sources are public official publications.

## 9. Architecture (functional view)

```
[Fedlex XML] [FINMA PDFs]
      │            │
      └── Ingestion & chunking ──► Index (chunks + embeddings + BM25)
                                          │
User ──► Streamlit UI ──► Retrieval ──► Prompt builder ──► Gemini API ──► structured answer ──► UI
                                                                  │
                                                     Evaluation runner (R0/R1/R2) ──► eval/results.md
```

External dependency: Google Gemini API (free tier) for embeddings and generation (the evaluation ran on the paid tier, see note at NFR-02). Hosting: Streamlit Community Cloud. Technical details: [Build spec](04_build_spec.md).

## 10. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-01 | Response time (median, hybrid RAG) | ≤ 10 s (to be calibrated on the first run) |
| NFR-02 | Running cost | CHF 0 (free tier); token usage per question is logged |
| NFR-03 | Availability | Best effort; free-tier rate limits are accepted and shown in the UI |
| NFR-04 | Secrets | API key only in `.env` / Streamlit secrets, never in the repository |
| NFR-05 | Reproducibility | Model IDs, prompt version and corpus versions recorded in every evaluation run |

Note on NFR-02 (as built): the evaluation ran on the paid Gemini tier (Google balance: $6.71 spent) and the judge is an NVIDIA model, not Gemini. Details in the [roadmap](05_roadmap.md) (M4).

## 11. Quality criteria and acceptance

Measured on the evaluation set ([`eval/eval_set.csv`](../eval/eval_set.csv), 32 questions). The targets are initial hypotheses and are **calibrated after the first run**, which I'll document in the results:

| Criterion | Target (hypothesis) |
|---|---|
| Retrieval hit@k (at least one expected source among the passages retrieved) on answerable questions | ≥ 85 % |
| Faithfulness (Ragas) on answerable questions | ≥ 0.85 |
| Correct behaviour on questions that need a refusal, a "not covered" or a clarifying question (Q29–Q32) | 4 / 4 |
| Version traps (Q20–Q21) answered using the final numbering | 2 / 2 |
| Answers with at least one valid citation | 100 % of answered questions |

## 12. Assumptions, constraints, open points

| Type | Item |
|---|---|
| Assumption | Gemini free-tier limits are enough for 3 configurations × 32 questions plus the judge calls (with caching and pauses). Not held: see the note at NFR-02. |
| Constraint | On the free tier, Google uses the data sent to improve its products; acceptable only because the corpus is public. |
| Constraint | The full corpus may be too large for the free tier's tokens-per-minute limit in baseline R0. If so, R0 runs on a reduced corpus and this is documented. |
| Open point | The evaluation set was written by one person; a second reviewer would increase confidence. |

## 13. Glossary

| Term | Meaning |
|---|---|
| Rz (Randziffer) | Margin number in a FINMA circular; the standard way to cite it |
| FIDLEG / FIDLEV | Financial Services Act / Ordinance (FinSA / FinSO) |
| Retrozessionen | Compensation from third parties (Art. 26 FIDLEG), e.g. distribution fees |
| Angemessenheits- / Eignungsprüfung | Appropriateness check (transaction-based advice) / suitability check (portfolio advice, asset management) |
| Execution-only | Pure execution or transmission of client orders, without advice |
| RAG | Retrieval-augmented generation: retrieve relevant passages, then generate an answer from them |
| hit@k | Share of questions where at least one expected source is among the top-k retrieved passages |
| Faithfulness | Share of an answer's statements that are supported by the retrieved passages |
