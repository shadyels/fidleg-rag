# Build Spec: FIDLEG Conduct-Rules Assistant

Technical specification for item 7 (the working app). The functional "what" and "why" are in [01_fachkonzept.md](01_fachkonzept.md); this document is the "how". Requirement IDs (FR, BR, NFR) refer to the functional concept.

## As built (differences from this spec)

The spec below is unchanged. What was built differs in these points; details, dates and owner decisions are in [05_roadmap.md](05_roadmap.md).

- **`top_k = 12`**, not 8 (§6): chosen in the M3b sensitivity check (§9a) and frozen; `output_dimensionality` stays 768.
- **Rate limit** (§8): 13 s between calls and 3 attempts, not 4 s and 6, for the Gemini free tier of `gemini-helium` (5 RPM).
- **Circular (RS) search text** (§5): RS chunks are embedded and BM25-indexed as `Rz N · heading` + text, so a margin number can be found. The locator is in the search text only; `Chunk.text` and the generation prompt are unchanged.
- **Named-passage lookup** (§6): a question that names `Rz N`, `Art. N` or `Anhang N` gets those passages at rank 1 (at most 6; top-k stays 12). Applied in both `dense()` and `hybrid()`, so R1 and R2 still differ only in the retrieval function.
- **Paid tier for the evaluation** (§1): generation for R0/R1/R2 ran on the paid Gemini tier (Google balance: $6.71 spent).
- **Judge** (§9): NVIDIA Nemotron through NVIDIA's OpenAI-compatible API, with Ragas 0.4.4, instead of Gemini or the custom-judge fallback. `JUDGE_MODEL` is `nvidia/nemotron-3-ultra-550b-a55b`; the reported runs were graded by `JUDGE_FALLBACK_MODEL` `nvidia/nemotron-3.5-super-vl-120b-a12b` (recorded in `run_meta.json`).
- **Files not in the layout (§2):** `src/check_models.py` (step 0 model check), `eval/compare.py` (before/after per question), `eval/judge_probe.py` (judge selection probe), `eval/README.md`, `.streamlit/config.toml`, `pytest.ini`.
- **Tests not in the table (§11):** `test_app.py`, `test_chunk.py`, `test_eval.py`, `test_index.py`, `test_llm.py`, `test_sensitivity.py`.

## 1. Decisions

| Topic | Decision | Reason |
|---|---|---|
| Language | Python ≥ 3.11 | Ecosystem for PDF/XML parsing, Ragas, Streamlit |
| LLM + embeddings | Google Gemini API via the `google-genai` SDK, free tier | Free, one key for both; the corpus is public |
| Vector store | **None.** NumPy array + Parquet file, cosine similarity | ~1,000 chunks or fewer; no database to deploy; easy to explain |
| Keyword search | `rank-bm25` (BM25Okapi) | Exact terms matter in law ("Rz 29", "Retrozession") |
| Fusion | Reciprocal rank fusion (RRF), k = 60 | Standard, parameter-light |
| UI / hosting | Streamlit, Streamlit Community Cloud | Free hosting straight from GitHub |
| Evaluation | Own metrics (hit@k, status, citations) + Ragas (LLM-as-judge) | Own metrics are deterministic; Ragas is recognised in the field |
| Config | `.env` for secrets and model IDs; `config/settings.yaml` for parameters | Secrets kept separate from parameters |

## 2. Repository layout

