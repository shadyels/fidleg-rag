"""Streamlit UI (spec §10): question → hybrid retrieval → generate → status, answer, sources.

Same path as evaluation config R2. The app never embeds the corpus; it only loads the index.
"""
import csv
import re
import sys
from pathlib import Path

import streamlit as st
from google.genai import errors

# `streamlit run src/app.py` puts only src/ on sys.path, so `from src…` needs the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import ROOT, load_settings  # noqa: E402
from src.generate import CITATION_GROUP, cited_ids, generate, load_prompt  # noqa: E402
from src.index import load_index  # noqa: E402
from src.ingest.chunk import Chunk  # noqa: E402
from src.ingest.download import load_sources  # noqa: E402
from src.retrieve import hybrid  # noqa: E402

DISCLAIMER = "Kein Rechtsrat. Prüfen Sie die zitierte Quelle."
FEDLEX = ("Dies ist keine amtliche Veröffentlichung. "
          "Massgebend ist allein die Veröffentlichung durch die Bundeskanzlei.")
DRAFT_NOTE = ("Diese Quelle verwendet die Randziffern des Entwurfs; "
              "sie können von der finalen Nummerierung im RS 2025/2 abweichen.")
STATUS = {  # status → (label, icon, colour); the label and icon carry the meaning, not the colour
    "answered": ("Beantwortet", ":material/check_circle:", "green"),
    "not_covered": ("Nicht abgedeckt", ":material/search_off:", "gray"),
    "clarification_needed": ("Rückfrage nötig", ":material/help:", "blue"),
    "out_of_scope": ("Ausserhalb des Themenbereichs", ":material/block:", "orange"),
}
EXAMPLE_IDS = ["Q04", "Q18", "Q20"]


def pretty_locator(loc: str) -> str:
    """Rz29 → Rz 29, Art26 → Art. 26, Anhang9 → Anhang 9, cover → Deckblatt; sections unchanged."""
    if loc == "cover":
        return "Deckblatt"
    m = re.fullmatch(r"(Rz|Art|Anhang)(\d+\w*)", loc)
    return f"{m.group(1)}{'.' if m.group(1) == 'Art' else ''} {m.group(2)}" if m else loc


def swiss_date(iso: str) -> str:
    """2026-10-01 → 1.10.2026"""
    y, m, d = iso.split("-")
    return f"{int(d)}.{int(m)}.{y}"


def cite_labels(answer: str, sources: list[Chunk], shorts: dict[str, str]) -> str:
    """Replace each [S…] group with one small badge per id. An unknown id gets a red badge:
    invalid citations are shown, never hidden."""
    def badge(sid: str) -> str:
        i = int(sid[1:])
        if sid != f"S{i}" or not 1 <= i <= len(sources):  # "S01" is flagged by validate() too
            return f":red-badge[{sid} ?]"
        c = sources[i - 1]
        return f":gray-badge[{shorts[c.doc_id]} · {pretty_locator(c.locator)}]"
    return CITATION_GROUP.sub(lambda m: " ".join(badge(s) for s in re.findall(r"S\d+", m.group())), answer)


def cited_sources(res: dict, chunks: list[Chunk]) -> list[Chunk]:
    """The chunks behind the valid citations, in citation order. Trusts validate()'s verdict
    (res["invalid_citations"]) instead of re-parsing, so a malformed id like "Rz29" cannot crash."""
    bad = set(res["invalid_citations"])
    return [chunks[int(s[1:]) - 1] for s in cited_ids(res) if s not in bad]


@st.cache_resource
def resources() -> dict:
    """Everything that is loaded once per server process."""
    with open(ROOT / "eval" / "eval_set.csv", encoding="utf-8", newline="") as f:
        questions = {r["id"]: r["question_de"] for r in csv.DictReader(f)}
    return {"settings": load_settings(), "index": load_index(),
            "shorts": {s["doc_id"]: s["short"] for s in load_sources()},
            "examples": [questions[i] for i in EXAMPLE_IDS]}


