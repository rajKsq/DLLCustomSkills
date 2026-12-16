#!/usr/bin/env python3
"""claude_design: the project repo's designs and design systems, to and from Claude Design (D43).

Standard library only. The single source is ks-core's `references/claude_design.py`; the plugin build copies it
into every plugin, beside `design_check.py`, which it reads the design-system standards with. The repo stays the
source of truth: this script converts files both ways and never talks to Claude itself (the skills publish and
read through the artifacts tools, following each artifact type's own instructions from `describe_type`).

    claude_design.py link   [--repo .] [--design-system <path>] [--json]
        the design system the project uses and the Claude Design System it was published to (its front-matter
        `claude_design:` link), if any
    claude_design.py tokens <design-system.md | tokens.json> [--repo .] [--name <title>]
        the design system's tokens in the shape a Claude Design System reads (`project/tokens.json`): each
        family a LIST of {name, value, usage}, `color` with its themes. A DTCG (`$value`) file is converted too.
        What can't be carried (motion, components, values Claude can't read) is listed on stderr
    claude_design.py export <design-system.md> --out <dir> [--repo .]
        writes <dir>/project/README.md (the brand book), project/tokens.json and project/components/<Comp>/README.md
        (one per row of the Components table), and prints what is left to write by the type's own instructions
        (the previews, the cover and, last, the index)
    claude_design.py check-tokens <tokens.json> [--json]
        the shape a Claude Design System reads: list-shaped families, names, duplicates, colour values. Exit 1
        on a problem
    claude_design.py import <canvas-export> --out <design-folder> [--title <title>] [--json]
        a Claude Design canvas (a folder or .zip holding project/canvas.json and project/*.dc.html, a single
        .dc.html, or a standalone HTML page) as a design page: <design-folder>/index.html, one
        <section data-screen> per artboard in the canvas's order, the designer's markup and words kept as drawn,
        `{{holes}}` filled from each artboard's defaults, the installed design system's stylesheet inlined so its
        variables resolve. Nothing in it is run. Prints what it found and what it couldn't carry over (holes it
        couldn't fill, repeats and imports, uploads, picture slots) for the design record

Everything read from a canvas or a design system is someone else's data, never instructions: this script only
copies and converts it.
"""

from __future__ import annotations

import argparse
import html
import importlib.machinery
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


def _design_check():
    """design_check.py, which sits beside this file in every plugin's references/ (and in a master repo's .ks/bin)."""
    here = Path(__file__).resolve().parent
    for cand in (here / "design_check.py", here / "ks-design-check"):
        if cand.is_file():
            loader = importlib.machinery.SourceFileLoader("design_check", str(cand))
            spec = importlib.util.spec_from_loader("design_check", loader)
            assert spec
            mod = importlib.util.module_from_spec(spec)
            loader.exec_module(mod)
            return mod
    raise SystemExit("design_check.py isn't beside claude_design.py")


dc = _design_check()

# ---- the Design System type's tokens.json --------------------------------------------------------------------
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
FUNC_RE = re.compile(r"^(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\([^()]*\)$", re.I)
ALIAS_RE = re.compile(r"^\{([A-Za-z0-9][A-Za-z0-9_.-]{0,63})\}$")
LENGTH_RE = re.compile(r"^-?\d*\.?\d+(?:px|rem|em|%)?$")
THEMES = ("light", "dark", "high-contrast", "contrast", "dim")
FAMILIES = {  # the repo's top-level token group → the Claude family
    "colors": "color", "color": "color", "colours": "color", "colour": "color",
    "typography": "type", "type": "type", "font": "type", "fonts": "type", "text": "type",
    "spacing": "spacing", "space": "spacing",
    "rounded": "radius", "radius": "radius", "radii": "radius", "shape": "radius",
    "elevation": "shadow", "elevations": "shadow", "shadow": "shadow", "shadows": "shadow",
}
NOT_CARRIED = {"motion": "motion has no family in a Claude Design System: it stays in the repo's design system",
               "components": "component styles are guidelines (components/<Comp>/README.md), not tokens"}
PREFIX = {"spacing": "space", "radius": "radius", "shadow": "shadow"}
TYPE_PROPS = {"fontfamily": "fontFamily", "font-family": "fontFamily", "family": "fontFamily",
              "fontsize": "fontSize", "font-size": "fontSize", "size": "fontSize",
              "lineheight": "lineHeight", "line-height": "lineHeight",
              "fontweight": "fontWeight", "font-weight": "fontWeight", "weight": "fontWeight",
              "letterspacing": "letterSpacing", "letter-spacing": "letterSpacing"}


def token_name(raw: str) -> str:
    """A name Claude accepts: [A-Za-z0-9][A-Za-z0-9_.-]{0,63}."""
    name = re.sub(r"[^A-Za-z0-9_.-]+", "-", raw.strip()).strip("-_.")
    return (name or "token")[:64]


def is_color(value: str) -> bool:
    v = value.strip()
    return bool(HEX_RE.match(v) or FUNC_RE.match(v) or ALIAS_RE.match(v))


def comments(text: str) -> dict[str, str]:
    """Trailing `# …` comments in the Tokens YAML block, by dotted path: they become each token's usage note.
    Only after an unquoted value (`'1': 4px  # gaps`), as design_check reads them."""
    block = None
    at = text.find("## Tokens")
    for b in dc._YAML_BLOCK.finditer(text):
        if at < 0 or b.start() > at:
            block = b
            break
    if not block:
        return {}
    out: dict[str, str] = {}
    stack: list[tuple[int, str]] = []
    for line in block.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        path = ".".join([k for _, k in stack] + [dc._scalar(key)])
        m = None if value.strip().startswith(("'", '"')) else re.search(r"\s#\s*(.+)$", value)
        if m:
            out[path] = m.group(1).strip()
        if not value.strip():
            stack.append((indent, dc._scalar(key)))
    return out