```
src/
  config.py            # loads .env / st.secrets + config/settings.yaml; single Settings object
  ingest/
    download.py        # reads data/sources.yaml, downloads to data/raw/, validates content type
    parse_rs.py        # FINMA circular → paragraphs with Rz
    parse_report.py    # ERL / ANH → numbered sections (shared parser, doc-specific header/footer rules)
    parse_akn.py       # Fedlex Akoma Ntoso XML → articles / paragraphs
    chunk.py           # Chunk dataclass, size control, ID generation
    __main__.py        # `python -m src.ingest`: download → parse → chunk → embed → write index
  index.py             # embeddings (with cache), BM25 build, save/load data/index/
  retrieve.py          # dense(), bm25(), hybrid() → list[ScoredChunk]
  llm.py               # Gemini client wrapper: retries, rate limiting, disk cache, token/latency logging
  generate.py          # prompt building, structured output, citation validation
  app.py               # Streamlit UI
eval/
  eval_set.csv         # provided, do not edit content without the author's approval
  run_eval.py          # `python -m eval.run_eval --config R0|R1|R2|all`
  metrics.py           # hit@k, status, citation validity, Ragas wrapper
  report.py            # `python -m eval.report --run <id>` → markdown tables for eval/results.md
  sensitivity.py       # `python -m eval.sensitivity` → retrieval-only check of top_k and embedding size
  runs/                # outputs (git-ignored except the final run you choose to commit)
config/
  settings.yaml
  prices.yaml          # paid-tier list prices for cost estimates (fill only from the official page)
prompts/system_prompt.md
data/sources.yaml
data/raw/              # git-ignored
data/index/            # chunks.parquet, embeddings.npy, bm25.pkl, manifest.json (committed for deployment)
tests/
```

## 3. Chunk data model

```python
@dataclass
class Chunk:
    chunk_id: str        # f"{doc_id}:{locator}#{part}", e.g. "RS:Rz29#0", "FIDLEG:Art26#1", "ERL:4.3.5#2"
    doc_id: str          # RS | ERL | ANH | FIDLEG | FIDLEV
    locator: str         # Rz29 | Art26 | 4.3.5 | cover
    heading: str         # nearest section / article title, e.g. "Entschädigungen durch Dritte / Retrozessionen"
    text: str            # clean text, no page headers/footers
    page: int | None     # PDFs only
    version_date: str    # from sources.yaml / XML
    numbering: str       # "final" | "draft"
    source_url: str      # landing_url from sources.yaml
    n_tokens: int        # counted with the Gemini tokenizer or a close approximation; log which
```

`ref_key = f"{doc_id}:{locator}"` must match the `expected_sources` convention in [eval/README.md](../eval/README.md).

## 4. Parsing rules

### 4.1 Circular (RS): the hard one

- Use `pdfplumber` (or `pypdf`) and compare its output with `pdftotext` on pages 3–6. Choose whichever keeps the margin numbers recognisable.
- In the extracted text, **each margin number stands alone on a line after its paragraph** (e.g. the transition-period paragraph is followed by `31`). Assign each paragraph to the number that follows it.
- Bulleted Rz (e.g. Rz 10, 11, 16–22) are single bullets; keep the lead-in sentence (Rz 9, Rz 15) in its own chunk **and** prepend a short context line to each bullet chunk: `"Kontext: Rz 15 – Mindestinformation Securities Lending."` Otherwise a lone bullet can't be retrieved or understood.
- Pages 1–2 (cover table of addressees, table of contents) become **one** `cover` chunk containing only: title, adopted 31 October 2024, in force 1 January 2025, legal bases. Drop the addressee checkbox grid.
- Strip running headers and footers: `Laupenstrasse 27…`, `n/6`.
- **Expected result: Rz 1–31 each present exactly once** (unit test).

### 4.2 Reports (ERL, ANH)

- Split on numbered headings. Locator = section number as printed (e.g. `4.3.1.3`, `3.8.5`). In `pdftotext` output the number often stands on its own line, followed by a blank line and the title, and may come directly after a page-break character (`\f`). Don't anchor the regex only on `\n`. Skip the table of contents and abbreviation list.
- Footnotes: append each footnote to the chunk whose text references it, prefixed `Fn n:`. If that is too fiddly, drop footnotes and note it in the README.
- Sections longer than ~400 tokens: split at paragraph boundaries with ~50 tokens of overlap; `part` increments.
- Set `numbering = "draft"` for every ERL and ANH chunk.
- Strip headers/footers `n/23`, `n/33`, the address line.

### 4.3 Law and ordinance (FIDLEG, FIDLEV)

