"""FINMA explanatory report (ERL) and consultation report (ANH), PDF → one section per numbered heading.

Both reports share one layout, told apart by font size: body 10 pt, footnote text 7.6 pt,
footnote markers 6.5 pt superscripts. Headings are "4.3.1.1 Title" at the left margin; the
deepest levels are body-sized, so they are found by their number. Everything before the first
"1 …" heading (title page, table of contents, key points, abbreviations) is skipped.
"""
import re
from collections import Counter
from pathlib import Path

import pdfplumber

from src.ingest.parse_rs import join_lines

HEADING = re.compile(r"^(\d+(?:\.\d+)*) ([A-ZÄÖÜ„].*)$")
FOOTNOTE_START = re.compile(r"^(\d+) (.*)$")
PAGE_FOOTER = re.compile(r"^\d+/\d+$")       # "7/23"
LEFT_MARGIN = 90                             # headings and new footnotes start at x ≈ 85
PARAGRAPH_GAP = 20                           # line pitch is ~13 pt, paragraph gaps ~26 pt


def _size(line: dict) -> float:
    return Counter(round(c["size"], 1) for c in line["chars"]).most_common(1)[0][0]


def parse_report(pdf_path: Path) -> list[dict]:
    """Return [{locator, heading, text, page}] per numbered section, footnotes appended as 'Fn n: …'."""
    sections: list[dict] = []
    footnotes: dict[str, list[str]] = {}
    started = False
    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            markers = [(w["top"], w["text"]) for w in page.filter(lambda o: o.get("size", 10) < 7).extract_words()
                       if w["text"].isdigit()]
            last_fn = None
            # footnote labels are 6.5 pt like the markers, so read < 9 pt and skip lone marker digits
            for line in page.filter(lambda o: o.get("size", 10) < 9).extract_text_lines():
                if PAGE_FOOTER.match(line["text"]) or line["text"].isdigit():
                    continue
                m = FOOTNOTE_START.match(line["text"])
                if m and line["x0"] < LEFT_MARGIN:
                    last_fn = m.group(1)
                    footnotes[last_fn] = [m.group(2)]
                elif last_fn:
                    footnotes[last_fn].append(line["text"])

            prev_top = None
            for line in page.filter(lambda o: o.get("size", 10) >= 9).extract_text_lines(return_chars=True):
                text, size = line["text"], _size(line)
                m = HEADING.match(text)
                if m and line["x0"] < LEFT_MARGIN and ("." in m.group(1) or size >= 12):
                    started = started or (m.group(1) == "1" and size >= 12)
                    if started:
                        sections.append({"locator": m.group(1), "heading": m.group(2), "size": size,
                                         "paras": [], "page": page_no, "fns": []})
                        prev_top = None
                        continue
                if not started:
                    continue
                s = sections[-1]
                if not s["paras"] and line["x0"] > LEFT_MARGIN + 10 and size == s["size"]:
                    s["heading"] = join_lines([s["heading"], text])  # heading wrapped onto an indented line
                    continue
                # prev_top is None at a page top: continue the paragraph (most page breaks fall mid-paragraph)
                if not s["paras"] or (prev_top is not None and line["top"] - prev_top > PARAGRAPH_GAP):
                    s["paras"].append([])
                s["paras"][-1].append(text)
                prev_top = line["top"]
                s["fns"] += [n for top, n in markers if line["top"] - 4 <= top <= line["bottom"]]

    result = []
    for s in sections:
        if not s["paras"]:
            continue  # parent heading directly followed by a sub-heading
        text = "\n\n".join(join_lines(p) for p in s["paras"])
        text = re.sub(r" +([.,;:)])", r"\1", text)  # gap left where a superscript marker was
        for n in dict.fromkeys(s["fns"]):
            if n in footnotes:
                text += f"\n\nFn {n}: {join_lines(footnotes[n])}"
        result.append({"locator": s["locator"], "heading": s["heading"], "text": text, "page": s["page"]})
    return result
