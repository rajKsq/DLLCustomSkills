#!/usr/bin/env python3
"""xlsx_lite: write real Excel workbooks (.xlsx) with the Python standard library only (zipfile + XML).

People's machines have no extra packages, so the skills that give the BA an Excel companion (the capability and
permission matrices, and any other skill that wants one) write it with this. What it does:

- several sheets, a cover "Read me" sheet (`readme_sheet`), and the dropdown lists on a hidden "Lists" sheet (the
  BA artifact standard, §8; `Workbook(lists_sheet=False)` puts short lists inline instead);
- a styled header row (fill, bold, white text), a frozen header (and first columns), an auto-filter, column widths
  (given or measured), wrapped text, optional row banding, merged cells, borders;
- dropdown data validation per column (a list), strict or warning-only;
- colour by value ("Phase 1" green, "GAP" amber, "BLOCKED" red): the cell is styled for its value when written, and
  a conditional-format rule recolours it when someone changes the value in Excel;
- real dates and numbers, formulas with a cached value (recalculated when the file opens), document properties,
  landscape fit-to-width printing with the header repeated on every page.

The files open cleanly in Excel, LibreOffice and openpyxl, and the bytes are the same for the same input (fixed zip
timestamps), so a rebuilt workbook only differs where its content does.

    from xlsx_lite import Workbook, readme_sheet
    wb = Workbook(title="Capability matrix", author="K-Accelerate")
    readme_sheet(wb, "Capability matrix – CAP-001", facts=[("Template", "scope-matrix")],
                 legend=[("Phase 1", "good", "built in phase 1")])
    ws = wb.sheet("Matrix", tab_color="1F4E79")
    ws.table(["ID", "Feature", "Phase"], rows, dropdowns={"Phase": ["1", "2", "out", "tbd"]},
             tones={"Phase": {"1": "good", "tbd": "warn"}}, freeze_cols=2)
    wb.save("CAP-001.xlsx")

Command line (a workbook from a JSON spec, for a skill that has no Python of its own):

    python3 xlsx_lite.py from-json spec.json out.xlsx
    python3 xlsx_lite.py demo out.xlsx

The spec: {"title", "author", "readme": {"title", "subtitle", "facts": [[label, value]], "sections":
[[heading, [line, …]]], "legend": [[label, tone, meaning]]}, "sheets": [{"name", "headers", "rows", "widths":
{header: n}, "dropdowns": {header: [options]}, "tones": {header: {value: tone}}, "freeze_cols": n, "band": bool,
"tab_color": "RRGGBB"}]}. Tones: good, strong, warn, bad, info, muted, accent, neutral.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import sys
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

try:  # the companion's built-from mark (ks-ba/scripts/built_from.py, beside this file)
    import built_from as _bf
except ImportError:  # loaded by path (the tests): its folder isn't on sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import built_from as _bf

__all__ = ["Workbook", "Sheet", "Style", "Formula", "TONES", "readme_sheet", "col_letter", "cell_ref",
           "MAX_SHEET_NAME"]

# ---- palette -----------------------------------------------------------------------------------------------------

NAVY = "1F3A5F"      # the BA artifact standard's header navy (ks-ba references/ba-artifact-standard.md §8)
HEADER = "1F3A5F"
WHITE = "FFFFFF"
BAND = "F5F7FA"
GRID = "CBD2D9"
INK = "1F2937"
SUBTLE = "6B7280"

# A tone is a (fill, text colour) pair: the Office "good / neutral / bad" family, plus a few more.
TONES: dict[str, tuple[str, str]] = {
    "good": ("C6EFCE", "006100"),     # agreed, allowed, phase 1
    "strong": ("A9D08E", "375623"),   # a stronger green
    "warn": ("FFEB9C", "9C5700"),     # gap, to confirm, with approval
    "bad": ("FFC7CE", "9C0006"),      # blocked, conflict
    "info": ("DDEBF7", "1F4E79"),     # phase 2, in review, read only
    "muted": ("EDEDED", "595959"),    # out of scope, not allowed, dropped
    "accent": ("E4DFEC", "5B3A87"),   # own records only, a later phase
    "neutral": ("FFF2CC", "7F6000"),  # tbd
}

MAX_SHEET_NAME = 31
MAX_CELL_TEXT = 32767
_BAD_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")  # and lone surrogates
_EPOCH = dt.date(1899, 12, 30)
_ZIP_TIME = (2020, 1, 1, 0, 0, 0)

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _x(text: Any) -> str:
    """Escape text for XML content and attributes, dropping characters XML can't hold."""
    s = _ILLEGAL_XML.sub("", str(text))
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def _rgb(colour: str) -> str:
    c = colour.lstrip("#").upper()
    if not re.fullmatch(r"[0-9A-F]{6}|[0-9A-F]{8}", c):
        raise ValueError(f"{colour!r} isn't a colour (RRGGBB)")
    return c if len(c) == 8 else "FF" + c


