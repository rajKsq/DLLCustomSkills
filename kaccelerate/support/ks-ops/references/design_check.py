#!/usr/bin/env python3
"""design_check: does a design follow the project's design system, WCAG 2.2 AA and its requirements?

Standard library only. The single source is ks-core's `references/design_check.py`; the plugin build copies it
into every plugin (`references/design_check.py`) and a master repo carries it as `.ks/bin/ks-design-check`, which
its CI runs on every saved design. Skills that make or change UI run it before they show anything as ready
(the design-screens, build-prototype, prototype and polish-ui skills).

    design_check.py systems [--repo .] [--json]
        the design-system standards the project has, and the one it uses (`design_system:` in .ks/project.yaml,
        else the only one; a client file extends the org one)
    design_check.py tokens  <design-system.md> [--json]
        the flattened tokens (a client file merged over the org file it extends)
    design_check.py css     <design-system.md>
        a `:root { --ds-… }` block of every token, for a design to use: var(--ds-colors-primary)
    design_check.py check   <file-or-folder> [<more> …] [--design-system <path>] [--mode system|own|named]
                            [--repo .] [--journey JRN-nnn] [--record <design record .md>] [--json]
        check HTML, CSS and component files: every colour, font, font size, radius, spacing, shadow and duration
        resolves to a token (DS-…); accessibility (WCAG 2.2 AA, computed where it can be); every screen and action
        traces to a requirement that exists and is in the current phase; with --journey, every in-scope
        requirement of the journey has a screen. Exit 1 when anything is an error. Craft warnings (kind `craft`,
        never errors) flag cheap-to-spot habits of generated interfaces: side-stripe borders, gradient text, hard
        offset and glow shadows, stripes, marquees, bounce easing, emoji icons, cramped or loose type, grey on
        colour, buzzword copy, em dashes everywhere and broken images (adapted from Impeccable, Apache-2.0; see
        ks-ui-craft's references/design-critique.md §3).
    design_check.py ci      [--repo .] [--json]
        what a master repo's CI runs: every design under artifacts/ux/designs/ (errors block) and every prototype
        under artifacts/prototypes/ that uses the project's design system (warnings only: a prototype is for
        agreeing requirements, its engine supplies the colours a design system leaves out)

Where a design's look comes from (`--mode`, or `design_system:` in its record), D40:
- system (default): a project design system in standards/. Adherence is enforced: an off-system value is an error.
- named: a published design system the person picked (Carbon, Material 3, Fluent 2, SLDS, GOV.UK, Polaris, …),
  loaded from its own package or CDN; record `design_system: {mode: named, name: Carbon, version: "11"}`.
  Its variables come from its stylesheet, so they can't be resolved here: adherence is judged in review, and
  values that are neither the page's own tokens nor the system's are `consistency` warnings.
- own: the design's own visual direction, declared as custom properties on the page (`:root { --brand: … }`);
  record `design_system: {mode: own}`. A value that isn't one of the page's own tokens is a `consistency`
  warning, never an error. Nothing about the look is locked.
Accessibility, requirement traces and the record's checks are the same in every mode, and their errors still block.

Tolerated without a token (documented in the design-screens skill): the CSS keywords transparent, currentColor,
inherit, initial, unset, revert, none and auto; 0; a token colour at any opacity (its RGB is a token's); radii
50%, 999px and 9999px (circles and pills); font sizes 100% and 1em; the generic font families; 1px and 2px in
borders and outlines (hairlines are not spacing). Everything else must be a token.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# ---- tokens ------------------------------------------------------------------------------------------------
_YAML_BLOCK = re.compile(r"```ya?ml\s*\n(.*?)```", re.S)
_FRONT = re.compile(r"^(?:<!--\s*)?---\s*\n(.*?)\n---", re.S)
REF = re.compile(r"^\{([\w.-]+)\}$")


def _scalar(v: str) -> str:
    return v.strip().strip("'\"").strip()


def _split_top(text: str, sep: str = ",") -> list[str]:
    """Split on `sep` outside quotes, brackets and parentheses."""
    parts, depth, quote, cur = [], 0, "", []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def _inline_map(value: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in _split_top(value.strip()[1:-1]):
        k, _, v = part.partition(":")
        if k.strip():
            out[_scalar(k)] = _scalar(v)
    return out


def front_matter(text: str) -> dict[str, str]:
    """Top-level `key: value` pairs of a file's front-matter (a value that is a map stays its raw text)."""
    m = _FRONT.match(text.lstrip("﻿"))
    if not m:
        return {}
    out: dict[str, str] = {}
    key = ""
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t" and key:  # a nested line: kept on the parent as raw text
            out[key] = (out[key] + "\n" + line.strip()).strip()
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        out[key] = value.split(" #", 1)[0].strip()
    return out


def nested(raw: str) -> dict[str, str]:
    """A front-matter value that is a map: `{path: x, version: y}` or indented `path: x` lines."""
    raw = raw.strip()
    if raw.startswith("{"):
        return _inline_map(raw)
    out = {}
    for line in raw.splitlines():
        k, _, v = line.partition(":")
        if k.strip() and v.strip():
            out[k.strip()] = _scalar(v)
    return out


def parse_tokens(text: str) -> dict[str, str]:
    """Every token in a design-system standard's Tokens YAML block (the create-design-system skill's format),
    flattened to dotted names (`colors.primary`, `typography.body.fontSize`), with `{colors.primary}`
    references resolved. A reader for that block's shape, not a YAML parser."""
    block = None
    tokens_at = text.find("## Tokens")
    for b in _YAML_BLOCK.finditer(text):
        if tokens_at < 0 or b.start() > tokens_at:
            block = b
            break
    if not block:
        return {}
    out: dict[str, str] = {}
    stack: list[tuple[int, str]] = []  # (indent, key) of the open parents
    for line in block.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        key, value = _scalar(key), value.strip()
        if not value.startswith(("'", '"')):
            value = value.split(" #", 1)[0].strip()  # a trailing comment
        while stack and stack[-1][0] >= indent:
            stack.pop()
        path = ".".join([k for _, k in stack] + [key])
        if value.startswith("{"):
            for k, v in _inline_map(value).items():
                out[f"{path}.{k}"] = v
        elif value:
            out[path] = _scalar(value)
        else:
            stack.append((indent, key))
    for _ in range(5):  # resolve references, a few levels deep
        changed = False
        for k, v in out.items():
            m = REF.match(v)
            if m and m.group(1) in out:
                out[k] = out[m.group(1)]
                changed = True
        if not changed:
            break
    return out


def load_tokens(ds: Path, repo: Path | None = None) -> dict[str, str]:
    """A design system's tokens; a client file's `extends:` org file is read first and overridden."""
    text = ds.read_text(encoding="utf-8")
    fm = front_matter(text)
    tokens: dict[str, str] = {}
    base = _scalar(fm.get("extends", ""))
    if base:
        root = repo or ds.parent.parent
        for cand in (root / base, ds.parent / Path(base).name):
            if cand.is_file() and cand.resolve() != ds.resolve():
                tokens.update(load_tokens(cand, repo))
                break
    tokens.update(parse_tokens(text))
    return tokens


def css_var(name: str) -> str:
    return "--ds-" + re.sub(r"[^A-Za-z0-9-]", "-", name.replace(".", "-"))


def token_css(tokens: dict[str, str]) -> str:
    decls = [f"  {css_var(k)}: {v};" for k, v in tokens.items() if re.match(r"^[#\w\s,.'\"()%/-]+$", v)]
    return ":root {\n" + "\n".join(decls) + "\n}\n"


# ---- colours -----------------------------------------------------------------------------------------------
NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
    "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0", "yellow": "#ffff00", "orange": "#ffa500",
    "purple": "#800080", "navy": "#000080", "teal": "#008080", "maroon": "#800000", "olive": "#808000",
    "lime": "#00ff00", "aqua": "#00ffff", "cyan": "#00ffff", "fuchsia": "#ff00ff", "magenta": "#ff00ff",
    "pink": "#ffc0cb", "brown": "#a52a2a", "gold": "#ffd700", "indigo": "#4b0082", "violet": "#ee82ee",
    "beige": "#f5f5dc", "coral": "#ff7f50", "crimson": "#dc143c", "darkgray": "#a9a9a9", "lightgray": "#d3d3d3",
    "whitesmoke": "#f5f5f5", "tomato": "#ff6347", "salmon": "#fa8072", "khaki": "#f0e68c", "ivory": "#fffff0",
}
COLOR_RE = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\([^)]*\)|(?<![-\w/.])(?:" + "|".join(NAMED) + r")(?![-\w.])", re.I
)
KEYWORDS = {"transparent", "currentcolor", "inherit", "initial", "unset", "revert", "none", "auto"}