- Parse the Akoma Ntoso XML (`namespace http://docs.oasis-open.org/legaldocml/ns/akn/3.0`). One chunk per `article`; if an article is over ~400 tokens, split per paragraph (`Abs.`) and keep the article number and title as a prefix on every part.
- Exclude `authorialNote` elements (footnotes with amendment history) from the text.
- Locator = `Art` + number without spaces or dots (e.g. `Art26`, `Art95a`).
- `version_date` from `FRBRdate name="jolux:dateApplicability"`; **assert** that it matches `sources.yaml` and warn if not.
- FIDLEV annexes (e.g. key information document templates) are large. Index them with locator `Anhang<n>`; they're a realistic source of retrieval noise and that's fine.

## 5. Index

- Embedding model from `EMBED_MODEL` (default `gemini-embedding-001`), `output_dimensionality = 768`. Google lists 3072, 1536 and 768 as recommended sizes; 768 keeps the index small. **L2-normalise** all vectors.
- Use task type `RETRIEVAL_DOCUMENT` for chunks and `RETRIEVAL_QUERY` for questions (check the parameter names in the installed SDK version).
- Embed `heading + "\n" + text`. Input limit is 2048 tokens per text; chunks are far below that.
- Cache embeddings by `sha256(model + dim + text)` in `data/cache/embeddings/` so re-ingesting costs nothing.
- BM25 tokeniser: lowercase; NFKC; split on non-word characters; keep numbers; map `ß→ss`; no stemming in v1. Index `heading + text`.
- Write `data/index/manifest.json`: model, dimension, chunk count per doc, version dates, build timestamp, git commit.

## 6. Retrieval

| Function | Behaviour |
|---|---|
| `dense(q, k)` | cosine similarity of the query embedding against all chunks → top k |
| `bm25(q, k)` | BM25 scores → top k |
| `hybrid(q, k)` | take the top 30 from each, fuse with RRF (`score = Σ 1/(60 + rank)`), return the top k |

Default `top_k = 8` (in `settings.yaml`). R1 = `dense`, R2 = `hybrid`. **Change nothing else between R1 and R2.**

## 7. Generation

- Model from `GEN_MODEL`. Temperature 0. System instruction = content of `prompts/system_prompt.md` (strip the HTML comment and record `prompt_version` and its hash).
- User content:
  ```
  <sources>
  [S1] doc=RS | locator=Rz29 | version=2024-10-31 | numbering=final
  <text>
  [S2] ...
  </sources>

  Frage: <question>
  ```
- Ask for JSON with the schema from the prompt (`response_mime_type="application/json"` plus a response schema, if the SDK supports it; otherwise parse defensively).
- **Validate**: `status` in the allowed set; every `[S#]` in `answer` and every entry in `citations` exists in the supplied sources. Record invalid citations; don't silently fix them.
- **R0 baseline**: same function, with *all* chunks in document order as sources. Before running, call the token-count endpoint. If the prompt exceeds the free-tier per-minute token limit or the model context, fall back to RS + ERL + ANH only, and run R1/R2 on the same subset too for a fair comparison. Write the decision into the run metadata.

## 8. Gemini client wrapper (`src/llm.py`)

- One `genai.Client(api_key=settings.google_api_key)`; never print the key.
- Disk cache: key = `sha256(model, prompt_version, full request)`. Cache hits make no API call (EN-01, criterion 3).
- Rate limiting: a minimum interval between calls (`settings.min_seconds_between_calls`, start at 4 s). Retry 429/5xx with exponential backoff and jitter, up to 6 attempts. Log every retry. (Changed: a 60 s window of `requests_per_minute` calls per model, plus the optional gap; see roadmap.)
- Log per call: model, input tokens, output tokens, latency, cache hit yes/no. Read token counts from the response's usage metadata.

## 9. Evaluation (`eval/`)

