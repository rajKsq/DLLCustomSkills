#!/usr/bin/env python3
"""templates.py: the templates an artifact can follow, and the one the project chose (references/templates.md).

Candidates for an artifact type are the building skill's own `templates/*.md` (front-matter: template, type, title,
best_for, format, recommended) and the project's samples for that type (folders in `.ks/layout.yaml` whose
`use_for` lists it, plus files in other examples folders whose name or first lines show they're that kind; under
`.ks/master/` in an app repo, except an existing product's own repo, which is its record: `.ks/app.yaml` has an
empty `master_repo:`, and after its own samples come those of its read-only copy of the platform's template
library, `.ks/library/`, whose own `.ks/layout.yaml` names its folders). A project's own sample is the recommended
one when there is one (it's the house style); otherwise the skill's `recommended: true` template. The project's
choice per type is kept in `docs/templates.yaml`.

A built-in template may also name a `preview:` page (relative to the template, shown before the person picks) and
`same_as:` the file names of the library samples it is a copy of (those samples aren't listed twice).

    python3 templates.py list   --type brd [--skill-dir DIR …] [--repo .] [--json]
    python3 templates.py chosen --type brd [--repo .] [--json]
    python3 templates.py save   --type brd --template lean-brd [--by po] [--skill-dir DIR …] [--repo .]
    python3 templates.py show   --type brd --template lean-brd [--skill-dir DIR …] [--repo .]
    python3 templates.py types  [--skill-dir DIR …] [--repo .] [--json]

Without --skill-dir, every installed plugin's skills are searched (the plugin folders next to this one).
Standard library only. Exit 0 on success, 2 when the request can't be done (unknown template, read-only copy,
a choices file too irregular to edit in place: save changes only its own type's entry, byte for byte elsewhere).
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import html
import json
import re
import sys
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

CHOICES = "docs/templates.yaml"
LAYOUT = ".ks/layout.yaml"
MASTER_COPY = ".ks/master"
APP_FILE = ".ks/app.yaml"
# An existing product has no master repo: onboarding writes `master_repo:` with nothing after it in .ks/app.yaml,
# and the app repo is the project's record (the same test as the ks-core hooks' _common.own_record).
NO_MASTER = re.compile(r"^master_repo[ \t]*:[ \t]*(\"\"|''|null|~)?[ \t]*(#.*)?$", re.M)
# where such a repo may keep samples when it has no .ks/layout.yaml
OWN_EXAMPLES = ("examples", "docs/examples", "docs/samples", "docs/templates", "samples")
# such a repo's read-only copy of the platform's template library (its examples and reference folders, with their
# own .ks/layout.yaml inside): searched after the repo's own samples, never written (like .ks/master/)
LIBRARY = ".ks/library"
SAMPLE_PREFIX = "sample:"
MAX_SAMPLES = 5  # project samples listed per type, best first
SKIP = {"README.md", ".gitkeep"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TYPE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".html", ".htm", ".svg", ".drawio", ".csv", ".yaml", ".yml"}

# Name clues for a sample filed in another examples folder (project-context.md, "Samples and standards"), matched
# against the file name and first lines with separators removed ("to-be", "tobe", "ToBe" all match "tobe").
CLUES: dict[str, list[str]] = {
    "brd": ["brd", "business requirements"],
    "requirement": ["requirement"],
    "persona": ["persona"],
    "journey": ["journey", "touchpoint"],
    "process": ["as-is", "to-be", "process", "swimlane", "flow"],
    "ux": ["style guide", "design system", "ux", "wireframe"],
    "user-story": ["user story", "user stories"],
    "rules": ["rules"],
    "decision-table": ["decision table"],
    "state-model": ["state model", "state machine", "lifecycle"],
    "mapping": ["mapping"],
    "migration": ["migration"],
    "report": ["report"],
    "architecture": ["architecture", "solution design", "hld"],
    "architecture-diagram": ["architecture", "solution design", "hld"],
    "adr": ["adr", "decision record"],
    "data-model": ["data model", "erd"],
    "contract": ["api", "openapi"],
    "test-plan": ["test plan", "test strategy"],
    "capability-matrix": ["capability", "feature matrix", "fit-gap", "fit gap"],
    "permission-matrix": ["permission", "access matrix", "rbac", "roles and access"],
    "user-guide": ["user guide", "user manual", "how-to", "handbook"],
    "technical-document": ["technical design", "technical document", "tdd", "design document", "lld"],
    "prototype": ["prototype", "mockup", "mock-up", "clickable"],
    "brief": ["brief", "one-pager", "one pager"],
    "prd": ["prd", "product requirements"],
    "prfaq": ["prfaq", "press release"],
    "deployment": ["deployment", "topology", "install guide", "landing zone"],
}
# Types that split one kind of sample by format: an architecture *diagram* is a page or a draw.io file, an
# architecture *document* is everything else (design-solution asks for the two separately).
ONLY_SUFFIXES: dict[str, set[str]] = {"architecture-diagram": {".html", ".htm", ".drawio"}}
NOT_SUFFIXES: dict[str, set[str]] = {"architecture": {".html", ".htm", ".drawio"}}
PREVIEW_SUFFIXES = {".html", ".htm", ".svg", ".pdf"}  # a sample that is itself the page to show
FORMATS = {
    ".md": "Markdown",
    ".markdown": "Markdown",
    ".txt": "Text",
    ".html": "HTML page",
    ".htm": "HTML page",
    ".docx": "Word document",
    ".doc": "Word document",
    ".xlsx": "Excel workbook",
    ".xls": "Excel workbook",
    ".pptx": "PowerPoint deck",
    ".pdf": "PDF",
    ".drawio": "draw.io diagram",
    ".svg": "SVG image",
    ".csv": "CSV table",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".zip": "Zip of files",
}


@dataclass
class Candidate:
    id: str
    title: str
    best_for: str
    source: str  # built-in | project sample
    format: str
    headings: list[str]
    path: str  # repo-relative for a sample, absolute for a built-in template
    recommended: bool = False
    flagged: bool = False  # a built-in template's own `recommended: true`
    preview: str = ""  # a page to show the person before they pick (a built-in's `preview:`, an HTML sample)
    same_as: list[str] = field(default_factory=list)  # library sample file names this built-in is a copy of


# ---- small readers (no YAML library) -----------------------------------------------------------------------


def _scalar(raw: str) -> str:
    """A YAML scalar: quotes removed, a trailing ` # comment` dropped."""
    text = raw.strip()
    if text[:1] == '"':
        end = text.find('"', 1)
        while end > 0 and text[end - 1] == "\\":
            end = text.find('"', end + 1)
        if end > 0:
            try:
                return str(json.loads(text[: end + 1]))
            except json.JSONDecodeError:
                return text[1:end]
    if text[:1] == "'":
        end = text.find("'", 1)
        if end > 0:
            return text[1:end].replace("''", "'")
    return re.split(r"\s+#", text, maxsplit=1)[0].strip()


def _flow_list(raw: str) -> list[str]:
    inner = raw.strip()[1:].rsplit("]", 1)[0]
    return [v for v in (_scalar(p) for p in inner.split(",")) if v]


def front_matter(text: str) -> tuple[dict[str, str] | None, str]:
    """(the `---` front-matter's top-level `key: value` pairs, the body); (None, text) when there is none."""
    text = text.lstrip("﻿")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            fields: dict[str, str] = {}
            for line in lines[1:i]:
                m = re.match(r"^([A-Za-z_][\w-]*)\s*:(.*)$", line)
                if m:
                    fields[m.group(1)] = _scalar(m.group(2))
            return fields, "\n".join(lines[i + 1 :])
    return None, text


def read_layout(base: Path) -> list[dict] | None:
    """`.ks/layout.yaml`'s sections as [{path, purpose, use_for, title}], or None without a layout. Reads the shape
    the platform writes (PyYAML's block style) and hand-written variants (indented items, flow lists)."""
    try:
        lines = (base / LAYOUT).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    sections: list[dict] = []
    in_sections = False
    item_indent: int | None = None
    key_indent: int | None = None
    current: dict | None = None
    list_key: str | None = None
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0 and not stripped.startswith("-"):
            key, _, rest = stripped.partition(":")
            in_sections = key.strip() == "sections" and not rest.strip().startswith("[")
            current, list_key = None, None
            continue
        if not in_sections:
            continue
        if stripped == "-" or stripped.startswith("- "):
            if list_key and current is not None and key_indent is not None and indent >= key_indent:
                value = _scalar(stripped[1:])
                if value:
                    current[list_key].append(value)
                continue
            if item_indent is None:
                item_indent = indent
            if indent != item_indent:
                continue
            current = {"path": "", "purpose": "examples", "use_for": [], "title": ""}
            sections.append(current)
            list_key, key_indent = None, None
            rest = stripped[1:].strip()
            if not rest:
                continue
            indent, stripped = line.index(rest), rest
        if current is None:
            continue
        if key_indent is None:
            key_indent = indent
        if indent != key_indent:
            continue  # a wrapped description's next line, or something nested
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:(.*)$", stripped)
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip()
        list_key = None
        if key == "use_for":
            if value.startswith("["):
                current["use_for"] = _flow_list(value)
            elif value:
                current["use_for"] = [_scalar(value)]
            else:
                list_key = "use_for"
        elif key in ("path", "purpose", "title"):
            current[key] = _scalar(value)
    out = []
    for s in sections:
        s["path"] = s["path"].strip().strip("/")
        if s["path"]:
            out.append(s)
    return out


def read_choices(file: Path) -> dict[str, dict[str, str]]:
    """`docs/templates.yaml`: {type: {template, chosen_on, by}}; {} when missing or unreadable."""
    try:
        lines = file.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    out: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)([A-Za-z0-9_][\w.-]*)\s*:(.*)$", line)
        if not m:
            continue
        indent, key, value = len(m.group(1)), m.group(2), m.group(3).strip()
        if indent == 0:
            current = None
            if value.startswith("{"):  # brd: {template: x, chosen_on: …}
                pairs = [p.split(":", 1) for p in value.strip("{} ").split(",") if ":" in p]
                out[key] = {k.strip(): _scalar(v) for k, v in pairs}
            elif not value:
                current = out.setdefault(key, {})
        elif current is not None:
            current[key] = _scalar(value)
    return {t: c for t, c in out.items() if c.get("template")}


