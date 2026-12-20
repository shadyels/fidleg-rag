"""Chunk data model and size control: sections from the parsers → Chunks of ≤ ~400 tokens."""
import re
from dataclasses import dataclass

from src.ingest.download import load_sources, raw_path

CHARS_PER_TOKEN = 4
SENTENCE_END = re.compile(r"(?<=[.;:])\s+")


@dataclass
class Chunk:
    chunk_id: str        # f"{doc_id}:{locator}#{part}", e.g. "RS:Rz29#0"
    doc_id: str          # RS | ERL | ANH | FIDLEG | FIDLEV
    locator: str         # Rz29 | Art26 | 4.3.5 | cover | Anhang9
    heading: str
    text: str
    page: int | None     # PDFs only
    version_date: str
    numbering: str       # "final" | "draft"
    source_url: str
    n_tokens: int        # approximation, see approx_tokens

    @property
    def ref_key(self) -> str:
        """Matches the `expected_sources` keys in eval/eval_set.csv."""
        return f"{self.doc_id}:{self.locator}"


def approx_tokens(text: str) -> int:
    # ponytail: ~4 chars per token instead of ~1,000 count_tokens API calls; only used for chunk
    # sizing. Exact token counts for cost/latency come from usage metadata at generation time.
    return len(text) // CHARS_PER_TOKEN


def _units(text: str, max_tokens: int) -> list[tuple[str, str]]:
    """(separator, piece) pairs: paragraphs; an oversized paragraph is split into sentences,
    an oversized sentence (e.g. a long list joined by commas) at word boundaries."""
    out = []
    for para in text.split("\n\n"):
        pieces = [para] if approx_tokens(para) <= max_tokens else SENTENCE_END.split(para)
        for i, piece in enumerate(pieces):
            sep = "\n\n" if i == 0 else " "
            while approx_tokens(piece) > max_tokens:
                cut = piece.rfind(" ", 0, max_tokens * CHARS_PER_TOKEN)
                cut = cut if cut > 0 else max_tokens * CHARS_PER_TOKEN
                out.append((sep, piece[:cut]))
                piece, sep = piece[cut:].lstrip(), " "
            out.append((sep, piece))
    return out


def split_text(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Greedily pack paragraphs into parts of ≤ max_tokens; each new part starts with the last
    ~overlap_tokens of the previous one so a sentence cut at the boundary stays retrievable."""
    if approx_tokens(text) <= max_tokens:
        return [text]
    parts, cur = [], ""
    for sep, piece in _units(text, max_tokens):
        if cur and approx_tokens(cur + sep + piece) > max_tokens:
            parts.append(cur)
            tail = cur[-overlap_tokens * CHARS_PER_TOKEN:]
            cur = (tail[tail.find(" ") + 1:] if " " in tail else tail) + sep + piece
        else:
            cur = cur + sep + piece if cur else piece
    parts.append(cur)
    return parts


def make_chunks(src: dict, sections: list[dict], version_date: str,
                max_tokens: int, overlap_tokens: int) -> list[Chunk]:
    """Turn one document's parsed sections into Chunks; metadata comes from sources.yaml."""
    chunks = []
    for s in sections:
        for part_no, part in enumerate(split_text(s["text"], max_tokens, overlap_tokens)):
            chunks.append(Chunk(
                chunk_id=f"{src['doc_id']}:{s['locator']}#{part_no}",
                doc_id=src["doc_id"], locator=s["locator"], heading=s["heading"], text=part,
                page=s["page"], version_date=version_date, numbering=src["numbering"],
                source_url=src["landing_url"], n_tokens=approx_tokens(s["heading"] + "\n" + part),
            ))
    return chunks


def build_chunks(params: dict) -> list[Chunk]:
    """Parse every source in data/sources.yaml (already downloaded) and chunk it."""
    # Imported here, not at module top: the app imports Chunk from this module, and the parsers
    # need lxml/pdfplumber, which are ingestion-only (requirements-eval.txt, not on Streamlit Cloud).
    from src.ingest.parse_akn import parse_akn
    from src.ingest.parse_report import parse_report
    from src.ingest.parse_rs import parse_rs

    chunks = []
    for src in load_sources():
        path = raw_path(src)
        if src["format"] == "akn_xml":
            sections, version_date = parse_akn(path, expected_date=src["version_date"])
        else:  # PDFs carry no machine-readable version date; sources.yaml is the record
            parse = parse_rs if src["doc_id"] == "RS" else parse_report
            sections, version_date = parse(path), src["version_date"]
        chunks += make_chunks(src, sections, version_date, **params["chunking"])
    return chunks
