#!/usr/bin/env python3
"""A searchable text copy of a large source (the intake skill): `docs/raw/SRC-nnn-<slug>.txt.md` beside the
`.pdf`, `.docx`, `.pptx` or `.xlsx` it is extracted from, so Claude can search it and read only the pages it needs.

    python -I extract_text.py <source> [--out PATH]     # default: <source without its extension>.txt.md

The copy is derived, never an artifact: no front-matter, no ID of its own (the SRC's sidecar lists it as `text:`).
It starts with an outline (each heading with its page or slide range and its lines in the copy), then the text
with a marker where each page, slide or sheet starts: `<!-- page 12 -->`, `<!-- slide 3 -->`, `<!-- sheet 2: Fees -->`.

- `.docx`: word/document.xml read with the standard library. Headings come from the paragraph styles (Heading 1-9,
  Title, or a style with an outline level). Pages come from where Word last laid them out (its rendered page
  breaks) when the file has them, else from explicit page breaks; with neither, everything is page 1 and the
  outline's line ranges are the way in.
- `.pdf`: `pdftotext -layout` when it is installed, else `pypdf` when it can be imported. The outline is the PDF's
  bookmarks (with pypdf), else headings guessed from numbered lines ("3.2 Claim window").
- `.pptx`: one marker per slide; the outline is the slide titles.
- `.xlsx`: one marker per sheet, rows as `a | b | c`; the outline is the sheets.

Exit 0: written (a one-line JSON summary on stdout). Exit 3: this machine can't extract it (a PDF with no extractor,
or no text layer, as in a scan): use the document skill to read it and write the copy yourself in the same format.
Exit 2: not a file type this script reads. Standard library only."""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
SUPPORTED = {".docx", ".pdf", ".pptx", ".xlsx"}
MIN_PDF_CHARS = 20  # fewer than this per page on average: no text layer (a scan)


class CannotExtract(Exception):
    """This machine can't extract the file; the skill falls back to the document skill."""


@dataclass
class Heading:
    level: int
    text: str
    page: int
    line: int  # index into Doc.lines
    starts_page: bool = False  # nothing but the marker before it on its page: the section before ends a page earlier


@dataclass
class Doc:
    unit: str  # page | slide | sheet
    lines: list[str] = field(default_factory=list)
    headings: list[Heading] = field(default_factory=list)
    pages: int = 1
    pages_known: bool = True
    note: str = ""
    _marker_at: int = -1

    def marker(self, n: int, label: str = "") -> None:
        if self.lines and self.lines[-1] != "":
            self.lines.append("")
        self.lines.append(f"<!-- {self.unit} {n}{': ' + label if label else ''} -->")
        self._marker_at = len(self.lines) - 1
        self.pages = max(self.pages, n)

    def heading(self, level: int, text: str, page: int, at: int | None = None, starts: bool | None = None) -> None:
        """A heading on `page` at line `at` (default: the next line written)."""
        text = " ".join(text.split())
        if not text:
            return
        at = len(self.lines) if at is None else at
        if starts is None:
            starts = self._marker_at >= 0 and not any(s.strip() for s in self.lines[self._marker_at + 1 : at])
        self.headings.append(Heading(min(max(level, 1), 9), text, page, at, starts))


def _xml(data: bytes) -> ET.Element:
    if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data[:2000]:
        raise ValueError("document XML declares a DTD; refusing to parse it")
    return ET.fromstring(data)


# ---- .docx --------------------------------------------------------------------------------------------------------