def to_rgba(value: str) -> tuple[int, int, int, float] | None:
    v = value.strip().lower()
    if v in NAMED:
        v = NAMED[v]
    if v.startswith("#"):
        h = v[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8) or not re.fullmatch(r"[0-9a-f]+", h):
            return None
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), round(a, 3)
    m = re.match(r"(rgba?|hsla?)\((.*)\)", v)
    if not m:
        return None
    nums = [p for p in re.split(r"[\s,/]+", m.group(2).strip()) if p]
    try:
        if m.group(1).startswith("rgb"):
            rgb = [round(float(p[:-1]) * 2.55) if p.endswith("%") else round(float(p)) for p in nums[:3]]
            a = nums[3] if len(nums) > 3 else "1"
            alpha = float(a[:-1]) / 100 if a.endswith("%") else float(a)
            return rgb[0], rgb[1], rgb[2], round(alpha, 3)
        hue = float(nums[0].rstrip("deg")) / 360
        sat, light = float(nums[1].rstrip("%")) / 100, float(nums[2].rstrip("%")) / 100
        r, g, b = colorsys.hls_to_rgb(hue, light, sat)
        a = nums[3] if len(nums) > 3 else "1"
        alpha = float(a[:-1]) / 100 if a.endswith("%") else float(a)
        return round(r * 255), round(g * 255), round(b * 255), round(alpha, 3)
    except (ValueError, IndexError):
        return None


def hexed(rgba: tuple[int, int, int, float]) -> str:
    return "#%02x%02x%02x" % rgba[:3] + ("" if rgba[3] >= 1 else f"@{rgba[3]:g}")


def luminance(rgb: tuple[int, int, int, float]) -> float:
    def ch(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def contrast(a: tuple[int, int, int, float], b: tuple[int, int, int, float]) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


# ---- lengths -----------------------------------------------------------------------------------------------
LEN = re.compile(r"^(-?\d*\.?\d+)(px|rem|em|pt)?$")


def px(value: str) -> float | None:
    m = LEN.match(value.strip().lower())
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2) or ("px" if float(m.group(1)) == 0 else "")
    if not unit:
        return None
    return abs(n * {"px": 1, "rem": 16, "em": 16, "pt": 4 / 3}[unit])


def ms(value: str) -> float | None:
    m = re.match(r"^(\d*\.?\d+)(ms|s)$", value.strip().lower())
    return float(m.group(1)) * (1 if m.group(2) == "ms" else 1000) if m else None


class Scale:
    """What the design system allows, by kind."""

    def __init__(self, tokens: dict[str, str]):
        self.tokens = tokens
        self.colors = {}  # rgb hex -> token names
        self.fonts: set[str] = set()
        self.sizes: dict[float, str] = {}
        self.radii: dict[float, str] = {}
        self.spacing: dict[float, str] = {}
        self.shadows: dict[str, str] = {}
        self.durations: dict[float, str] = {}
        for name, value in tokens.items():
            top, last = name.split(".", 1)[0].lower(), name.rsplit(".", 1)[-1].lower()
            rgba = to_rgba(value) if COLOR_RE.fullmatch(value.strip()) or value.strip().startswith("#") else None
            if rgba:
                self.colors.setdefault(hexed(rgba[:3] + (1.0,)), []).append(name)
            if last in ("fontfamily", "font-family", "family"):
                for fam in _split_top(value):
                    self.fonts.add(_scalar(fam).lower())
            if last in ("fontsize", "font-size", "size") and top == "typography" and px(value) is not None:
                self.sizes[px(value)] = name
            if (top in ("rounded", "radius", "radii") or last == "radius") and px(value) is not None:
                self.radii[px(value)] = name
            if top in ("spacing", "space") and px(value) is not None:
                self.spacing[px(value)] = name
            if top in ("elevation", "shadow", "shadows", "elevations"):
                self.shadows[_norm(value)] = name
            if top == "motion" and ms(value) is not None:
                self.durations[ms(value)] = name
        self.vars = {css_var(k): v for k, v in tokens.items()}

    @classmethod
    def from_page(cls, values: dict[str, str]) -> "Scale":
        """A design's own token set: the custom properties its page declares, sorted by what each value is."""
        s = cls({})
        for name, value in values.items():
            v = value.strip()
            for lit in COLOR_RE.findall(v):
                rgba = to_rgba(lit)
                if rgba:
                    s.colors.setdefault(hexed(rgba[:3] + (1.0,)), []).append(name)
            length = px(v)
            if length is not None:
                for scale in (s.sizes, s.radii, s.spacing):
                    scale.setdefault(length, name)
            if ms(v) is not None:
                s.durations.setdefault(ms(v), name)
            if re.search(r"\d+(px|rem|em)?\s+\d", v) and COLOR_RE.search(v):
                s.shadows.setdefault(_norm(v), name)
            if ("," in v or v[:1] in "'\"") and not COLOR_RE.search(v) and length is None:
                for fam in _split_top(v):
                    s.fonts.add(_scalar(fam).lower())
        return s


def _norm(v: str) -> str:
    return re.sub(r"\s+", " ", v.strip().lower())


# ---- CSS -----------------------------------------------------------------------------------------------------
class Decl:
    def __init__(self, prop: str, value: str, where: str, selector: str, file: str, line: int):
        self.prop, self.value, self.where, self.selector, self.file, self.line = prop, value, where, selector, file, line


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def parse_css(css: str, file: str, base_line: int = 1) -> list[list[Decl]]:
    """Declaration blocks of a stylesheet, each a list of declarations with its selector and line."""
    css_clean = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), css, flags=re.S)
    blocks: list[list[Decl]] = []
    stack: list[str] = []
    i, start = 0, 0
    while i < len(css_clean):
        ch = css_clean[i]
        if ch == "{":
            stack.append(css_clean[start:i].strip())
            start = i + 1
        elif ch == "}":
            body = css_clean[start:i]
            sel = stack.pop() if stack else ""
            if ":" in body and not sel.startswith("@"):
                decls = []
                for raw in _split_top(body, ";"):
                    prop, sep, value = raw.partition(":")
                    if not sep or not prop.strip():
                        continue
                    lead = raw[: len(raw) - len(raw.lstrip())]
                    off = start + body.find(raw) + len(lead)
                    value = re.sub(r"\s*!important\s*$", "", value.strip())
                    decls.append(Decl(prop.strip().lower(), value, f"{sel}", sel, file,
                                      base_line + _line(css_clean, off) - 1))
                if decls:
                    blocks.append(decls)
            start = i + 1
        elif ch == ";" and not stack:
            start = i + 1  # an @import or @charset at the top
        i += 1
    return blocks


def parse_inline(style: str, where: str, file: str, line: int) -> list[Decl]:
    decls = []
    for raw in _split_top(style, ";"):
        prop, sep, value = raw.partition(":")
        if sep and prop.strip():
            decls.append(Decl(prop.strip().lower(), re.sub(r"\s*!important\s*$", "", value.strip()), where, "",
                              file, line))
    return decls


# ---- HTML ----------------------------------------------------------------------------------------------------
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
INTERACTIVE = {"button", "a", "input", "select", "textarea", "summary"}


class Page(HTMLParser):
    def __init__(self, file: str):
        super().__init__(convert_charrefs=True)
        self.file = file
        self.elements: list[dict[str, Any]] = []
        self.stack: list[dict[str, Any]] = []
        self.styles: list[tuple[str, int]] = []
        self._in_style: tuple[int, list[str]] | None = None
        self.lang: str | None = None
        self.has_html = False
        self.path: Path | None = None
        self.texts: list[tuple[int, str]] = []  # visible text (not scripts or styles), with its line

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "html":
            self.has_html, self.lang = True, a.get("lang")
        if tag == "style":
            self._in_style = (line, [])
            return
        el = {"tag": tag, "attrs": a, "line": line, "text": "", "parents": list(self.stack)}
        self.elements.append(el)
        if tag not in VOID:
            self.stack.append(el)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1]["tag"] == tag:
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._in_style:
            self.styles.append(("".join(self._in_style[1]), self._in_style[0]))
            self._in_style = None
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._in_style[1].append(data)
            return
        for el in self.stack:
            el["text"] += data
        if not any(el["tag"] in ("script", "noscript", "template") for el in self.stack):
            self.texts.append((self.getpos()[0], data))