def ask(q: str, r: dict) -> dict | None:
    """hybrid → generate (the R2 path). Shows a visible error and returns None if the call fails."""
    s = r["settings"]
    try:
        with st.spinner("Suche in den Quellen …"):
            chunks = [h.chunk for h in hybrid(q, s.params["retrieval"]["top_k"], r["index"], s)]
            return generate(q, chunks, s) | {"chunks": chunks}
    except RuntimeError:
        st.error("API-Schlüssel fehlt. Lokal GOOGLE_API_KEY in `.env` setzen, "
                 "auf Streamlit Cloud unter Secrets eintragen. Danach die App neu starten.")
    except errors.APIError as e:
        st.error("Free-Tier-Limit erreicht. Bitte in einer Minute erneut versuchen." if e.code == 429
                 else f"API-Fehler {e.code}: {e.message}")


def show_result(res: dict, shorts: dict[str, str]) -> None:
    chunks = res["chunks"]
    if res["parse_error"]:
        st.error("Die Antwort des Modells konnte nicht gelesen werden.")
        st.code(res["raw"])
        return
    if isinstance(res["status"], str) and res["status"] in STATUS:
        label, icon, colour = STATUS[res["status"]]
        st.badge(label, icon=icon, color=colour)
    else:
        st.error(f"Ungültiger Status: {res['status']}")
    st.markdown(cite_labels(res["answer"], chunks, shorts))
    for option in res["clarifying_options"]:
        st.markdown(f"- {option}")
    if res["invalid_citations"]:
        st.warning("Ungültige Zitate (nicht unter den Quellen): " + ", ".join(res["invalid_citations"]))
    st.caption(DISCLAIMER)

    valid = cited_sources(res, chunks)
    with st.expander(f"Quellen ({len(valid)})"):
        for c in valid:
            short = shorts[c.doc_id]
            with st.container(border=True):
                st.markdown(f"**{short}** · {pretty_locator(c.locator)}"
                            + (f" · S. {c.page}" if c.page else "") + f" · Stand {swiss_date(c.version_date)}")
                if c.numbering == "draft":
                    st.markdown(":orange-badge[Entwurfsnummerierung] " + DRAFT_NOTE)
                st.text(c.text)
                st.link_button(f"Originalquelle öffnen: {short}, {pretty_locator(c.locator)}", c.source_url)


def sidebar(r: dict) -> None:
    s, shorts = r["settings"], r["shorts"]
    _, prompt_version, _ = load_prompt(ROOT / s.params["generation"]["prompt_file"])
    manifest = r["index"]["manifest"]
    with st.sidebar:
        st.subheader("Korpus")
        for doc_id, date in manifest["version_dates"].items():
            st.markdown(f"- {shorts[doc_id]}: Stand {swiss_date(date)}")
        st.markdown(f"{manifest['chunk_count']} Abschnitte")
        st.subheader("System")
        st.markdown(f"Generierung: `{s.gen_model}`, Thinking: {s.gen_thinking_level or 'Standard'}  \n"
                    f"Embeddings: `{s.embed_model}`  \n"
                    f"Prompt-Version: {prompt_version}  \nRetrieval: hybrid, top-k = {s.params['retrieval']['top_k']}")
        st.link_button("GitHub", "https://github.com/shadyels/fidleg-rag")


def start_example(text: str) -> None:
    """Button callback: runs before the rerun, so it may set the text area's key."""
    st.session_state.q = text
    st.session_state.go = True


def main() -> None:
    st.set_page_config(page_title="FIDLEG-Assistent", page_icon=":material/balance:")
    r = resources()
    sidebar(r)
    st.title("FIDLEG-Assistent")
    st.write("Fragen zum FINMA-Rundschreiben 2025/2, zu FIDLEG und FIDLEV, beantwortet mit Quellenangabe.")
    st.caption(f"{DISCLAIMER} {FEDLEX}")

    with st.form("ask"):
        st.text_area("Ihre Frage", key="q")
        submitted = st.form_submit_button("Frage stellen", type="primary")
    q = st.session_state.get("q", "").strip()
    if (submitted or st.session_state.pop("go", False)) and q:
        res = ask(q, r)
        if res:
            show_result(res, r["shorts"])

    st.caption("Beispiele:")
    for i, text in enumerate(r["examples"]):
        st.button(text, key=f"ex{i}", on_click=start_example, args=(text,))


if __name__ == "__main__":
    main()