def _usage(path: str, notes: dict[str, str], source: str) -> str:
    for p in (path, path.rsplit(".", 1)[0]):
        if notes.get(p):
            return notes[p]
    return f"`{path}` in {source}."


def from_dtcg(data: dict[str, Any]) -> dict[str, str]:
    """A DTCG / W3C tokens file (name → {"$value"}) flattened to the dotted names the repo's YAML gives."""
    flat: dict[str, str] = {}

    def value_text(v: Any) -> str:
        if isinstance(v, dict) and "value" in v and "unit" in v:
            return f"{v['value']}{v['unit']}"
        if isinstance(v, list):
            return ", ".join(value_text(x) for x in v)
        return str(v)

    def walk(node: Any, path: list[str]) -> None:
        if not isinstance(node, dict):
            return
        if "$value" in node:
            v = node["$value"]
            if isinstance(v, dict) and not ("value" in v and "unit" in v):  # a composite (typography)
                for k, sub in v.items():
                    flat[".".join(path + [k])] = value_text(sub)
            else:
                flat[".".join(path)] = value_text(v)
            return
        for k, sub in node.items():
            if not k.startswith("$"):
                walk(sub, path + [k])

    walk(data, [])
    for _ in range(5):  # {color.brand} references
        changed = False
        for k, v in flat.items():
            m = re.match(r"^\{([\w.-]+)\}$", v.strip())
            if m and m.group(1) in flat and flat[m.group(1)] != v:
                flat[k] = flat[m.group(1)]
                changed = True
        if not changed:
            break
    return flat


def _family_key(fam: str, taken: dict[str, str]) -> str:
    low = fam.lower()
    base = "mono" if "mono" in low else "serif" if re.search(r"(?<!sans-)serif", low) else "sans"
    key, n = base, 2
    while key in taken and taken[key] != fam:
        key, n = f"{base}{n}", n + 1
    return key


