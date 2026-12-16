#!/usr/bin/env python3
"""built_from: the mark a companion carries saying which version of its Markdown artifact it was built from.

A companion (the capability matrix's .xlsx, the permission matrix's .xlsx and permissions.json, the prototype's
index.html, the user guide's .docx, a technical document's Word or HTML copy) is generated from the Markdown, which
is the record. Each one carries

    built from CAP-001@<the Markdown's 12-character version>; content <a fingerprint of the companion as written>

in its document properties (Office files: docProps/core.xml, dc:description, which Word and Excel show as
"Comments"), as an HTML comment, or as a JSON field (`built_from`). `ks-trace validate` (pe_common) then warns when
the Markdown changed and the companion wasn't rebuilt, and when the companion was changed after it was built (by
hand, or opened and saved: edits there are never read back).

The algorithms are pe_common.version's (text_version, object_version, companion_content_version), so the numbers
agree with `ks-trace version` and `ks-trace-lite version`; plugins/ks-ba/tests/test_built_from.py keeps them in
step. A copy of this file is in plugins/ks-fde/skills/write-technical-document/ (the same bytes; a test checks).

    python3 built_from.py version <artifact.md>                      # CAP-001@<version>
    python3 built_from.py stamp <companion> --from <artifact.md>     # stamp an .html, .docx, .xlsx or .json
    python3 built_from.py read <companion>                           # the mark, and whether the content changed

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

ZIP_SUFFIXES = (".xlsx", ".xlsm", ".docx", ".pptx")
MARK_RE = re.compile(
    r"built from (?P<id>[A-Z][A-Za-z0-9-]*)@(?P<version>[0-9a-f]{12})(?:;\s*content (?P<content>[0-9a-f]{12}))?"
)
_HTML_MARK_RE = re.compile(r"[ \t]*<!--\s*built from [^>]*?-->[ \t]*\r?\n?")
_MD = re.compile(r"\A---\r?\n(?P<meta>.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_HTML = re.compile(r"\A\s*<!--\s*\r?\n---\r?\n(?P<meta>.*?)\r?\n---\s*\r?\n-->[ \t]*(?:\r?\n|\Z)", re.S)
_ID = re.compile(r"^id:[ \t]*['\"]?(?P<v>[^'\"#\s]+)", re.M)
_DESC = re.compile(r"<dc:description>.*?</dc:description>|<dc:description\s*/>", re.S)
_CORE_END = "</cp:coreProperties>"


class StampError(Exception):
    pass


# ---- versions (pe_common.version) ----------------------------------------------------------------------------


def normalise(body: str) -> str:
    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines).strip("\n")


def text_version(body: str) -> str:
    return hashlib.sha256(normalise(body).encode("utf-8")).hexdigest()[:12]


def object_version(obj: Any) -> str:
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def artifact_ref(text: str, suffix: str = ".md") -> tuple[str, str]:
    """(the artifact's ID, its version) from its file's text: the version `ks-trace version` gives (the body after
    the front-matter). ("", "") when the file has no front-matter or no id."""
    m = (_HTML if suffix.lower() in {".html", ".htm"} else _MD).match(text)
    if not m:
        return "", ""
    found = _ID.search(m.group("meta"))
    if not found:
        return "", ""
    return found.group("v"), text_version(text[m.end() :])


def artifact_ref_of(path: Path) -> tuple[str, str]:
    """artifact_ref of a file; ("", "") when there is no such file."""
    if not path.is_file():
        return "", ""
    return artifact_ref(path.read_text(encoding="utf-8"), path.suffix)


# ---- the mark -------------------------------------------------------------------------------------------------


def mark(artifact_id: str, version: str, content: str) -> str:
    return f"built from {artifact_id}@{version}; content {content}"


def zip_content_version(parts: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name in sorted(parts):
        if not name.startswith("docProps/"):
            digest.update(name.encode("utf-8") + b"\0" + parts[name] + b"\0")
    return digest.hexdigest()[:12]


def content_version(name: str, data: bytes) -> str:
    """A companion's fingerprint without its mark (pe_common.version.companion_content_version)."""
    lower = name.lower()
    if lower.endswith(ZIP_SUFFIXES):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return zip_content_version({p: z.read(p) for p in z.namelist()})
    if lower.endswith(".json"):
        obj = json.loads(data.decode("utf-8"))
        if isinstance(obj, dict):
            obj = {k: v for k, v in obj.items() if k != "built_from"}
        return object_version(obj)
    return text_version(_HTML_MARK_RE.sub("", data.decode("utf-8")))


def read(name: str, data: bytes) -> dict[str, str] | None:
    """{id, version, content} from a companion, or None when it carries no mark."""
    lower = name.lower()
    try:
        if lower.endswith(ZIP_SUFFIXES):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = set(z.namelist())
                text = " ".join(z.read(p).decode("utf-8", "replace")
                                for p in ("docProps/core.xml", "docProps/custom.xml") if p in names)
        elif lower.endswith(".json"):
            found = json.loads(data.decode("utf-8")).get("built_from")
            if isinstance(found, dict):
                if not (found.get("id") and found.get("version")):
                    return None
                return {k: str(found.get(k) or "") for k in ("id", "version", "content")}
            text = str(found or "")
            if text and not text.startswith("built from"):
                text = f"built from {text}"
        else:
            text = data.decode("utf-8", "replace")
    except (zipfile.BadZipFile, UnicodeDecodeError, ValueError, AttributeError):
        return None
    m = MARK_RE.search(text)
    if not m:
        return None
    return {"id": m.group("id"), "version": m.group("version"), "content": m.group("content") or ""}


# ---- stamping -------------------------------------------------------------------------------------------------


def stamp_html(page: str, artifact_id: str, version: str) -> str:
    """The page with its mark as an HTML comment: after the doctype when there is one, else first. A mark already
    there is replaced."""
    page = _HTML_MARK_RE.sub("", page)
    m = re.match(r"\A(﻿?\s*<!doctype[^>]*>[ \t]*\r?\n?)", page, re.I)
    head, rest = "", page
    if m:
        head = m.group(1) if m.group(1).endswith("\n") else m.group(1) + "\n"
        rest = page[m.end() :]
    comment = "<!-- " + mark(artifact_id, version, text_version(head + rest)) + " -->\n"
    return head + comment + rest


def stamp_json(obj: dict[str, Any], artifact_id: str, version: str) -> dict[str, Any]:
    """The object with `built_from: {id, version, content}` (content: the object without it)."""
    clean = {k: v for k, v in obj.items() if k != "built_from"}
    return {**clean, "built_from": {"id": artifact_id, "version": version, "content": object_version(clean)}}


def stamp_parts(parts: dict[str, bytes], artifact_id: str, version: str) -> dict[str, bytes]:
    """An Office package's parts ({name: bytes}) with the mark in docProps/core.xml's dc:description."""
    if "docProps/core.xml" not in parts:
        raise StampError("the file has no document properties (docProps/core.xml) to carry the mark")
    core = parts["docProps/core.xml"].decode("utf-8")
    if _CORE_END not in core:
        raise StampError("docProps/core.xml isn't a core-properties part")
    text = mark(artifact_id, version, zip_content_version(parts))
    core = _DESC.sub("", core)
    if "xmlns:dc=" not in core:
        core = core.replace("<cp:coreProperties", '<cp:coreProperties xmlns:dc="http://purl.org/dc/elements/1.1/"', 1)
    core = core.replace(_CORE_END, f"<dc:description>{text}</dc:description>{_CORE_END}", 1)
    return {**parts, "docProps/core.xml": core.encode("utf-8")}


def stamp_file(path: Path, artifact_id: str, version: str) -> str:
    """Stamp a companion file in place; returns the mark written."""
    name = path.name.lower()
    if name.endswith(ZIP_SUFFIXES):
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            parts = {i.filename: z.read(i.filename) for i in infos}
        stamped = stamp_parts(parts, artifact_id, version)
        tmp = path.with_name(path.name + ".tmp")
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for info in infos:  # same order as before ([Content_Types].xml first, as Office expects)
                    z.writestr(info, stamped[info.filename])
            tmp.replace(path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    elif name.endswith(".json"):
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict):
            raise StampError(f"{path.name} isn't a JSON object")
        path.write_text(json.dumps(stamp_json(obj, artifact_id, version), indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    elif name.endswith((".html", ".htm")):
        path.write_text(stamp_html(path.read_text(encoding="utf-8"), artifact_id, version), encoding="utf-8",
                        newline="\n")
    else:
        raise StampError(f"{path.name}: only .html, .docx, .xlsx and .json companions carry a mark")
    found = read(path.name, path.read_bytes())
    assert found is not None
    return mark(found["id"], found["version"], found["content"])


# ---- command line ---------------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("version", help="the artifact's ID@version, as a companion records it")
    v.add_argument("markdown", type=Path)
    s = sub.add_parser("stamp", help="write the mark into a companion built from the Markdown")
    s.add_argument("companion", type=Path)
    s.add_argument("--from", dest="markdown", type=Path, required=True)
    r = sub.add_parser("read", help="a companion's mark, and whether it was changed after it was built")
    r.add_argument("companion", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd in ("version", "stamp"):
            aid, ver = artifact_ref_of(a.markdown)
            if not aid:
                raise StampError(f"{a.markdown}: no front-matter id")
            if a.cmd == "version":
                print(f"{aid}@{ver}")
            else:
                print(stamp_file(a.companion, aid, ver))
            return 0
        data = a.companion.read_bytes()
        found = read(a.companion.name, data)
        if found is None:
            print(f"{a.companion.name}: no built-from mark")
            return 1
        changed = bool(found["content"]) and found["content"] != content_version(a.companion.name, data)
        print(json.dumps({**found, "changed_since_built": changed}))
        return 0
    except (OSError, StampError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