def _docx_heading_styles(z: zipfile.ZipFile) -> dict[str, int]:
    """styleId -> heading level, from styles.xml (names such as "heading 2", "Title", or an outline level)."""
    levels: dict[str, int] = {}
    try:
        root = _xml(z.read("word/styles.xml"))
    except (KeyError, ET.ParseError):
        return levels  # no or unreadable styles: built-in Heading1… style ids still count (_docx_level)
    for style in root.iter(f"{{{W}}}style"):
        sid = style.get(f"{{{W}}}styleId") or ""
        name_el = style.find(f"{{{W}}}name")
        name = (name_el.get(f"{{{W}}}val") if name_el is not None else "") or ""
        outline = style.find(f"{{{W}}}pPr/{{{W}}}outlineLvl")
        m = re.fullmatch(r"heading\s*(\d)", name.strip(), re.I) or re.fullmatch(r"Heading(\d)", sid)
        if m:
            levels[sid] = int(m.group(1))
        elif name.strip().lower() == "title" or sid == "Title":
            levels[sid] = 1
        elif outline is not None and (outline.get(f"{{{W}}}val") or "").isdigit():
            level = int(outline.get(f"{{{W}}}val") or 9) + 1
            if level <= 9:
                levels[sid] = level
    return levels


def _docx_level(p: ET.Element, styles: dict[str, int]) -> int:
    ppr = p.find(f"{{{W}}}pPr")
    if ppr is None:
        return 0
    outline = ppr.find(f"{{{W}}}outlineLvl")
    if outline is not None and (outline.get(f"{{{W}}}val") or "").isdigit() and int(outline.get(f"{{{W}}}val")) < 9:
        return int(outline.get(f"{{{W}}}val")) + 1
    style = ppr.find(f"{{{W}}}pStyle")
    sid = style.get(f"{{{W}}}val") if style is not None else ""
    if sid in styles:
        return styles[sid]
    m = re.fullmatch(r"Heading(\d)", sid or "")
    return int(m.group(1)) if m else 0


def read_docx(path: Path) -> Doc:
    with zipfile.ZipFile(path) as z:
        styles = _docx_heading_styles(z)
        root = _xml(z.read("word/document.xml"))
    body = root.find(f"{{{W}}}body")
    if body is None:
        return Doc("page")
    rendered = any(True for _ in body.iter(f"{{{W}}}lastRenderedPageBreak"))
    doc = Doc("page", note="pages as Word last laid them out" if rendered else "pages from explicit page breaks")
    page = 1
    doc.marker(1)

    def new_page() -> None:
        nonlocal page
        page += 1
        doc.marker(page)

    def segments(p: ET.Element, cell: bool = False) -> list[str]:
        """The paragraph's text, split where a page starts inside it (never inside a table cell): one segment
        per page it runs over, so a trailing page break leaves an empty last segment."""
        parts: list[list[str]] = [[]]
        ppr = p.find(f"{{{W}}}pPr")
        if not rendered and not cell and ppr is not None:
            before = ppr.find(f"{{{W}}}pageBreakBefore")
            if before is not None and (before.get(f"{{{W}}}val") or "true") not in ("0", "false"):
                parts.insert(0, [])
        for el in p.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "t":  # not w:delText: deleted text in tracked changes
                parts[-1].append(el.text or "")
            elif tag == "tab":
                parts[-1].append("\t")
            elif tag == "br" and el.get(f"{{{W}}}type") != "page":
                parts[-1].append("\n")
            elif not cell and ((tag == "br" and not rendered) or (tag == "lastRenderedPageBreak" and rendered)):
                if tag == "lastRenderedPageBreak" or el.get(f"{{{W}}}type") == "page":
                    parts.append([])
        return ["".join(seg).strip() for seg in parts]

    for child in body:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            level = _docx_level(child, styles)
            segs = segments(child)
            first = next((j for j, s in enumerate(segs) if s), -1)
            for i, text in enumerate(segs):
                if i:
                    new_page()
                if not text:
                    continue
                if level and i == first:
                    doc.heading(level, text, page)
                    doc.lines.append("#" * min(level, 6) + " " + " ".join(text.split()))
                else:
                    doc.lines.append(text)
        elif tag == "tbl":
            for row in child.iter(f"{{{W}}}tr"):
                # a page that starts inside a row starts before it (a row split across pages stays on the first)
                breaks = (sum(1 for _ in row.iter(f"{{{W}}}lastRenderedPageBreak")) if rendered else
                          sum(1 for b in row.iter(f"{{{W}}}br") if b.get(f"{{{W}}}type") == "page"))  # fmt: skip
                for _ in range(breaks):
                    new_page()
                cells = []
                for tc in row.findall(f"{{{W}}}tc"):
                    cells.append(" ".join(" ".join(segments(p, cell=True)) for p in tc.iter(f"{{{W}}}p")).strip())
                if any(cells):
                    doc.lines.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    doc.pages_known = page > 1
    return doc


