# Roadmap: build progress

Implementation of [04_build_spec.md](04_build_spec.md) §13. One branch and one PR per phase, each branch cut from the previous one; the owner merges. Ticked when the phase's PR is opened.

- [x] **Phase 0: housekeeping + Step 0** (`feat/scaffolding`): scaffolding committed, `.env.example`, `.gitignore`, venv (Python 3.13.5), `src/config.py`, `src/check_models.py`, versions pinned
  - [ ] Owner runs `python -m src.check_models` and confirms the model IDs (**owner checkpoint**)
- [ ] **M1: ingest → index** (`feat/m1-ingest`): download, RS / report / AKN parsers with tests, chunking, embeddings + BM25 index, `test_eval_keys`
- [ ] **M2: retrieval + generation** (`feat/m2-generate`): `retrieve.py`, `llm.py`, `generate.py`; Q04 and Q18 answered with valid citations from the CLI
- [ ] **M3: Streamlit app** (`feat/m3-app`): `src/app.py` runs locally with sources panel and disclaimer
- [ ] **M3b: sensitivity check** (`feat/m3b-sensitivity`): table + decision rule §9a; parameters frozen (**owner checkpoint**)
- [ ] **M4: full evaluation** (`feat/m4-eval`): `run_eval --config all`, `report.py` tables
- [ ] **M5/M6 prep: write-up** (`feat/m6-writeup`): `results.md` §1–4, README data placeholders, spot-check CSV, secrets check; deployment is the owner's decision
