from src.ingest.chunk import approx_tokens, make_chunks, split_text

SRC = {"doc_id": "ERL", "numbering": "draft", "landing_url": "https://example.org"}


def test_short_text_is_one_part():
    assert split_text("Kurzer Absatz.", max_tokens=400, overlap_tokens=50) == ["Kurzer Absatz."]


def test_long_text_split_at_paragraphs_with_overlap():
    paras = [f"Absatz {i}. " + "Wort " * 120 for i in range(6)]  # ~150 tokens each
    parts = split_text("\n\n".join(paras), max_tokens=400, overlap_tokens=50)
    assert len(parts) > 1
    assert all(approx_tokens(p) <= 400 + 50 for p in parts)
    assert parts[1].split("\n\n")[0] in parts[0]  # the overlap is the previous part's tail
    assert all("Absatz 5." in p for p in parts[-1:])


def test_oversized_paragraph_without_sentences_still_split():
    parts = split_text("x" * 10 + " y" * 3000, max_tokens=400, overlap_tokens=50)
    assert all(approx_tokens(p) <= 450 for p in parts)


def test_make_chunks_ids_and_metadata():
    sections = [{"locator": "4.3.5", "heading": "Retrozessionen", "text": "Text.", "page": 18}]
    [c] = make_chunks(SRC, sections, version_date="2024-10-31", max_tokens=400, overlap_tokens=50)
    assert c.chunk_id == "ERL:4.3.5#0" and c.ref_key == "ERL:4.3.5"
    assert c.numbering == "draft" and c.version_date == "2024-10-31" and c.page == 18