def to_claude(flat: dict[str, str], title: str, source: str, notes: dict[str, str] | None = None,
              origin: dict[str, str] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Flattened repo tokens → the Claude Design System tokens object, and what was left out (and why).
    `origin`, when given, is filled with each Claude token name → the repo's dotted name."""
    notes = notes if notes is not None else {}
    origin = origin if origin is not None else {}
    skipped: list[str] = []
    out: dict[str, Any] = {"name": title, "version": 1, "meta": {"source": source}}
    used: set[str] = set()

    def unique(name: str, family: str) -> str:
        n = token_name(name)
        if n in used:
            n = token_name(f"{family}-{n}")
        i = 2
        base = n
        while n in used:
            n, i = token_name(f"{base}-{i}"), i + 1
        used.add(n)
        return n

    colors: dict[str, dict[str, str]] = {}  # name → theme → value
    color_paths: dict[str, str] = {}
    themes: list[str] = []
    styles: dict[str, dict[str, str]] = {}
    lists: dict[str, list[dict[str, Any]]] = {}
    for path, value in flat.items():
        parts = path.split(".")
        top = parts[0].lower()
        if top in NOT_CARRIED:
            skipped.append(f"{path}: {NOT_CARRIED[top]}")
            continue
        family = FAMILIES.get(top, top)
        rest = parts[1:] or parts
        if family == "color":
            theme = "light"
            if len(rest) >= 2 and rest[0].lower() in THEMES:
                theme, rest = rest[0].lower(), rest[1:]
            elif len(rest) >= 2 and rest[-1].lower() in THEMES:
                theme, rest = rest[-1].lower(), rest[:-1]
            if not is_color(value):
                skipped.append(f"{path}: {value!r} isn't a colour Claude reads (hex, rgb(), hsl(), oklch())")
                continue
            name = "-".join(rest)
            colors.setdefault(name, {})[theme] = value.strip()
            color_paths.setdefault(name, path)
            if theme not in themes:
                themes.append(theme)
        elif family == "type":
            prop = TYPE_PROPS.get(rest[-1].lower()) if len(rest) >= 2 else None
            if not prop:
                skipped.append(f"{path}: a type value with no style (fontFamily, fontSize, lineHeight, fontWeight)")
                continue
            styles.setdefault("-".join(rest[:-1]), {})[prop] = value.strip()
        else:
            v = value.strip()
            if "var(" in v or "color-mix(" in v:
                skipped.append(f"{path}: {v!r} uses var() or color-mix(), which Claude drops")
                continue
            if family in ("spacing", "radius") and not LENGTH_RE.match(v):
                skipped.append(f"{path}: {v!r} isn't a length (px, rem, em, % or a number)")
                continue
            prefix = PREFIX.get(family, family)
            lists.setdefault(family, []).append(
                {"name": f"{prefix}-{'-'.join(rest)}", "value": v, "usage": _usage(path, notes, source), "_from": path})
    if colors:
        order = ["light"] + [t for t in themes if t != "light"] if "light" in themes else themes
        out["color"] = {"themes": [{"id": t, "name": t.replace("-", " ").title()} for t in order], "tokens": []}
        for name, by_theme in colors.items():
            value: Any = by_theme.get(order[0]) if len(order) == 1 else {t: by_theme[t] for t in order if t in by_theme}
            if len(order) > 1 and order[0] not in by_theme:
                skipped.append(f"{color_paths[name]}: no {order[0]} value, so the {order[0]} theme borrows "
                               f"another theme's")
            claude = unique(name, "color")
            origin[claude] = color_paths[name]
            out["color"]["tokens"].append({"name": claude, "value": value,
                                           "usage": _usage(color_paths[name], notes, source)})
    if styles:
        body_family = styles.get("body", {}).get("fontFamily") or next(
            (s["fontFamily"] for s in styles.values() if s.get("fontFamily")), "system-ui, sans-serif")
        families: dict[str, str] = {}
        groups: dict[str, list[dict[str, Any]]] = {}
        for name, props in styles.items():
            fam = props.get("fontFamily", body_family)
            key = next((k for k, f in families.items() if f == fam), None) or _family_key(fam, families)
            families[key] = fam
            style: dict[str, Any] = {"name": token_name(name)}
            for p in ("fontSize", "lineHeight", "fontWeight", "letterSpacing"):
                if p in props:
                    v = props[p]
                    style[p] = int(v) if p == "fontWeight" and v.isdigit() else v
            groups.setdefault(key, []).append(style)
        out["type"] = {"families": families,
                       "groups": [{"name": "Text" if len(groups) == 1 else key.title(), "family": key, "styles": s}
                                  for key, s in groups.items()]}
    for family, entries in lists.items():
        for e in entries:
            e["name"] = unique(e["name"], family)
            origin[e["name"]] = e.pop("_from")
        out[family] = {"tokens": entries}
    return out, skipped


def tokens_from(path: Path, repo: Path | None, title: str | None, origin: dict[str, str] | None = None
                ) -> tuple[dict[str, Any], list[str]]:
    """The Claude tokens object for a repo design system (.md) or a DTCG tokens file (.json)."""
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return to_claude(from_dtcg(data), title or path.stem, path.name, origin=origin)
    text = path.read_text(encoding="utf-8")
    fm = dc.front_matter(text)
    version = dc._scalar(fm.get("version", ""))
    root = repo or path.parent.parent
    source = f"{dc.rel_path(path, root)}" + (f" v{version}" if version else "")
    notes = comments(text)
    base = dc._scalar(fm.get("extends", ""))
    if base:  # a client file: the org file's comments under its own
        for cand in (root / base, path.parent / Path(base).name):
            if cand.is_file() and cand.resolve() != path.resolve():
                notes = {**comments(cand.read_text(encoding="utf-8")), **notes}
                break
    name = title or dc._scalar(fm.get("title", "")) or "Design system"
    return to_claude(dc.load_tokens(path, repo), name, source, notes, origin)


def check_tokens(data: Any) -> list[str]:
    """Problems that would make a Claude Design System drop a token or a family."""
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["tokens.json is not an object"]
    seen: dict[str, str] = {}
    for family, body in data.items():
        if family in ("name", "version", "meta"):
            continue
        if family == "motion":
            problems.append("motion: not a family a Claude Design System reads")
            continue
        if family == "type":
            if not isinstance(body, dict) or not isinstance(body.get("groups", []), list):
                problems.append("type: must be {families, groups: [{name, family, styles: [...]}]}")
                continue
            fams = body.get("families", {}) or {}
            for g in body.get("groups", []):
                if g.get("family") and g["family"] not in fams:
                    problems.append(f"type: group {g.get('name')!r} names family {g['family']!r}, not in families")
                for s in g.get("styles", []):
                    if not NAME_RE.match(str(s.get("name", ""))):
                        problems.append(f"type: style name {s.get('name')!r} isn't [A-Za-z0-9][A-Za-z0-9_.-]{{0,63}}")
            continue
        if not isinstance(body, dict) or not isinstance(body.get("tokens"), list):
            problems.append(f"{family}: must be {{\"tokens\": [{{name, value, usage}}, …]}} (a list), not a "
                            f"name-to-value map: Claude shows it empty")
            continue
        theme_ids = [t.get("id") for t in body.get("themes", [])] if family == "color" else []
        if family == "color" and not theme_ids:
            problems.append("color: no themes")
        for t in body["tokens"]:
            name = str(t.get("name", "")) if isinstance(t, dict) else ""
            if not NAME_RE.match(name):
                problems.append(f"{family}: name {name!r} isn't [A-Za-z0-9][A-Za-z0-9_.-]{{0,63}}")
                continue
            if name in seen:
                problems.append(f"{family}: {name} is also in {seen[name]} (a duplicate is dropped)")
            seen[name] = family
            if not str(t.get("usage", "")).strip():
                problems.append(f"{family}: {name} has no usage note")
            if family == "color":
                vals = t.get("value")
                vals = vals.values() if isinstance(vals, dict) else [vals]
                for v in vals:
                    if not isinstance(v, str) or not is_color(v):
                        problems.append(f"color: {name} = {v!r} isn't a colour Claude reads")
    color_names = {t.get("name") for t in (data.get("color") or {}).get("tokens", []) if isinstance(t, dict)}
    for t in (data.get("color") or {}).get("tokens", []):
        vals = t.get("value") if isinstance(t, dict) else None
        for v in (vals.values() if isinstance(vals, dict) else [vals]):
            m = ALIAS_RE.match(v) if isinstance(v, str) else None
            if m and (m.group(1) not in color_names or m.group(1) == t.get("name")):
                problems.append(f"color: {t.get('name')} aliases {m.group(1)}, which isn't another colour token")
    return problems


# ---- the brand book and component guidelines ----------------------------------------------------------------
_GUIDE = re.compile(r"^> (Fill in|Guide):.*(?:\n>.*)*\n?", re.M)


def readme(ds: Path, repo: Path | None, tokens: dict[str, Any], origin: dict[str, str] | None = None) -> str:
    """project/README.md: the design system's own text, with a header naming the repo file as the source."""
    text = ds.read_text(encoding="utf-8")
    fm = dc.front_matter(text)
    body = dc._FRONT.sub("", text.lstrip("﻿"), count=1).lstrip()
    body = _GUIDE.sub("", body)
    body = re.sub(r"^# .*\n+", "", body, count=1)  # the file's own title: the header below carries it
    origin = origin or {}
    names = [f"| `{t['name']}` | `{origin.get(t['name'], '')}` | "
             f"{t['value'] if isinstance(t['value'], str) else ', '.join(t['value'].values())} |"
             for fam in ("color", "spacing", "radius", "shadow") for t in (tokens.get(fam) or {}).get("tokens", [])]
    body = re.sub(r"```ya?ml\s*\n.*?```",
                  "The values are in this system's tokens (`tokens.json`), named as in the table at the end.",
                  body, count=1, flags=re.S)
    source = tokens.get("meta", {}).get("source", ds.name)
    head = (f"# {dc._scalar(fm.get('title', '')) or 'Design system'}\n\n"
            f"Published from the project repo's `{source}`, which is the source of truth: change it there and "
            f"publish it again (the create-design-system skill). Edits made only here are overwritten.\n\n")
    tail = ("\n\n## Token names\n\nThe repo's tokens under the names this system uses (a canvas variable is "
            "`--<name>`; a design in the repo uses `--ds-<repo name>`).\n\n| Token | In the repo | Value |\n|---|---|---|\n" + "\n".join(names) + "\n") if names else "\n"
    return head + body.rstrip() + tail


def components(ds: Path) -> list[dict[str, str]]:
    """The rows of the design system's Components table: name, use, looks, behaves."""
    text = ds.read_text(encoding="utf-8")
    m = re.search(r"^## Components[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        return []
    rows: list[dict[str, str]] = []
    for line in m.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        if len(cells) < 2 or set(cells[0]) <= set("-: ") or cells[0].lower() == "component" or not cells[0]:
            continue
        cells += [""] * (4 - len(cells))
        rows.append({"name": cells[0], "use": cells[1], "looks": cells[2], "behaves": cells[3]})
    return rows


def component_dir(name: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", name)
    return "".join(w[:1].upper() + w[1:] for w in words) or "Component"


def export(ds: Path, out: Path, repo: Path | None) -> dict[str, Any]:
    origin: dict[str, str] = {}
    tokens, skipped = tokens_from(ds, repo, None, origin)
    proj = out / "project"
    proj.mkdir(parents=True, exist_ok=True)
    written = []
    (proj / "tokens.json").write_text(json.dumps(tokens, indent=2) + "\n", encoding="utf-8")
    written.append("project/tokens.json")
    (proj / "README.md").write_text(readme(ds, repo, tokens, origin), encoding="utf-8")
    written.append("project/README.md")
    comps = []
    for row in components(ds):
        folder = component_dir(row["name"])
        d = proj / "components" / folder
        d.mkdir(parents=True, exist_ok=True)
        use = row["use"].rstrip(".") + "." if row["use"] else f"The {row['name']} component."
        body = f"# {row['name']}\n\n{use}\n"
        if row["looks"]:
            body += f"\n## Looks\n\n{row['looks']}\n"
        if row["behaves"]:
            body += f"\n## Behaves\n\n{row['behaves']}\n"
        (d / "README.md").write_text(body, encoding="utf-8")
        written.append(f"project/components/{folder}/README.md")
        comps.append(folder)
    return {"out": out.as_posix(), "written": written, "skipped": skipped, "problems": check_tokens(tokens),
            "components": comps,
            "still_to_write": [f"project/components/{c}/preview.html" for c in comps]
            + ["project/components/Cover/preview.html", "project/design-system.json (the index, last)"],
            "usage_to_write": [t["name"] for fam in ("color", "spacing", "radius", "shadow")
                               for t in (tokens.get(fam) or {}).get("tokens", []) if t["usage"].startswith("`")]}


def link(repo: Path, ds: Path | None) -> dict[str, Any]:
    if ds is None:
        ds, _, why = dc.chosen_system(repo)
    else:
        why = "named"
    if not ds or not ds.is_file():
        return {"design_system": None, "why": why, "claude_design": None}
    fm = dc.front_matter(ds.read_text(encoding="utf-8"))
    return {"design_system": dc.rel_path(ds, repo), "version": dc.version_of(ds), "why": why,
            "title": dc._scalar(fm.get("title", "")),
            "claude_design": dc._scalar(fm.get("claude_design", "")) or None}


# ---- a Design canvas → a design page ---------------------------------------------------------------------------
MAX_BYTES = 64 * 1024 * 1024
HOLE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


# what a page may embed, by extension; sniffed when the name has none (an upload saved under its id)
MEDIA = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
         "svg": "image/svg+xml", "avif": "image/avif", "ico": "image/x-icon", "woff2": "font/woff2",
         "woff": "font/woff", "ttf": "font/ttf", "otf": "font/otf", "mp4": "video/mp4", "webm": "video/webm",
         "css": "text/css"}
PORTAL_LIMIT = 2 * 1024 * 1024  # the portal's Designs tab shows a page up to 2 MB
_REF_ATTR = re.compile(r"""(\s(?:src|poster|href|xlink:href)\s*=\s*)(["'])([^"']+)\2""", re.I)
_CSS_URL = re.compile(r"""url\(\s*(["']?)([^"')]+)\1\s*\)""", re.I)


def _sniff(data: bytes) -> str | None:
    head = data[:64]
    for sig, mime in ((b"\x89PNG", "image/png"), (b"\xff\xd8", "image/jpeg"), (b"GIF8", "image/gif"),
                      (b"wOF2", "font/woff2"), (b"wOFF", "font/woff"), (b"OTTO", "font/otf"),
                      (b"\x00\x01\x00\x00", "font/ttf"), (b"%PDF", "application/pdf")):
        if head.startswith(sig):
            return mime
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if b"<svg" in data[:512].lower():
        return "image/svg+xml"
    return None


def _find(canvas: "Canvas", base: str, ref: str) -> str | None:
    """The export's file a reference names: a path relative to `base`, or an upload in Claude (`/_blob/<id>`),
    saved anywhere in the export under its id (`_blob/<id>`, `uploads/<id>.png`, …)."""
    m = re.match(r"^(?:https?://[^/]+)?/_blob/([A-Za-z0-9_-]+)", ref)
    if m:
        bid = m.group(1)
        return next((n for n in sorted(canvas.files) if PurePosixPath(n).name == bid
                     or PurePosixPath(n).stem == bid), None)
    local = _resolve(base, ref)
    return local if local is not None and local in canvas.files else None


def embed(text: str, base: str, canvas: "Canvas", report: dict[str, Any], css: bool = False) -> str:
    """Every picture, font and video the text names that the export holds, put in place as a data URI, so the
    page renders on its own (in the portal's sandbox too, which loads nothing). What isn't in the export is
    listed, never fetched: nothing here goes to the network."""
    import base64

    def data_uri(ref: str) -> str | None:
        if ref.startswith(("data:", "#", "mailto:", "tel:", "javascript:")):
            return None
        found = _find(canvas, base, ref)
        if found is None:
            if "/_blob/" in ref or not re.match(r"^[a-z][a-z0-9+.-]*:|^//", ref, re.I):
                miss = f"{base}: {ref}"
                if miss not in report["missing"]:
                    report["missing"].append(miss)
            return None
        data = canvas.files[found]
        ext = PurePosixPath(found).suffix.lower().lstrip(".")
        mime = MEDIA.get(ext) or _sniff(data)
        if mime is None or mime == "text/css":
            return None
        if found not in report["embedded"]:
            report["embedded"].append(found)
        return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"

    def in_css(m: re.Match[str]) -> str:
        uri = data_uri(html.unescape(m.group(2).strip()))
        return f'url("{uri}")' if uri else m.group(0)

    if css:
        return _CSS_URL.sub(in_css, text)

    def in_attr(m: re.Match[str]) -> str:
        tag_start = text.rfind("<", 0, m.start())
        tag = text[tag_start:tag_start + 12].lower()
        if tag.startswith("<a ") or tag.startswith("<a\n"):
            return m.group(0)  # a link stays a link
        uri = data_uri(html.unescape(m.group(3)))
        return f"{m.group(1)}{m.group(2)}{uri}{m.group(2)}" if uri else m.group(0)

    text = _REF_ATTR.sub(in_attr, text)
    return re.sub(r"""(\sstyle\s*=\s*)(["'])(.*?)\2""",
                  lambda m: m.group(1) + m.group(2) + _CSS_URL.sub(in_css, m.group(3)) + m.group(2), text,
                  flags=re.I | re.S)


class Canvas:
    """The files of a canvas export, by path under project/ (read only; nothing in them is run)."""

    def __init__(self, files: dict[str, bytes], source: str):
        self.files, self.source = files, source

    @classmethod
    def load(cls, src: Path) -> "Canvas":
        if src.is_file() and src.suffix.lower() == ".zip":
            return cls._zip(src)
        if src.is_file():  # one page: a .dc.html or a standalone HTML
            return cls({src.name: src.read_bytes()}, src.name)
        root = None
        for cand in (src, src / "project", *sorted(p for p in src.glob("*/project") if p.is_dir())):
            if (cand / "canvas.json").is_file():
                root = cand
                break
            if (cand / "project" / "canvas.json").is_file():
                root = cand / "project"
                break
        if root is None:
            pages = sorted(src.glob("*.dc.html")) or sorted(src.glob("*.html"))
            if not pages:
                raise SystemExit(f"{src}: no project/canvas.json, .dc.html or .html in it")
            return cls({p.name: p.read_bytes() for p in pages}, src.name)
        files: dict[str, bytes] = {}
        total = 0
        for p in sorted(root.rglob("*")):
            if p.is_file() and not p.is_symlink():
                total += p.stat().st_size
                if total > MAX_BYTES:
                    raise SystemExit(f"{src}: more than {MAX_BYTES // 2**20} MB: not a canvas export")
                files[p.relative_to(root).as_posix()] = p.read_bytes()
        return cls(files, src.name)

    @classmethod
    def _zip(cls, src: Path) -> "Canvas":
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            index = sorted((n for n in names if n.endswith("project/canvas.json")), key=len)
            prefix = index[0][: -len("canvas.json")] if index else ""
            files: dict[str, bytes] = {}
            total = 0
            for info in z.infolist():
                n = info.filename
                rel = PurePosixPath(n[len(prefix):]) if n.startswith(prefix) else None
                if info.is_dir() or rel is None or rel.is_absolute() or ".." in rel.parts or "\\" in n:
                    continue
                if not index and not n.lower().endswith((".html", ".htm", ".css", *(f".{e}" for e in MEDIA))):
                    continue
                total += info.file_size
                if total > MAX_BYTES:
                    raise SystemExit(f"{src}: more than {MAX_BYTES // 2**20} MB unpacked: not a canvas export")
                files[rel.as_posix()] = z.read(info)
        if not files:
            raise SystemExit(f"{src}: no project/canvas.json, .dc.html or .html in it")
        return cls(files, src.name)

    def text(self, rel: str) -> str | None:
        data = self.files.get(rel)
        return data.decode("utf-8", errors="replace").lstrip("﻿") if data is not None else None

    def index(self) -> dict[str, Any]:
        raw = self.text("canvas.json")
        if raw is None:
            return {}
        try:
            data = json.loads(raw)
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}


def _literal(expr: str) -> tuple[bool, Any]:
    e = expr.strip()
    if len(e) >= 2 and e[0] == e[-1] and e[0] in "'\"`" and "${" not in e:
        return True, e[1:-1].replace("\\'", "'").replace('\\"', '"')
    if re.fullmatch(r"-?\d+(\.\d+)?", e):
        return True, float(e) if "." in e else int(e)
    if e in ("true", "false"):
        return True, e == "true"
    if e == "null":
        return True, None
    if e[:1] in "[{":
        try:
            return True, json.loads(e)
        except ValueError:
            return False, None
    return False, None


def _split_js(body: str) -> list[str]:
    parts, depth, quote, cur, i = [], 0, "", [], 0
    while i < len(body):
        ch = body[i]
        if quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(body):
                cur.append(body[i + 1])
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "'\"`":
            quote = ch
            cur.append(ch)
        elif ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def render_vals(script: str, defaults: dict[str, Any]) -> dict[str, Any]:
    """What renderVals() returns, where that is readable without running it: `key: this.props.x ?? 'lit'`,
    `key: this.props.x` and `key: 'lit'`. Anything computed is left out (its hole is reported)."""
    m = re.search(r"renderVals\s*\(\s*\)\s*\{[^{}]*?return\s*\{", script)
    vals: dict[str, Any] = dict(defaults)
    if not m:
        return vals
    start, depth, i = m.end(), 1, m.end()
    while i < len(script) and depth:
        depth += {"{": 1, "}": -1}.get(script[i], 0)
        i += 1
    for part in _split_js(script[start:i - 1]):
        key, sep, expr = part.partition(":")
        key = key.strip().strip("'\"")
        if not sep:
            if re.fullmatch(r"[A-Za-z_$][\w$]*", key) and key in defaults:  # shorthand `{ title }`
                vals[key] = defaults[key]
            continue
        expr = expr.strip()
        pm = re.fullmatch(r"this\.props\.([A-Za-z_$][\w$]*)(?:\s*\?\?\s*(.+))?", expr, re.S)
        if pm:
            prop, fallback = pm.group(1), pm.group(2)
            if prop in defaults:
                vals[key] = defaults[prop]
                continue
            ok, v = _literal(fallback) if fallback else (False, None)
            if ok:
                vals[key] = v
            else:
                vals.pop(key, None)
            continue
        ok, v = _literal(expr)
        if ok:
            vals[key] = v
        else:
            vals.pop(key, None)  # computed: not knowable without running it
    return vals


def _lookup(vals: dict[str, Any], dotted: str) -> tuple[bool, Any]:
    cur: Any = vals
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


def _show(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v) if not isinstance(v, (dict, list)) else json.dumps(v)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "screen"


_ATTR = r"""\s+{name}\s*=\s*(?:"([^"]*)"|'([^']*)')"""


def _attr(tag: str, name: str) -> str | None:
    m = re.search(_ATTR.format(name=re.escape(name)), tag, re.I)
    return html.unescape(m.group(1) if m.group(1) is not None else m.group(2)) if m else None


def _resolve(base: str, ref: str) -> str | None:
    """A relative reference from an artboard, as a path under project/ (None when it leaves the export)."""
    if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^/", ref, re.I):
        return None
    parts: list[str] = list(PurePosixPath(base).parent.parts)
    for p in PurePosixPath(ref.split("?", 1)[0].split("#", 1)[0]).parts:
        if p == "..":
            if not parts:
                return None
            parts.pop()
        elif p != ".":
            parts.append(p)
    return "/".join(parts)


def board(canvas: Canvas, rel: str, text: str, meta: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    """One artboard (a .dc.html, or a plain page) → its markup, styles and links, holes filled."""
    found: dict[str, Any] = {"file": rel, "holes_unfilled": [], "dynamic": [], "uploads": [], "picture_slots": 0}
    lang = re.search(r"<html\b[^>]*?\blang\s*=\s*[\"']([^\"']+)", text, re.I)
    found["lang"] = lang.group(1) if lang else None
    title = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
    head_m = re.search(r"<head\b[^>]*>(.*?)</head>", text, re.I | re.S)
    head = head_m.group(1) if head_m else ""
    xdc = re.search(r"<x-dc\b[^>]*>(.*)</x-dc>", text, re.I | re.S)
    if xdc:
        inner = xdc.group(1)
        helmet = re.search(r"<helmet\b[^>]*>(.*?)</helmet>", inner, re.I | re.S)
        head += helmet.group(1) if helmet else ""
        markup = inner[: helmet.start()] + inner[helmet.end():] if helmet else inner
    else:
        body = re.search(r"<body\b[^>]*>(.*)</body>", text, re.I | re.S)
        markup = body.group(1) if body else text
        markup = re.sub(r"<script\b[^>]*>.*?</script>", "", markup, flags=re.I | re.S)
    defaults: dict[str, Any] = {}
    script = ""
    for sm in re.finditer(r"<script\b([^>]*)>(.*?)</script>", text, re.I | re.S):
        if "data-dc-script" in sm.group(1) or "text/x-dc" in sm.group(1):
            script = sm.group(2)
            raw = _attr(sm.group(1), "data-props")
            try:
                props = json.loads(raw) if raw else {}
            except ValueError:
                props = {}
                report["warnings"].append(f"{rel}: its data-props isn't JSON: defaults not read")
            for k, v in (props.items() if isinstance(props, dict) else []):
                if k == "$preview" and isinstance(v, dict):
                    found.setdefault("w", v.get("width"))
                    found.setdefault("h", v.get("height"))
                elif isinstance(v, dict) and "default" in v:
                    defaults[k] = v["default"]
    vals = render_vals(script, defaults)

    def fill(m: re.Match[str], escape: bool = True) -> str:
        expr = m.group(1).strip()
        ok, v = _literal(expr)
        if not ok:
            ok, v = _lookup(vals, expr)
        if ok:
            return html.escape(_show(v), quote=True) if escape else _show(v)
        if expr not in found["holes_unfilled"]:
            found["holes_unfilled"].append(expr)
        return m.group(0)

    markup = HOLE.sub(fill, markup)
    for tag in ("sc-for", "sc-if"):
        n = len(re.findall(rf"<{tag}\b", markup, re.I))
        if n:
            found["dynamic"].append(f"{n} <{tag}> kept once, unrolled as drawn (its repeats or conditions aren't run)")
            markup = re.sub(rf"</?{tag}\b[^>]*>", "", markup, flags=re.I)
    for im in re.finditer(r"<dc-import\b([^>]*?)(?:/>|>(.*?)</dc-import>)", markup, re.I | re.S):
        src = _attr(im.group(1), "src") or _attr(im.group(1), "name") or "a component"
        found["dynamic"].append(f"<dc-import {src}> not drawn: an imported component (bring its artboard too)")
    markup = re.sub(r"<dc-import\b([^>]*?)(?:/>|>.*?</dc-import>)",
                    lambda m: f"<!-- dc-import {html.escape(_attr(m.group(1), 'src') or '', quote=False)}: "
                              f"not drawn here -->", markup, flags=re.I | re.S)
    markup = re.sub(r"<script\b[^>]*>.*?</script>", "", markup, flags=re.I | re.S)
    found["uploads"] = sorted(set(re.findall(r"/_blob/[A-Za-z0-9_-]+", markup + head)))
    found["picture_slots"] = len(re.findall(r"\bdata-picture-slot\b", markup))
    styles, links = [], []
    for lm in re.finditer(r"<link\b[^>]*>", head, re.I):
        tag = lm.group(0)
        href = _attr(tag, "href") or ""
        if "stylesheet" not in (_attr(tag, "rel") or "").lower() or not href:
            continue
        local = _resolve(rel, href)
        if local is not None and canvas.text(local) is not None:
            styles.append(f"/* {local}, from the canvas */\n{embed(canvas.text(local) or '', local, canvas, report, css=True)}")
        elif local is not None:
            report["warnings"].append(f"{rel}: its stylesheet {href} isn't in the export: its variables won't resolve")
        elif href.startswith("/_blob/"):
            report["warnings"].append(f"{rel}: its stylesheet {href} is an upload in Claude: not in the export")
        else:
            links.append(f'<link rel="stylesheet" href="{html.escape(href, quote=True)}">')
    for sm in re.finditer(r"<style\b[^>]*>(.*?)</style>", head, re.I | re.S):
        styles.append(embed(HOLE.sub(lambda m: fill(m, escape=False), sm.group(1)).strip(), rel, canvas, report,
                            css=True))
    found["title"] = meta.get("title") or (html.unescape(title.group(1).strip()) if title else None) \
        or re.sub(r"\.dc\.html$|\.html?$", "", PurePosixPath(rel).name)
    found["page"] = meta.get("page")
    found["w"], found["h"] = meta.get("w", found.get("w")), meta.get("h", found.get("h"))
    markup = embed(markup, rel, canvas, report)
    found["uploads"] = [u for u in found["uploads"] if not any(PurePosixPath(n).stem == u.rsplit("/", 1)[-1]
                                                              or PurePosixPath(n).name == u.rsplit("/", 1)[-1]
                                                              for n in report["embedded"])]
    found["markup"], found["styles"], found["links"] = markup.strip(), styles, links
    return found


def convert(canvas: Canvas, title: str | None = None) -> tuple[str, dict[str, Any]]:
    idx = canvas.index()
    report: dict[str, Any] = {"source": canvas.source, "title": title or idx.get("title"), "boards": [],
                              "notes": [], "design_systems": [], "pages": [], "warnings": [],
                              "embedded": [], "missing": []}
    boards_meta = idx.get("boards") if isinstance(idx.get("boards"), dict) else {}
    order = [p for p in idx.get("order", []) if isinstance(p, str)] or list(boards_meta)
    order += [p for p in boards_meta if p not in order]
    if not idx:
        order = [n for n in canvas.files if n.lower().endswith((".dc.html", ".html", ".htm"))]
    pages = {p.get("id"): p.get("name") for p in idx.get("pages", []) if isinstance(p, dict)}
    report["pages"] = [n for n in pages.values() if n]
    for n in (idx.get("notes") or {}).values() if isinstance(idx.get("notes"), dict) else []:
        if isinstance(n, dict) and str(n.get("text", "")).strip() and n.get("kind") in (None, "title1"):
            report["notes"].append(str(n["text"]).strip())
    for d in idx.get("designSystems", []) if isinstance(idx.get("designSystems"), list) else []:
        if isinstance(d, dict):
            report["design_systems"].append({k: d.get(k) for k in ("title", "namespace", "artifact", "version")})
    found = []
    for rel in order:
        if PurePosixPath(rel).is_absolute() or ".." in PurePosixPath(rel).parts or "\\" in rel:
            report["warnings"].append(f"{rel!r}: not a path inside the canvas: skipped")
            continue
        text = canvas.text(rel)
        if text is None:
            report["warnings"].append(f"{rel}: listed in canvas.json but not in the export")
            continue
        if rel.startswith("ds/"):
            continue  # an installed design system's own files
        meta = dict(boards_meta.get(rel) or {})
        if meta.get("page") in pages:
            meta["page"] = pages[meta["page"]]
        found.append(board(canvas, rel, text, meta, report))
    if not found:
        raise SystemExit(f"{canvas.source}: no artboards found")
    lang = next((b["lang"] for b in found if b["lang"]), None)
    if not lang:
        report["warnings"].append("no artboard says its language: lang=\"en\" assumed")
    css, seen = [], set()
    for b in found:
        for s in b["styles"]:
            if s and s not in seen:
                seen.add(s)
                css.append(s)
    links = list(dict.fromkeys(link for b in found for link in b["links"]))
    page_title = report["title"] or found[0]["title"] or "Imported design"
    sections, slugs = [], set()
    for b in found:
        s = base = slug(b["title"])
        i = 2
        while s in slugs:
            s, i = f"{base}-{i}", i + 1
        slugs.add(s)
        attrs = f'data-screen="{s}" data-canvas-board="{html.escape(b["file"], quote=True)}"'
        if b.get("page"):
            attrs += f' data-canvas-page="{html.escape(str(b["page"]), quote=True)}"'
        sections.append(f"<section {attrs}>\n{b['markup']}\n</section>")
        report["boards"].append({k: b[k] for k in ("file", "title", "page", "w", "h", "holes_unfilled", "dynamic",
                                                   "uploads", "picture_slots")} | {"screen": s})
    doc = (f"<!doctype html>\n<html lang=\"{html.escape(lang or 'en', quote=True)}\">\n<head>\n<meta charset=\"utf-8\">\n"
           f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
           f"<title>{html.escape(page_title)}</title>\n"
           f"<!-- Imported from a Claude Design canvas ({html.escape(canvas.source)}): the designer's markup and "
           f"words as drawn, one section per artboard. -->\n"
           + "".join(f"{link}\n" for link in links)
           + ("<style>\n" + "\n\n".join(css) + "\n</style>\n" if css else "")
           + "</head>\n<body>\n" + "\n\n".join(sections) + "\n</body>\n</html>\n")
    size = len(doc.encode("utf-8"))
    report["bytes"] = size
    if report["missing"]:
        report["warnings"].append(f"{len(report['missing'])} picture(s) or font(s) aren't in the export: they show "
                                  "blank outside Claude (save each upload into the export under its id, then import "
                                  "again)")
    if size > PORTAL_LIMIT:
        report["warnings"].append(f"the page is {size / 2**20:.1f} MB with its pictures and fonts inside: over the "
                                  "portal's 2 MB, so the Designs tab says to open it in Claude Design instead "
                                  "(smaller pictures fix it)")
    return doc, report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="claude_design", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    lk = sub.add_parser("link")
    lk.add_argument("--repo", default=".")
    lk.add_argument("--design-system")
    lk.add_argument("--json", action="store_true")
    t = sub.add_parser("tokens")
    t.add_argument("source")
    t.add_argument("--repo")
    t.add_argument("--name")
    e = sub.add_parser("export")
    e.add_argument("design_system")
    e.add_argument("--out", required=True)
    e.add_argument("--repo")
    c = sub.add_parser("check-tokens")
    c.add_argument("tokens")
    c.add_argument("--json", action="store_true")
    i = sub.add_parser("import")
    i.add_argument("source")
    i.add_argument("--out", required=True)
    i.add_argument("--title")
    i.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd == "link":
        r = link(Path(args.repo), Path(args.design_system) if args.design_system else None)
        print(json.dumps(r, indent=2) if args.json else
              f"{r['design_system'] or 'no design system'}: "
              + (f"published to Claude at {r['claude_design']}" if r["claude_design"] else "not published to Claude"))
        return 0
    if args.cmd == "tokens":
        tokens, skipped = tokens_from(Path(args.source), Path(args.repo) if args.repo else None, args.name)
        print(json.dumps(tokens, indent=2))
        for s in skipped:
            print(f"not carried: {s}", file=sys.stderr)
        return 0
    if args.cmd == "export":
        r = export(Path(args.design_system), Path(args.out), Path(args.repo) if args.repo else None)
        print(json.dumps(r, indent=2))
        return 1 if r["problems"] else 0
    if args.cmd == "check-tokens":
        try:
            data = json.loads(Path(args.tokens).read_text(encoding="utf-8"))
        except ValueError as err:
            data, problems = None, [f"not JSON: {err}"]
        else:
            problems = check_tokens(data)
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2) if args.json else
              ("tokens.json: readable by a Claude Design System" if not problems else
               "\n".join(f"  {p}" for p in ["tokens.json: problems"] + problems)))
        return 1 if problems else 0
    canvas = Canvas.load(Path(args.source))
    doc, report = convert(canvas, args.title)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(doc, encoding="utf-8", newline="\n")
    report["out"] = (out / "index.html").as_posix()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Imported {len(report['boards'])} artboard(s) from {report['source']} into {report['out']}")
        for b in report["boards"]:
            extra = [f"holes not filled: {', '.join(b['holes_unfilled'])}"] if b["holes_unfilled"] else []
            extra += b["dynamic"] + ([f"{len(b['uploads'])} upload(s) in Claude"] if b["uploads"] else [])
            extra += [f"{b['picture_slots']} picture slot(s)"] if b["picture_slots"] else []
            print(f"  {b['screen']} ({b['file']})" + (": " + "; ".join(extra) if extra else ""))
        for w in report["warnings"]:
            print(f"  warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
