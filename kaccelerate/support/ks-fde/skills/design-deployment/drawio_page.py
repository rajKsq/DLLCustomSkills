#!/usr/bin/env python3
"""Add or replace ONE page of an existing draw.io file without touching its other pages, check the result, and
render the page to PNG so it can be looked at. Standard library only (rendering uses a renderer if one exists).

    python3 drawio_page.py backup  <file.drawio>                      # a timestamped copy outside the repo
    python3 drawio_page.py pages   <file.drawio>                      # page names, ids, compressed or not
    python3 drawio_page.py style   <file.drawio>                      # the styles the existing pages use
    python3 drawio_page.py put     <file.drawio> <page.xml>           # insert or replace the page in page.xml
    python3 drawio_page.py check   <backup.drawio> <file.drawio> --page <name>
    python3 drawio_page.py render  <file.drawio> --page <name> --out <page.png>

`put` edits the file as text: the bytes of every other page stay exactly as they were (no re-serialising, no
re-compressing). `page.xml` holds one `<diagram name="..." id="...">` element with a plain `<mxGraphModel>`.

`check` prints JSON {"ok": bool, "findings": [{"check", "detail"}]} and always exits 0; the skill decides:
  parse        not well-formed XML, or no <mxfile>
  other-pages  a page other than --page was changed, removed or reordered (compare with the backup)
  missing      no page named --page
  compressed   the new page is stored compressed (people and diffs can't read it)
  ids          a duplicate cell id on the page, or an edge whose source or target isn't on the page
  overlap      two boxes overlap (a container holding another box is fine)
  crossing     an edge's path runs through a box that isn't its source, its target or a container of them
               (approximate: straight segments through waypoints; orthogonal edges try both L-routes)
  style        the page uses a fontFamily or fillColor none of the other pages use (style drift)

`render` tries, in order: the draw.io desktop CLI (`drawio`, or DRAWIO_CLI), which keeps everything on this
computer; then Python Playwright with the draw.io web viewer's script (viewer.diagrams.net, a third party: listed
in connectors.json) loaded into a local page that holds the client's diagram. That page may reach
viewer.diagrams.net and nothing else, and the output says the web viewer was used. DRAWIO_NO_WEB_VIEWER=1 never
uses it. Exit 2 when no renderer is available: say so, and ask the person to open the page.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

DIAGRAM = re.compile(r"<diagram\b[^>]*>.*?</diagram>|<diagram\b[^>]*/>", re.S)
VIEWER = "https://viewer.diagrams.net/js/viewer-static.min.js"
VIEWER_HOST = "viewer.diagrams.net"


def web_request_allowed(url: str) -> bool:
    """What the page holding the client's diagram may load: itself, and the viewer's own site over https. The
    viewer script can't send the diagram anywhere else."""
    from urllib.parse import urlsplit

    p = urlsplit(url)
    return p.scheme in ("file", "data", "blob", "about") or (p.scheme == "https" and p.hostname == VIEWER_HOST)


def diagrams(text: str) -> list[tuple[str, str, int, int]]:
    """(name, raw element text, start, end) of each <diagram> in file order."""
    out = []
    for m in DIAGRAM.finditer(text):
        name = re.search(r'\bname="([^"]*)"', m.group(0)[: m.group(0).find(">") + 1])
        out.append((html.unescape(name.group(1)) if name else "", m.group(0), m.start(), m.end()))
    return out


def is_compressed(raw: str) -> bool:
    return "<mxGraphModel" not in raw and not raw.rstrip().endswith("/>")


def cmd_backup(a) -> int:
    src = Path(a.file)
    folder = Path(tempfile.gettempdir()) / "drawio-backups"
    folder.mkdir(parents=True, exist_ok=True)
    dst = folder / f"{src.stem}.{time.strftime('%Y%m%d-%H%M%S')}{src.suffix}"
    shutil.copy2(src, dst)
    print(dst)
    return 0


def cmd_pages(a) -> int:
    text = Path(a.file).read_text(encoding="utf-8")
    for n, (name, raw, _, _) in enumerate(diagrams(text), 1):
        pid = re.search(r'\bid="([^"]*)"', raw[: raw.find(">") + 1])
        print(f"{n}. {name!r} id={pid.group(1) if pid else '-'}{' (compressed)' if is_compressed(raw) else ''}")
    return 0


def _cells(raw: str) -> list[ET.Element]:
    m = re.search(r"<mxGraphModel\b.*</mxGraphModel>", raw, re.S)
    if not m:
        return []
    return list(ET.fromstring(m.group(0)).iter("mxCell"))


