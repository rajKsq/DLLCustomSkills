#!/usr/bin/env python3
"""Check a decision table (the write-decision-table skill) for gaps, overlaps and unreachable rows.

    decision_table.py <DT-nnn-….md | table.csv> [--json]

The table is the first fenced ```csv block of the Markdown file (or the whole .csv file):

    # values claim_type: motor | home | travel
    # values amount_band: under-1000 | 1000-10000 | over-10000
    rule,claim_type,amount_band,then:police_report,then:adjuster_review
    D1,motor,*,required,-
    D2,home|travel,under-1000,not needed,-
    default,*,*,not needed,-

- A column named `rule` (or `id`) holds the row's ID. Columns starting with `then:` are outcomes; every other
  column is a condition.
- A condition cell is a value, several values separated by `|`, or `*` / `-` / blank for "any".
- `# values <condition>: a | b | c` lines give each condition's full list of values. Without one, the list is
  the values the table mentions, and the report says the list was inferred (a value nobody wrote down can't
  be found missing).
- A row whose conditions are all "any", or whose rule is `default`, is the stated default: it covers every
  combination no other row covers.

Reports:
- gaps: combinations no row covers (and no default);
- overlaps: combinations two rows cover with different outcomes (same outcomes: a redundancy warning);
- unreachable rows: a row that uses a value outside its condition's list, or whose every combination an
  earlier row already covers.
Exit code 1 when there is a gap, an overlap or an unreachable row. Standard library only."""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import sys
from pathlib import Path

ANY = {"*", "-", "", "any"}
MAX_COMBINATIONS = 200_000
FENCE = re.compile(r"^```csv[^\n]*\n(.*?)^```", re.S | re.M)
VALUES = re.compile(r"^#\s*values\s+(?P<cond>[^:]+):\s*(?P<vals>.*)$", re.I)