def _quote(value: str) -> str:
    return value if re.match(r"^[A-Za-z0-9][\w./-]*$", value) else json.dumps(value, ensure_ascii=False)


CHOICES_HEAD = (
    "# The template each kind of artifact follows on this project, chosen by the team.\n"
    '# Change it by asking Claude ("use the lean layout for the BRD from now on"); see templates.md.\n'
)


def _choice_block(kind: str, c: dict[str, str]) -> list[str]:
    body = [f"{kind}:"]
    for key in ("template", "chosen_on", "by"):
        if c.get(key):
            body.append(f"  {key}: {_quote(str(c[key]))}")
    for key, value in c.items():
        if key not in ("template", "chosen_on", "by") and value:
            body.append(f"  {key}: {_quote(str(value))}")
    return body


def write_choices(file: Path, choices: dict[str, dict[str, str]]) -> None:
    """Write a new choices file (save_choice edits an existing one in place)."""
    body = [line for kind, c in choices.items() for line in _choice_block(kind, c)]
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(CHOICES_HEAD + "\n".join(body) + "\n", encoding="utf-8", newline="\n")


class ChoicesError(Exception):
    """The choices file can't be edited safely: it is left as it is."""


_TOP_KEY = re.compile(r"^([A-Za-z0-9_][\w.-]*)\s*:(.*)$")