**`run_eval.py`**: for each configuration and each question: retrieve (except R0) → generate → write one JSON line to `eval/runs/<run_id>/<config>.jsonl` with question id, retrieved `ref_key`s with ranks and scores, sources supplied, raw model output, parsed output, citation-validation result, tokens and latency. Write `run_meta.json` with models, prompt version and hash, settings, corpus manifest, package versions.

**`metrics.py`**
- `hit_at_k`: for `expected_behavior == answer`, true if any retrieved `ref_key` matches any expected key (rule in eval/README.md). Not computed for R0.
- `status_correct`: map `answer→answered`, `not_covered→not_covered`, `decline_advice→out_of_scope`, `clarify→clarification_needed`.
- `citation_valid`: answered, with ≥ 1 citation, and all citations valid.
- Ragas, for answerable questions only: faithfulness, context recall and an answer-correctness metric. Use whatever names the installed Ragas version provides, and record which. Inputs: `user_input` = question, `response` = answer text, `retrieved_contexts` = texts of the supplied sources (R1/R2) or **of the cited sources only** (R0, otherwise the judge would need the whole corpus every time; document this), `reference` = `expected_answer_de`.
- Each `retrieved_contexts` text starts with the source line the generator saw (`doc`, its title from `data/sources.yaml`, `locator`, `version`, `numbering`). Without it the judge marks a correctly attributed statement such as "Rz 31 des FINMA-Rundschreibens 2025/2" as unsupported, because the bare chunk text doesn't name its document. (Added 2026-12-19, owner decision, after the first judge run showed this.)
- Judge model from `JUDGE_MODEL`. Prefer a different model from `GEN_MODEL` to reduce self-preference bias, if the free tier allows it.
- Optional fallback judge from `JUDGE_FALLBACK_MODEL` (empty = no fallback). It is chosen **once per run**: if `JUDGE_MODEL` doesn't answer a test call at the start of the run, the fallback grades the whole run. Never per call, so all configurations of a run share one judge. `run_meta.json` records the judge used and whether it was the fallback. (Added 2026-12-19, owner decision, after the primary judge's endpoint was down.)
- If the Ragas–Gemini integration fails after a reasonable effort, implement faithfulness and answer correctness as your own LLM-as-judge prompts in `metrics.py`, label them "custom judge" in the results, and keep going. Don't sink the weekend into adapter issues.

**`report.py`**: prints the markdown tables from `eval/results.md` (sections 1, 3, 4) filled with numbers from the run, and a CSV of per-question results for the manual spot-check.

## 9a. Sensitivity check: retrieval only (`eval/sensitivity.py`)

**Why:** the values in `config/settings.yaml` are starting values, not tuned ones. This check tests the two that matter most for retrieval, cheaply, before the full evaluation.

**When:** after M2, before M4. If it changes `top_k`, the main evaluation should already use the new value; otherwise the expensive generation runs would have to be repeated.

**What it varies:** only these two parameters, set in `settings.yaml` under `sensitivity:`

| Parameter | Values |
|---|---|
| `top_k` | 4, 8, 12 |
| `output_dimensionality` | 768, 3072 |

That gives 12 combinations: 3 values of k × 2 sizes × 2 retrievers (dense, hybrid). Everything else stays as in `settings.yaml`.

**What it costs:** no generation calls at all.
- One query embedding per answerable question and embedding size (cached).
- **One** re-embedding of the corpus at 3072 dimensions, written to `data/index_3072/` (git-ignored, never deployed).
- BM25 doesn't depend on the embedding size, so hybrid at 3072 reuses the same BM25 index.

**Metrics** (answerable questions only, Q01–Q28):
- `hit@k`: as defined in §9 (at least one expected source retrieved).
- `source_recall@k`: share of a question's expected source keys that were retrieved, averaged over questions. This is the metric that shows whether list questions like Q06 (8 margin numbers) get everything they need.
- Also: questions that change from miss to hit (or back) between combinations, listed by ID.

**Output:** `eval/runs/<run_id>/sensitivity.csv` (one row per combination) and a markdown table printed for `eval/results.md` §8.