def load(path: Path) -> tuple[dict[str, list[str]], list[str], list[list[str]]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".md":
        m = FENCE.search(text)
        if not m:
            raise SystemExit(f"{path}: no ```csv block found")
        text = m.group(1)
    declared: dict[str, list[str]] = {}
    lines = []
    for line in text.splitlines():
        v = VALUES.match(line.strip())
        if v:
            declared[v.group("cond").strip()] = [x.strip() for x in v.group("vals").split("|") if x.strip()]
        elif line.strip() and not line.lstrip().startswith("#"):
            lines.append(line)
    rows = list(csv.reader(lines))
    if not rows:
        raise SystemExit(f"{path}: the table is empty")
    header = [h.strip() for h in rows[0]]
    return declared, header, [[c.strip() for c in r] + [""] * (len(header) - len(r)) for r in rows[1:]]


def cell_values(cell: str) -> set[str] | None:
    """None means "any"."""
    if cell.lower() in ANY:
        return None
    return {v.strip() for v in cell.split("|") if v.strip()}


def analyse(declared: dict[str, list[str]], header: list[str], rows: list[list[str]]) -> dict:
    id_col = next((i for i, h in enumerate(header) if h.lower() in {"rule", "id"}), None)
    outcomes = [i for i, h in enumerate(header) if h.lower().startswith("then:")]
    conditions = [i for i in range(len(header)) if i != id_col and i not in outcomes]
    if not conditions or not outcomes:
        raise SystemExit("the table needs at least one condition column and one then: outcome column")
    names = [header[i] for i in conditions]
    unknown = set(declared) - set(names)
    if unknown:
        raise SystemExit(f"# values lines name columns that aren't conditions: {', '.join(sorted(unknown))}")

    parsed = []
    for n, r in enumerate(rows, start=1):
        rid = r[id_col] if id_col is not None and r[id_col] else f"row {n}"
        conds = [cell_values(r[i]) for i in conditions]
        outcome = tuple(r[i] for i in outcomes)
        is_default = rid.lower() == "default" or all(c is None for c in conds)
        parsed.append({"rule": rid, "conds": conds, "outcome": outcome, "default": is_default})

    domains: dict[str, list[str]] = {}
    inferred = []
    for k, name in enumerate(names):
        if name in declared:
            domains[name] = declared[name]
        else:
            seen: list[str] = []
            for p in parsed:
                for v in sorted(p["conds"][k] or []):
                    if v not in seen:
                        seen.append(v)
            domains[name] = seen
            inferred.append(name)

    unreachable = []
    for p in parsed:
        for k, name in enumerate(names):
            bad = sorted((p["conds"][k] or set()) - set(domains[name]))
            if bad:
                reason = f"{name} = {', '.join(bad)} isn't a listed value"
                unreachable.append({"rule": p["rule"], "reason": reason})

    total = 1
    for name in names:
        total *= max(len(domains[name]), 1)
    if total > MAX_COMBINATIONS:
        raise SystemExit(f"{total} combinations: split the table (limit {MAX_COMBINATIONS})")

    rules = [p for p in parsed if not p["default"]]
    defaults = [p for p in parsed if p["default"]]
    gaps, overlaps, redundant = [], {}, {}
    first_hit: dict[str, int] = {}
    for combo in itertools.product(*(domains[n] for n in names)):
        hits = [p for p in rules if all(c is None or combo[k] in c for k, c in enumerate(p["conds"]))]
        label = ", ".join(f"{n}={v}" for n, v in zip(names, combo, strict=True))
        if hits:
            first_hit[hits[0]["rule"]] = first_hit.get(hits[0]["rule"], 0) + 1
        elif defaults:
            first_hit[defaults[0]["rule"]] = first_hit.get(defaults[0]["rule"], 0) + 1
        else:
            gaps.append(label)
        for a, b in itertools.combinations(hits, 2):
            key = f"{a['rule']} / {b['rule']}"
            target = overlaps if a["outcome"] != b["outcome"] else redundant
            target.setdefault(key, []).append(label)
    for p in parsed:
        if p["rule"] not in first_hit and not any(u["rule"] == p["rule"] for u in unreachable):
            why = (
                "the default is never used: other rows cover everything"
                if p["default"]
                else ("every combination it covers is already covered by an earlier row")
            )
            unreachable.append({"rule": p["rule"], "reason": why})
    return {
        "conditions": {n: domains[n] for n in names},
        "inferred_values": inferred,
        "combinations": total,
        "rows": len(parsed),
        "default": [d["rule"] for d in defaults],
        "gaps": gaps,
        "overlaps": [{"rules": k, "combinations": v} for k, v in overlaps.items()],
        "redundant": [{"rules": k, "combinations": v} for k, v in redundant.items()],
        "unreachable": unreachable,
        "ok": not gaps and not overlaps and not unreachable,
    }


def _clip(items: list[str], n: int = 10) -> str:
    more = f" … and {len(items) - n} more" if len(items) > n else ""
    return "; ".join(items[:n]) + more


def markdown(r: dict) -> str:
    out = [
        f"Conditions: {', '.join(f'{k} ({len(v)})' for k, v in r['conditions'].items())} → "
        f"{r['combinations']} combinations, {r['rows']} rows"
        + (f", default {', '.join(r['default'])}" if r["default"] else ", no default"),
    ]
    if r["inferred_values"]:
        inferred = ", ".join(r["inferred_values"])
        out.append(f"Values inferred from the table (add `# values` lines to check them): {inferred}")
    out.append(f"Gaps: {len(r['gaps'])}" + (f": {_clip(r['gaps'])}" if r["gaps"] else ""))
    out.append(f"Overlaps: {len(r['overlaps'])}")
    out += [f"- {o['rules']}: {_clip(o['combinations'], 5)}" for o in r["overlaps"]]
    if r["redundant"]:
        out.append(f"Redundant (same outcome): {len(r['redundant'])}")
        out += [f"- {o['rules']}: {_clip(o['combinations'], 5)}" for o in r["redundant"]]
    out.append(f"Unreachable rows: {len(r['unreachable'])}")
    out += [f"- {u['rule']}: {u['reason']}" for u in r["unreachable"]]
    out.append("Result: " + ("complete, no overlaps" if r["ok"] else "needs fixing"))
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.file.exists():
        print(f"no such file: {a.file}", file=sys.stderr)
        return 2
    result = analyse(*load(a.file))
    print(json.dumps(result, indent=2) if a.json else markdown(result), end="" if not a.json else "\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