def col_letter(n: int) -> str:
    """1 → A, 26 → Z, 27 → AA."""
    if n < 1:
        raise ValueError("columns start at 1")
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def cell_ref(row: int, col: int, absolute: bool = False) -> str:
    if row < 1:
        raise ValueError("rows start at 1")
    d = "$" if absolute else ""
    return f"{d}{col_letter(col)}{d}{row}"


def _range(r1: int, c1: int, r2: int, c2: int) -> str:
    a, b = cell_ref(r1, c1), cell_ref(r2, c2)
    return a if a == b else f"{a}:{b}"


def _quote_sheet(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


# ---- styles ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Style:
    """How a cell looks. Workbooks register each distinct style once."""
    bold: bool = False
    italic: bool = False
    size: float = 11
    color: str | None = None        # text colour, RRGGBB
    fill: str | None = None         # background, RRGGBB
    wrap: bool = False
    halign: str | None = None       # left | center | right
    valign: str = "top"             # top | center | bottom
    border: str | None = None       # None | "thin" (all sides) | "bottom" (a heading rule)
    num_fmt: str | None = None      # e.g. "yyyy-mm-dd", "0", "0%"
    indent: int = 0
    font: str = "Calibri"

    def but(self, **changes: Any) -> "Style":
        return replace(self, **changes)


BODY = Style(wrap=True, border="thin")
HEAD = Style(bold=True, color=WHITE, fill=HEADER, wrap=True, valign="center", border="thin")
DATE_FMT = "yyyy-mm-dd"


@dataclass(frozen=True)
class Formula:
    """A formula (without the leading "=") and the value to show until the workbook recalculates."""
    expr: str
    cached: Any = None


class _Registry:
    """styles.xml: fonts, fills, borders, number formats and the cell formats (cellXfs) that combine them."""

    def __init__(self) -> None:
        self.fonts: list[tuple] = [("Calibri", 11.0, False, False, None)]
        self.fills: list[str | None] = [None, "gray125"]
        self.borders: list[str | None] = [None]
        self.num_fmts: dict[str, int] = {}
        self.xfs: list[tuple] = [(0, 0, 0, 0, None)]
        self._xf_index: dict[Style, int] = {}
        self.dxfs: list[tuple[str, str]] = []
        self._dxf_index: dict[tuple[str, str], int] = {}

    def _add(self, items: list, key: Any) -> int:
        if key not in items:
            items.append(key)
        return items.index(key)

    def xf(self, style: Style | None) -> int:
        if style is None:
            return 0
        if style in self._xf_index:
            return self._xf_index[style]
        font = self._add(self.fonts, (style.font, float(style.size), style.bold, style.italic,
                                      _rgb(style.color) if style.color else None))
        fill = self._add(self.fills, _rgb(style.fill) if style.fill else None) if style.fill else 0
        border = self._add(self.borders, style.border) if style.border else 0
        fmt = 0
        if style.num_fmt:
            builtin = {"0": 1, "0.00": 2, "#,##0": 3, "#,##0.00": 4, "0%": 9, "0.00%": 10}
            fmt = builtin.get(style.num_fmt) or self.num_fmts.setdefault(style.num_fmt, 164 + len(self.num_fmts))
        align = (style.halign, style.valign, style.wrap, style.indent)
        self.xfs.append((fmt, font, fill, border, align))
        self._xf_index[style] = len(self.xfs) - 1
        return self._xf_index[style]

    def dxf(self, tone: str) -> int:
        fill, text = TONES[tone]
        key = (fill, text)
        if key not in self._dxf_index:
            self.dxfs.append(key)
            self._dxf_index[key] = len(self.dxfs) - 1
        return self._dxf_index[key]

    def xml(self) -> str:
        out = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<styleSheet xmlns="{NS_MAIN}">']
        if self.num_fmts:
            out.append(f'<numFmts count="{len(self.num_fmts)}">')
            out += [f'<numFmt numFmtId="{i}" formatCode="{_x(code)}"/>' for code, i in self.num_fmts.items()]
            out.append("</numFmts>")
        out.append(f'<fonts count="{len(self.fonts)}">')
        for name, size, bold, italic, colour in self.fonts:
            out.append("<font>" + ("<b/>" if bold else "") + ("<i/>" if italic else "")
                       + f'<sz val="{size:g}"/>' + (f'<color rgb="{colour}"/>' if colour else "")
                       + f'<name val="{_x(name)}"/><family val="2"/></font>')
        out.append("</fonts>")
        out.append(f'<fills count="{len(self.fills)}">')
        for fill in self.fills:
            if fill is None:
                out.append('<fill><patternFill patternType="none"/></fill>')
            elif fill == "gray125":
                out.append('<fill><patternFill patternType="gray125"/></fill>')
            else:
                out.append(f'<fill><patternFill patternType="solid"><fgColor rgb="{fill}"/>'
                           f'<bgColor indexed="64"/></patternFill></fill>')
        out.append("</fills>")
        out.append(f'<borders count="{len(self.borders)}">')
        grid = f'<color rgb="{_rgb(GRID)}"/>'
        for b in self.borders:
            if b == "thin":
                side = f'style="thin">{grid}'
                out.append(f"<border><left {side}</left><right {side}</right><top {side}</top>"
                           f"<bottom {side}</bottom><diagonal/></border>")
            elif b == "bottom":
                out.append(f'<border><left/><right/><top/><bottom style="medium"><color rgb="{_rgb(HEADER)}"/>'
                           f"</bottom><diagonal/></border>")
            else:
                out.append("<border><left/><right/><top/><bottom/><diagonal/></border>")
        out.append("</borders>")
        out.append('<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>')
        out.append(f'<cellXfs count="{len(self.xfs)}">')
        for fmt, font, fill, border, align in self.xfs:
            attrs = f'numFmtId="{fmt}" fontId="{font}" fillId="{fill}" borderId="{border}" xfId="0"'
            attrs += (' applyNumberFormat="1"' if fmt else "") + (' applyFont="1"' if font else "")
            attrs += (' applyFill="1"' if fill else "") + (' applyBorder="1"' if border else "")
            if align is None:
                out.append(f"<xf {attrs}/>")
                continue
            halign, valign, wrap, indent = align
            a = (f' horizontal="{halign}"' if halign else "") + (f' vertical="{valign}"' if valign else "")
            a += (' wrapText="1"' if wrap else "") + (f' indent="{indent}"' if indent else "")
            out.append(f'<xf {attrs} applyAlignment="1"><alignment{a}/></xf>')
        out.append("</cellXfs>")
        out.append('<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>')
        out.append(f'<dxfs count="{len(self.dxfs)}">')
        for fill, text in self.dxfs:
            out.append(f'<dxf><font><color rgb="{_rgb(text)}"/></font><fill><patternFill patternType="solid">'
                       f'<fgColor rgb="{_rgb(fill)}"/><bgColor rgb="{_rgb(fill)}"/></patternFill></fill></dxf>')
        out.append("</dxfs>")
        out.append('<tableStyles count="0" defaultTableStyle="TableStyleMedium2" '
                   'defaultPivotStyle="PivotStyleLight16"/></styleSheet>')
        return "".join(out)


# ---- sheets ------------------------------------------------------------------------------------------------------

@dataclass
class TableInfo:
    """Where `Sheet.table` put things: header row, first and last data row, and each header's column."""
    header_row: int
    first_row: int
    last_row: int
    columns: dict[str, int]
    first_col: int
    last_col: int

    def col(self, header: str) -> int:
        return self.columns[header]

    def data_range(self, header: str, absolute: bool = True) -> str:
        c = self.columns[header]
        last = max(self.last_row, self.first_row)
        return f"{cell_ref(self.first_row, c, absolute)}:{cell_ref(last, c, absolute)}"


class Sheet:
    def __init__(self, wb: "Workbook", name: str, tab_color: str | None = None, hidden: bool = False,
                 gridlines: bool = True) -> None:
        self.wb = wb
        self.name = name
        self.tab_color = tab_color
        self.hidden = hidden
        self.gridlines = gridlines
        self.cells: dict[tuple[int, int], tuple[Any, Style | None]] = {}
        self.widths: dict[int, float] = {}
        self.heights: dict[int, float] = {}
        self.merges: list[str] = []
        self.frozen: tuple[int, int] = (0, 0)
        self.filter_ref: str | None = None
        self.validations: list[dict] = []
        self.conditional: list[tuple[str, str, str]] = []   # (sqref, value, tone)
        self.print_title_rows: tuple[int, int] | None = None
        self.landscape = True

    # -- cells
    def cell(self, row: int, col: int, value: Any = None, style: Style | None = None) -> None:
        if row < 1 or col < 1:
            raise ValueError("rows and columns start at 1")
        if row > 1048576 or col > 16384:
            raise ValueError("outside Excel's grid")
        self.cells[(row, col)] = (value, style)

    def row(self, row: int, values: Iterable[Any], style: Style | None = None, start_col: int = 1) -> None:
        for i, v in enumerate(values):
            self.cell(row, start_col + i, v, style)

    def value(self, row: int, col: int) -> Any:
        return self.cells.get((row, col), (None, None))[0]

    def merge(self, r1: int, c1: int, r2: int, c2: int) -> None:
        if (r1, c1) == (r2, c2):
            return
        new = (min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2))
        for ref in self.merges:
            a, b = ref.split(":")
            o = (*_parse_ref(a), *_parse_ref(b))
            if not (new[2] < o[0] or new[0] > o[2] or new[3] < o[1] or new[1] > o[3]):
                raise ValueError(f"merge {_range(*new)} overlaps {ref}")
        self.merges.append(_range(*new))

    def width(self, col: int, width: float) -> None:
        self.widths[col] = max(1.0, min(255.0, float(width)))

    def height(self, row: int, height: float) -> None:
        self.heights[row] = max(1.0, min(409.0, float(height)))

    def freeze(self, rows: int = 1, cols: int = 0) -> None:
        self.frozen = (max(0, rows), max(0, cols))

    def autofilter(self, r1: int, c1: int, r2: int, c2: int) -> None:
        self.filter_ref = _range(r1, c1, max(r1, r2), c2)

    def dropdown(self, r1: int, c1: int, r2: int, c2: int, options: Sequence[str], strict: bool = True,
                 prompt: str | None = None) -> None:
        """A list dropdown on a range. Short lists go inline; long ones (or ones with commas) on the hidden
        Lists sheet. strict: anything else is refused; otherwise Excel only warns."""
        opts = [str(o) for o in options if str(o).strip()]
        if not opts:
            raise ValueError("a dropdown needs at least one option")
        inline = ",".join(opts)
        if not self.wb.lists_sheet and len(inline) <= 250 and not any("," in o or '"' in o for o in opts):
            formula = f'"{inline}"'
        else:
            formula = self.wb._list_range(opts)
        self.validations.append({"sqref": _range(r1, c1, r2, c2), "formula": formula, "strict": strict,
                                 "prompt": prompt})

    def highlight(self, r1: int, c1: int, r2: int, c2: int, value: str, tone: str) -> None:
        """Colour cells in the range whose value equals `value` (live: recolours when the value changes)."""
        if tone not in TONES:
            raise ValueError(f"unknown tone {tone!r}; use one of {sorted(TONES)}")
        self.wb.styles.dxf(tone)
        self.conditional.append((_range(r1, c1, r2, c2), str(value), tone))

    # -- a whole table
    def table(self, headers: Sequence[str], rows: Iterable[Sequence[Any]], start_row: int = 1, start_col: int = 1,
              widths: Mapping[str, float] | None = None, wrap: bool = True, band: bool = True,
              freeze: bool = True, freeze_cols: int = 0, filter: bool = True,
              dropdowns: Mapping[str, Sequence[str]] | None = None, strict: Mapping[str, bool] | None = None,
              tones: Mapping[str, Mapping[str, str]] | None = None, spare_rows: int = 200,
              header_style: Style | None = None, min_width: float = 8, max_width: float = 50,
              centre: Iterable[str] = (), date_format: str = DATE_FMT, bold_cols: Iterable[str] = ()) -> TableInfo:
        """A header row and data rows with the house style. `tones` colours a column's cells by value
        ({"Phase": {"1": "good"}}, matched without regard to case); `dropdowns` adds a list to a column, over
        the data rows and `spare_rows` more, so rows added in Excel get it too."""
        headers = [str(h) for h in headers]
        if len(set(headers)) != len(headers):
            raise ValueError("headers must be unique")
        rows = [list(r) for r in rows]
        cols = {h: start_col + i for i, h in enumerate(headers)}
        for name in [*(dropdowns or {}), *(tones or {}), *(widths or {})]:
            if name not in cols:
                raise ValueError(f"no column {name!r} in {headers}")
        hs = header_style or HEAD
        for h, c in cols.items():
            self.cell(start_row, c, h, hs)
        centred = set(centre)
        bold = set(bold_cols)
        tone_of = {h: {str(k).strip().lower(): t for k, t in m.items()} for h, m in (tones or {}).items()}
        for m in tone_of.values():
            for t in m.values():
                if t not in TONES:
                    raise ValueError(f"unknown tone {t!r}; use one of {sorted(TONES)}")
        for i, values in enumerate(rows):
            r = start_row + 1 + i
            base = BODY.but(wrap=wrap, fill=BAND if band and i % 2 else None)
            for h, c in cols.items():
                j = c - start_col
                v = values[j] if j < len(values) else None
                st = base
                if h in centred:
                    st = st.but(halign="center")
                if h in bold:
                    st = st.but(bold=True)
                if isinstance(v, (dt.date, dt.datetime)):
                    st = st.but(num_fmt=date_format, halign=st.halign or "left")
                key = str(v).strip().lower() if v is not None else ""
                if h in tone_of and key in tone_of[h]:
                    fill, text = TONES[tone_of[h][key]]
                    st = st.but(fill=fill, color=text)
                self.cell(r, c, v, st)
        last = start_row + len(rows)
        last_col = start_col + len(headers) - 1
        span_end = max(last, start_row + 1) + spare_rows
        for h, opts in (dropdowns or {}).items():
            c = cols[h]
            self.dropdown(start_row + 1, c, span_end, c, opts, strict=(strict or {}).get(h, True))
        for h, m in (tones or {}).items():
            c = cols[h]
            for value, tone in m.items():
                self.highlight(start_row + 1, c, span_end, c, value, tone)
        for h, c in cols.items():
            if widths and h in widths:
                self.width(c, widths[h])
            elif c not in self.widths:
                longest = max([_text_width(h) + 3] + [_text_width(r[c - start_col]) for r in rows
                                                       if c - start_col < len(r)])
                self.width(c, min(max_width, max(min_width, longest + 2)))
        if freeze:
            self.freeze(start_row, start_col - 1 + freeze_cols)
        if filter:
            self.autofilter(start_row, start_col, max(last, start_row + 1), last_col)
        self.print_title_rows = (start_row, start_row)
        return TableInfo(start_row, start_row + 1, last, cols, start_col, last_col)

    # -- XML
    def _xml(self, index: int, selected: bool) -> str:
        reg = self.wb.styles
        out = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               f'<worksheet xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">']
        pr = (f'<tabColor rgb="{_rgb(self.tab_color)}"/>' if self.tab_color else "") + \
             '<pageSetUpPr fitToPage="1"/>'
        out.append(f"<sheetPr>{pr}</sheetPr>")
        if self.cells:
            rmax = max(r for r, _ in self.cells)
            cmax = max(c for _, c in self.cells)
            out.append(f'<dimension ref="{_range(1, 1, rmax, cmax)}"/>')
        else:
            out.append('<dimension ref="A1"/>')
        view = '<sheetView workbookViewId="0"' + (' tabSelected="1"' if selected else "") + \
               ("" if self.gridlines else ' showGridLines="0"') + ">"
        fr, fc = self.frozen
        if fr or fc:
            pane = "bottomRight" if fr and fc else ("bottomLeft" if fr else "topRight")
            top_left = cell_ref(fr + 1, fc + 1)
            view += (f'<pane{f" xSplit=\"{fc}\"" if fc else ""}{f" ySplit=\"{fr}\"" if fr else ""} '
                     f'topLeftCell="{top_left}" activePane="{pane}" state="frozen"/>'
                     f'<selection pane="{pane}" activeCell="{top_left}" sqref="{top_left}"/>')
        else:
            view += '<selection activeCell="A1" sqref="A1"/>'
        out.append(f"<sheetViews>{view}</sheetView></sheetViews>")
        out.append('<sheetFormatPr defaultRowHeight="15"/>')
        if self.widths:
            out.append("<cols>")
            out += [f'<col min="{c}" max="{c}" width="{w:.2f}" customWidth="1"/>'
                    for c, w in sorted(self.widths.items())]
            out.append("</cols>")
        out.append("<sheetData>")
        by_row: dict[int, list[int]] = {}
        for r, c in self.cells:
            by_row.setdefault(r, []).append(c)
        for r in sorted(set(by_row) | set(self.heights)):
            attrs = f' ht="{self.heights[r]:.2f}" customHeight="1"' if r in self.heights else ""
            cells = []
            for c in sorted(by_row.get(r, [])):
                value, style = self.cells[(r, c)]
                cells.append(self._cell_xml(r, c, value, reg.xf(style)))
            out.append(f'<row r="{r}"{attrs}>' + "".join(cells) + "</row>")
        out.append("</sheetData>")
        if self.filter_ref:
            out.append(f'<autoFilter ref="{self.filter_ref}"/>')
        if self.merges:
            out.append(f'<mergeCells count="{len(self.merges)}">'
                       + "".join(f'<mergeCell ref="{m}"/>' for m in self.merges) + "</mergeCells>")
        priority = 1
        for sqref, value, tone in self.conditional:
            literal = '"' + value.replace('"', '""') + '"'
            out.append(f'<conditionalFormatting sqref="{sqref}"><cfRule type="cellIs" dxfId="{reg.dxf(tone)}" '
                       f'priority="{priority}" operator="equal"><formula>{_x(literal)}</formula></cfRule>'
                       f"</conditionalFormatting>")
            priority += 1
        if self.validations:
            out.append(f'<dataValidations count="{len(self.validations)}">')
            for v in self.validations:
                style = "" if v["strict"] else ' errorStyle="warning"'
                prompt = (f' showInputMessage="1" promptTitle="Choose" prompt="{_x(v["prompt"][:255])}"'
                          if v["prompt"] else "")
                out.append(f'<dataValidation type="list" allowBlank="1" showErrorMessage="1"{style}{prompt} '
                           f'errorTitle="Not in the list" error="Choose a value from the list." '
                           f'sqref="{v["sqref"]}"><formula1>{_x(v["formula"])}</formula1></dataValidation>')
            out.append("</dataValidations>")
        out.append('<pageMargins left="0.4" right="0.4" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>')
        out.append(f'<pageSetup orientation="{"landscape" if self.landscape else "portrait"}" '
                   f'fitToWidth="1" fitToHeight="0"/>')
        out.append("<headerFooter><oddFooter>&amp;L&amp;A&amp;RPage &amp;P of &amp;N</oddFooter></headerFooter>")
        out.append("</worksheet>")
        return "".join(out)

    def _cell_xml(self, r: int, c: int, value: Any, xf: int) -> str:
        ref = cell_ref(r, c)
        s = f' s="{xf}"' if xf else ""
        if value is None or value == "":
            return f'<c r="{ref}"{s}/>'
        if isinstance(value, Formula):
            expr = value.expr[1:] if value.expr.startswith("=") else value.expr
            cached = value.cached
            if cached is None:
                return f'<c r="{ref}"{s}><f>{_x(expr)}</f></c>'
            if isinstance(cached, bool):
                return f'<c r="{ref}"{s} t="b"><f>{_x(expr)}</f><v>{int(cached)}</v></c>'
            if isinstance(cached, (int, float)) and math.isfinite(cached):
                return f'<c r="{ref}"{s}><f>{_x(expr)}</f><v>{cached!r}</v></c>'
            return f'<c r="{ref}"{s} t="str"><f>{_x(expr)}</f><v>{_x(cached)}</v></c>'
        if isinstance(value, bool):
            return f'<c r="{ref}"{s} t="b"><v>{int(value)}</v></c>'
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if isinstance(value, float) and not math.isfinite(value):
                value = str(value)
            else:
                return f'<c r="{ref}"{s}><v>{value!r}</v></c>'
        if isinstance(value, dt.datetime):
            if value.tzinfo is not None:  # Excel has no time zones: show the time as it is here
                value = value.astimezone().replace(tzinfo=None)
            serial = (value - dt.datetime(1899, 12, 30)).total_seconds() / 86400
            return f'<c r="{ref}"{s}><v>{serial!r}</v></c>'
        if isinstance(value, dt.date):
            return f'<c r="{ref}"{s}><v>{(value - _EPOCH).days}</v></c>'
        text = _ILLEGAL_XML.sub("", str(value))[:MAX_CELL_TEXT]
        return f'<c r="{ref}"{s} t="s"><v>{self.wb._shared(text)}</v></c>'


