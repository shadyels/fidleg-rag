"""Generation (spec §7): sources → prompt → JSON answer → validation. `python -m src.generate "Frage"`.

Validation records problems (unknown status, citations to sources that were not supplied) and
never fixes them: the evaluation must see what the model actually produced.
"""
import hashlib
import json
import logging
import re
import sys
from pathlib import Path

from google.genai import errors

from src.config import ROOT, Settings, load_settings
from src.index import load_index
from src.ingest.chunk import Chunk
from src.llm import generate_json
from src.retrieve import hybrid

STATUSES = ["answered", "not_covered", "clarification_needed", "out_of_scope"]
SCHEMA = {  # mirrors the output format in prompts/system_prompt.md
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": STATUSES},
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "clarifying_options": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "answer", "citations", "clarifying_options"],
}
CITATION_GROUP = re.compile(r"\[\s*S\d+[^\]]*\]")  # [S3], [S2, S5], [S2; S5]
FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def load_prompt(path: Path) -> tuple[str, str, str]:
    """(system instruction, prompt_version, sha256 of the instruction). The leading HTML comment
    holds the version and is not sent to the model."""
    raw = path.read_text(encoding="utf-8")
    comment = re.match(r"\s*<!--(.*?)-->", raw, re.DOTALL)
    version = re.search(r"prompt_version:\s*([\d.]+)", comment.group(1)).group(1)
    text = raw[comment.end():].strip()
    return text, version, hashlib.sha256(text.encode()).hexdigest()


def format_sources(chunks: list[Chunk], question: str) -> str:
    """The user message: numbered <sources> block (spec §7), then the question."""
    blocks = [f"[S{i}] doc={c.doc_id} | locator={c.locator} | version={c.version_date} | "
              f"numbering={c.numbering}\n{c.text}" for i, c in enumerate(chunks, 1)]
    return "<sources>\n" + "\n".join(blocks) + f"\n</sources>\n\nFrage: {question}"


def _list(v) -> list[str]:
    """A JSON-mode answer can still carry null or a wrong type; treat it as empty, never crash."""
    return [str(x) for x in v] if isinstance(v, list) else []


def parse_output(text: str) -> dict | None:
    """JSON from the model, tolerating a ```json fence. None if it is not a JSON object."""
    m = FENCE.match(text.strip())
    try:
        parsed = json.loads(m.group(1) if m else text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def cited_ids(parsed: dict) -> list[str]:
    """Every S# the model cited: the `citations` list first, then the answer's [S…] groups,
    deduped in order. Shared by validate() and the app's Quellen panel."""
    cited = _list(parsed.get("citations"))
    for group in CITATION_GROUP.findall(str(parsed.get("answer") or "")):
        cited += re.findall(r"S\d+", group)
    return list(dict.fromkeys(cited))


def validate(parsed: dict, n_sources: int) -> tuple[bool, list[str]]:
    """(status is allowed, invalid citations): every S# in `citations` and in the answer's
    [S…] groups must be one of S1..S{n_sources}."""
    valid = {f"S{i}" for i in range(1, n_sources + 1)}
    invalid = [c for c in cited_ids(parsed) if c not in valid]
    return parsed.get("status") in STATUSES, invalid


def generate(question: str, sources: list[Chunk], settings: Settings) -> dict:
    """Answer from the given sources. RAG passes the retrieved chunks; R0 passes all chunks."""
    system, version, prompt_hash = load_prompt(ROOT / settings.params["generation"]["prompt_file"])
    out = generate_json(settings, system, format_sources(sources, question), version, SCHEMA)
    parsed = parse_output(out["text"])
    status_valid, invalid = validate(parsed, len(sources)) if parsed else (False, [])
    parsed = parsed or {}
    return {
        "status": parsed.get("status"),
        "answer": str(parsed.get("answer") or ""),
        "citations": _list(parsed.get("citations")),
        "clarifying_options": _list(parsed.get("clarifying_options")),
        "sources": [c.ref_key for c in sources],
        "parse_error": not parsed,
        "status_valid": status_valid,
        "invalid_citations": invalid,
        "raw": out["text"],
        "prompt_version": version,
        "prompt_hash": prompt_hash,
        **{k: v for k, v in out.items() if k != "text"},  # tokens, latency, cache_hit
    }


def main() -> int:
    if len(sys.argv) != 2:
        print('usage: python -m src.generate "Frage"')
        return 2
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    try:
        index = load_index()
    except FileNotFoundError:
        print("data/index/ not found: run `python -m src.ingest` first.")
        return 1
    try:
        hits = hybrid(sys.argv[1], settings.params["retrieval"]["top_k"], index, settings)
        sources = [h.chunk for h in hits]
        r = generate(sys.argv[1], sources, settings)
    except RuntimeError as e:  # missing GOOGLE_API_KEY (raised by llm.client)
        print(e)
        return 1
    except errors.APIError as e:  # e.g. 429 after all retries, or a wrong model ID in .env
        print(f"API error {e.code}: {e.message}")
        return 1
    print(f"\nstatus: {r['status']}" + ("" if r["status_valid"] else "  (INVALID)")
          + ("  (PARSE ERROR)" if r["parse_error"] else ""))
    print(f"\n{r['answer'] or r['raw']}\n")
    for opt in r["clarifying_options"]:
        print(f"  - {opt}")
    refs = {f"S{i}": c.ref_key for i, c in enumerate(sources, 1)}
    for s in dict.fromkeys(r["citations"]):
        print(f"  [{s}] → {refs.get(s, '??')}")
    if r["invalid_citations"]:
        print(f"invalid citations: {', '.join(r['invalid_citations'])}")
    print(f"\ntokens in={r['input_tokens']} out={r['output_tokens']} thoughts={r['thoughts_tokens']} "
          f"latency={r['latency_s']}s cache_hit={r['cache_hit']} prompt={r['prompt_version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