def save_choice(file: Path, kind: str, changes: dict[str, str]) -> dict[str, str]:
    """Set `kind`'s choice in `file`, editing only that type's top-level block (from its `kind:` line to the next
    line at the left margin) and keeping every other byte (comments, other entries, nested keys, line endings) as
    it is. Raises ChoicesError, writing nothing, when the file's shape is not plain enough to do that safely.
    Returns the entry written."""
    if not file.exists():
        entry = {k: v for k, v in changes.items() if v}
        write_choices(file, {kind: entry})
        return entry
    try:
        text = file.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ChoicesError(f"{CHOICES} couldn't be read ({exc})") from exc
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if "\r\n" in text else "\n"

    def bare(n: int) -> str:
        line = lines[n].rstrip("\r\n")
        return line.lstrip("\ufeff") if n == 0 else line

    starts: list[tuple[int, str]] = []  # (line number, key) of every top-level entry
    margin: list[int] = []  # every non-blank line at the left margin (keys and comments)
    for n in range(len(lines)):
        line = bare(n)
        if not line.strip():
            continue
        if line[0] in " \t":
            if not starts:
                raise ChoicesError(f"{CHOICES} couldn't be read: line {n + 1} is indented before any type")
            if "\t" in line[: len(line) - len(line.lstrip())]:
                raise ChoicesError(f"{CHOICES} couldn't be read: line {n + 1} is indented with a tab")
            continue
        margin.append(n)
        if line.startswith("#"):
            continue
        m = _TOP_KEY.match(line)
        if not m:
            raise ChoicesError(f"{CHOICES} couldn't be read: line {n + 1} ({line[:40]!r}) isn't 'type:'")
        starts.append((n, m.group(1)))
    mine = [n for n, key in starts if key == kind]
    if len(mine) > 1:
        raise ChoicesError(f"{CHOICES} couldn't be read: '{kind}' is in it {len(mine)} times")
    old: dict[str, str] = {}
    if mine:
        first = mine[0]
        last = next((n for n in margin if n > first), len(lines))
        while last - 1 > first and not lines[last - 1].strip():  # blank lines after the block stay
            last -= 1
        head_value = _TOP_KEY.match(bare(first)).group(2).strip()
        body = range(first + 1, last)
        if head_value.startswith("{"):
            if body or not re.fullmatch(r"\{[^{}\[\]]*\}(\s+#.*)?", head_value):
                raise ChoicesError(f"{CHOICES} couldn't be read: '{kind}' isn't a plain {{template: …}} entry")
            inner = head_value[1 : head_value.rindex("}")]
            old = {k.strip(): _scalar(v) for k, v in (x.split(":", 1) for x in inner.split(",") if ":" in x)}
        elif head_value and not head_value.startswith("#"):
            if body:
                raise ChoicesError(f"{CHOICES} couldn't be read: '{kind}' has a value and lines under it")
        else:
            indent = None
            for n in body:
                line = bare(n)
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                here = len(line) - len(line.lstrip())
                m = _TOP_KEY.match(line.lstrip())
                value = m.group(2).strip() if m else ""
                if indent is None:
                    indent = here
                if here != indent or not m or not value or value[:1] in "{[|>&*!":
                    raise ChoicesError(f"{CHOICES} couldn't be read: '{kind}' has nested or multi-line values "
                                       f"(line {n + 1}); edit it by hand")
                old[m.group(1)] = _scalar(value)
    else:
        first = last = len(lines)
    entry = {**old, **changes}
    block = "".join(line + newline for line in _choice_block(kind, entry))
    before = "".join(lines[:first])
    if before and not before.endswith(("\n", "\r")):
        before += newline
    file.write_bytes((before + block + "".join(lines[last:])).encode("utf-8"))
    return entry


