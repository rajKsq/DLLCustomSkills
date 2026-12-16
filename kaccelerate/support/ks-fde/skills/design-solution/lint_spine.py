#!/usr/bin/env python3
"""Lint a decision spine (specs/architecture/ARCH-nnn-decision-spine.md) for the mechanical misses a script
catches better than a reader. Standard library only.

    python3 lint_spine.py specs/architecture/ARCH-004-decision-spine.md

Prints JSON: {"ok": bool, "findings": [{"check", "detail", "line"}]}. Always exits 0; the skill decides.

Checks:
  placeholder  TBD / TODO / FIXME / XXX, "similar to AD-n", an unfilled <token>, a template comment left in
  ad_id        an AD-n id reused or out of order (ids ascend and are never renumbered)
  ad_fields    an AD block without Binds, Prevents, Rule or Trace
  ad_trace     a Trace line that names no REQ / ADR / ASM / SRC id and doesn't say "adopted"
  section      no Decisions or no Deferred section
  version_pin  a Stack row with a name and no version

Adapted from the BMAD Method's lint_spine.py (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

AD_HEADING = re.compile(r"^#{2,4}\s*AD-(\d+)\b.*$", re.M)
HEADING = re.compile(r"^#{1,6}\s", re.M)
FENCE = re.compile(r"```.*?```", re.S)
PLACEHOLDER = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b")
SIMILAR_TO = re.compile(r"similar to AD-\d+", re.I)
TOKEN = re.compile(r"<(?!!--)[a-z][a-z0-9 ,./|…-]*>")
TRACE_ID = re.compile(r"\b(REQ|ADR|ASM|SRC|PER|PRC)-\d{3,}\b|\badopted\b", re.I)


def split_front_matter(text: str) -> tuple[str, int]:
    """(body, number of lines before the body)."""
    lines = text.split("\n")
    if lines and lines[0] == "---":
        for i in range(1, len(lines)):
            if lines[i] == "---":
                return "\n".join(lines[i + 1 :]), i + 1
    return text, 0


def blank_fences(text: str) -> str:
    """Blank fenced blocks (Mermaid, trees) but keep their line count, so line numbers still match."""
    return FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def lint(text: str) -> list[dict]:
    body, offset = split_front_matter(text)
    scan = blank_fences(body)
    out: list[dict] = []

    def add(check: str, detail: str, idx: int) -> None:
        out.append({"check": check, "detail": detail, "line": offset + line_of(scan, idx)})

    for rx, label in ((PLACEHOLDER, "placeholder"), (SIMILAR_TO, "unresolved cross-reference"), (TOKEN, "unfilled token")):
        for m in rx.finditer(scan):
            add("placeholder", f"{label}: {m.group(0)!r}", m.start())
    for m in re.finditer(r"<!--", scan):
        add("placeholder", "template comment left in", m.start())

    headings = list(AD_HEADING.finditer(scan))
    seen: set[int] = set()
    prev = 0
    for m in headings:
        num = int(m.group(1))
        if num in seen:
            add("ad_id", f"AD-{num} used twice", m.start())
        elif num <= prev:
            add("ad_id", f"AD-{num} comes after AD-{prev}: ids ascend and are never renumbered", m.start())
        seen.add(num)
        prev = max(prev, num)
        nxt = HEADING.search(scan, m.end())
        block = scan[m.end() : nxt.start() if nxt else len(scan)]
        if re.search(r"\bretired\b", block, re.I):
            continue  # a retired decision keeps its id and says what replaced it
        missing = [f for f in ("binds", "prevents", "rule", "trace") if not re.search(rf"\*\*{f}:?\*\*", block, re.I)]
        if missing:
            add("ad_fields", f"AD-{num} has no {', '.join(missing)}", m.start())
        trace = re.search(r"\*\*trace:?\*\*(.*)", block, re.I)
        if trace and not TRACE_ID.search(trace.group(1)):
            add("ad_trace", f"AD-{num} Trace names no REQ, ADR, ASM or SRC id and doesn't say 'adopted'", m.start())

    if not headings:
        out.append({"check": "section", "detail": "no decisions (### AD-1 – …)", "line": offset + 1})
    if not re.search(r"^##\s+Deferred\b", scan, re.M):
        out.append({"check": "section", "detail": "no ## Deferred section", "line": offset + 1})

    out += unpinned_stack(scan, offset)
    return out


def unpinned_stack(scan: str, offset: int) -> list[dict]:
    out, in_stack, header, name_i, ver_i = [], False, False, 0, 1
    for i, raw in enumerate(scan.splitlines()):
        if HEADING.match(raw):
            in_stack, header = bool(re.match(r"^##\s+Stack\b", raw)), False
            continue
        if not in_stack or not raw.lstrip().startswith("|") or set(raw.strip()) <= set("|-: "):
            continue
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        if not header:
            header = True
            lowered = [c.lower() for c in cells]
            name_i = lowered.index("name") if "name" in lowered else 0
            ver_i = lowered.index("version") if "version" in lowered else 1
            continue
        name = cells[name_i] if len(cells) > name_i else ""
        version = cells[ver_i] if len(cells) > ver_i else ""
        if name and not version:
            out.append({"check": "version_pin", "detail": f"Stack entry {name!r} has no version", "line": offset + i + 1})
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    try:
        findings = lint(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        print(json.dumps({"ok": False, "error": f"can't read {path}: {exc}", "findings": []}))
        return 0
    print(json.dumps({"ok": not findings, "spine": str(path), "findings": findings}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