def describe(el: dict[str, Any]) -> str:
    a = el["attrs"]
    bits = el["tag"]
    if a.get("id"):
        bits += f"#{a['id']}"
    if a.get("class"):
        bits += "." + ".".join(a["class"].split()[:2])
    if a.get("data-trace"):
        bits += f' [data-trace="{a["data-trace"]}"]'
    return bits


# ---- the check -----------------------------------------------------------------------------------------------
COLOR_PROPS = re.compile(
    r"^(color|background(-color)?|border(-(top|right|bottom|left|block|inline)(-(start|end))?)?(-color)?|"
    r"outline(-color)?|fill|stroke|text-decoration(-color)?|caret-color|accent-color|column-rule(-color)?|"
    r"box-shadow|text-shadow)$"
)
SPACING_PROPS = re.compile(r"^(margin|padding)(-(top|right|bottom|left|block|inline)(-(start|end))?)?$|^(row-|column-)?gap$")
GENERIC_FONTS = {"serif", "sans-serif", "monospace", "system-ui", "cursive", "fantasy", "emoji", "math", "ui-sans-serif",
                 "ui-serif", "ui-monospace", "ui-rounded", "inherit", "initial", "unset", "-apple-system",
                 "blinkmacsystemfont"}
MODES = ("system", "own", "named")
RULES = {"color": "DS-C", "font": "DS-T", "size": "DS-T", "spacing": "DS-L", "radius": "DS-E", "shadow": "DS-E",
         "motion": "DS-E", "component": "DS-K"}