def _parse_ref(ref: str) -> tuple[int, int]:
    m = re.fullmatch(r"\$?([A-Z]{1,3})\$?(\d+)", ref)
    if not m:
        raise ValueError(f"{ref!r} isn't a cell reference")
    col = 0
    for ch in m.group(1):
        col = col * 26 + ord(ch) - 64
    return int(m.group(2)), col


def _text_width(value: Any) -> float:
    if value is None:
        return 0
    if isinstance(value, (dt.date, dt.datetime)):
        return 11
    lines = str(value).splitlines() or [""]
    return max(len(line) for line in lines)


# ---- the workbook ------------------------------------------------------------------------------------------------

class Workbook:
    def __init__(self, title: str = "", author: str = "K-Accelerate", subject: str = "",
                 created: dt.datetime | None = None, lists_sheet: bool = True,
                 built_from: tuple[str, str] | None = None) -> None:
        """lists_sheet: dropdown options live on a hidden "Lists" sheet (the BA artifact standard, §8), where
        someone can extend them; False puts short lists inline in the validation instead.
        built_from: (artifact ID, version) of the Markdown this workbook is a companion of: written to the
        document properties as `built from CAP-001@<version>; content <fingerprint>` (built_from.py), so
        `ks-trace validate` notices a workbook not rebuilt after the Markdown changed, or changed by hand."""
        self.lists_sheet = lists_sheet
        self.built_from = built_from
        self.title = title
        self.author = author
        self.subject = subject
        self.created = created or dt.datetime(2020, 1, 1)
        self.sheets: list[Sheet] = []
        self.styles = _Registry()
        self._strings: dict[str, int] = {}
        self._lists: Sheet | None = None
        self._list_cols: dict[tuple[str, ...], str] = {}

    def sheet(self, name: str, tab_color: str | None = None, hidden: bool = False, gridlines: bool = True) -> Sheet:
        name = str(name).strip()
        if not name or len(name) > MAX_SHEET_NAME or _BAD_SHEET_CHARS.search(name) or name.startswith("'"):
            raise ValueError(f"{name!r} can't be a sheet name (1–31 characters, none of []:*?/\\)")
        if name.lower() in {s.name.lower() for s in self.sheets}:
            raise ValueError(f"there's already a sheet called {name!r}")
        ws = Sheet(self, name, tab_color=tab_color, hidden=hidden, gridlines=gridlines)
        self.sheets.append(ws)
        return ws

    def get(self, name: str) -> Sheet:
        for s in self.sheets:
            if s.name == name:
                return s
        raise KeyError(name)

    def _shared(self, text: str) -> int:
        if text not in self._strings:
            self._strings[text] = len(self._strings)
        return self._strings[text]

    def _list_range(self, options: Sequence[str]) -> str:
        key = tuple(options)
        if key in self._list_cols:
            return self._list_cols[key]
        if self._lists is None:  # "Lists", or "Lists 2" … when the workbook already has a sheet called that
            taken = {x.name.lower() for x in self.sheets}
            name = next(n for n in ("Lists", *(f"Lists {k}" for k in range(2, 1000))) if n.lower() not in taken)
            self._lists = self.sheet(name, hidden=True)
        col = len(self._list_cols) + 1
        for i, o in enumerate(options):
            self._lists.cell(i + 1, col, o)
        ref = f"{_quote_sheet(self._lists.name)}!{cell_ref(1, col, True)}:{cell_ref(len(options), col, True)}"
        self._list_cols[key] = ref
        return ref

    # -- writing
    def to_bytes(self) -> bytes:
        import io
        buf = io.BytesIO()
        self._write(buf)
        return buf.getvalue()

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        try:
            with open(tmp, "wb") as fh:
                self._write(fh)
            tmp.replace(path)
        except BaseException:
            tmp.unlink(missing_ok=True)  # never leave a half-written file behind
            raise
        return path

    def _write(self, fh: Any) -> None:
        if not self.sheets:
            raise ValueError("a workbook needs at least one sheet")
        visible = [s for s in self.sheets if not s.hidden]
        if not visible:
            raise ValueError("a workbook needs at least one visible sheet")
        if self._lists is not None:  # the hidden Lists sheet goes last, whenever it was first needed
            self.sheets = [s for s in self.sheets if s is not self._lists] + [self._lists]
        # sheets first: they fill the shared strings and the style registry
        sheet_xml = [s._xml(i, s is visible[0]) for i, s in enumerate(self.sheets)]
        n = len(self.sheets)
        files: list[tuple[str, str]] = [
            ("[Content_Types].xml", self._content_types()),
            ("_rels/.rels", self._root_rels()),
            ("docProps/app.xml", self._app()),
            ("docProps/core.xml", self._core()),
            ("xl/workbook.xml", self._workbook_xml(visible[0])),
            ("xl/_rels/workbook.xml.rels", self._workbook_rels()),
            ("xl/styles.xml", self.styles.xml()),
            ("xl/sharedStrings.xml", self._shared_xml()),
        ]
        files += [(f"xl/worksheets/sheet{i + 1}.xml", sheet_xml[i]) for i in range(n)]
        if self.built_from and self.built_from[0]:
            stamped = _bf.stamp_parts({name: text.encode("utf-8") for name, text in files}, *self.built_from)
            files = [(name, stamped[name].decode("utf-8")) for name, _ in files]
        with zipfile.ZipFile(fh, "w", zipfile.ZIP_DEFLATED) as z:
            for name, text in files:
                info = zipfile.ZipInfo(name, date_time=_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, text.encode("utf-8"))

    def _content_types(self) -> str:
        sheets = "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/'
                         f'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                         for i in range(len(self.sheets)))
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/xl/workbook.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                f"{sheets}"
                '<Override PartName="/xl/styles.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                '<Override PartName="/xl/sharedStrings.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
                '<Override PartName="/docProps/core.xml" ContentType="application/'
                'vnd.openxmlformats-package.core-properties+xml"/>'
                '<Override PartName="/docProps/app.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.extended-properties+xml"/>'
                "</Types>")

    def _root_rels(self) -> str:
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<Relationships xmlns="{NS_PKG_REL}">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'officeDocument" Target="xl/workbook.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/'
                'metadata/core-properties" Target="docProps/core.xml"/>'
                '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'extended-properties" Target="docProps/app.xml"/>'
                "</Relationships>")

    def _app(self) -> str:
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                "<Application>Microsoft Excel</Application><AppVersion>16.0300</AppVersion></Properties>")

    def _core(self) -> str:
        created = self.created
        if created.tzinfo is not None:
            created = created.astimezone(dt.timezone.utc)
        when = created.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
                'core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/'
                'terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/'
                'XMLSchema-instance">'
                f"<dc:title>{_x(self.title)}</dc:title><dc:subject>{_x(self.subject)}</dc:subject>"
                f"<dc:creator>{_x(self.author)}</dc:creator><cp:lastModifiedBy>{_x(self.author)}</cp:lastModifiedBy>"
                f'<dcterms:created xsi:type="dcterms:W3CDTF">{when}</dcterms:created>'
                f'<dcterms:modified xsi:type="dcterms:W3CDTF">{when}</dcterms:modified>'
                "</cp:coreProperties>")

    def _workbook_xml(self, first_visible: Sheet) -> str:
        sheets = "".join(f'<sheet name="{_x(s.name)}" sheetId="{i + 1}"'
                         + (' state="hidden"' if s.hidden else "") + f' r:id="rId{i + 1}"/>'
                         for i, s in enumerate(self.sheets))
        names = []
        for i, s in enumerate(self.sheets):
            q = _quote_sheet(s.name)
            if s.filter_ref:
                a, _, b = s.filter_ref.partition(":")
                b = b or a
                ra, ca = _parse_ref(a)
                rb, cb = _parse_ref(b)
                names.append(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
                             f"{_x(q)}!{cell_ref(ra, ca, True)}:{cell_ref(rb, cb, True)}</definedName>")
            if s.print_title_rows:
                r1, r2 = s.print_title_rows
                names.append(f'<definedName name="_xlnm.Print_Titles" localSheetId="{i}">'
                             f"{_x(q)}!${r1}:${r2}</definedName>")
        defined = f"<definedNames>{''.join(names)}</definedNames>" if names else ""
        active = self.sheets.index(first_visible)
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
                '<workbookPr defaultThemeVersion="164011"/>'
                f'<bookViews><workbookView xWindow="0" yWindow="0" windowWidth="28800" windowHeight="15000" '
                f'activeTab="{active}" firstSheet="{active}"/></bookViews>'
                f"<sheets>{sheets}</sheets>{defined}"
                '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')

    def _workbook_rels(self) -> str:
        n = len(self.sheets)
        rels = "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/'
                       f'2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(n))
        rels += (f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                 f'relationships/styles" Target="styles.xml"/>'
                 f'<Relationship Id="rId{n + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                 f'relationships/sharedStrings" Target="sharedStrings.xml"/>')
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<Relationships xmlns="{NS_PKG_REL}">{rels}</Relationships>')

    def _shared_xml(self) -> str:
        items = []
        for text in self._strings:
            space = ' xml:space="preserve"' if text != text.strip() or "\n" in text else ""
            items.append(f"<si><t{space}>{_x(text)}</t></si>")
        n = len(self._strings)
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<sst xmlns="{NS_MAIN}" count="{n}" uniqueCount="{n}">' + "".join(items) + "</sst>")


# ---- the cover sheet ---------------------------------------------------------------------------------------------

def readme_sheet(wb: Workbook, title: str, subtitle: str | None = None,
                 facts: Sequence[tuple[str, Any]] = (), sections: Sequence[tuple[str, Sequence[str]]] = (),
                 legend: Sequence[tuple[str, str, str]] = (), name: str = "Read me",
                 legend_title: str = "Colour legend") -> Sheet:
    """A cover sheet: a title, the key facts (label: value), sections of short lines, and a colour legend
    (label, tone, meaning). Make it the first sheet so the workbook opens on it."""
    ws = wb.sheet(name, tab_color=NAVY, gridlines=False)
    ws.landscape = False
    ws.width(1, 2)
    ws.width(2, 28)
    ws.width(3, 80)
    r = 2
    ws.cell(r, 2, title, Style(bold=True, size=18, color=NAVY, valign="center"))
    ws.merge(r, 2, r, 3)
    ws.height(r, 30)
    r += 1
    if subtitle:
        ws.cell(r, 2, subtitle, Style(italic=True, color=SUBTLE, wrap=True))
        ws.merge(r, 2, r, 3)
        r += 1
    r += 1
    label = Style(bold=True, color=INK, border="thin", fill=BAND)
    value = Style(wrap=True, border="thin")
    for k, v in facts:
        ws.cell(r, 2, k, label)
        ws.cell(r, 3, v if v not in (None, "") else "–", value)
        r += 1
    heading = Style(bold=True, size=12, color=NAVY, border="bottom")
    line = Style(wrap=True, color=INK)
    for head, lines in sections:
        r += 1
        ws.cell(r, 2, head, heading)
        ws.cell(r, 3, None, heading)
        r += 1
        for text in lines:
            ws.cell(r, 2, text, line)
            ws.merge(r, 2, r, 3)
            r += 1
    if legend:
        r += 1
        ws.cell(r, 2, legend_title, heading)
        ws.cell(r, 3, None, heading)
        r += 1
        for lab, tone, meaning in legend:
            fill, text = TONES[tone]
            ws.cell(r, 2, lab, Style(bold=True, fill=fill, color=text, border="thin", halign="center"))
            ws.cell(r, 3, meaning, Style(wrap=True, border="thin"))
            r += 1
    return ws


# ---- command line ------------------------------------------------------------------------------------------------

def from_spec(spec: Mapping[str, Any]) -> Workbook:
    wb = Workbook(title=spec.get("title", ""), author=spec.get("author", "K-Accelerate"))
    rd = spec.get("readme")
    if rd:
        readme_sheet(wb, rd.get("title", spec.get("title", "Read me")), rd.get("subtitle"),
                     [tuple(f) for f in rd.get("facts", [])],
                     [(h, list(lines)) for h, lines in rd.get("sections", [])],
                     [tuple(x) for x in rd.get("legend", [])])
    for sh in spec.get("sheets", []):
        ws = wb.sheet(sh["name"], tab_color=sh.get("tab_color"))
        ws.table(sh["headers"], sh.get("rows", []), widths=sh.get("widths"), dropdowns=sh.get("dropdowns"),
                 tones=sh.get("tones"), freeze_cols=sh.get("freeze_cols", 0), band=sh.get("band", True))
    return wb


def _demo() -> Workbook:
    wb = Workbook(title="xlsx_lite demo")
    readme_sheet(wb, "xlsx_lite demo", "Every feature on one page.", facts=[("Made by", "xlsx_lite")],
                 sections=[("What this is", ["A sample workbook."])],
                 legend=[("Phase 1", "good", "built first"), ("GAP", "warn", "not in the SOW"),
                         ("BLOCKED", "bad", "waiting on the client")])
    ws = wb.sheet("Matrix", tab_color=HEADER)
    ws.table(["ID", "Feature", "Phase", "Status", "Date"],
             [["F01", "Submit a claim", "Phase 1", "OK", dt.date(2026, 12, 3)],
              ["F02", "Bulk upload", "Phase 2", "GAP", dt.date(2026, 12, 4)],
              ["F03", "Pay online", "Out", "BLOCKED", None]],
             dropdowns={"Phase": ["Phase 1", "Phase 2", "Out", "TBD"], "Status": ["OK", "GAP", "BLOCKED"]},
             tones={"Phase": {"Phase 1": "good", "Phase 2": "info", "Out": "muted"},
                    "Status": {"OK": "good", "GAP": "warn", "BLOCKED": "bad"}}, freeze_cols=2)
    return wb


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 3 and args[0] == "from-json":
        spec = json.loads(Path(args[1]).read_text(encoding="utf-8"))
        print(from_spec(spec).save(args[2]))
        return 0
    if len(args) == 2 and args[0] == "demo":
        print(_demo().save(args[1]))
        return 0
    print(__doc__.split("Command line", 1)[1].split('The spec:', 1)[0].strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