# ---- headings ----------------------------------------------------------------------------------------------


def md_headings(text: str) -> list[str]:
    """The top-level sections: `##` headings (or `#` ones after the title when there are none), outside code."""
    found: list[tuple[int, str]] = []
    fence = False
    for line in text.splitlines():
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
            continue
        m = None if fence else re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            found.append((len(m.group(1)), m.group(2).strip()))
    if not found:
        return []
    h2 = [t for level, t in found if level == 2]
    if h2:
        return h2
    h1 = [t for level, t in found if level == 1]
    if len(h1) > 1:
        return h1[1:]  # the first is the title
    deeper = [level for level, _ in found if level > 2]
    return [t for level, t in found if level == min(deeper)] if deeper else []


META_HEADING = re.compile(r"(?i)^(front[- ]?matter|how .* map|notes?\b|rules?\b|checks?\b|companion)")
STOP_HEADING = re.compile(r"(?i)^(worked|example|sample fragment)")


def _blocks(text: str) -> list[tuple[int, str, list[str]]]:
    """(level, heading, body lines) for each heading outside code fences; text before the first heading is
    level 0."""
    out: list[tuple[int, str, list[str]]] = [(0, "", [])]
    fence = False
    for line in text.splitlines():
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
        m = None if fence else re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            out.append((len(m.group(1)), m.group(2).strip(), []))
        else:
            out[-1][2].append(line)
    return out


def _item_name(text: str) -> str:
    """A section's name from an outline line: its bold part, or the words before the dash, bracket or colon."""
    text = text.strip()
    bold = re.match(r"^\*\*(.+?)\*\*", text)
    if bold:
        return bold.group(1).strip().rstrip(":")
    name = re.split(r"\s+[–—-]\s+|\s*\[|:\s", text, maxsplit=1)[0]
    return name.strip(" *`").rstrip(".:")


def outline_sections(body: str) -> list[str]:
    """A built-in template's sections, in order. Templates list them as `##` headings, or under a `## Sections…`
    heading as a numbered list, bold lead-ins or `###` headings; worked fragments and notes don't count."""
    blocks = _blocks(body)
    for i, (level, heading, lines) in enumerate(blocks):
        if level == 2 and re.match(r"(?i)^(the\s+)?sections\b", heading):
            fence, numbered, bold = False, [], []
            for line in lines:
                if re.match(r"^\s*(```|~~~)", line):
                    fence = not fence
                    continue
                if fence:
                    continue
                m = re.match(r"^\d+[.)]\s+(.+)$", line)
                if m:
                    numbered.append(_item_name(m.group(1)))
                elif re.match(r"^\*\*[^*]+\*\*", line):
                    bold.append(_item_name(line))
            nested = []
            for lv, h, _ in blocks[i + 1 :]:
                if lv <= 2:
                    break
                if lv == 3:
                    nested.append(h)
            found = [n for n in (numbered or bold or nested) if n]
            if found:
                return found
    out = []
    for level, heading, _ in blocks:
        if level == 2 and STOP_HEADING.match(heading):
            break
        if (
            level == 2
            and not META_HEADING.match(heading)
            and not re.match(r"(?i)^(the\s+)?sections\b", heading)
        ):
            out.append(heading)
    return out or md_headings(body)


def html_headings(text: str) -> list[str]:
    def clean(s: str) -> str:
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()

    h2 = [clean(m) for m in re.findall(r"<h2\b[^>]*>(.*?)</h2>", text, re.I | re.S)]
    h1 = [clean(m) for m in re.findall(r"<h1\b[^>]*>(.*?)</h1>", text, re.I | re.S)]
    return [h for h in (h2 or h1[1:]) if h]


