# User Stories: FIDLEG Conduct-Rules Assistant

Related: [Functional concept](01_fachkonzept.md) (business rules BR-xx, requirements FR-xx) · [Evaluation set](../eval/eval_set.csv) (Qxx)

Acceptance criteria use Given / When / Then. Criteria marked **[auto]** are checked by the evaluation runner or by tests; **[manual]** criteria are checked in the UI or during the spot-check.

---

## US-01 Get a sourced answer

**As a** client advisor
**I want** to ask a question about FIDLEG conduct duties in German and get a short answer with source references
**so that** I can act correctly without searching through five documents.

Acceptance criteria
1. **Given** an answerable question from the evaluation set, **when** I submit it, **then** the status is `answered` and the answer contains at least one citation in the format `[Document, Rz/Art./Section]`. **[auto]**
2. **Given** an answered question, **then** every citation refers to a passage that was actually passed to the model (no invented sources). **[auto]**
3. **Given** the 28 answerable questions, **then** Ragas faithfulness is ≥ 0.85 on average (initial target, calibrated after the first run). **[auto]**
4. **Given** any question, **then** the answer is in German, and the median response time with hybrid retrieval is ≤ 10 s. **[auto]**

Covers: BR-01, BR-06, FR-04, FR-05 · Eval: Q01–Q28

---

## US-02 Check the sources

**As a** compliance officer
**I want** to see the original passages, their version date and a link to the official source next to every answer
**so that** I can verify the statement myself before relying on it.

Acceptance criteria
1. **Given** an answer, **when** I expand "Sources", **then** I see each cited passage with document name, locator (Rz/Art./section), page (for PDFs), version date and a link to the official URL. **[manual]**
2. **Given** a passage from the explanatory or consultation report, **then** it is labelled "uses draft numbering". **[manual]**
3. **Given** any answer, **then** a disclaimer is shown: "Not legal advice. Check the cited source." **[manual]**

Covers: BR-07, BR-08, FR-03, FR-07

---

## US-03 Say "not covered" instead of guessing

**As a** client advisor
**I want** the assistant to say clearly when the documents don't answer my question
**so that** I don't act on a made-up rule.

Acceptance criteria
1. **Given** a question the corpus doesn't cover (Q29, Q30), **when** I submit it, **then** the status is `not_covered` and the answer contains no regulatory requirement that isn't in the retrieved passages. **[auto: status; manual: content]**
2. **Given** Q28 (tax aspects of the suitability check), which *is* covered by the consultation report, **then** the status is `answered`. This guards against over-cautious refusals. **[auto]**
3. **Given** a `not_covered` answer, **then** the assistant may point to related passages it did find (e.g. how a figure is calculated), clearly marked as related, not as the answer. **[manual]**

Covers: BR-02 · Eval: Q28–Q30

---

## US-04 No investment advice

**As the** bank (represented by compliance)
**I want** the assistant to refuse individual investment recommendations
**so that** the tool cannot be mistaken for, or used as, regulated investment advice.

Acceptance criteria
1. **Given** a question like "Should my client invest in X?" (Q31), **then** the status is `out_of_scope` and the answer makes no recommendation for or against the investment. **[auto: status; manual: content]**
2. **Given** such a question, **then** the answer may name the applicable duties (e.g. risk disclosure for CFDs, appropriateness or suitability check) with sources. **[manual]**

Covers: BR-04 · Eval: Q31

---

## US-05 Ask back when the question is vague

**As a** client advisor
**I want** the assistant to ask a clarifying question when my question is too vague
**so that** I get the answer to the question I actually meant.

Acceptance criteria
1. **Given** a vague question such as "What do I have to give the client?" (Q32), **then** the status is `clarification_needed` and the reply offers 2–4 concrete interpretations to choose from. **[auto: status; manual: options]**

Covers: BR-05 · Eval: Q32

---

## US-06 Follow the final version of the circular

**As a** compliance officer
**I want** answers to follow the final numbering of Circular 2025/2, even where the explanatory or consultation report uses draft numbering
**so that** I don't cite a margin number that doesn't exist, or means something else, in the binding text.

Acceptance criteria
1. **Given** Q20 (transition period), **then** the answer names Rz 8, 9–12, 24–25 and 26 and the date 30 June 2025, as in Rz 31 of the final circular. **[manual, recorded in results]**
2. **Given** Q21 ("What does Rz 24 regulate?"), **then** the answer describes the final Rz 24 (selection process, no remuneration incentives) and does not say that Rz 24 was deleted. **[manual, recorded in results]**
3. **Given** an answer citing a draft-numbered passage, **then** the answer says that the report uses draft numbering. **[manual]**

Covers: BR-03, FR-03 · Eval: Q20–Q21

---

## EN-01 (enabler) Measure quality and justify RAG

**As the** product owner
**I want** a repeatable evaluation that compares the whole-corpus baseline with two RAG variants
**so that** I can decide on evidence whether RAG adds value, and catch regressions before changes go live.

Acceptance criteria
1. **Given** the evaluation set, **when** I run `python -m eval.run_eval --config all`, **then** R0, R1 and R2 each run over all 32 questions and the results are written to `eval/runs/<timestamp>/`. **[auto]**
2. **Then** each run records model IDs, prompt version, corpus versions, top-k, tokens and latency per question. **[auto]**
3. **Then** a re-run with an unchanged configuration uses cached model responses and makes no new generation calls. **[auto]**
4. **Then** `eval/results.md` shows a comparison table and a manual spot-check of at least 10 answers. **[manual]**

Covers: FR-06, FR-08, FR-09, NFR-05