class Checker:
    def __init__(self, tokens: dict[str, str] | None, repo: Path | None, journey: str | None,
                 mode: str = "system"):
        self.mode = mode if mode in MODES else "system"
        self.scale = Scale(tokens) if tokens and self.mode == "system" else None
        self.repo = repo
        self.journey = journey
        self.findings: list[dict[str, Any]] = []
        self.page_vars: dict[str, str] = {}
        self.traced: set[str] = set()
        self.not_checked: list[str] = []
        self.no_screen: set[str] = set()  # journey requirements the design record says need no screen, and why

    def add(self, kind: str, rule: str, severity: str, file: str, line: int, element: str, detail: str,
            fix: str = "") -> None:
        if kind == "design-system" and self.mode != "system" and rule != "DS":
            # own or named look: the page's own tokens are a guide, never a lock (D40)
            kind, severity = "consistency", "warning"
            for a, b in (("is neither a design-system token nor set on this page", "is not set on this page"),
                         ("the design system's", "the page's own"), ("a design-system", "one of the page's own"),
                         ("design-system", "page token"), ("design system", "page's tokens")):
                detail, fix = detail.replace(a, b), fix.replace(a, b)
        f = {"kind": kind, "rule": rule, "severity": severity, "where": f"{file}:{line}", "element": element,
             "detail": detail}
        if fix:
            f["fix"] = fix
        if f not in self.findings:
            self.findings.append(f)

    # -- values --------------------------------------------------------------------------------------------
    def resolve(self, value: str, depth: int = 0) -> str:
        """`var(--x, fallback)` replaced by the token's or the page's value."""
        if depth > 6:
            return value

        def sub(m: re.Match[str]) -> str:
            name, fallback = m.group(1), (m.group(2) or "").strip()
            if self.scale and name in self.scale.vars:
                return self.scale.vars[name]
            if name in self.page_vars:
                return self.resolve(self.page_vars[name], depth + 1)
            return fallback or m.group(0)

        return re.sub(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)", sub, value)

    def color_ok(self, literal: str) -> bool:
        rgba = to_rgba(literal)
        return bool(rgba and self.scale and hexed(rgba[:3] + (1.0,)) in self.scale.colors)

    def check_decl(self, d: Decl, element: str) -> None:
        s = self.scale
        if not s:
            return
        raw = d.value
        if d.prop.startswith("--"):
            return  # a custom property is checked where it's used (its value is substituted there)
        value = self.resolve(raw)
        low = value.strip().lower()
        if low in KEYWORDS:
            return
        unresolved = re.search(r"var\(\s*(--[\w-]+)", value)
        if unresolved and self.mode == "named":
            return  # a published system's variable, defined by its own stylesheet
        if unresolved:
            self.add("design-system", "DS-C" if COLOR_PROPS.match(d.prop) else "DS-L", "error", d.file, d.line,
                     element, f"{d.prop} uses {unresolved.group(1)}, which is neither a design-system token nor set "
                     "on this page", "use a --ds-… token variable (design_check.py css)")
            return
        if COLOR_PROPS.match(d.prop):
            for lit in COLOR_RE.findall(value):
                if lit.lower() in KEYWORDS:
                    continue
                if not self.color_ok(lit):
                    near = self.nearest_color(lit)
                    self.add("design-system", "DS-C", "error", d.file, d.line, element,
                             f"{d.prop}: {lit} is not a design-system colour",
                             f"use {near}" if near else "use a colour token")
            if d.prop in ("border", "outline") or d.prop.startswith("border-") and not d.prop.endswith("color"):
                pass  # widths of 1px/2px are tolerated; other widths are not spacing
            if d.prop in ("box-shadow",) and s.shadows and _norm(value) not in s.shadows and low != "none":
                self.add("design-system", "DS-E", "error", d.file, d.line, element,
                         f"box-shadow {raw} is not one of the design system's elevations",
                         "use an elevation token: " + ", ".join(list(s.shadows.values())[:3]))
            elif d.prop == "box-shadow" and not s.shadows and low != "none":
                self.add("design-system", "DS-E", "warning", d.file, d.line, element,
                         "the design system defines no elevations, so this shadow can't be checked")
            return
        if d.prop in ("font-family",):
            self.check_family(value, d, element)
        elif d.prop == "font":
            m = re.search(r"(\d*\.?\d+(?:px|rem|em|pt))(?:\s*/\s*\S+)?\s+(.+)$", value)
            if m:
                self.check_size(m.group(1), d, element)
                self.check_family(m.group(2), d, element)
        elif d.prop == "font-size":
            self.check_size(value, d, element)
        elif d.prop in ("border-radius",) or d.prop.endswith("-radius"):
            for part in value.replace("/", " ").split():
                if part in ("0", "50%", "999px", "9999px", "100vmax") or part.lower() in KEYWORDS:
                    continue
                v = px(part)
                if v is None or v not in s.radii:
                    self.add("design-system", "DS-E", "error", d.file, d.line, element,
                             f"{d.prop}: {part} is not a design-system radius",
                             "use " + self.nearest(v, s.radii) if v is not None and s.radii else "use a radius token")
        elif SPACING_PROPS.match(d.prop):
            for part in value.split():
                if part in ("0", "auto") or part.lower() in KEYWORDS or part.startswith("calc("):
                    continue
                v = px(part)
                if v is None or (v not in s.spacing and s.spacing):
                    self.add("design-system", "DS-L", "error", d.file, d.line, element,
                             f"{d.prop}: {part} is not on the design system's spacing scale",
                             "use " + self.nearest(v, s.spacing) if v is not None and s.spacing else "use a spacing token")
        elif d.prop in ("transition", "transition-duration", "animation", "animation-duration") and s.durations:
            for part in re.findall(r"\b\d*\.?\d+m?s\b", value):
                v = ms(part)
                if v is not None and v not in s.durations and v != 0:
                    self.add("design-system", "DS-E", "error", d.file, d.line, element,
                             f"{d.prop}: {part} is not a design-system duration",
                             "use " + self.nearest(v, s.durations, "ms"))

    def check_family(self, value: str, d: Decl, element: str) -> None:
        s = self.scale
        assert s
        fams = [_scalar(f).lower() for f in _split_top(value)]
        first = next((f for f in fams if f not in GENERIC_FONTS), None)
        if first and s.fonts and first not in s.fonts:
            self.add("design-system", "DS-T", "error", d.file, d.line, element,
                     f"font family {first!r} is not the design system's", "use " + ", ".join(sorted(s.fonts)))

    def check_size(self, value: str, d: Decl, element: str) -> None:
        s = self.scale
        assert s
        if value.strip().lower() in ("100%", "1em", "inherit", "initial", "unset"):
            return
        v = px(value)
        if s.sizes and (v is None or v not in s.sizes):
            self.add("design-system", "DS-T", "error", d.file, d.line, element,
                     f"font size {value} is not on the design system's type scale",
                     "use " + self.nearest(v, s.sizes) if v is not None else "use a type token")

    @staticmethod
    def nearest(v: float | None, scale: dict[float, str], unit: str = "px") -> str:
        if v is None or not scale:
            return "a token"
        k = min(scale, key=lambda x: abs(x - v))
        return f"{scale[k]} ({k:g}{unit})"

    def nearest_color(self, lit: str) -> str:
        rgba = to_rgba(lit)
        if not rgba or not self.scale or not self.scale.colors:
            return ""
        best = min(self.scale.colors, key=lambda h: sum((a - b) ** 2 for a, b in zip(to_rgba(h)[:3], rgba[:3])))  # type: ignore[index]
        return f"{self.scale.colors[best][0]} ({best})"

    # -- blocks: components, contrast, focus, targets ------------------------------------------------------
    def check_block(self, decls: list[Decl], element: str, tag: str = "", classes: str = "") -> None:
        for d in decls:
            self.check_decl(d, element)
        props = {d.prop: self.resolve(d.value) for d in decls}
        line, file = decls[0].line, decls[0].file
        self.check_craft(props, file, line, element, tag)
        # contrast where both colours are set together
        fg = props.get("color")
        bg = props.get("background-color") or props.get("background")
        if fg and bg:
            a, b = to_rgba((COLOR_RE.findall(fg) or [""])[0]), to_rgba((COLOR_RE.findall(bg) or [""])[0])
            if a and b and a[3] >= 1 and b[3] >= 1:
                size = px(props.get("font-size", "16px")) or 16
                bold = props.get("font-weight", "").strip() in ("bold", "bolder", "600", "700", "800", "900")
                need = 3.0 if size >= 24 or (bold and size >= 18.66) else 4.5
                ratio = contrast(a, b)
                if ratio < need:
                    self.add("accessibility", "WCAG 1.4.3", "error", file, line, element,
                             f"text {hexed(a)} on {hexed(b)} has contrast {ratio}:1; needs {need}:1",
                             "use a darker text token or a lighter background token")
        # target size on interactive things
        sel = (decls[0].selector or "").lower()
        interactive = tag in INTERACTIVE or bool(
            re.search(r"(^|[\s,>+~])(button|a|input|select|textarea|summary)\b|\[role=.?button|\.btn\b|button", sel))
        if interactive:
            for prop in ("height", "min-height", "width", "min-width"):
                v = px(props.get(prop, "")) if props.get(prop) else None
                if v is not None and 0 < v < 24:
                    self.add("accessibility", "WCAG 2.5.8", "error", file, line, element,
                             f"{prop} {props[prop]} makes the target smaller than 24 × 24 px",
                             "give it at least 24px (44px on touch screens)")
        # focus removed with nothing in its place
        if any(k in ("outline", "outline-style") for k in props):
            out = (props.get("outline") or props.get("outline-style") or "").strip().lower()
            if out in ("none", "0") and ":focus" in sel and "box-shadow" not in props and "border" not in props:
                self.add("accessibility", "WCAG 2.4.7", "error", file, line, element,
                         "focus outline removed with no other focus style", "use a visible :focus-visible style")
        # components
        if self.scale:
            for comp, spec in self.components().items():
                if f".{comp}" in sel or f'data-component="{comp}"' in sel or comp in classes.split():
                    for key, want_prop in (("background", "background"), ("foreground", "color"),
                                           ("radius", "border-radius"), ("border", "border-color")):
                        want = spec.get(key)
                        got = props.get(want_prop) or (props.get("background-color") if key == "background" else None)
                        if want and got and _norm(self.resolve(got)) != _norm(want):
                            wr, gr = to_rgba(want), to_rgba((COLOR_RE.findall(got) or [got])[0])
                            if wr and gr and wr[:3] == gr[:3]:
                                continue
                            if px(want) is not None and px(got) == px(want):
                                continue
                            self.add("design-system", "DS-K", "error", file, line, element,
                                     f"{comp}: {want_prop} is {got}, the design system's {comp} uses {want}",
                                     f"use the {comp} component's {key} token")

    # -- craft: habits of generated interfaces (warnings; adapted from Impeccable, Apache-2.0) --------------------
    def craft(self, rule: str, file: str, line: int, element: str, detail: str, fix: str) -> None:
        self.add("craft", rule, "warning", file, line, element, detail,
                 fix + " (unless the design system or the spec chose it; say so in the review note)")

    def check_craft(self, props: dict[str, str], file: str, line: int, element: str, tag: str = "") -> None:
        """Cheap rules on one declaration block (design-critique.md §3)."""
        low = {k: v.strip().lower() for k, v in props.items() if not k.startswith("--")}
        sel = element.lower()
        heading = tag in ("h1", "h2", "h3", "h4", "h5", "h6") or bool(
            re.search(r"(^|[\s,>+~(])h[1-6]\b|title|heading|hero|display|headline|logo|brand", sel))
        size = px(low.get("font-size", "")) if low.get("font-size") else None
        body = not heading and (size is None or size < 24)
        # a thick coloured bar down one side of a rounded box
        radius = low.get("border-radius", "")
        rounded = bool(radius) and any((px(p) or 0) > 0 or p.endswith("%") and p != "0%" for p in radius.split())
        all_sides = low.get("border", "")
        base = 0.0 if not all_sides or "none" in all_sides.split() else next(
            (px(p) for p in all_sides.split() if px(p) is not None), 0.0) or 0.0
        if rounded:
            for side in ("left", "right", "inline-start", "inline-end"):
                width = None
                if f"border-{side}" in low:
                    v = low[f"border-{side}"]
                    if "none" not in v.split() and "hidden" not in v.split():
                        width = next((px(p) for p in v.split() if px(p) is not None), None)
                elif f"border-{side}-width" in low:
                    width = px(low[f"border-{side}-width"])
                if width is not None and width >= 3 and width > base + 1:
                    self.craft("side-tab", file, line, element,
                               f"a {width:g}px border down one side of a rounded box (the side-stripe card)",
                               "use a full hairline border, a background tint or a leading icon instead")
                    break
        # gradient-filled text
        clip = low.get("background-clip", "") + " " + low.get("-webkit-background-clip", "")
        paint = low.get("background", "") + " " + low.get("background-image", "")
        if "text" in clip.split() and "gradient(" in paint:
            self.craft("gradient-text", file, line, element, "gradient-filled text",
                       "use one solid text colour; emphasis comes from weight or size")
        # stripes
        if re.search(r"repeating-(linear|radial|conic)-gradient\(", paint):
            self.craft("repeating-stripes", file, line, element, "a repeating stripe or grid background",
                       "use a plain surface unless this is a canvas, map or measuring surface")
        # shadows: hard offsets with no blur, zero-offset coloured glows
        for prop in ("box-shadow", "text-shadow"):
            value = low.get(prop, "")
            if not value or value in KEYWORDS:
                continue
            for layer in _split_top(value):
                colours = COLOR_RE.findall(layer)
                rest = COLOR_RE.sub(" ", layer).replace("inset", " ").split()
                lengths = [px(p) for p in rest]
                if len(lengths) < 2 or any(n is None for n in lengths):
                    continue
                x, y = lengths[0] or 0, lengths[1] or 0
                blur = lengths[2] if len(lengths) > 2 else 0
                if (x or y) and not blur:
                    self.craft("hard-offset-shadow", file, line, element,
                               f"{prop} {layer.strip()} is offset with no blur",
                               "use one of the design system's elevations")
                    break
                rgba = to_rgba(colours[0]) if colours else None
                if not x and not y and (blur or 0) >= 8 and rgba and rgba[3] >= 0.15:
                    _, light, sat = colorsys.rgb_to_hls(*(c / 255 for c in rgba[:3]))
                    if sat >= 0.4 and 0.15 < light < 0.9:
                        self.craft("dark-glow", file, line, element, f"a coloured glow: {prop} {layer.strip()}",
                                   "use the design system's elevation, or no shadow")
                        break
        # marquees and bounce easing
        motion = " ".join(low.get(k, "") for k in ("animation", "animation-name", "transition",
                                                    "transition-timing-function", "animation-timing-function"))
        if re.search(r"\b(marquee|ticker)\b", motion):
            self.craft("marquee", file, line, element, "an auto-scrolling marquee",
                       "show the items still; let people scroll them")
        bounce = re.search(r"\b(bounce|elastic|spring)\w*", motion)
        for m in re.finditer(r"cubic-bezier\(([^)]*)\)", motion):
            try:
                pts = [float(n) for n in m.group(1).split(",")]
            except ValueError:
                continue
            if len(pts) == 4 and not (0 <= pts[1] <= 1 and 0 <= pts[3] <= 1):
                bounce = m
        if bounce:
            self.craft("bounce-easing", file, line, element, f"bounce or overshoot easing ({bounce.group(0)})",
                       "use an ease-out curve from the design system's motion tokens")
        # type
        if body:
            mw = low.get("max-width") or low.get("width") or ""
            m = re.fullmatch(r"(\d*\.?\d+)ch", mw)
            if m and float(m.group(1)) > 80:
                self.craft("line-length", file, line, element, f"lines up to {m.group(1)} characters long",
                           "keep body text to about 65-75ch")
            if low.get("text-align") == "justify" and "auto" not in (low.get("hyphens", "") +
                                                                       low.get("-webkit-hyphens", "")):
                self.craft("justified-text", file, line, element, "justified text without hyphenation",
                           "align left (start), or add hyphens: auto")
            lh = low.get("line-height", "")
            ratio = None
            if re.fullmatch(r"\d*\.?\d+", lh):
                ratio = float(lh)
            elif lh.endswith("%") and re.fullmatch(r"\d*\.?\d+%", lh):
                ratio = float(lh[:-1]) / 100
            elif px(lh) is not None and size:
                ratio = (px(lh) or 0) / size
            if ratio is not None and 0 < ratio < 1.3:
                self.craft("tight-leading", file, line, element, f"line-height {lh} on body text",
                           "use 1.4-1.6 on body text")
            if size is not None and 0 < size < 12:
                self.craft("tiny-text", file, line, element, f"font size {props['font-size'].strip()} is under 12px",
                           "use the type scale's smallest body size")
        ls = low.get("letter-spacing", "")
        em = None
        m = re.fullmatch(r"(-?\d*\.?\d+)em", ls)
        if m:
            em = float(m.group(1))
        elif re.fullmatch(r"-?\d*\.?\d+px", ls):
            em = float(ls[:-2]) / (size or 16)
        if em is not None:
            if em < -0.04:
                self.craft("extreme-negative-tracking", file, line, element, f"letter-spacing {ls} squeezes letters",
                           "keep tracking at -0.02em or wider")
            elif em > 0.05 and body and low.get("text-transform") != "uppercase":
                self.craft("wide-tracking", file, line, element, f"letter-spacing {ls} on body text",
                           "use normal tracking on body text")
        # grey text on a coloured background
        fg = (COLOR_RE.findall(low.get("color", "")) or [""])[0]
        bg = (COLOR_RE.findall(low.get("background-color") or low.get("background", "")) or [""])[0]
        a, b = to_rgba(fg) if fg else None, to_rgba(bg) if bg else None
        if a and b and a[3] >= 1 and b[3] >= 1:
            _, fl, fs = colorsys.rgb_to_hls(*(c / 255 for c in a[:3]))
            _, bl, bs = colorsys.rgb_to_hls(*(c / 255 for c in b[:3]))
            if fs < 0.12 and 0.2 < fl < 0.85 and bs >= 0.35 and 0.12 < bl < 0.92:
                self.craft("gray-on-color", file, line, element, f"grey text {hexed(a)} on coloured {hexed(b)}",
                           "use a tint or shade of the background's colour, or the on-colour token")

    BUZZWORDS = re.compile(
        r"\b(streamline your|empower(s|ing)? (your|you|teams)|supercharge\w*|world-class|best-in-class|"
        r"next-generation|next-gen|cutting-edge|seamless(ly)? (experience|integration)|game-?changer|"
        r"revolutioni[sz]e\w*|unlock (the|your) (full )?potential|take \w+ to the next level|"
        r"elevate your|effortless(ly)?|blazing(ly)?[- ]fast|state-of-the-art)\b", re.I)
    EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
    PLACEHOLDER_IMG = re.compile(r"(placeholder\.com|placehold\.(co|it)|picsum\.photos|dummyimage\.com|"
                                 r"lorempixel|via\.placeholder|unsplash\.it|fakeimg\.pl)", re.I)

    def check_craft_page(self, page: Page, rel: str) -> None:
        """Cheap rules on a page's markup and copy (design-critique.md §3)."""
        for el in page.elements:
            tag, a, where = el["tag"], el["attrs"], describe(el)
            if tag == "marquee":
                self.craft("marquee", rel, el["line"], where, "an auto-scrolling marquee",
                           "show the items still; let people scroll them")
            if tag in ("button", "a") and self.EMOJI.search(el["text"]):
                self.craft("emoji-icon", rel, el["line"], where,
                           f"an emoji or symbol stands in for an icon: {el['text'].strip()[:40]!r}",
                           "use an icon from the design system's icon library, with a text label or aria-label")
            if tag == "img":
                src = a.get("src", "").strip()
                broken = not src or src == "#" or bool(self.PLACEHOLDER_IMG.search(src))
                if not broken and page.path and not re.match(r"^([a-z][\w+.-]*:|//|/|\{|\$)", src, re.I):
                    target = (page.path.parent / src.split("?")[0].split("#")[0])
                    broken = not target.exists()
                if broken:
                    self.craft("broken-image", rel, el["line"], where,
                               f"an image that is missing or a placeholder ({src or 'no src'})",
                               "use the real asset, or an empty state the design system defines")
        text = "".join(t for _, t in page.texts)
        seen: set[str] = set()
        for line, chunk in page.texts:
            for m in self.BUZZWORDS.finditer(chunk):
                word = m.group(0).lower()
                if word not in seen:
                    seen.add(word)
                    self.craft("marketing-buzzword", rel, line, "copy", f"marketing buzzword {m.group(0)!r}",
                               "say what it does, plainly (the humanize-text skill rewrites copy like this)")
        dashes = text.count("\u2014")
        if dashes >= 8 and len(text) / dashes <= 500:
            self.craft("em-dash-overuse", rel, 1, "copy", f"{dashes} em dashes in {len(text)} characters of copy",
                       "use commas, colons, full stops or brackets for most of them")

    def components(self) -> dict[str, dict[str, str]]:
        out: dict[str, dict[str, str]] = {}
        for k, v in (self.scale.tokens if self.scale else {}).items():
            if k.startswith("components."):
                parts = k.split(".")
                if len(parts) >= 3:
                    out.setdefault(parts[1], {})[parts[2]] = v
        return out

    # -- files -----------------------------------------------------------------------------------------------
    def check_css_text(self, css: str, file: str, base_line: int = 1) -> list[list[Decl]]:
        blocks = parse_css(css, file, base_line)
        for b in blocks:
            for d in b:
                if d.prop.startswith("--"):
                    self.page_vars[d.prop] = d.value
        return blocks

    def check_html(self, path: Path, rel: str) -> None:
        page = Page(rel)
        page.path = path
        page.feed(path.read_text(encoding="utf-8", errors="replace"))
        page.close()
        all_blocks = []
        for css, line in page.styles:
            all_blocks += self.check_css_text(css, rel, line)
        for el in page.elements:  # page variables set inline count too
            for d in parse_inline(el["attrs"].get("style", ""), describe(el), rel, el["line"]):
                if d.prop.startswith("--"):
                    self.page_vars[d.prop] = d.value
        if self.mode != "system":  # the design's own tokens: what its page declares
            self.scale = Scale.from_page({k: self.resolve(v) for k, v in self.page_vars.items()})
        focus_rule = any(":focus" in (b[0].selector or "") for b in all_blocks)
        for b in all_blocks:
            self.check_block(b, b[0].selector or "(style)")
        for el in page.elements:
            style = el["attrs"].get("style")
            if style:
                decls = parse_inline(style, describe(el), rel, el["line"])
                if decls:
                    self.check_block(decls, describe(el), el["tag"], el["attrs"].get("class", ""))
        self.check_markup(page, rel, focus_rule)

    def check_markup(self, page: Page, rel: str, focus_rule: bool) -> None:
        if page.has_html and not page.lang:
            self.add("accessibility", "WCAG 3.1.1", "warning", rel, 1, "html", "the page has no lang attribute",
                     'add lang="en" (or the client\'s language)')
        labels_for = {el["attrs"].get("for") for el in page.elements if el["tag"] == "label"}
        last_h = 0
        saw_h1 = False
        for el in page.elements:
            a, tag, where = el["attrs"], el["tag"], describe(el)
            if tag == "img" and "alt" not in a:
                self.add("accessibility", "WCAG 1.1.1", "error", rel, el["line"], where, "image with no alt text",
                         'add alt="…" (alt="" when it is decoration)')
            if tag in ("input", "select", "textarea") and a.get("type", "").lower() not in (
                    "hidden", "submit", "button", "reset", "image"):
                labelled = (a.get("aria-label") or a.get("aria-labelledby") or a.get("title")
                            or (a.get("id") and a.get("id") in labels_for)
                            or any(p["tag"] == "label" for p in el["parents"]))
                if not labelled:
                    self.add("accessibility", "WCAG 1.3.1", "error", rel, el["line"], where, "a field with no label",
                             "add a <label for> (placeholder text is not a label)")
            if tag in ("button", "a") and not el["text"].strip() and not (a.get("aria-label") or a.get("aria-labelledby")
                                                                          or a.get("title")):
                if not any(e["tag"] == "img" and e["attrs"].get("alt") for e in page.elements
                           if any(p is el for p in e["parents"])):
                    self.add("accessibility", "WCAG 4.1.2", "error", rel, el["line"], where,
                             f"a {tag} with no name a screen reader can say", "give it text or an aria-label")
            m = re.fullmatch(r"h([1-6])", tag)
            if m:
                lvl = int(m.group(1))
                saw_h1 = saw_h1 or lvl == 1
                if last_h and lvl > last_h + 1:
                    self.add("accessibility", "WCAG 1.3.1", "error", rel, el["line"], where,
                             f"heading jumps from h{last_h} to h{lvl}", f"use h{last_h + 1}")
                last_h = lvl
            if a.get("data-screen") is not None:
                last_h = 0  # each screen starts its own outline
        if page.elements and not saw_h1 and any(e["tag"] in ("h2", "h3") for e in page.elements):
            self.add("accessibility", "WCAG 2.4.6", "warning", rel, 1, "page", "no h1 heading")
        self.check_trace(page, rel)
        self.check_states(page, rel)
        self.check_craft_page(page, rel)

    def check_states(self, page: Page, rel: str) -> None:
        """Each screen shows (or says why it hasn't) its empty, loading and error states (DS-S)."""
        for el in page.elements:
            if el["attrs"].get("data-screen") is None:
                continue
            states = {e["attrs"].get("data-state", "").lower() for e in page.elements
                      if any(p is el for p in e["parents"])}
            states |= {s.strip().lower() for s in el["attrs"].get("data-states-na", "").split(",") if s.strip()}
            missing = [s for s in ("empty", "loading", "error") if s not in states]
            if missing:
                self.add("ux", "DS-S", "warning", rel, el["line"], describe(el),
                         f"screen {el['attrs'].get('data-screen') or ''} shows no {', '.join(missing)} state",
                         'add data-state="…" panels, or data-states-na="loading" with the reason in the record')

    # -- traceability --------------------------------------------------------------------------------------------
    def check_trace(self, page: Page, rel: str) -> None:
        known = self.known_ids()
        for el in page.elements:
            a = el["attrs"]
            ids = [i for i in re.split(r"[\s,/]+", a.get("data-trace", "")) if i]
            self.traced.update(ids)
            is_screen = a.get("data-screen") is not None
            is_action = el["tag"] == "button" or (el["tag"] == "a" and a.get("href")) or a.get("role") == "button" \
                or (el["tag"] == "input" and a.get("type", "").lower() in ("submit", "button"))
            if (is_screen or is_action) and not ids:
                what = "screen" if is_screen else "action"
                self.add("trace", "BRD", "error", rel, el["line"], describe(el),
                         f"this {what} traces to no requirement: out of scope unless one is found",
                         'add data-trace="REQ-…" (or remove it, or raise it as an open question); '
                         'navigation chrome is data-trace="nav"')
            if known is None:
                continue
            for i in ids:
                if i == "nav":
                    continue
                info = known.get(i)
                if info is None:
                    self.add("trace", "BRD", "error", rel, el["line"], describe(el), f"{i} does not exist in the project",
                             "trace to an existing REQ, JRN or UX, or record it as an open assumption (ASM)")
                    continue
                if info.get("assumption") and info["assumption"] != "confirmed":
                    self.add("trace", "BRD", "warning", rel, el["line"], describe(el),
                             f"{i} is an assumption ({info['assumption']}), not an agreed requirement",
                             "the PO confirms it (as a requirement) or it's taken out before this is built")
                    continue
                phase = info.get("phase", "")
                if i.startswith("REQ-") and phase and not self.in_phase(phase):
                    self.add("trace", "BRD", "error", rel, el["line"], describe(el),
                             f"{i} is tagged phase {phase}, not the current phase: not designed now",
                             "leave it out of this design")

    def in_phase(self, phase: str) -> bool:
        cur = "1"
        if self.repo and (self.repo / ".ks" / "project.yaml").is_file():
            m = re.search(r"^current_phase:\s*['\"]?(\w+)", (self.repo / ".ks" / "project.yaml").read_text(
                encoding="utf-8", errors="replace"), re.M)
            cur = m.group(1) if m else "1"
        p = phase.strip().strip("'\"").lower().replace("phase", "").strip()
        if p in ("out", "tbd", "later", "won't", "wont"):
            return False
        try:
            return int(p) <= int(cur)
        except ValueError:
            return True

    _known: dict[str, dict[str, str]] | None = None

    def known_ids(self) -> dict[str, dict[str, str]] | None:
        if self._known is not None:
            return self._known
        if not self.repo or not any((self.repo / d).is_dir() for d in ("artifacts", "specs")):
            if "trace" not in self.not_checked:
                self.not_checked.append("trace (no artifacts/ or specs/ folder here: run it in the master repo)")
            return None
        out: dict[str, dict[str, str]] = {}
        for top in ("artifacts", "specs"):
            for f in (self.repo / top).rglob("*"):
                if f.suffix not in (".md", ".html", ".htm") or not f.is_file():
                    continue
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")[:4000]
                except OSError:
                    continue
                fm = front_matter(text)
                ident = _scalar(fm.get("id", ""))
                # an ID in the file's name, or its folder's (a design is artifacts/ux/designs/UX-nnn-<slug>/)
                names = (re.match(r"^([A-Z]+-\d{3,}|[A-Z]+-[A-Z][\w]*)", n) for n in (f.name, f.parent.name))
                for i in {ident, *(m.group(1) for m in names if m)} - {""}:
                    out.setdefault(i, {"path": f.relative_to(self.repo).as_posix(),
                                       "phase": _scalar(fm.get("phase", ""))})
        # assumptions are sections of artifacts/assumptions.md (`## ASM-012 – …` with `- status: open`)
        log = self.repo / "artifacts" / "assumptions.md"
        if log.is_file():
            text = log.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r"^#{2,4}\s+(ASM-\d{3,})\b(.*?)(?=^#{2,4}\s|\Z)", text, re.M | re.S):
                st = re.search(r"^[-*]\s*status:\s*([\w-]+)", m.group(2), re.M)
                out.setdefault(m.group(1), {"path": "artifacts/assumptions.md", "phase": "",
                                            "assumption": (st.group(1) if st else "open").lower()})
        self._known = out
        return out

    def check_journey(self) -> None:
        known = self.known_ids()
        if not self.journey or known is None:
            return
        info = known.get(self.journey)
        if not info:
            self.add("trace", "BRD", "error", self.journey, 0, self.journey, f"journey {self.journey} does not exist")
            return
        text = (self.repo / info["path"]).read_text(encoding="utf-8", errors="replace")  # type: ignore[operator]
        for req in sorted(set(re.findall(r"\bREQ-\d{3,}\b", text))):
            r = known.get(req)
            if r and not self.in_phase(r.get("phase", "") or "1"):
                continue
            if req not in self.traced and req not in self.no_screen:
                self.add("trace", "BRD", "error", info["path"], 0, self.journey,
                         f"{req} is in the journey but no screen or action traces to it",
                         "design it, or say why it needs no screen in the record's no_screen")

    # -- component code (tsx, jsx, vue, svelte) -----------------------------------------------------------------
    def check_code(self, path: Path, rel: str) -> None:
        s = self.scale
        if not s:
            return
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\b(bg|text|border|ring|fill|stroke|from|to|via|outline|decoration|shadow)-\[([^\]]+)\]",
                             text):
            if COLOR_RE.fullmatch(m.group(2)) and not self.color_ok(m.group(2)):
                self.add("design-system", "DS-C", "error", rel, _line(text, m.start()), m.group(0),
                         f"{m.group(2)} is not a design-system colour", "use the theme's token class")
        for m in re.finditer(r"\b(p|px|py|pt|pr|pb|pl|m|mx|my|mt|mr|mb|ml|gap|gap-x|gap-y|space-x|space-y)-\[([^\]]+)\]",
                             text):
            v = px(m.group(2))
            if s.spacing and (v is None or v not in s.spacing):
                self.add("design-system", "DS-L", "error", rel, _line(text, m.start()), m.group(0),
                         f"{m.group(2)} is not on the spacing scale", "use the theme's spacing class")
        for m in re.finditer(r"\brounded(?:-[trbl]{1,2})?-\[([^\]]+)\]", text):
            v = px(m.group(1))
            if v is None or v not in s.radii:
                self.add("design-system", "DS-E", "error", rel, _line(text, m.start()), m.group(0),
                         f"{m.group(1)} is not a design-system radius", "use the theme's radius class")
        for m in re.finditer(r"\btext-\[(\d*\.?\d+(?:px|rem))\]", text):
            v = px(m.group(1))
            if s.sizes and (v is None or v not in s.sizes):
                self.add("design-system", "DS-T", "error", rel, _line(text, m.start()), m.group(0),
                         f"{m.group(1)} is not on the type scale", "use the theme's text size class")
        for m in re.finditer(r"""(?<![\w&])(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})(?![\w-])""", text):
            ctx = text[max(0, m.start() - 40): m.start()]
            if re.search(r"(color|background|fill|stroke|border|style|['\"])", ctx, re.I) and not self.color_ok(m.group(1)):
                self.add("design-system", "DS-C", "error", rel, _line(text, m.start()), m.group(1),
                         f"{m.group(1)} is not a design-system colour", "use a token")

    def run(self, paths: list[Path], root: Path) -> None:
        files: list[Path] = []
        for p in paths:
            if p.is_dir():
                files += sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in
                                (".html", ".htm", ".css", ".tsx", ".jsx", ".vue", ".svelte"))
            elif p.is_file():
                files.append(p)
        for f in files:
            try:
                rel = f.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                rel = f.as_posix()
            suffix = f.suffix.lower()
            if suffix in (".html", ".htm"):
                self.check_html(f, rel)
            elif suffix == ".css":
                for b in self.check_css_text(f.read_text(encoding="utf-8", errors="replace"), rel):
                    self.check_block(b, b[0].selector or "(style)")
            else:
                self.check_code(f, rel)
        self.check_journey()