def _style(cell: ET.Element) -> dict[str, str]:
    out = {}
    for part in (cell.get("style") or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
        elif part.strip():
            out[part.strip()] = ""
    return out


def cmd_style(a) -> int:
    """The look the existing pages share, so the new page can reuse it verbatim."""
    text = Path(a.file).read_text(encoding="utf-8")
    keys = ("fontFamily", "fontSize", "fillColor", "strokeColor", "fontColor", "edgeStyle", "shape", "rounded",
            "dashed", "container")
    seen: dict[str, dict[str, int]] = {k: {} for k in keys}
    examples: dict[str, str] = {}
    for name, raw, _, _ in diagrams(text):
        if is_compressed(raw):
            print(f"page {name!r} is compressed: open it in draw.io (Extras > Compressed off) to read its styles")
            continue
        for c in _cells(raw):
            st = _style(c)
            kind = "edge" if c.get("edge") == "1" else "container" if st.get("container") == "1" or "group" in st \
                else "vertex" if c.get("vertex") == "1" else None
            if kind and kind not in examples and c.get("style"):
                examples[kind] = c.get("style")
            for k in keys:
                if k in st:
                    seen[k][st[k]] = seen[k].get(st[k], 0) + 1
    print(json.dumps({"most_used": {k: sorted(v, key=lambda x: -v[x])[:6] for k, v in seen.items() if v},
                      "example_styles": examples}, indent=2))
    return 0


def cmd_put(a) -> int:
    path = Path(a.file)
    with open(path, encoding="utf-8", newline="") as fh:
        text = fh.read()
    page = Path(a.page_xml).read_text(encoding="utf-8").strip()
    found = diagrams(page)
    if len(found) != 1:
        print("page.xml must hold exactly one <diagram> element", file=sys.stderr)
        return 1
    name, raw, _, _ = found[0]
    ET.fromstring(raw)  # well-formed, or stop here
    if is_compressed(raw):
        print("write the page as a plain <mxGraphModel>, not compressed", file=sys.stderr)
        return 1
    same = [d for d in diagrams(text) if d[0] == name]
    if len(same) > 1:
        print(f"{len(same)} pages are named {name!r}; rename one in draw.io first", file=sys.stderr)
        return 1
    if same:
        _, _, s, e = same[0]
        new = text[:s] + raw + text[e:]
        what = "replaced"
    else:
        end = text.rfind("</mxfile>")
        if end < 0:
            print("no </mxfile> in the file", file=sys.stderr)
            return 1
        nl = "\r\n" if "\r\n" in text else "\n"
        body = raw.replace("\r\n", "\n").replace("\n", nl)
        last = diagrams(text)
        if last:  # right after the last page, indented like it; everything after it stays as it was
            line = text.rfind("\n", 0, last[-1][2]) + 1
            ind = text[line:last[-1][2]] if not text[line:last[-1][2]].strip() else ""
            new = text[:last[-1][3]] + nl + ind + body + text[last[-1][3]:]
        else:
            new = text[:end] + body + nl + text[end:]
        what = "added"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    print(f"{what} page {name!r}")
    return 0


def _boxes(cells: list[ET.Element]) -> dict[str, tuple[float, float, float, float, str | None, bool]]:
    """id -> (x, y, w, h, parent, is_container) in page coordinates."""
    raw = {}
    for c in cells:
        g = c.find("mxGeometry")
        if c.get("vertex") != "1" or g is None:
            continue
        st = _style(c)
        raw[c.get("id")] = (float(g.get("x", 0)), float(g.get("y", 0)), float(g.get("width", 0)),
                            float(g.get("height", 0)), c.get("parent"),
                            st.get("container") == "1" or "group" in st or st.get("swimlane") is not None
                            or "swimlane" in st)
    out = {}
    for k, (x, y, w, h, parent, cont) in raw.items():
        p = parent
        while p in raw:  # child geometry is relative to its parent
            x, y = x + raw[p][0], y + raw[p][1]
            p = raw[p][4]
        out[k] = (x, y, w, h, parent, cont)
    return out


def _ancestors(k: str, boxes) -> set[str]:
    out, p = set(), boxes[k][4] if k in boxes else None
    while p in boxes:
        out.add(p)
        p = boxes[p][4]
    return out


def _contains(outer, inner) -> bool:
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[0] + outer[2] >= inner[0] + inner[2] \
        and outer[1] + outer[3] >= inner[1] + inner[3]


def _seg_hits(p, q, box, pad=2.0) -> bool:
    """Does segment p-q pass through the box's interior (Liang-Barsky clip)?"""
    x0, y0, x1, y1 = box[0] + pad, box[1] + pad, box[0] + box[2] - pad, box[1] + box[3] - pad
    if x1 <= x0 or y1 <= y0:
        return False
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return t1 - t0 > 1e-6


def _center(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


def check_page(raw: str, others_style: dict[str, set[str]]) -> list[dict[str, str]]:
    f: list[dict[str, str]] = []
    cells = _cells(raw)
    ids = [c.get("id") for c in cells]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        f.append({"check": "ids", "detail": f"duplicate cell ids: {', '.join(dupes[:10])}"})
    boxes = _boxes(cells)
    label = {c.get("id"): re.sub(r"<[^>]+>", " ", html.unescape(c.get("value") or "")).strip()[:40] or c.get("id")
             for c in cells}
    for c in cells:
        if c.get("edge") == "1":
            for end in ("source", "target"):
                if c.get(end) and c.get(end) not in ids:
                    f.append({"check": "ids", "detail": f"edge {c.get('id')} {end} {c.get(end)} is not on the page"})
    plain = [k for k, b in boxes.items() if not b[5] and b[2] > 0 and b[3] > 0 and not label[k].startswith("Legend")]
    for i, a in enumerate(plain):
        for b in plain[i + 1:]:
            A, B = boxes[a], boxes[b]
            if b in _ancestors(a, boxes) or a in _ancestors(b, boxes):
                continue
            if A[0] < B[0] + B[2] and B[0] < A[0] + A[2] and A[1] < B[1] + B[3] and B[1] < A[1] + A[3]:
                f.append({"check": "overlap", "detail": f"'{label[a]}' and '{label[b]}' overlap"})
    for c in cells:
        if c.get("edge") != "1" or c.get("source") not in boxes or c.get("target") not in boxes:
            continue
        s, t = c.get("source"), c.get("target")
        skip = {s, t} | _ancestors(s, boxes) | _ancestors(t, boxes)
        pts = [(float(p.get("x", 0)), float(p.get("y", 0))) for p in c.iter("mxPoint")
               if p.get("as") is None]
        a0, b0 = _center(boxes[s]), _center(boxes[t])
        routes = [[a0] + pts + [b0]]
        if not pts and "orthogonalEdgeStyle" in (c.get("style") or ""):
            routes = [[a0, (b0[0], a0[1]), b0], [a0, (a0[0], b0[1]), b0]]
        candidates = [k for k, b in boxes.items() if k not in skip and not b[5] and b[2] > 0 and b[3] > 0
                      and not _contains(b, boxes[s]) and not _contains(b, boxes[t])]

        def hits(route):
            return sorted({label[k] for k in candidates for p, q in zip(route, route[1:]) if _seg_hits(p, q, boxes[k])})
        results = [hits(r) for r in routes]
        if all(results):
            f.append({"check": "crossing", "detail": f"edge '{label[s]}' -> '{label[t]}' runs through "
                                                     f"{', '.join(min(results, key=len))}: move a box or add waypoints"})
    for key in ("fontFamily", "fillColor"):
        used = {_style(c).get(key) for c in cells} - {None, "", "none"}
        new = sorted(used - others_style.get(key, set()))
        if others_style.get(key) and new:
            f.append({"check": "style", "detail": f"{key} {', '.join(new)} is used on no other page "
                                                  f"(they use {', '.join(sorted(others_style[key])[:6])})"})
    return f


def cmd_check(a) -> int:
    findings: list[dict[str, str]] = []
    try:
        old = Path(a.backup).read_text(encoding="utf-8")
        new = Path(a.file).read_text(encoding="utf-8")
        ET.fromstring(new[new.find("<mxfile"):] if "<mxfile" in new else new)
    except (OSError, ET.ParseError) as e:
        print(json.dumps({"ok": False, "findings": [{"check": "parse", "detail": str(e)}]}))
        return 0
    before = [(n, r) for n, r, _, _ in diagrams(old) if n != a.page]
    after = [(n, r) for n, r, _, _ in diagrams(new) if n != a.page]
    if before != after:
        lost = [n for n, r in before if (n, r) not in after]
        findings.append({"check": "other-pages", "detail": "pages other than the new one changed or moved: "
                                                           f"{', '.join(repr(n) for n in lost) or 'their order'}; "
                                                           "restore them from the backup"})
    page = [r for n, r, _, _ in diagrams(new) if n == a.page]
    if not page:
        findings.append({"check": "missing", "detail": f"no page named {a.page!r}"})
    elif is_compressed(page[0]):
        findings.append({"check": "compressed", "detail": "the page is compressed; write a plain <mxGraphModel>"})
    else:
        others: dict[str, set[str]] = {"fontFamily": set(), "fillColor": set()}
        for _, r in after:
            if not is_compressed(r):
                for c in _cells(r):
                    for k in others:
                        v = _style(c).get(k)
                        if v and v != "none":
                            others[k].add(v)
        findings += check_page(page[0], others)
    print(json.dumps({"ok": not findings, "findings": findings}, indent=2))
    return 0


def _drawio_cli() -> str | None:
    for c in (os.environ.get("DRAWIO_CLI"), shutil.which("drawio"), shutil.which("draw.io"),
              r"C:\Program Files\draw.io\draw.io.exe", "/Applications/draw.io.app/Contents/MacOS/draw.io"):
        if c and Path(c).exists():
            return c
    return None


def cmd_render(a) -> int:
    text = Path(a.file).read_text(encoding="utf-8")
    pages = diagrams(text)
    idx = next((n for n, d in enumerate(pages) if d[0] == a.page), None)
    if idx is None:
        print(f"no page named {a.page!r}", file=sys.stderr)
        return 1
    out = Path(a.out).resolve()
    cli = _drawio_cli()
    if cli:
        r = subprocess.run([cli, "--export", "--format", "png", "--page-index", str(idx + 1), "--border", "10",
                            "--output", str(out), str(Path(a.file).resolve())], capture_output=True, text=True)
        if r.returncode == 0 and out.exists():
            print(f"rendered with the draw.io CLI (on this computer): {out}")
            return 0
        print(f"the draw.io CLI couldn't render the page ({(r.stderr or r.stdout).strip()[:200]})", file=sys.stderr)
    if os.environ.get("DRAWIO_NO_WEB_VIEWER") == "1":
        print("no renderer: the draw.io desktop app isn't installed (or set DRAWIO_CLI), and the web viewer is "
              "switched off (DRAWIO_NO_WEB_VIEWER=1)", file=sys.stderr)
        return 2
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        print("no renderer: install the draw.io desktop app (or set DRAWIO_CLI), or Python Playwright "
              "(pip install playwright; playwright install chromium)", file=sys.stderr)
        return 2

    def gate(route) -> None:  # type: ignore[no-untyped-def]
        if web_request_allowed(route.request.url):
            route.continue_()
        else:
            route.abort()
    single = "<mxfile>" + pages[idx][1] + "</mxfile>"
    cfg = json.dumps({"xml": single, "toolbar": "", "nav": False, "lightbox": False, "resize": True})
    page_html = ("<!doctype html><html><head><meta charset='utf-8'></head><body style='margin:0;background:#fff'>"
                 f"<div class='mxgraph' style='width:2300px' data-mxgraph='{html.escape(cfg, quote=True)}'>"
                 f"</div><script src='{VIEWER}' charset='utf-8'></script></body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "page.html"
        local.write_text(page_html, encoding="utf-8")
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                pg = browser.new_page(viewport={"width": 2400, "height": 1600})
                pg.route("**/*", gate)  # the diagram's page reaches the viewer's site and nothing else
                pg.goto(local.as_uri())
                pg.wait_for_function("typeof GraphViewer !== 'undefined'", timeout=30000)
                if not pg.query_selector(".mxgraph svg"):  # not drawn on load: draw it now
                    pg.evaluate("GraphViewer.createViewerForElement(document.querySelector('.mxgraph'))")
                pg.wait_for_selector(".mxgraph svg", timeout=30000)
                pg.wait_for_timeout(500)
                pg.locator(".mxgraph svg").first.screenshot(path=str(out))
                browser.close()
        except Exception as e:  # noqa: BLE001 - any browser failure means "no renderer here"
            print(f"no renderer: Playwright couldn't render the page ({str(e).splitlines()[0][:200]})", file=sys.stderr)
            return 2
    print(f"rendered with Playwright and the draw.io WEB viewer: {out}\n"
          f"Note: no draw.io desktop app here, so the viewer's script was downloaded from {VIEWER_HOST} (a third "
          "party) and ran in a local page holding this diagram; that page could reach no other site. Install the "
          "draw.io desktop app to keep rendering entirely on this computer.")  # fmt: skip
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("backup"); s.add_argument("file"); s.set_defaults(fn=cmd_backup)
    s = sub.add_parser("pages"); s.add_argument("file"); s.set_defaults(fn=cmd_pages)
    s = sub.add_parser("style"); s.add_argument("file"); s.set_defaults(fn=cmd_style)
    s = sub.add_parser("put"); s.add_argument("file"); s.add_argument("page_xml"); s.set_defaults(fn=cmd_put)
    s = sub.add_parser("check"); s.add_argument("backup"); s.add_argument("file"); s.add_argument("--page", required=True)
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("render"); s.add_argument("file"); s.add_argument("--page", required=True)
    s.add_argument("--out", required=True); s.set_defaults(fn=cmd_render)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