def docx_headings(path: Path) -> list[str]:
    try:
        xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return []
    levels: dict[int, list[str]] = {}
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        style = re.search(r'<w:pStyle w:val="([^"]+)"', para)
        m = re.match(r"(?i)^(?:heading|titre|.*berschrift|kop)\s*(\d)$", style.group(1)) if style else None
        if not m:
            continue
        text = html.unescape("".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", para))).strip()
        if text:
            levels.setdefault(int(m.group(1)), []).append(text)
    return levels[min(levels)] if levels else []


def xlsx_headings(path: Path) -> list[str]:
    try:
        xml = zipfile.ZipFile(path).read("xl/workbook.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return []
    return [html.unescape(n) for n in re.findall(r'<sheet\b[^>]*\bname="([^"]*)"', xml)]


def file_headings(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return docx_headings(path)
    if suffix == ".xlsx":
        return xlsx_headings(path)
    if suffix in (".md", ".markdown", ".html", ".htm"):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        return md_headings(front_matter(text)[1]) if suffix in (".md", ".markdown") else html_headings(text)
    return []


# ---- candidates ----------------------------------------------------------------------------------------------


def own_record(repo: Path) -> bool:
    """An existing product's app repo, which is its project's record: `.ks/app.yaml` says there is no master repo."""
    try:
        return bool(NO_MASTER.search((repo / APP_FILE).read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return False


def master_base(repo: Path) -> Path:
    """Where the project's master content is: the repo itself (a master repo, or an existing product's own repo),
    or its read-only copy `.ks/master/` (an app repo of a new build)."""
    if own_record(repo) or (repo / LAYOUT).is_file() or not (repo / MASTER_COPY / LAYOUT).is_file():
        return repo
    return repo / MASTER_COPY


def is_app_copy(repo: Path) -> bool:
    """An app repo whose master content is a read-only copy: nothing is saved here."""
    return not own_record(repo) and (repo / MASTER_COPY).is_dir() and not (repo / LAYOUT).is_file()


def plugin_roots() -> list[Path]:
    """Folders holding installed plugins: next to this plugin (`plugins/<p>/`), and a plugin cache's
    `<marketplace>/<plugin>/<version>/`."""
    plugin = Path(__file__).resolve().parent.parent
    return [plugin.parent, plugin.parent.parent]


def template_files(skill_dirs: list[Path] | None, roots: list[Path] | None) -> list[Path]:
    if skill_dirs:
        return [f for d in skill_dirs for f in sorted((Path(d) / "templates").glob("*.md"))]
    files: list[Path] = []
    for root in roots or plugin_roots():
        for pattern in ("*/skills/*/templates/*.md", "*/*/skills/*/templates/*.md"):
            files += sorted(Path(root).glob(pattern))
    # a plugin cache can hold several versions of a plugin: keep each skill's newest copy of a template
    newest: dict[tuple[str, str, str], Path] = {}
    for f in files:
        key = (_plugin_name(f), f.parents[1].name, f.name)
        if key not in newest or f.stat().st_mtime > newest[key].stat().st_mtime:
            newest[key] = f
    return sorted(set(newest.values()), key=lambda p: (_plugin_name(p), p.parents[1].name, p.name))


def _plugin_name(template: Path) -> str:
    """The plugin a skill template belongs to: `<plugin>/skills/…` or `<plugin>/<version>/skills/…`."""
    top = template.parents[3]  # the folder that holds skills/
    return top.parent.name if re.match(r"^\d+\.\d+", top.name) else top.name


def built_ins(
    kind: str, skill_dirs: list[Path] | None, roots: list[Path] | None, problems: list[str]
) -> list[Candidate]:
    out: list[Candidate] = []
    seen: dict[str, Path] = {}
    for f in template_files(skill_dirs, roots):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            problems.append(f"{f}: can't read it ({exc.__class__.__name__}); skipped")
            continue
        fm, body = front_matter(text)
        if fm is None:
            problems.append(f"{f}: no front-matter (--- … ---); skipped")
            continue
        missing = [k for k in ("template", "type", "title") if not fm.get(k)]
        if missing:
            problems.append(f"{f}: front-matter lacks {', '.join(missing)}; skipped")
            continue
        if not ID_RE.match(fm["template"]):
            problems.append(f"{f}: template id {fm['template']!r} isn't kebab-case; skipped")
            continue
        if fm["type"] != kind:
            continue
        if fm["template"] in seen:
            problems.append(f"{f}: template id {fm['template']!r} is also {seen[fm['template']]}; skipped")
            continue
        seen[fm["template"]] = f
        flag = fm.get("recommended", "").lower()
        if flag not in ("", "true", "false", "yes", "no"):
            problems.append(f"{f}: recommended should be true or false, not {fm.get('recommended')!r}")
        preview = ""
        if fm.get("preview"):
            page = (f.parent / fm["preview"]).resolve()
            if page.is_file():
                preview = str(page)
            else:
                problems.append(f"{f}: preview {fm['preview']!r} not found")
        same = fm.get("same_as", "")
        same_as = _flow_list(same) if same.startswith("[") else [same] if same else []
        out.append(
            Candidate(
                id=fm["template"],
                title=fm["title"],
                best_for=fm.get("best_for", ""),
                source="built-in",
                format=fm.get("format", "Markdown"),
                headings=outline_sections(body),
                path=str(f),
                flagged=flag in ("true", "yes"),
                preview=preview,
                same_as=same_as,
            )
        )
    return out


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _matches_clue(kind: str, f: Path) -> bool:
    clues = [_squash(c) for c in CLUES.get(kind, [kind.replace("-", " ")])]
    name = _squash(f.stem)
    if any(c and c in name for c in clues):
        return True
    if f.suffix.lower() not in TEXT_SUFFIXES:
        return False
    try:
        with f.open(encoding="utf-8", errors="replace") as fh:
            head = "".join(fh.readline() for _ in range(15))
    except OSError:
        return False
    head = _squash(head)
    return any(c and len(c) > 3 and c in head for c in clues)


def _files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return [
        f
        for f in folder.rglob("*")
        if f.is_file()
        and f.name not in SKIP
        and not f.name.endswith(".meta.yaml")
        and not f.name.startswith(".")
    ]


def samples(kind: str, repo: Path, problems: list[str]) -> list[Candidate]:
    base = master_base(repo)
    sections = read_layout(base)
    if sections is None:
        folders = OWN_EXAMPLES if own_record(repo) else ("examples",)
        where = ", ".join(f + "/" for f in folders)
        problems.append(f"no {LAYOUT} in {base}: looked for samples in {where} by name only")
        sections = [{"path": f, "purpose": "examples", "use_for": [], "title": "Samples"} for f in folders]
    places = [(base, sections, 0)]
    library = read_layout(repo / LIBRARY) if own_record(repo) else None
    if library:  # the platform's library, after the product's own samples
        places.append((repo / LIBRARY, [{**s, "library": True} for s in library], 2))
    found: dict[Path, tuple[int, float, dict]] = {}
    for root, folders, after in places:
        for s in folders:
            typed = kind in s["use_for"]
            if not typed and s["purpose"] != "examples":
                continue
            for f in _files(root / s["path"]):
                suffix = f.suffix.lower()
                if kind in ONLY_SUFFIXES and suffix not in ONLY_SUFFIXES[kind]:
                    continue
                if suffix in NOT_SUFFIXES.get(kind, ()):
                    continue
                if typed or _matches_clue(kind, f):
                    tier = after + (0 if typed else 1)
                    if f not in found or found[f][0] > tier:
                        found[f] = (tier, f.stat().st_mtime, s)
    ranked = sorted(found.items(), key=lambda kv: (kv[1][0], -kv[1][1], kv[0].name.lower()))
    if len(ranked) > MAX_SAMPLES:
        problems.append(f"{len(ranked) - MAX_SAMPLES} more project sample(s) for {kind} not listed")
    out = []
    for f, (_, _, s) in ranked[:MAX_SAMPLES]:
        rel = f.relative_to(base).as_posix()
        shown = f.relative_to(repo).as_posix() if base != repo else rel
        headings = file_headings(f)
        title = _sample_title(f)
        where = s.get("title") or s["path"]
        if s.get("library"):
            best_for = f"The platform's template library ({where}, a read-only copy in {LIBRARY}/)"
        else:
            best_for = f"This project's own sample ({where}): its house style"
        out.append(
            Candidate(
                id=SAMPLE_PREFIX + rel,
                title=title,
                best_for=best_for,
                source="project sample",
                format=FORMATS.get(f.suffix.lower(), f.suffix.lstrip(".").upper() or "File"),
                headings=headings,
                path=shown,
                preview=shown if f.suffix.lower() in PREVIEW_SUFFIXES else "",
            )
        )
    return out


def _sample_title(f: Path) -> str:
    if f.suffix.lower() in (".md", ".markdown"):
        try:
            fm, body = front_matter(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            fm, body = None, ""
        if fm and fm.get("title"):
            return fm["title"]
        m = re.search(r"^#\s+(.+)$", body, re.M)
        if m:
            return m.group(1).strip()
    if f.suffix.lower() in (".html", ".htm"):
        try:
            with f.open(encoding="utf-8", errors="replace") as fh:
                m = re.search(r"<title>([^<]+)</title>", fh.read(8192), re.I)
        except OSError:
            m = None
        if m and m.group(1).strip():
            return html.unescape(m.group(1).strip())
    words = re.sub(r"[-_]+", " ", f.stem).strip()
    return words[:1].upper() + words[1:] if words else f.name


def candidates(
    kind: str,
    repo: Path,
    skill_dirs: list[Path] | None = None,
    roots: list[Path] | None = None,
    problems: list[str] | None = None,
) -> list[Candidate]:
    """Every candidate for the type, numbered order: the recommended one first, then the project's samples, then
    the built-in templates."""
    problems = problems if problems is not None else []
    mine = samples(kind, repo, problems)
    builtin = built_ins(kind, skill_dirs, roots, problems)
    copies = {name.lower() for c in builtin for name in c.same_as}
    mine = [c for c in mine if Path(c.path).name.lower() not in copies]  # the built-in already offers it
    if mine:
        mine[0].recommended = True
    elif builtin:
        flagged = [c for c in builtin if c.flagged]
        if len(flagged) > 1:
            problems.append(
                f"more than one built-in {kind} template says recommended: true; the first is used"
            )
        (flagged or builtin)[0].recommended = True
    ordered = [c for c in mine + builtin if c.recommended] + [c for c in mine + builtin if not c.recommended]
    return ordered


def find(
    kind: str,
    template: str,
    repo: Path,
    skill_dirs: list[Path] | None,
    roots: list[Path] | None,
    problems: list[str],
) -> Candidate | None:
    for c in candidates(kind, repo, skill_dirs, roots, problems):
        if c.id == template:
            return c
    if template.startswith(SAMPLE_PREFIX):  # a sample past the listed few, or one the person named
        rel = template[len(SAMPLE_PREFIX) :].replace("\\", "/")
        base = master_base(repo)
        f = (base / rel).resolve()
        if ".." not in Path(rel).parts and f.is_file() and f.is_relative_to(base.resolve()):
            shown = f.relative_to(repo.resolve()).as_posix()
            return Candidate(
                template,
                _sample_title(f),
                "This project's own sample",
                "project sample",
                FORMATS.get(f.suffix.lower(), "File"),
                file_headings(f),
                shown,
            )
    return None


# ---- commands ------------------------------------------------------------------------------------------------


def choice_file(repo: Path) -> Path:
    return master_base(repo) / CHOICES


def chosen(kind: str, repo: Path) -> dict[str, str] | None:
    return read_choices(choice_file(repo)).get(kind)


def _out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def cmd_list(a: argparse.Namespace) -> int:
    problems: list[str] = []
    found = candidates(a.type, a.repo, a.skill_dir, a.plugins_root, problems)
    saved = chosen(a.type, a.repo)
    if saved:
        saved = {
            **saved,
            "available": any(c.id == saved["template"] for c in found)
            or find(a.type, saved["template"], a.repo, a.skill_dir, a.plugins_root, []) is not None,
        }
    if a.json:
        rows = []
        for n, c in enumerate(found, 1):
            row = asdict(c)
            row.pop("flagged", None)
            row.pop("same_as", None)
            rows.append({"n": n, **row})
        _out(
            json.dumps(
                {"type": a.type, "candidates": rows, "saved": saved, "problems": problems},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if not found:
        _out(f"No templates or samples for {a.type}.")
    for n, c in enumerate(found, 1):
        mark = " (recommended)" if c.recommended else ""
        _out(f"{n}. {c.title}{mark}  [id: {c.id}]")
        _out(f"   {c.source} · {c.format}" + (f" · best for: {c.best_for}" if c.best_for else ""))
        if c.headings:
            more = f" … (+{len(c.headings) - 8})" if len(c.headings) > 8 else ""
            _out("   Sections: " + "; ".join(c.headings[:8]) + more)
        _out(f"   {c.path}")
        if c.preview and c.preview != c.path:
            _out(f"   Preview: {c.preview}")
    if saved:
        state = "" if saved["available"] else " (no longer available: ask again)"
        _out(
            f"Saved choice: {saved['template']} (chosen {saved.get('chosen_on', '?')} by "
            f"{saved.get('by', '?')}){state}"
        )
    else:
        _out("Saved choice: none")
    for p in problems:
        _out(f"Note: {p}")
    return 0


def cmd_chosen(a: argparse.Namespace) -> int:
    saved = chosen(a.type, a.repo)
    if a.json:
        _out(json.dumps(saved, ensure_ascii=False))
    elif saved:
        _out(saved["template"])
    return 0


def cmd_save(a: argparse.Namespace) -> int:
    if is_app_copy(a.repo):
        _out(f"This is an app repo: {MASTER_COPY}/ is a read-only copy. Save the choice in the master repo.")
        return 2
    parts = a.repo.resolve().parts
    if any(parts[i : i + 2] in ((".ks", "library"), (".ks", "master")) for i in range(len(parts))):
        _out(f"{a.repo} is a read-only copy ({LIBRARY}/ or {MASTER_COPY}/). Save from the repo's own folder.")
        return 2
    if not TYPE_RE.match(a.type):
        _out(f"{a.type!r} isn't an artifact type (kebab-case, e.g. brd, capability-matrix).")
        return 2
    problems: list[str] = []
    known = candidates(a.type, a.repo, a.skill_dir, a.plugins_root, problems)
    if find(a.type, a.template, a.repo, a.skill_dir, a.plugins_root, []) is None:
        if a.template.startswith(SAMPLE_PREFIX) or known:
            listed = ", ".join(c.id for c in known) or "none"
            _out(f"No {a.type} template {a.template!r} here. Known: {listed}")
            return 2
        if not ID_RE.match(a.template):
            _out(f"{a.template!r} isn't a template id (kebab-case).")
            return 2
        _out(f"Note: no {a.type} templates found to check {a.template!r} against; saved as given.")
    file = choice_file(a.repo)
    try:
        save_choice(file, a.type, {"template": a.template, "chosen_on": a.on or dt.date.today().isoformat(),
                                   "by": a.by})
    except ChoicesError as exc:
        _out(f"{exc}, so it wasn't changed. Fix it, then save again.")
        return 2
    _out(f"Saved: {a.type} → {a.template} ({file.relative_to(a.repo).as_posix()})")
    if own_record(a.repo):
        _out("This repo is the project's record (no master repo): it goes in the same pull request as the artifact.")
    return 0


def cmd_show(a: argparse.Namespace) -> int:
    c = find(a.type, a.template, a.repo, a.skill_dir, a.plugins_root, [])
    if c is None:
        _out(f"No {a.type} template {a.template!r}. List them: templates.py list --type {a.type}")
        return 2
    _out(f"{c.title} [{c.id}] · {c.source} · {c.format}")
    if c.best_for:
        _out(f"Best for: {c.best_for}")
    if c.preview:
        _out(f"Preview: {c.preview} (show this page to the person)")
    if c.source == "built-in":
        body = front_matter(Path(c.path).read_text(encoding="utf-8"))[1].strip("\n")
        _out("")
        _out(body)
    else:
        _out(f"File: {c.path}")
        if c.headings:
            _out("Sections: " + "; ".join(c.headings))
        _out(
            "Read it as references/project-context.md says (Samples and standards): its shape, never its content."
        )
    return 0


def cmd_types(a: argparse.Namespace) -> int:
    problems: list[str] = []
    counts: dict[str, int] = {}
    for f in template_files(a.skill_dir, a.plugins_root):
        try:
            fm, _ = front_matter(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        if fm and fm.get("type") and fm.get("template"):
            counts[fm["type"]] = counts.get(fm["type"], 0) + 1
    saved = read_choices(choice_file(a.repo))
    kinds = sorted(set(counts) | set(saved))
    rows = [
        {"type": k, "built_in": counts.get(k, 0), "saved": saved.get(k, {}).get("template")} for k in kinds
    ]
    if a.json:
        _out(json.dumps({"types": rows, "problems": problems}, indent=2, ensure_ascii=False))
        return 0
    if not rows:
        _out("No templates found.")
    for r in rows:
        _out(f"{r['type']}: {r['built_in']} built-in" + (f" · saved: {r['saved']}" if r["saved"] else ""))
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="templates.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp: argparse.ArgumentParser, kind: bool = True) -> None:
        if kind:
            sp.add_argument("--type", required=True, help="artifact type, e.g. brd, capability-matrix")
        sp.add_argument("--repo", type=Path, default=Path("."), help="the master repo (or an app repo) root")
        sp.add_argument(
            "--skill-dir", type=Path, action="append", help="a skill folder with templates/ (repeat)"
        )
        sp.add_argument("--plugins-root", type=Path, action="append", help=argparse.SUPPRESS)

    for name, kind in (("list", True), ("chosen", True), ("save", True), ("show", True), ("types", False)):
        sp = sub.add_parser(name)
        common(sp, kind)
        if name in ("list", "chosen", "types"):
            sp.add_argument("--json", action="store_true")
        if name in ("save", "show"):
            sp.add_argument("--template", required=True, help="the template id (or sample:<path>)")
        if name == "save":
            sp.add_argument("--by", default="team", help="who chose it (a role: po, fde)")
            sp.add_argument("--on", help=argparse.SUPPRESS)  # the date, for tests
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):  # a captured or detached stream
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    a = parser().parse_args(argv)
    a.repo = Path(str(a.repo).replace("\\", "/")).expanduser()
    a.type = a.type.strip().lower() if getattr(a, "type", None) else None
    return {"list": cmd_list, "chosen": cmd_chosen, "save": cmd_save, "show": cmd_show, "types": cmd_types}[
        a.cmd
    ](a)


if __name__ == "__main__":
    sys.exit(main())