def find_systems(repo: Path) -> list[Path]:
    found: list[Path] = []
    for base in (repo / "standards", repo / ".ks" / "master" / "standards"):
        if base.is_dir():
            found += sorted(base.glob("design-system*.md"))
    return found


def chosen_system(repo: Path) -> tuple[Path | None, list[Path], str]:
    """The design system the project uses, the candidates, and why."""
    cands = find_systems(repo)
    yml = repo / ".ks" / "project.yaml"
    if not yml.is_file() and (repo / ".ks" / "master" / ".ks" / "project.yaml").is_file():
        yml = repo / ".ks" / "master" / ".ks" / "project.yaml"
    if yml.is_file():
        m = re.search(r"^design_system:\s*['\"]?([^'\"#\n]+)", yml.read_text(encoding="utf-8", errors="replace"), re.M)
        if m and m.group(1).strip():
            name = m.group(1).strip()
            for c in cands:
                if c.as_posix().endswith(name) or c.name == Path(name).name:
                    return c, cands, "project setting (design_system: in .ks/project.yaml)"
            return None, cands, f"project setting names {name}, which is not in standards/"
    clients = [c for c in cands if c.name != "design-system.md"]
    if len(clients) == 1:
        return clients[0], cands, "the project's only client design system (it extends the org one)"
    if not clients and len(cands) == 1:
        return cands[0], cands, "the org design system (the only one)"
    if not cands:
        return None, cands, "no design system in standards/"
    return None, cands, "several client design systems: ask which one, and offer to save it as design_system:"