# ---- .pptx --------------------------------------------------------------------------------------------------------

def read_pptx(path: Path) -> Doc:
    doc = Doc("slide", note="one marker per slide")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        order: list[str] = []
        if "ppt/presentation.xml" in names and "ppt/_rels/presentation.xml.rels" in names:
            rels = {r.get("Id"): r.get("Target", "") for r in _xml(z.read("ppt/_rels/presentation.xml.rels"))}
            for sid in _xml(z.read("ppt/presentation.xml")).iter(f"{{{P}}}sldId"):
                target = rels.get(sid.get(f"{{{R}}}id"), "").lstrip("/")
                order.append(target if target.startswith("ppt/") else f"ppt/{target}")
        if not order:
            order = sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                           key=lambda n: int(re.findall(r"\d+", n)[-1]))  # fmt: skip
        for n, name in enumerate(order, 1):
            doc.marker(n)
            at = len(doc.lines) - 1
            title = ""
            for sp in _xml(z.read(name)).iter(f"{{{P}}}sp"):
                ph = sp.find(f"{{{P}}}nvSpPr/{{{P}}}nvPr/{{{P}}}ph")
                paras = ["".join(t.text or "" for t in para.iter(f"{{{A}}}t")).strip()
                         for para in sp.iter(f"{{{A}}}p")]  # fmt: skip
                text = "\n".join(p for p in paras if p)
                if not text:
                    continue
                if ph is not None and ph.get("type") in ("title", "ctrTitle") and not title:
                    title = " ".join(text.split())
                    doc.heading(1, title, n, starts=True)
                    doc.lines.append(f"# {title}")
                else:
                    doc.lines.append(text)
            folder, _, base = name.rpartition("/")
            rels_name = f"{folder}/_rels/{base}.rels"
            if rels_name in names:  # the speaker notes, through the slide's own relationships
                for rel in _xml(z.read(rels_name)):
                    if not rel.get("Type", "").endswith("/notesSlide"):
                        continue
                    target = rel.get("Target", "")
                    notes = target.lstrip("/") if target.startswith("/") else f"ppt/{target.replace('../', '')}"
                    if notes not in names:
                        continue
                    said = " ".join(" ".join(t.text or "" for t in _xml(z.read(notes)).iter(f"{{{A}}}t")).split())
                    if said and not said.isdigit():
                        doc.lines.append(f"Notes: {said}")
            if not title:
                doc.heading(1, f"Slide {n} (no title)", n, at=at, starts=True)
    return doc


# ---- .xlsx --------------------------------------------------------------------------------------------------------

def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]*", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return max(n - 1, 0)