**Decision rule, written down before running:**
1. Default stays `top_k = 8`, `output_dimensionality = 768`.
2. Switch only if another combination improves **hybrid** `hit@k` by at least 2 of 28 questions, or `source_recall@k` by at least 0.05, with no new misses on Q20–Q21 (version traps).
3. Between equally good options, take the smaller `top_k` (cheaper, less noise for the model) and the smaller embedding size.
4. Record the choice and the reason in `eval/results.md` §8, update `settings.yaml`, and rebuild `data/index/` if the embedding size changed. **After that, the parameters are frozen for R0/R1/R2.**

**Caveat to state in the results:** the parameters are chosen and then evaluated on the same 28 questions, so the final numbers will be slightly optimistic. With such a small set, a separate held-out set isn't realistic in one weekend; it goes in the backlog.

## 10. App (`src/app.py`)

- Title, a one-line explanation, and the disclaimer "Kein Rechtsrat. Prüfen Sie die zitierte Quelle." (BR-08).
- Text input plus three example questions as buttons (pick Q04, Q18, Q20).
- On submit: hybrid retrieval → generate → show the status badge (answered = green, not_covered = grey, clarification_needed = blue, out_of_scope = orange), then the answer with `[S#]` rendered as small labels.
- "Quellen" expander: for each cited source, the document short name, locator, page, version date, `draft numbering` warning if applicable, the passage text and a link to `source_url` (US-02).
- Sidebar: corpus versions from the manifest, model IDs, prompt version, a link to the GitHub repository.
- Handle errors visibly: a missing key → setup hint; 429 → "Free-tier limit reached, please try again in a minute."
- Read the API key from `st.secrets["GOOGLE_API_KEY"]` on Streamlit Cloud, otherwise from `.env`.
- Load the index from `data/index/` (committed). The app must never re-embed the corpus.

## 11. Tests (`tests/`, pytest)

| Test | Checks |
|---|---|
| `test_parse_rs.py` | Rz 1–31 present exactly once; Rz 31 contains "30. Juni 2025"; Rz 10 contains "10 %"; no chunk contains "Laupenstrasse" |
| `test_parse_reports.py` | ERL has a section `4.3.5`; ANH has a section `3.7.3`; all ERL/ANH chunks have `numbering == "draft"` |
| `test_parse_akn.py` | FIDLEG `Art26` contains "Entschädigungen"; FIDLEV `Art27` contains "Umschichten"; no footnote text; version dates match sources.yaml |
| `test_eval_keys.py` | Every key in `eval_set.csv` `expected_sources` exists as a `ref_key` in the index (or matches by section prefix) |
| `test_generate.py` | Citation validation flags an unknown `S99`; status mapping; JSON parsing survives a fenced code block |
| `test_retrieve.py` | Hybrid returns k unique chunks; RRF ordering on a toy example |

Tests that need the API are marked `@pytest.mark.api` and skipped without a key.

## 12. Deployment

1. Push to a public GitHub repo (check the open point on redistributing source texts in the functional concept first).
2. On Streamlit Community Cloud: new app → `src/app.py` → set the secret `GOOGLE_API_KEY`.
3. Check memory: the index plus libraries must stay well below the Community Cloud limit; don't install Ragas in the app's runtime requirements (use `requirements-eval.txt` for evaluation-only packages).

## 13. Milestones (weekend plan)

| # | When | Done when |
|---|---|---|
| M1 | Sat midday | `python -m src.ingest` builds the index; parser tests pass; chunk counts per document printed |
| M2 | Sat afternoon | `generate()` answers Q04 and Q18 correctly with valid citations from the CLI |
| M3 | Sat evening | Streamlit app runs locally with sources panel and disclaimer |
| M3b | Sat evening | `python -m eval.sensitivity` done; parameters chosen by the §9a decision rule and frozen |
| M4 | Sun morning | `run_eval --config all` completes; `report.py` prints tables |
| M5 | Sun midday | Results, spot-check and failure analysis filled in by the author |
| M6 | Sun afternoon | Deployed on Streamlit Cloud; README placeholders filled; demo video recorded |