def version_of(ds: Path) -> str:
    return _scalar(front_matter(ds.read_text(encoding="utf-8")).get("version", ""))


def rel_path(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def report(checker: Checker, ds: Path | None, root: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    errors = [f for f in checker.findings if f["severity"] == "error"]
    warnings = [f for f in checker.findings if f["severity"] != "error"]
    counts: dict[str, int] = {}
    for f in checker.findings:
        counts[f"{f['kind']}:{f['severity']}"] = counts.get(f"{f['kind']}:{f['severity']}", 0) + 1
    out = {
        "ok": not errors,
        "design_system": {"path": rel_path(ds, root) if ds else None, "version": version_of(ds) if ds else None},
        "errors": len(errors),
        "warnings": len(warnings),
        "counts": counts,
        "findings": errors + warnings,
        "not_checked": checker.not_checked,
    }
    if extra:
        out.update(extra)
    return out


def print_human(r: dict[str, Any]) -> None:
    ds = r.get("design_system") or {}
    print(f"Design check: {'passed' if r['ok'] else 'FAILED'} — {r['errors']} error(s), {r['warnings']} warning(s)"
          + (f" against {ds.get('path')} v{ds.get('version')}" if ds.get("path") else "")
          + (f" (its own look: page tokens guide, never lock)" if ds.get("mode") == "own" else "")
          + (f" (on {ds.get('name') or 'a published design system'}: adherence judged in review)"
             if ds.get("mode") == "named" else ""))
    for f in r["findings"]:
        fix = f" → {f['fix']}" if f.get("fix") else ""
        print(f"  [{f['severity']}] {f['rule']} {f['where']} {f['element']}: {f['detail']}{fix}")
    for n in r.get("not_checked", []):
        print(f"  not checked: {n}")


def no_screen(record: Path) -> set[str]:
    """The journey's requirements a design record says need no screen: `no_screen: {REQ-002: why, …}`."""
    text = record.read_text(encoding="utf-8", errors="replace")
    head = text.split("\n---", 1)[0] if text.startswith("---") else ""
    m = re.search(r"^no_screen:(.*(?:\n[ \t]+.*)*)", head, re.M)
    return set(re.findall(r"\bREQ-\d{3,}\b", m.group(1))) if m else set()


def record_mode(record: Path) -> tuple[str, dict[str, str]]:
    """Where a design's look comes from, as its record says: `design_system: {path: …}` (system),
    `{mode: named, name: Carbon, version: "11"}` or `{mode: own}`."""
    fm = front_matter(record.read_text(encoding="utf-8"))
    raw = fm.get("design_system", "")
    info = nested(raw) if (raw.strip().startswith("{") or "\n" in raw) else {}
    mode = _scalar(info.get("mode", "")) if info else ("own" if _scalar(raw) == "own" else "")
    if mode in ("own", "named"):
        return mode, {k: _scalar(v) for k, v in info.items()}
    return "system", {k: _scalar(v) for k, v in info.items()}


def look(mode: str, info: dict[str, str]) -> dict[str, Any]:
    """The report's design_system entry for an own or named look."""
    out: dict[str, Any] = {"path": None, "version": info.get("version") or None, "mode": mode}
    if mode == "named":
        out["name"] = info.get("name") or None
    return out


def stale_record(record: Path, root: Path) -> tuple[Path | None, dict[str, Any] | None]:
    """The design system a design record names, and a finding when its version moved on since the check."""
    fm = front_matter(record.read_text(encoding="utf-8"))
    raw = fm.get("design_system", "")
    ds_info = nested(raw) if (raw.strip().startswith("{") or "\n" in raw) else {}
    path = ds_info.get("path", "") if ds_info else _scalar(raw)
    if not path:
        return None, None
    ds = root / path
    if not ds.is_file():
        return None, {"kind": "design-system", "rule": "DS", "severity": "error", "where": record.as_posix(),
                      "element": "design record", "detail": f"the design system {path} it was checked against is gone"}
    was, now = ds_info.get("version", ""), version_of(ds)
    if was and now and was != now:
        return ds, {"kind": "design-system", "rule": "DS", "severity": "warning", "where": record.as_posix(),
                    "element": "design record",
                    "detail": f"checked against {path} v{was}; it is now v{now}: re-check this design",
                    "fix": "ask for the design to be checked again (the design-screens skill)"}
    return ds, None


def check_prototype(spec_file: Path, repo: Path) -> dict[str, Any] | None:
    """A clickable prototype (the build-prototype skill) on the project's design system: its colours are the
    design system's. Warnings only, never blocking: a prototype is for agreeing requirements, and its engine
    supplies the neutral colours a design system leaves out. None when it doesn't use the design system."""
    try:
        spec = json.loads(spec_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not (spec.get("design_system") or spec.get("theme") == "project-design-system"):
        return None
    ds = repo / spec["design_system"] if spec.get("design_system") else chosen_system(repo)[0]
    checker = Checker(None, repo, None)
    page = spec_file.parent / "index.html"
    if not ds or not ds.is_file() or not load_tokens(ds, repo):
        checker.add("design-system", "DS", "warning", rel_path(spec_file, repo), 1, "prototype",
                    "uses the project design system, but no design-system tokens were found: shown in the "
                    "neutral look")
    elif page.is_file():
        tokens = load_tokens(ds, repo)
        colors = {hexed(c[:3] + (1.0,)) for c in (to_rgba(v) for v in tokens.values()) if c}
        text = page.read_text(encoding="utf-8", errors="replace")
        block = re.findall(r":root, :root\[data-ds\] \{([^}]*)\}", text)
        injected = {hexed(c[:3] + (1.0,)) for c in (to_rgba(h) for h in COLOR_RE.findall(block[-1] if block else ""))
                    if c}
        for h in sorted(injected - colors):
            checker.add("design-system", "DS-C", "warning", rel_path(page, repo), 1, "prototype",
                        f"{h} in the prototype's colours is not a design-system colour")
        if not block:
            checker.add("design-system", "DS-C", "warning", rel_path(page, repo), 1, "prototype",
                        "the page carries none of the design system's colours: render it again")
    r = report(checker, ds, repo, {"prototype": rel_path(spec_file.parent, repo)})
    r["ok"] = True  # prototypes warn, never block
    return r


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows console's code page can't print the arrows and dashes
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="design_check", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("systems")
    s.add_argument("--repo", default=".")
    s.add_argument("--json", action="store_true")
    t = sub.add_parser("tokens")
    t.add_argument("design_system")
    t.add_argument("--repo")
    t.add_argument("--json", action="store_true")
    c = sub.add_parser("css")
    c.add_argument("design_system")
    c.add_argument("--repo")
    k = sub.add_parser("check")
    k.add_argument("paths", nargs="+")
    k.add_argument("--design-system")
    k.add_argument("--mode", choices=MODES)
    k.add_argument("--name", help="with --mode named: the published design system's name")
    k.add_argument("--repo", default=".")
    k.add_argument("--journey")
    k.add_argument("--record")
    k.add_argument("--json", action="store_true")
    i = sub.add_parser("ci")
    i.add_argument("--repo", default=".")
    i.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd == "systems":
        repo = Path(args.repo)
        ds, cands, why = chosen_system(repo)
        out = {"selected": ds.relative_to(repo).as_posix() if ds else None, "why": why,
               "candidates": [{"path": p.relative_to(repo).as_posix(), "version": version_of(p),
                               "extends": _scalar(front_matter(p.read_text(encoding="utf-8")).get("extends", ""))}
                              for p in cands]}
        print(json.dumps(out, indent=2) if args.json else
              f"{out['selected'] or 'none selected'} ({why}); candidates: "
              + (", ".join(c["path"] for c in out["candidates"]) or "none"))
        return 0
    if args.cmd in ("tokens", "css"):
        ds = Path(args.design_system)
        tokens = load_tokens(ds, Path(args.repo) if args.repo else None)
        if args.cmd == "css":
            sys.stdout.write(token_css(tokens))
        else:
            print(json.dumps(tokens, indent=2) if args.json else "\n".join(f"{k}: {v}" for k, v in tokens.items()))
        return 0
    if args.cmd == "check":
        repo = Path(args.repo)
        protos = [Path(p) / "prototype.spec.json" for p in args.paths if (Path(p) / "prototype.spec.json").is_file()]
        if protos:  # a clickable prototype folder: checked as the master repo's CI checks it (warnings)
            found = [r for r in (check_prototype(f, repo) for f in protos) if r]
            for r in found:
                print(json.dumps(r, indent=2)) if args.json else print_human(r)
            if not found:
                print("Not on the project's design system (its spec names none): nothing to check.")
            return 0
        ds = Path(args.design_system) if args.design_system else None
        stale = None
        mode, info = args.mode or "system", {"name": args.name or ""}
        if args.record:
            rec_mode, rec_info = record_mode(Path(args.record))
            if not args.mode and rec_mode != "system":
                mode, info = rec_mode, rec_info
            if mode == "system":
                from_record, stale = stale_record(Path(args.record), repo)
                ds = ds or from_record
        if mode != "system":
            checker = Checker(None, repo, args.journey, mode)
            if args.record:
                checker.no_screen = no_screen(Path(args.record))
            checker.run([Path(p) for p in args.paths], repo)
            r = report(checker, None, repo, {"design_system": look(mode, info)})
            print(json.dumps(r, indent=2)) if args.json else print_human(r)
            return 0 if r["ok"] else 1
        if ds is None:
            ds, _, _ = chosen_system(repo)
        tokens = load_tokens(ds, repo) if ds and ds.is_file() else None
        checker = Checker(tokens, repo, args.journey)
        if args.record:
            checker.no_screen = no_screen(Path(args.record))
        if not tokens:
            checker.not_checked.append("design-system adherence (no design system found, or it has no Tokens block; "
                                       "a design in its own look or a published system: --mode own or named)")
        checker.run([Path(p) for p in args.paths], repo)
        if stale:
            checker.findings.append(stale)
        r = report(checker, ds if tokens else None, repo)
        print(json.dumps(r, indent=2)) if args.json else print_human(r)
        return 0 if r["ok"] else 1
    # ci
    repo = Path(args.repo)
    results: list[dict[str, Any]] = []
    ok = True
    designs = repo / "artifacts" / "ux" / "designs"
    for record in sorted(designs.glob("*/*.md")) if designs.is_dir() else []:
        fm = front_matter(record.read_text(encoding="utf-8"))
        if _scalar(fm.get("kind", "")) != "design":
            continue
        mode, info = record_mode(record)
        if mode != "system":
            checker = Checker(None, repo, _scalar(fm.get("journey", "")) or None, mode)
            checker.no_screen = no_screen(record)
            checker.run([record.parent], repo)
            r = report(checker, None, repo, {"design": record.parent.relative_to(repo).as_posix(),
                                             "design_system": look(mode, info)})
            ok = ok and r["ok"]
            results.append(r)
            continue
        ds, stale = stale_record(record, repo)
        ds = ds or chosen_system(repo)[0]
        tokens = load_tokens(ds, repo) if ds and ds.is_file() else None
        checker = Checker(tokens, repo, _scalar(fm.get("journey", "")) or None)
        checker.no_screen = no_screen(record)
        if not tokens:
            checker.add("design-system", "DS", "error", record.relative_to(repo).as_posix(), 1, "design record",
                        "no design system to check this design against",
                        "name one in the record's design_system, or say the design has its own look "
                        "(design_system: {mode: own}) or uses a published one ({mode: named, name: …})")
        checker.run([record.parent], repo)
        if stale:
            checker.findings.append(stale)
        r = report(checker, ds if tokens else None, repo, {"design": record.parent.relative_to(repo).as_posix()})
        ok = ok and r["ok"]
        results.append(r)
    protos = repo / "artifacts" / "prototypes"
    for spec_file in sorted(protos.glob("*/prototype.spec.json")) if protos.is_dir() else []:
        r = check_prototype(spec_file, repo)
        if r:
            results.append(r)
    summary = {"ok": ok, "designs": results}
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        if not results:
            print("Design check: no designs or design-system prototypes to check.")
        for r in results:
            print(f"== {r.get('design') or r.get('prototype')}")
            print_human(r)
            for f in r["findings"]:  # GitHub annotations
                level = "error" if f["severity"] == "error" else "warning"
                file, _, line = f["where"].partition(":")
                print(f"::{level} file={file},line={line or 1}::{f['rule']} {f['detail']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