def read_xlsx(path: Path) -> Doc:
    doc = Doc("sheet", note="one marker per sheet")
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in _xml(z.read("xl/sharedStrings.xml")).findall(f"{{{M}}}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{M}}}t")))
        rels = {r.get("Id"): r.get("Target", "") for r in _xml(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = _xml(z.read("xl/workbook.xml")).findall(f"{{{M}}}sheets/{{{M}}}sheet")
        for n, sheet in enumerate(sheets, 1):
            name = sheet.get("name") or f"Sheet{n}"
            doc.marker(n, name)
            doc.heading(1, name, n)
            target = rels.get(sheet.get(f"{{{R}}}id"), "").lstrip("/")
            target = target if target.startswith("xl/") else f"xl/{target}"
            if target not in z.namelist():
                continue
            for row in _xml(z.read(target)).iter(f"{{{M}}}row"):
                values: dict[int, str] = {}
                for c in row.findall(f"{{{M}}}c"):
                    kind, v = c.get("t"), c.find(f"{{{M}}}v")
                    if kind == "inlineStr":
                        text = "".join(t.text or "" for t in c.iter(f"{{{M}}}t"))
                    elif v is None:
                        continue
                    elif kind == "s":
                        text = shared[int(v.text or 0)]
                    elif kind == "b":
                        text = "TRUE" if v.text == "1" else "FALSE"
                    else:
                        text = v.text or ""
                    values[_col(c.get("r", "A"))] = " ".join(text.split()).replace("|", "/")
                if any(values.values()):
                    doc.lines.append("| " + " | ".join(values.get(i, "") for i in range(max(values) + 1)) + " |")
    return doc


# ---- .pdf ---------------------------------------------------------------------------------------------------------

NUMBERED = re.compile(r"^\s{0,6}((?:\d{1,2}\.){0,3}\d{1,2})\.?\s{1,4}([A-Z][^\n]{2,80})$")


def guessed_heading(line: str) -> tuple[int, str] | None:
    """A numbered line that reads like a heading: "3.2 Claim window", not a sentence, a list item or a TOC line."""
    m = NUMBERED.match(line)
    if not m:
        return None
    title = m.group(2).strip()
    if (re.search(r"\.{3,}|\s\d+$", title) or title.endswith((".", ",", ";", ":")) or len(title.split()) > 10
            or "  " in title):  # fmt: skip
        return None
    return m.group(1).count(".") + 1, f"{m.group(1)} {title}"


def pdf_pages() -> tuple[str, object]:
    """Which PDF extractor this machine has: ("pdftotext", path), ("pypdf", module) or raises CannotExtract."""
    exe = shutil.which("pdftotext")
    if exe:
        return "pdftotext", exe
    try:
        return "pypdf", importlib.import_module("pypdf")
    except ImportError:
        raise CannotExtract(
            "no PDF text extractor here (pdftotext isn't installed and pypdf can't be imported)"
        ) from None


def _bookmarks(pypdf: object, path: Path) -> list[tuple[int, str, int]]:
    """(level, title, page) from the PDF's outline; [] when it has none or pypdf can't read it."""
    try:
        reader = pypdf.PdfReader(str(path))  # type: ignore[attr-defined]
        found: list[tuple[int, str, int]] = []

        def walk(items: list, level: int) -> None:
            for item in items:
                if isinstance(item, list):
                    walk(item, level + 1)
                else:
                    found.append((level, str(item.title), reader.get_destination_page_number(item) + 1))

        walk(reader.outline, 1)
        return found
    except Exception:  # a broken or missing outline isn't fatal: guess from numbered lines instead
        return []


def read_pdf(path: Path) -> Doc:
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # its repair warnings ("incorrect startxref") aren't ours
    how, tool = pdf_pages()
    if how == "pdftotext":
        out = subprocess.run([str(tool), "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True,
                             timeout=600, check=False)  # fmt: skip
        if out.returncode != 0:
            raise CannotExtract(f"pdftotext failed: {out.stderr.decode('utf-8', 'replace').strip()[:300]}")
        pages = out.stdout.decode("utf-8", "replace").split("\f")
        if pages and not pages[-1].strip():
            pages = pages[:-1]
    else:
        reader = tool.PdfReader(str(path))  # type: ignore[attr-defined]
        pages = [(page.extract_text() or "") for page in reader.pages]
    if not pages or sum(len(p.strip()) for p in pages) < MIN_PDF_CHARS * len(pages):
        raise CannotExtract("the PDF has (almost) no text layer, as in a scan: it needs OCR")
    doc = Doc("page", note=f"text from {how}")
    marks: list[tuple[int, str, int]] = []
    try:
        marks = _bookmarks(importlib.import_module("pypdf"), path)
    except ImportError:
        pass
    for n, text in enumerate(pages, 1):
        doc.marker(n)
        for level, title, page in marks:
            if page == n:  # where on the page a bookmark points isn't known: its range includes this page
                doc.heading(level, title, n, starts=False)
        for line in text.strip("\n").splitlines():
            found = None if marks else guessed_heading(line)
            if found:
                doc.heading(found[0], found[1], n)
            doc.lines.append(line.rstrip())
    if marks:
        doc.note += ", outline from the PDF's bookmarks"
    elif doc.headings:
        doc.note += ", outline guessed from numbered headings"
    return doc


# ---- the copy -----------------------------------------------------------------------------------------------------

READERS = {".docx": read_docx, ".pptx": read_pptx, ".xlsx": read_xlsx, ".pdf": read_pdf}


def render(doc: Doc, source: Path) -> str:
    """The outline, then the text. Each outline entry: the heading, its page range (to the page where the next
    heading of the same or a higher level starts), and its lines in this file, for Read with offset and limit."""
    unit = {"page": ("p.", "pp."), "slide": ("slide", "slides"), "sheet": ("sheet", "sheets")}[doc.unit]
    head = [
        f"<!-- Searchable text copy of {source.name}, made by extract_text.py at intake ({doc.note}). Derived from "
        "the source: no ID of its own; the source's .meta.yaml lists it as `text:`. Cite the source and its pages. -->",
        "",
        "## Outline",
        "",
    ]
    outline_len = len(doc.headings) or 1
    first_text_line = len(head) + outline_len + 4  # outline, blank, "## Text", blank: 1-based line of lines[0]
    entries = []
    for i, h in enumerate(doc.headings):
        nxt = next((o for o in doc.headings[i + 1 :] if o.level <= h.level), None)
        end_page = max(h.page, (nxt.page - 1 if nxt.starts_page else nxt.page) if nxt else doc.pages)
        end_line = (nxt.line if nxt else len(doc.lines)) - 1
        span = f"{unit[0]} {h.page}" if end_page <= h.page else f"{unit[1]} {h.page}–{end_page}"
        where = span if doc.pages_known or doc.unit != "page" else "no page breaks in the file"
        lines = f"lines {first_text_line + h.line}–{first_text_line + max(end_line, h.line)}"
        entries.append(f"{'  ' * (h.level - 1)}- {h.text} ({where}; {lines})")
    if not entries:
        entries = [f"- (no headings found; {doc.pages} {doc.unit}{'s' if doc.pages != 1 else ''})"]
    body = ["", "## Text", ""] + doc.lines
    return "\n".join(head + entries + body).rstrip() + "\n"


def default_out(source: Path) -> Path:
    return source.with_name(source.stem + ".txt.md")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", type=Path, help="default: <source without its extension>.txt.md")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    source: Path = args.source
    suffix = source.suffix.lower()
    if suffix not in SUPPORTED:
        print(f"not a .pdf, .docx, .pptx or .xlsx: {source.name}; Claude can search it as it is", file=sys.stderr)
        return 2
    if not source.is_file():
        print(f"no such file: {source}", file=sys.stderr)
        return 2
    try:
        doc = READERS[suffix](source)
    except CannotExtract as exc:
        print(f"can't extract {source.name}: {exc}. Read it with the document skill and write "
              f"{(args.out or default_out(source)).name} yourself, in the same format.", file=sys.stderr)  # fmt: skip
        return 3
    except (zipfile.BadZipFile, KeyError, ValueError, ET.ParseError) as exc:
        print(f"can't read {source.name} ({exc}). Read it with the document skill and write "
              f"{(args.out or default_out(source)).name} yourself, in the same format.", file=sys.stderr)  # fmt: skip
        return 3
    out = args.out or default_out(source)
    out.write_text(render(doc, source), encoding="utf-8", newline="\n")
    print(json.dumps({"text": out.name, doc.unit + "s": doc.pages, "headings": len(doc.headings),
                      "pages_known": doc.pages_known, "note": doc.note}))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
