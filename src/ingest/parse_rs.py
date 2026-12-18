"""FINMA circular 2025/2 (PDF) → one section per margin number (Rz), plus a cover section.

Why coordinates instead of plain text: pdfplumber puts each margin number at the end of the
*first* line of its paragraph (pdftotext puts it on its own line *after* the paragraph), and a
body line can end in a number too ("(Art. 3"). The margin numbers are a separate column
(x ≈ 530, 7.6 pt), so we read them by position and match them to body lines by height.
"""
import re
from collections import Counter
from pathlib import Path

import pdfplumber

BODY = (0, 0, 500, 780)     # left of the margin-number column, above the "n/6" footer
MARGIN_X = 500
BODY_SIZE = 10.0            # body text; section headings are 12 pt, "(Art. …)" references 9 pt
SUBHEADING = re.compile(r"^[a-z]\) ")  # "a) Information über …" is body-sized, so match by pattern
LEVELS = [re.compile(r"^[IVX]+\. "), re.compile(r"^[A-Z]\. "), SUBHEADING]
KEEP_HYPHEN_BEFORE = {"und", "oder", "bzw."}  # "Gegenpartei- und Marktrisiko"


def join_lines(lines: list[str]) -> str:
    """Re-flow PDF lines: undo end-of-line hyphenation, keep bullets on their own line."""
    text = ""
    for line in lines:
        first_word = line.split(" ", 1)[0]
        if text.endswith("-") and line[:1].islower() and first_word not in KEEP_HYPHEN_BEFORE:
            text = text[:-1] + line
        elif line.startswith("•") and text:
            text += "\n" + line
        else:
            text += (" " if text else "") + line
    return text


def _cover(page) -> dict:
    """Title, adoption date, entry into force, legal bases; drops the addressee grid and address."""
    lines = []
    for line in page.extract_text().splitlines():
        if line.startswith("Adressaten"):
            break
        lines.append(line)
    return {"locator": "cover", "heading": "Deckblatt", "text": join_lines(lines), "page": 1}


def parse_rs(pdf_path: Path) -> list[dict]:
    """Return [{locator, heading, text, page}] for the cover and Rz 1–31, in document order."""
    with pdfplumber.open(pdf_path) as pdf:
        sections = [_cover(pdf.pages[0])]
        titles: list[str] = []       # current heading path, e.g. ["IV. …", "A. …", "a) …"]
        current: dict | None = None  # the Rz being collected
        for page_no, page in enumerate(pdf.pages[2:], start=3):  # page 2 = table of contents
            margin = [(w["top"], w["text"]) for w in page.extract_words()
                      if w["x0"] > MARGIN_X and w["text"].isdigit()]
            for line in page.crop(BODY).extract_text_lines(return_chars=True):
                text = line["text"]
                size = Counter(round(c["size"], 1) for c in line["chars"]).most_common(1)[0][0]
                rz = next((n for top, n in margin if abs(top - line["top"]) < 4), None)
                if rz is None and (size != BODY_SIZE or SUBHEADING.match(text)):
                    if text.startswith("(Art."):
                        continue  # legal-basis line under a heading; not part of any Rz
                    level = next((i for i, rx in enumerate(LEVELS) if rx.match(text)), None)
                    if level is None:
                        titles[-1] += " " + text  # heading wrapped onto a second line
                    else:
                        titles = titles[:level] + [text]
                    current = None
                    continue
                if rz is not None:
                    current = {"locator": f"Rz{rz}", "heading": titles[-1], "lines": [], "page": page_no}
                    sections.append(current)
                current["lines"].append(text)

    lead = None  # last non-bullet Rz: the lead-in sentence that bullets continue
    for s in sections[1:]:
        s["text"] = join_lines(s.pop("lines"))
        if s["text"].startswith("•"):
            s["text"] = f"Kontext: Rz {lead['locator'][2:]} – {lead['text']}\n{s['text']}"
        else:
            lead = s
    return sections
