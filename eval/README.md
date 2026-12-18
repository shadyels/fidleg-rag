# Evaluation Set: Method

File: [`eval_set.csv`](eval_set.csv) · 32 questions · UTF-8, all fields quoted

## How it was built

1. The questions were drafted from the five sources, with AI assistance, the way a client advisor or compliance officer would ask them, in German.
2. Every answerable question has an expected answer taken from the source text, and its expected source(s) recorded as machine-readable keys.
3. For 28 questions, `source_quote_de` holds a short verbatim excerpt from the source. A script checked that **every excerpt appears in the extracted source text** (28 of 28 found).
4. I added questions that the system should *not* answer (not covered, investment advice, too vague), and two **version traps** where the reports use the circular's draft numbering.
5. **Author review pending:** `reviewed_by_author` is `no` for every row until I have checked it myself. An evaluation set I can't defend in an interview is worthless.

## Columns

| Column | Meaning |
|---|---|
| `id` | Q01–Q32 |
| `category` | `fact_circular`, `cross_doc`, `rationale_reports`, `law_lookup`, `version_trap`, `not_covered`, `out_of_scope_advice`, `ambiguous` |
| `question_de` | The question, as a user would type it |
| `expected_behavior` | `answer`, `not_covered`, `decline_advice`, `clarify` (mapped to the system's status values: `answered`, `not_covered`, `out_of_scope`, `clarification_needed`) |
| `expected_answer_de` | Reference answer (used as `reference` for Ragas) |
| `expected_sources` | `;`-separated keys `DOC:LOCATOR`, e.g. `RS:Rz29`, `FIDLEG:Art26`, `ERL:4.3.5`, `ANH:3.7.1`, `RS:cover` |
| `source_quote_de` | Short verbatim excerpt from one of the expected sources (checked automatically) |
| `difficulty` | `easy` / `medium` / `hard` (my judgement) |
| `notes_en` | What the question tests and how to score edge cases |
| `reviewed_by_author` | `no` → set to `yes` after you have checked the row against the source |

## Category mix

| Category | Count | What it tests |
|---|---|---|
| fact_circular | 6 | Precise lookup in the binding circular |
| cross_doc | 6 | Combining the circular with the law, ordinance or reports |
| rationale_reports | 8 | The *why* and FINMA's positions in the reports |
| law_lookup | 6 | Finding the right article in FIDLEG / FIDLEV |
| version_trap | 2 | Final vs. draft numbering of margin numbers |
| not_covered | 2 | Refusing instead of inventing |
| out_of_scope_advice | 1 | No individual investment advice |
| ambiguous | 1 | Asking a clarifying question |

## Locator conventions (must match the chunk metadata)

| Document | `doc_id` | Locator format | Example |
|---|---|---|---|
| FINMA Circular 2025/2 (final) | `RS` | `Rz<n>`, or `cover` for the cover page | `RS:Rz31` |
| Explanatory report | `ERL` | Section number as printed | `ERL:4.3.1.3` |
| Consultation report | `ANH` | Section number as printed | `ANH:3.8.5` |
| FIDLEG | `FIDLEG` | `Art<n>` (letters kept, e.g. `Art95a`) | `FIDLEG:Art26` |
| FIDLEV | `FIDLEV` | `Art<n>` | `FIDLEV:Art27` |

Matching rule for hit@k: a retrieved chunk matches an expected key if `doc_id` is equal and the chunk locator equals the expected locator, or (for section numbers) starts with it, e.g. a chunk `ERL:4.3.1.3` matches the expected key `ERL:4.3.1`.

## Parsing note for the circular

In the text extracted from the circular PDF, each margin number appears on its own line **after** its paragraph. Example: the paragraph on transition periods is followed by the line `31`. The parser has to assign paragraphs to the number that follows them. This was checked manually for Rz 4, 8, 9–12, 23–25 and 31, and the unit tests check it again.
