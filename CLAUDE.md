# CLAUDE.md

You are building the working app (item 7) for a one-weekend portfolio project: a German-language RAG assistant on Swiss FIDLEG conduct rules. The owner is applying for a **Senior Business Engineer, Applied AI** role. The functional design, user stories, risk note and evaluation set are already written. Your job is to implement them faithfully, simply and readably. The owner must be able to explain every line in an interview.

## Read first, in this order

1. `docs/04_build_spec.md`: **the technical spec. Follow it.**
2. `docs/01_fachkonzept.md`: business rules BR-01 to BR-08 and requirements.
3. `docs/02_user_stories.md`: acceptance criteria.
4. `eval/README.md` and `eval/eval_set.csv`: locator conventions that your chunk metadata must match.
5. `prompts/system_prompt.md`: the system prompt (a versioned design artefact).

## Non-negotiables

- **No invented numbers.** Every figure in `eval/results.md` and `README.md` comes from an actual run. If a run fails, leave the placeholder and say why.
- **Don't change the content of `eval/eval_set.csv`** (questions, expected answers, sources). If you think a row is wrong, tell the owner and explain; don't edit it. Only the owner sets `reviewed_by_author`.
- **Don't change `prompts/system_prompt.md` silently.** If a change is needed, bump `prompt_version`, note the reason in the commit message, and re-run the evaluation.
- **R1 and R2 differ only in the retrieval function** (dense vs. hybrid). Same top-k, prompt, model and chunks.
- **Parameters are frozen after the sensitivity check (M3b).** Don't change `settings.yaml` after seeing R0/R1/R2 results. If a later change seems necessary, ask the owner; it means a full re-run and a note in the results.
- **Secrets**: `GOOGLE_API_KEY` only in `.env` (local) or Streamlit secrets; `NVIDIA_API_KEY` (evaluation judge) only in `.env`. Never log, print or commit them.
- **Model IDs come from `.env`**, never hard-coded. Google changes and retires models: verify before use (step 0).
- **Respect the free tier**: disk-cache every model call, rate-limit, back off on 429. Never loop on failing calls.
- **Keep it simple**: no LangChain or LlamaIndex, no vector database, no async unless needed. Plain functions with type hints and short docstrings explaining *why*.

## Step 0: environment and model check (do this first, then report to the owner)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-eval.txt
cp .env.example .env   # owner fills in GOOGLE_API_KEY
python -m src.check_models
```

Write `src/check_models.py`: list the available models with the SDK (`client.models.list()`) and make one tiny test call each to `GEN_MODEL` and `EMBED_MODEL` (Gemini) and to `JUDGE_MODEL` and, if set, `JUDGE_FALLBACK_MODEL` (NVIDIA's OpenAI-compatible API, with `NVIDIA_API_KEY`) from `.env`. Report to the owner which models work on their key. If a default model in `.env.example` isn't available, propose a replacement: the newest stable (non-preview) Flash or Flash-Lite model for generation, and `gemini-embedding-001` for embeddings. Then **wait for the owner to confirm** before continuing. After installing, pin exact versions in `requirements*.txt` (`pip freeze`, filtered to direct dependencies).

## Build order

Follow the milestones in `docs/04_build_spec.md` §13 (M1 to M6, including M3b: the retrieval-only sensitivity check in §9a, which must run **before** the full evaluation). Apply its decision rule exactly as written, show the owner the table and your proposed choice, and wait for confirmation before freezing the parameters. After each milestone: run the tests, show the owner a short summary (what works, what doesn't, numbers if any), and commit with a clear message.

## Commands

```bash
python -m src.ingest                      # download → parse → chunk → embed → data/index/
pytest -q                                 # unit tests (API tests skipped without a key)
pytest -q -m api                          # API tests
streamlit run src/app.py
python -m eval.sensitivity                # retrieval only: top_k × embedding size → sensitivity.csv
python -m eval.run_eval --config all      # R0, R1, R2 → eval/runs/<run_id>/
python -m eval.report --run <run_id>      # markdown tables for eval/results.md
```

## Known pitfalls (already investigated)

- **Circular PDF**: each margin number appears on its own line *after* its paragraph. Unit-test Rz 1–31.
- **Draft numbering**: the explanatory report (ERL) and consultation report (ANH) cite Rz numbers of the *draft* circular (e.g. ERL "Retrozessionen (Rz 25–29)" = final Rz 26–30; ANH "Rz 24 … wird gestrichen" refers to the draft). Flag all ERL/ANH chunks `numbering="draft"`. Questions Q20 and Q21 test this.
- **Fedlex XML**: exclude `authorialNote` (footnotes). FIDLEV is large because of its annexes; that's expected.
- **Baseline R0** may exceed free-tier token limits. Count tokens first; follow the fallback rule in the build spec §7 and record it.
- **Judge**: the evaluation judge is NVIDIA Nemotron through Ragas 0.4.4 on NVIDIA's OpenAI-compatible API, not Gemini, so the custom-judge fallback (build spec §9) was not needed. Details and the judge fallback in `docs/05_roadmap.md` (M4).
- **Streamlit Cloud** memory is limited: keep Ragas and other evaluation-only packages out of `requirements.txt` (use `requirements-eval.txt`).

## Stop and ask the owner when

- a model in `.env` is unavailable or a free-tier limit blocks a whole milestone
- a parsing test can't pass without changing the locator conventions
- you believe a row in the evaluation set, the system prompt or a business rule is wrong
- something would need a paid service, a new external dependency beyond `requirements*.txt`, or publishing anything

## Definition of done

- [ ] All unit tests pass; `pytest -m api` passes with the owner's key
- [ ] `data/index/` built from the five sources; manifest shows the version dates
- [ ] App runs locally and on Streamlit Cloud, showing status, citations, sources, version dates and the disclaimer
- [ ] Sensitivity check run; chosen parameters and reason recorded in `eval/results.md` §8
- [ ] `run_eval --config all` completed; `eval/results.md` sections 1–4 filled from the run; sections 5–7 left for the owner (prepare the spot-check CSV)
- [ ] README placeholders that come from data are filled; personal ones (`{{YOUR_NAME}}` etc.) left for the owner
- [ ] No secrets in the repository (`git grep -i "AIza"` returns nothing)
