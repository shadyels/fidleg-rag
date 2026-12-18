"""Fedlex Akoma Ntoso XML (FIDLEG, FIDLEV) → one section per article and per annex.

Paragraphs (Abs.) are separated by blank lines so that long articles split at Abs. boundaries;
the article number and title travel with every part as the heading (spec §4.3).
"""
import re
import warnings
from pathlib import Path

from lxml import etree

AKN = "http://docs.oasis-open.org/legaldocml/ns/akn/3.0"
NS = {"a": AKN}
ANNEX_BLOCKS = {"p", "heading", "listIntroduction", "item", "tr"}


INLINE = {"b", "i", "u", "sup", "sub", "inline", "ref", "span"}


def _text(el) -> str:
    """Element text, whitespace (incl. non-breaking spaces) collapsed. Block children are
    separated by a space (itertext() would glue "wenn sie:" + "a. die …"); inline tags are not."""
    def walk(e):
        yield e.text or ""
        for child in e:
            if isinstance(child.tag, str):  # skip comments / processing instructions
                sep = "" if etree.QName(child).localname in INLINE else " "
                yield sep
                yield from walk(child)
                yield sep
            yield child.tail or ""
    return " ".join("".join(walk(el)).split())


def _blocks(el, tags: set[str]) -> list[str]:
    """Top-most descendants whose tag is in `tags`, as text. A `level` number ("1.1") is
    prefixed to the block after it; table rows are joined cell by cell."""
    out, num = [], ""
    for e in el.iter(*(f"{{{AKN}}}{t}" for t in tags | {"num"})):
        if any(etree.QName(a).localname in tags for a in e.iterancestors()):
            continue  # already part of an enclosing block
        name = etree.QName(e).localname
        if name == "num":
            if etree.QName(e.getparent()).localname == "level":
                num = _text(e) + " "
            continue
        text = " | ".join(_text(td) for td in e) if name == "tr" else _text(e)
        if text:
            out.append(num + text)
            num = ""
    return out


def parse_akn(xml_path: Path, expected_date: str | None = None) -> tuple[list[dict], str]:
    """Return ([{locator, heading, text, page}], version_date) for articles then annexes."""
    tree = etree.parse(str(xml_path))
    # footnotes carry amendment history ("Fassung gemäss …"); keep the text that follows them
    etree.strip_elements(tree, f"{{{AKN}}}authorialNote", with_tail=False)
    version_date = tree.find(".//a:FRBRdate[@name='jolux:dateApplicability']", NS).get("date")
    if expected_date and version_date != expected_date:
        warnings.warn(f"{xml_path.name}: dateApplicability {version_date} != sources.yaml {expected_date}")

    sections = []
    for art in tree.iterfind(".//a:body//a:article", NS):
        num = _text(art.find("a:num", NS))                       # "Art. 26"
        heading_el = art.find("a:heading", NS)
        heading = f"{num} {_text(heading_el)}" if heading_el is not None else num
        locator = "Art" + re.sub(r"[^0-9a-z]", "", num.removeprefix("Art."))
        paras = _blocks(art, {"paragraph"}) or [_text(art)]
        sections.append({"locator": locator, "heading": heading, "text": "\n\n".join(paras), "page": None})

    for doc in tree.iterfind(".//a:components/a:component/a:doc[@name='annex']", NS):
        num = _text(doc.find(".//a:preface//a:block", NS))  # "Anhang 9" (FIDLEG: just "Anhang")
        body = doc.find("a:mainBody", NS)
        first_heading = body.find(".//a:heading", NS)
        heading = f"{num} {_text(first_heading)}" if first_heading is not None else num
        sections.append({"locator": num.replace(" ", ""), "heading": heading,
                         "text": "\n\n".join(_blocks(body, ANNEX_BLOCKS)), "page": None})
    return sections, version_date
