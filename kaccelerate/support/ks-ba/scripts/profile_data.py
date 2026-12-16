#!/usr/bin/env python3
"""Profile a data export for a source-to-target mapping (the map-data skill). Counts only: no row values leave
the file, except the top values of columns the BA confirms are codes or lists.

    profile_data.py <export.csv|.xlsx> [--sheet NAME] [--codes COL,COL] [--target target.csv] [--json]

Per column: rows, fill %, distinct count, max length, the commonest format patterns (letters → A, digits → 9,
`AB-1234` → `AA-9999`) and counts of placeholder values (N/A, 0, -, TBD, 1900-01-01, 000-00-0000 …).

`--codes` asks for the top values of code or list columns. It is refused, with the reason, for any column
that looks personal or free text: names, emails, phones, IDs and reference numbers, addresses, dates of
birth, notes. Those columns keep counts and patterns only.

`--target` checks the data against the target's fields. A CSV with the columns
`target_field,source_column,type,max_length,required,allowed`:
  type      text | number | integer | date | email | code | boolean
  required  y / n (a blank or a placeholder in a required field fails)
  allowed   the allowed values, separated by `|` (blank: any)
            for a code you will translate, list the source codes the translation covers (O|C|P)
The result is per target field: blank, placeholder, too long, wrong type, not allowed, and the number of rows
in which at least one field would fail (a load that rejects the whole record on one bad value).

XLSX is read with the standard library (the first sheet unless --sheet); cells are read as stored, so Excel
dates arrive as serial numbers. Standard library only."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

PLACEHOLDERS = {
    "",
    "n/a",
    "na",
    "none",
    "null",
    "nil",
    "-",
    "--",
    "tbd",
    "tba",
    "unknown",
    "?",
    ".",
    "0",
    "xx",
    "1900-01-01",
    "01/01/1900",
    "1/1/1900",
    "00/00/0000",
    "0000-00-00",
    "9999-12-31",
    "12/31/9999",
    "31/12/9999",
    "2099-12-31",
    "12/31/2099",
}
# names that say a column holds something about a person, or an identifier, or free text
PERSONAL_NAME = re.compile(
    r"(^|[\W_])(name|first|last|surname|given|middle|full ?name|email|e-?mail|mail|phone|mobile|cell|tel|"
    r"fax|address|addr|street|line ?[12]|postcode|post ?code|zip|dob|birth|ssn|sin|nin|national|passport|"
    r"licen[cs]e|tax|iban|account|card|id|ident|number|num|no|ref|reference|employer|signature|note|notes|"
    r"comment|comments|description|remarks|reason|text|memo)($|[\W_])",
    re.I,
)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONEISH = re.compile(r"^\+?[\d\s().-]{7,}$")
DATE_FORMATS = {
    "iso": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "d/m/y or m/d/y": re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$"),
    "d.m.y": re.compile(r"^\d{1,2}\.\d{1,2}\.\d{2,4}$"),
    "d-mon-y": re.compile(r"^\d{1,2}-[A-Za-z]{3}-\d{2,4}$"),
}
TOP_N = 15
CODE_MAX_DISTINCT = 50


# ---- reading --------------------------------------------------------------------------------------------


def read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(text.splitlines(), dialect))
    if not rows:
        return [], []
    header = [h.strip() for h in rows[0]]
    return header, [r + [""] * (len(header) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref)
    n = 0
    for ch in letters.group(0) if letters else "A":
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(path: Path, sheet: str | None = None) -> tuple[list[str], list[list[str]]]:
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        book = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target", "") for r in rels}
        sheets = book.findall("m:sheets/m:sheet", _NS)
        if not sheets:
            return [], []
        chosen = next((s for s in sheets if s.get("name") == sheet), None) if sheet else sheets[0]
        if chosen is None:
            names = ", ".join(str(s.get("name")) for s in sheets)
            raise SystemExit(f"no sheet named {sheet!r}; sheets: {names}")
        target = targets[chosen.get(_REL)].lstrip("/")
        target = target if target.startswith("xl/") else f"xl/{target}"
        data = ET.fromstring(z.read(target))
    grid: list[list[str]] = []
    for row in data.iter(f"{{{_NS['m']}}}row"):
        values: dict[int, str] = {}
        for c in row.findall("m:c", _NS):
            kind, v = c.get("t"), c.find("m:v", _NS)
            if kind == "inlineStr":
                text = "".join(t.text or "" for t in c.iter(f"{{{_NS['m']}}}t"))
            elif v is None:
                text = ""
            elif kind == "s":
                text = shared[int(v.text or 0)]
            elif kind == "b":
                text = "TRUE" if v.text == "1" else "FALSE"
            else:
                text = v.text or ""
            values[_col_index(c.get("r", "A"))] = text
        width = max(values) + 1 if values else 0
        grid.append([values.get(i, "") for i in range(width)])
    if not grid:
        return [], []
    header = [h.strip() for h in grid[0]]
    rows = [r[: len(header)] + [""] * (len(header) - len(r)) for r in grid[1:] if any(c.strip() for c in r)]
    return header, rows


def read_table(path: Path, sheet: str | None = None) -> tuple[list[str], list[list[str]]]:
    if path.suffix.lower() in {".xlsx", ".xlsm"}:
        return read_xlsx(path, sheet)
    if path.suffix.lower() == ".xls":
        raise SystemExit("old .xls files can't be read; save it as .xlsx or .csv first")
    return read_csv(path)


# ---- profiling ------------------------------------------------------------------------------------------


def pattern(value: str) -> str:
    """`AB-1234 x` → `AA-9999 A`; long values are cut, so free text keeps no shape of its own."""
    out = []
    for ch in value[:20]:
        out.append("9" if ch.isdigit() else "A" if ch.isalpha() else ch)
    return "".join(out) + ("…" if len(value) > 20 else "")


def is_placeholder(value: str) -> bool:
    v = value.strip().lower()
    if v in PLACEHOLDERS:
        return True
    digits = re.sub(r"[^0-9a-z]", "", v)
    return bool(digits) and set(digits) == {"0"}  # 000-00-0000, 000-000-0000, 00/00/0000


def personal_reason(name: str, values: list[str]) -> str | None:
    """Why a column must not show values, or None when it may (a code or list column)."""
    if PERSONAL_NAME.search(name.replace("-", " ")):
        return f"the name '{name}' suggests personal data, an identifier or free text"
    filled = [v for v in values if v.strip() and not is_placeholder(v)]
    if not filled:
        return None
    if sum(bool(EMAIL.match(v.strip())) for v in filled) > len(filled) * 0.2:
        return "values look like email addresses"
    if sum(bool(PHONEISH.match(v.strip())) for v in filled) > len(filled) * 0.5:
        return "values look like phone or identity numbers"
    if sum(len(v) > 40 or len(v.split()) > 4 for v in filled) > len(filled) * 0.2:
        return "values look like free text"
    return None


def withheld_reason(name: str, values: list[str]) -> str | None:
    """Why a column's values aren't shown: personal, or too many distinct values to be a code or list."""
    reason = personal_reason(name, values)
    if reason:
        return reason
    filled = [v.strip() for v in values if v.strip() and not is_placeholder(v)]
    distinct = len(set(filled))
    if distinct > CODE_MAX_DISTINCT or (distinct > 10 and distinct > len(filled) * 0.5):
        return f"{distinct} distinct values: not a code or list column"
    return None


def profile_column(name: str, values: list[str], show_top: bool) -> dict:
    rows = len(values)
    stripped = [v.strip() for v in values]
    placeholders = Counter(v for v in stripped if v and is_placeholder(v))
    real = [v for v in stripped if v and not is_placeholder(v)]
    personal = personal_reason(name, values)
    reason = withheld_reason(name, values)
    col = {
        "column": name,
        "rows": rows,
        "filled": len(real),
        "fill_pct": round(100 * len(real) / rows, 1) if rows else 0.0,
        "blank": sum(1 for v in stripped if not v),
        "placeholders": dict(placeholders.most_common()),
        "distinct": len(set(real)),
        "max_length": max((len(v) for v in values), default=0),
        "padded": sum(1 for v in values if v and v != v.strip()),
        "patterns": dict(Counter(pattern(v) for v in real).most_common(5)),
        "personal": personal is not None,
        "values_withheld": reason,
        "code_candidate": reason is None and 0 < len(set(real)) <= CODE_MAX_DISTINCT,
    }
    if show_top:
        if reason:
            col["top_values_refused"] = reason
        else:
            col["top_values"] = dict(Counter(real).most_common(TOP_N))
    return col


def profile(header: list[str], rows: list[list[str]], codes: set[str]) -> list[dict]:
    unknown = codes - set(header)
    if unknown:
        raise SystemExit(f"--codes names columns that aren't in the file: {', '.join(sorted(unknown))}")
    return [profile_column(h, [r[i] for r in rows], h in codes) for i, h in enumerate(header)]


# ---- checking against the target ------------------------------------------------------------------------


def _number(v: str) -> bool:
    try:
        float(v.replace(",", ""))
    except ValueError:
        return False
    return True


def type_ok(kind: str, v: str) -> bool:
    kind = kind.strip().lower()
    if kind == "number":
        return _number(v)
    if kind == "integer":
        return bool(re.fullmatch(r"[+-]?\d+", v.replace(",", "")))
    if kind == "date":
        return bool(DATE_FORMATS["iso"].match(v))
    if kind == "email":
        return bool(EMAIL.match(v))
    if kind == "boolean":
        return v.lower() in {"true", "false", "y", "n", "yes", "no", "1", "0"}
    return True


def date_formats(values: list[str]) -> dict[str, int]:
    seen: Counter[str] = Counter()
    for v in values:
        name = next((k for k, rx in DATE_FORMATS.items() if rx.match(v)), "other")
        seen[name] += 1
    return dict(seen.most_common())


def check_target(header: list[str], rows: list[list[str]], target: Path) -> dict:
    spec_header, spec_rows = read_csv(target)
    need = {"target_field", "source_column", "type", "max_length", "required", "allowed"}
    missing = need - set(spec_header)
    if missing:
        raise SystemExit(f"{target}: missing columns {', '.join(sorted(missing))}")
    specs = [dict(zip(spec_header, r, strict=False)) for r in spec_rows]
    index = {h: i for i, h in enumerate(header)}
    failing_rows: set[int] = set()
    fields = []
    for s in specs:
        src = s["source_column"].strip()
        result: dict = {"target_field": s["target_field"], "source_column": src or None}
        if not src:
            result["unmapped"] = True
            fields.append(result)
            continue
        if src not in index:
            result["error"] = f"source column '{src}' isn't in the file"
            fields.append(result)
            continue
        i = index[src]
        required = s["required"].strip().lower() in {"y", "yes", "true", "1"}
        max_len = int(s["max_length"]) if s["max_length"].strip().isdigit() else None
        allowed = {a.strip() for a in s["allowed"].split("|") if a.strip()}
        counts = Counter()
        for n, row in enumerate(rows):
            v = row[i].strip()
            bad = False
            if not v:
                counts["blank"] += 1
                bad = required
            elif is_placeholder(v):
                counts["placeholder"] += 1
                bad = required
            else:
                if max_len is not None and len(v) > max_len:
                    counts["too_long"] += 1
                    bad = True
                if not type_ok(s["type"], v):
                    counts["wrong_type"] += 1
                    bad = True
                if allowed and v not in allowed:
                    counts["not_allowed"] += 1
                    bad = True
            if bad:
                counts["fails"] += 1
                failing_rows.add(n)
        result.update({k: counts.get(k, 0) for k in ("blank", "placeholder", "too_long", "wrong_type")})
        result["not_allowed"] = counts.get("not_allowed", 0)
        result["fails"] = counts.get("fails", 0)
        if s["type"].strip().lower() == "date":
            dates = [r[i].strip() for r in rows if r[i].strip() and not is_placeholder(r[i])]
            result["date_formats"] = date_formats(dates)
        if allowed:
            # the values outside the list are codes the target lacks; never echo a personal column's values
            outside = Counter(r[i].strip() for r in rows if r[i].strip() and r[i].strip() not in allowed)
            outside_clean = {k: c for k, c in outside.items() if not is_placeholder(k)}
            if withheld_reason(src, [r[i] for r in rows]) is None:
                result["values_not_allowed"] = dict(Counter(outside_clean).most_common(TOP_N))
        fields.append(result)
    return {
        "rows": len(rows),
        "rows_with_a_failure": len(failing_rows),
        "rows_with_a_failure_pct": round(100 * len(failing_rows) / len(rows), 1) if rows else 0.0,
        "fields": fields,
    }


# ---- output ---------------------------------------------------------------------------------------------


def _fmt(d: dict) -> str:
    return ", ".join(f"`{k}` {v}" for k, v in d.items()) or "–"


def markdown(path: Path, cols: list[dict], checked: dict | None) -> str:
    rows = cols[0]["rows"] if cols else 0
    out = [f"# Profile of {path.name}", "", f"{rows} rows, {len(cols)} columns. Counts only.", ""]
    out += [
        "| Column | Fill % | Blank | Placeholders | Distinct | Max len | Patterns | Values |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in cols:
        if "top_values" in c:
            values = _fmt(c["top_values"])
        elif "top_values_refused" in c:
            values = f"refused: {c['top_values_refused']}"
        elif c["values_withheld"]:
            values = f"counts only: {c['values_withheld']}"
        elif c["code_candidate"]:
            values = f"looks like a code list ({c['distinct']} values): confirm with --codes"
        else:
            values = "–"
        out.append(
            f"| {c['column']} | {c['fill_pct']} | {c['blank']} | {_fmt(c['placeholders'])} | "
            f"{c['distinct']} | {c['max_length']} | {_fmt(c['patterns'])} | {values} |"
        )
    if checked:
        out += [
            "",
            "## Against the target",
            "",
            f"Rows with at least one failing field: **{checked['rows_with_a_failure']} of "
            f"{checked['rows']}** ({checked['rows_with_a_failure_pct']}%).",
            "",
            "| Target field | Source column | Blank | Placeholder | Too long | Wrong type | Not allowed "
            "| Fails |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for f in checked["fields"]:
            if f.get("unmapped") or f.get("error"):
                note = f.get("error") or "no source column"
                out.append(f"| {f['target_field']} | {f['source_column'] or '–'} | {note} ||||||")
                continue
            out.append(
                f"| {f['target_field']} | {f['source_column']} | {f['blank']} | {f['placeholder']} | "
                f"{f['too_long']} | {f['wrong_type']} | {f['not_allowed']} | {f['fails']} |"
            )
        notes = [f for f in checked["fields"] if f.get("date_formats") or f.get("values_not_allowed")]
        for f in notes:
            if f.get("date_formats"):
                out.append(f"- {f['target_field']}: date formats {_fmt(f['date_formats'])}")
            if f.get("values_not_allowed"):
                out.append(f"- {f['target_field']}: values outside the list {_fmt(f['values_not_allowed'])}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--sheet")
    ap.add_argument("--codes", default="", help="comma-separated code or list columns to show top values for")
    ap.add_argument("--target", type=Path, help="target field list to check the data against")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.file.exists():
        print(f"no such file: {a.file}", file=sys.stderr)
        return 2
    header, rows = read_table(a.file, a.sheet)
    if not header:
        print(f"{a.file} has no header row", file=sys.stderr)
        return 2
    cols = profile(header, rows, {c.strip() for c in a.codes.split(",") if c.strip()})
    checked = check_target(header, rows, a.target) if a.target else None
    if a.json:
        print(json.dumps({"file": a.file.name, "columns": cols, "target": checked}, indent=2))
    else:
        print(markdown(a.file, cols, checked), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
