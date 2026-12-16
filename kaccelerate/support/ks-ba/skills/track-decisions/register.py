#!/usr/bin/env python3
"""The client register (the track-decisions skill): open client decisions (DEC-nnn) and client dependencies
(DEP-nnn: a test environment, VPN, accounts, data, a third party's account), each with a named client owner, a
needed-by date from the earliest story it holds up, a status, the stories it holds up, the question, the default
assumption, and the answer with its source.

    register.py [--root DIR] [--today YYYY-MM-DD] add --kind decision|dependency --title T --ask Q --owner O
                 [--assumption A] [--category C] [--story KEY[=YYYY-MM-DD[:why]]]... [--needed-by D] [--raised D]
                 [--source S] [--dry-run] [--json]
    register.py … update ID [--title T] [--ask Q] [--owner O] [--assumption A] [--category C] [--story …]...
                 [--drop-story KEY]... [--needed-by D] [--marked KEY]... [--unmarked KEY]... [--withdraw WHY]
                 [--reopen] [--note N] [--dry-run] [--json]
    register.py … answer ID --answer TEXT --source S [--on D] [--differs] [--dry-run] [--json]
    register.py … refresh [--dry-run] [--json]       # overdue after the agreed time; assumed after needed-by
    register.py … list [--status open,overdue] [--story KEY] [--json]
    register.py … pack [--json]                      # the weekly governance pack, Markdown and HTML
    register.py … settings                           # the project's settings, with the defaults filled in

The register is `docs/client-register/register.json` in the master repo (--root; default: the nearest folder
above the current one with a `.ks` folder). Every write also rewrites `docs/client-register/REGISTER.md`, the
readable view. `pack` writes `docs/client-register/packs/<today>-governance-pack.md` and `.html`.

Statuses: open (asked) → overdue (unanswered after the agreed answer time, `escalate_after_working_days`,
default 5 working days: escalate to the client PM) → assumed (unanswered on its needed-by date, and an
assumption is written: work goes ahead on it; reversing it later is a change request). answered (with the
answer's source) and withdrawn (no longer needed) close it. `refresh` moves records along; every write runs it.

Settings, in `.ks/project.yaml` (a lead sets them; all optional):

    client_register:
      escalate_after_working_days: 5        # the answer time agreed with the client
      lead_working_days: 2                  # an answer is needed this long before the story's sprint starts
      client_pm: the client's programme manager   # who escalations are addressed to

Working days are Monday to Friday. Standard library only (PyYAML is used for the settings when present).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path

REGISTER = Path("docs/client-register/register.json")
VIEW = Path("docs/client-register/REGISTER.md")
PACKS = Path("docs/client-register/packs")
KINDS = {"decision": "DEC", "dependency": "DEP"}
CATEGORIES = ("environment", "access", "accounts", "data", "third-party", "other")
STATUSES = ("open", "overdue", "assumed", "answered", "withdrawn")
PENDING = ("open", "overdue")  # the client still owes an answer and the stories wait
DEFAULTS = {"escalate_after_working_days": 5, "lead_working_days": 2, "client_pm": "the client's project manager"}
SCAN_DIRS = ("docs", "artifacts", "specs")
TEXT = {".md", ".html", ".yaml", ".yml", ".json", ".txt"}
ABOUT = ("The client register (ks-ba's track-decisions skill): client decisions (DEC) and dependencies (DEP) "
         "that hold up stories. Written by the skill; read by refine-backlog, plan-sprint and ks-team-delivery's claim.")


class RegisterError(Exception):
    pass


# ---- dates -----------------------------------------------------------------------------------------------------

def day(text: str | None) -> dt.date | None:
    if not text:
        return None
    try:
        return dt.date.fromisoformat(str(text)[:10])
    except ValueError as exc:
        raise RegisterError(f"{text!r} isn't a date (YYYY-MM-DD)") from exc


def working_days(start: dt.date, end: dt.date) -> int:
    """Weekdays after `start`, up to and including `end` (0 when end isn't after start)."""
    if end <= start:
        return 0
    n, d = 0, start
    while d < end:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def add_working_days(start: dt.date, n: int) -> dt.date:
    d, step = start, (1 if n >= 0 else -1)
    left = abs(n)
    while left:
        d += dt.timedelta(days=step)
        if d.weekday() < 5:
            left -= 1
    return d


def show(d: str | dt.date | None) -> str:
    if not d:
        return "–"
    d = day(d) if isinstance(d, str) else d
    return f"{d.day} {d.strftime('%b %Y')}"


# ---- settings and files ----------------------------------------------------------------------------------------

def find_root(start: Path) -> Path:
    for p in (start, *start.parents):
        if (p / ".ks").is_dir():
            return p
    return start


def _scalar(v: str):
    v = v.split(" #", 1)[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def settings(root: Path) -> dict:
    """`client_register:` in .ks/project.yaml over the defaults."""
    out = dict(DEFAULTS)
    path = root / ".ks" / "project.yaml"
    if not path.is_file():
        return out
    text = path.read_text(encoding="utf-8")
    found: dict = {}
    try:
        import yaml  # type: ignore

        found = (yaml.safe_load(text) or {}).get("client_register") or {}
    except ImportError:
        m = re.search(r"^client_register:[ \t]*(\{[^\n]*\})?[ \t]*\n((?:[ \t]+[^\n]*\n?)*)", text, re.M)
        if m and m.group(1):
            for part in m.group(1).strip("{}").split(","):
                if ":" in part:
                    k, v = part.split(":", 1)
                    found[k.strip()] = _scalar(v)
        elif m:
            for line in m.group(2).splitlines():
                if ":" in line and not line.strip().startswith("#"):
                    k, v = line.split(":", 1)
                    found[k.strip()] = _scalar(v)
    except Exception:  # noqa: BLE001 - a broken manifest leaves the defaults
        found = {}
    if isinstance(found, dict):
        for k in DEFAULTS:
            if k in found and found[k] not in (None, ""):
                out[k] = found[k]
    for k in ("escalate_after_working_days", "lead_working_days"):
        try:
            out[k] = max(0, int(out[k]))
        except (TypeError, ValueError):
            out[k] = DEFAULTS[k]
    return out


def load(root: Path) -> dict:
    path = root / REGISTER
    if not path.is_file():
        return {"about": ABOUT, "records": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("records"), list):
        raise RegisterError(f"{REGISTER.as_posix()} must hold an object with a 'records' list")
    return data


def save(root: Path, data: dict, today: dt.date, cfg: dict) -> None:
    path = root / REGISTER
    path.parent.mkdir(parents=True, exist_ok=True)
    data["about"] = ABOUT
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / VIEW).write_text(register_view(data, today, cfg), encoding="utf-8")


def highest_used(root: Path, prefix: str) -> int:
    """The highest PREFIX-nnn the master repo's text mentions anywhere (as ks-trace's next-id counts)."""
    pattern = re.compile(rf"\b{prefix}-(\d{{3,}})\b")
    top = 0
    for folder in SCAN_DIRS:
        base = root / folder
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix.lower() in TEXT:
                try:
                    top = max([top, *(int(n) for n in pattern.findall(p.read_text(encoding="utf-8")))])
                except (OSError, UnicodeDecodeError):
                    continue
    return top


def next_id(root: Path, data: dict, kind: str) -> str:
    prefix = KINDS[kind]
    mine = [int(r["id"].split("-")[1]) for r in data["records"] if str(r.get("id", "")).startswith(prefix + "-")]
    return f"{prefix}-{max([highest_used(root, prefix), *mine]) + 1:03d}"


# ---- records ---------------------------------------------------------------------------------------------------

def parse_story(text: str) -> dict:
    """KEY, KEY=YYYY-MM-DD or KEY=YYYY-MM-DD:why (the date the story's sprint starts, and why it's that date)."""
    key, _, rest = text.partition("=")
    key = key.strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*-\d+|#\d+", key):
        raise RegisterError(f"{key!r} isn't a story key (CLM-112, GH-42)")
    if key.startswith("#"):
        key = "GH-" + key[1:]
    when, _, why = rest.partition(":")
    out = {"key": key.upper() if key.upper().startswith("GH-") else key}
    if when.strip():
        out["needed"] = day(when.strip()).isoformat()
    if why.strip():
        out["why"] = why.strip()
    return out


def merge_stories(rec: dict, items: list[str], drop: list[str]) -> None:
    stories = {s["key"]: s for s in rec.get("stories") or []}
    for text in items or []:
        s = parse_story(text)
        stories[s["key"]] = {**stories.get(s["key"], {}), **s}
    for key in drop or []:
        k = parse_story(key)["key"]
        stories.pop(k, None)
    rec["stories"] = list(stories.values())


def find(data: dict, rid: str) -> dict:
    for r in data["records"]:
        if r.get("id") == rid.upper():
            return r
    raise RegisterError(f"no {rid} in the register")


def derive_needed_by(rec: dict, cfg: dict) -> None:
    """needed_by: the earliest of the date the person gave and `lead_working_days` before the earliest story's
    sprint start."""
    best, why = None, ""
    dated = [s for s in rec.get("stories") or [] if s.get("needed")]
    if dated:
        first = min(dated, key=lambda s: s["needed"])
        best = add_working_days(day(first["needed"]), -cfg["lead_working_days"])
        why = (f"{cfg['lead_working_days']} working days before {first['key']}"
               + (f" ({first['why']})" if first.get("why") else "") + f" starts on {first['needed']}")
    given = day(rec.get("needed_by_given"))
    if given and (best is None or given < best):
        best, why = given, "the date given when it was raised"
    rec["needed_by"] = best.isoformat() if best else None
    rec["needed_by_why"] = why if best else "no story with a sprint date yet"


def note(rec: dict, today: dt.date, what: str) -> None:
    rec.setdefault("history", []).append({"on": today.isoformat(), "what": what})


def refresh(data: dict, today: dt.date, cfg: dict) -> list[str]:
    """Move records along: open → overdue after the agreed answer time; open or overdue → assumed once the
    needed-by date has passed and an assumption is written. Returns a line per change."""
    changes = []
    sla = cfg["escalate_after_working_days"]
    for rec in data["records"]:
        derive_needed_by(rec, cfg)
        raised = day(rec.get("raised")) or today
        rec["escalate_from"] = add_working_days(raised, sla).isoformat()
        status = rec.get("status", "open")
        if status == "open" and working_days(raised, today) > sla:
            rec["status"] = status = "overdue"
            note(rec, today, f"overdue: no answer after {sla} working days")
            changes.append(f"{rec['id']} is overdue: no answer after {sla} working days; escalate to {cfg['client_pm']}")
        needed = day(rec.get("needed_by"))
        if status in PENDING and needed and today > needed:
            if (rec.get("assumption") or "").strip():
                rec["status"] = "assumed"
                rec["assumed_on"] = today.isoformat()
                note(rec, today, "assumed: unanswered on its needed-by date, work goes ahead on the written assumption")
                changes.append(f"{rec['id']} now goes ahead on its assumption ({rec['assumption']}); "
                               "changing it later is a change request")
            elif status == "open":
                rec["status"] = "overdue"
                note(rec, today, "overdue: past its needed-by date with no assumption written")
                changes.append(f"{rec['id']} is past its needed-by date with no assumption written: the stories stay held up")
    return changes


def age(rec: dict, today: dt.date) -> int:
    """Working days the client has had it: until the answer, the assumption or the withdrawal, else today."""
    end = today
    if rec.get("status") == "answered" and rec.get("answer"):
        end = day(rec["answer"].get("on")) or today
    elif rec.get("status") == "assumed" and rec.get("assumed_on"):
        end = day(rec["assumed_on"]) or today
    elif rec.get("status") == "withdrawn" and rec.get("withdrawn_on"):
        end = day(rec["withdrawn_on"]) or today
    return working_days(day(rec.get("raised")) or today, min(end, today))


def story_days(rec: dict, today: dt.date) -> int:
    """Cost of delay: the stories it holds up × the working days it has been waiting."""
    return len(rec.get("stories") or []) * age(rec, today)


def escalate(rec: dict, today: dt.date, cfg: dict) -> bool:
    return rec.get("status") in PENDING and working_days(day(rec.get("raised")) or today, today) > cfg["escalate_after_working_days"]


# ---- views -----------------------------------------------------------------------------------------------------

def _cell(text) -> str:
    return str(text if text not in (None, "") else "–").replace("|", "\\|").replace("\n", " ")


def keys(rec: dict) -> str:
    return ", ".join(s["key"] for s in rec.get("stories") or []) or "–"


def register_view(data: dict, today: dt.date, cfg: dict) -> str:
    lines = [
        "<!-- Written by the track-decisions skill from register.json: edit through the skill, not by hand. -->",
        "# Client decisions and dependencies",
        "",
        f"As of {show(today)} · agreed answer time {cfg['escalate_after_working_days']} working days · "
        f"escalations to {cfg['client_pm']}",
        "",
        "An item not answered by its needed-by date goes ahead on the assumption written here; changing it after "
        "that date is a change request.",
        "",
        "| ID | Kind | What we need | Client owner | Asked | Needed by | Status | Stories | Assumption | Answer |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    order = {s: i for i, s in enumerate(("overdue", "open", "assumed", "answered", "withdrawn"))}
    for r in sorted(data["records"], key=lambda r: (order.get(r.get("status"), 9), r.get("needed_by") or "9999", r["id"])):
        ans = r.get("answer") or {}
        answer = f"{ans.get('text')} ({ans.get('source')}, {ans.get('on')})" if ans else ""
        kind = r["kind"] + (f" ({r['category']})" if r.get("category") else "")
        lines.append(f"| {r['id']} | {_cell(kind)} | {_cell(r.get('ask') or r.get('title'))} | {_cell(r.get('owner'))} | "
                     f"{_cell(r.get('raised'))} | {_cell(r.get('needed_by'))} | {r.get('status')}"
                     f"{' (change request)' if r.get('change_request') else ''} | {_cell(keys(r))} | "
                     f"{_cell(r.get('assumption'))} | {_cell(answer)} |")
    return "\n".join(lines) + "\n"


def last_pack_date(root: Path, today: dt.date) -> dt.date | None:
    folder = root / PACKS
    dates = []
    if folder.is_dir():
        for p in folder.glob("*-governance-pack.md"):
            with_date = day(p.name[:10]) if re.match(r"\d{4}-\d{2}-\d{2}", p.name) else None
            if with_date and with_date < today:
                dates.append(with_date)
    return max(dates) if dates else None


def pack_data(root: Path, data: dict, today: dt.date, cfg: dict) -> dict:
    recs = data["records"]
    pending = [r for r in recs if r.get("status") in PENDING]
    since = last_pack_date(root, today) or (today - dt.timedelta(days=7))
    answered = [r for r in recs if r.get("status") == "answered" and (day((r.get("answer") or {}).get("on")) or today) > since]
    assumed = [r for r in recs if r.get("status") == "assumed"]
    rows = []
    for r in sorted(pending, key=lambda r: (-story_days(r, today), -age(r, today), r["id"])):
        rows.append({"id": r["id"], "kind": r["kind"], "category": r.get("category"), "title": r.get("title"),
                     "ask": r.get("ask"), "owner": r.get("owner"), "raised": r.get("raised"),
                     "age": age(r, today), "needed_by": r.get("needed_by"), "status": r.get("status"),
                     "stories": [s["key"] for s in r.get("stories") or []], "story_days": story_days(r, today),
                     "escalate": escalate(r, today, cfg), "assumption": r.get("assumption") or "",
                     "no_assumption": not (r.get("assumption") or "").strip()})
    buckets = {"0-5": [], "6-10": [], "over 10": []}
    for row in rows:
        buckets["0-5" if row["age"] <= 5 else "6-10" if row["age"] <= 10 else "over 10"].append(row["id"])
    held = sorted({s for row in rows for s in row["stories"]})
    return {
        "today": today.isoformat(), "since": since.isoformat(), "settings": cfg,
        "counts": {s: sum(1 for r in recs if r.get("status") == s) for s in STATUSES},
        "pending": rows, "escalate": [row for row in rows if row["escalate"]], "by_age": buckets,
        "stories_held": held, "story_days": sum(row["story_days"] for row in rows),
        "assumed": [{"id": r["id"], "ask": r.get("ask") or r.get("title"), "assumption": r.get("assumption"),
                     "since": r.get("assumed_on"), "stories": [s["key"] for s in r.get("stories") or []]} for r in assumed],
        "answered": [{"id": r["id"], "ask": r.get("ask") or r.get("title"), "answer": (r.get("answer") or {}).get("text"),
                      "source": (r.get("answer") or {}).get("source"), "on": (r.get("answer") or {}).get("on"),
                      "change_request": bool(r.get("change_request"))} for r in answered],
    }


RULE = ("An item the client hasn't answered by its needed-by date goes ahead on the assumption written in this "
        "pack. Changing it after that date is a change request (new scope, estimated and scheduled), not a correction.")


def pack_markdown(p: dict, project: str) -> str:
    cfg, c = p["settings"], p["counts"]
    out = [
        f"# Client decisions and dependencies – {project}, week of {show(p['today'])}",
        "",
        f"Draft for the delivery lead to send: nothing here has been sent to the client. Agreed answer time "
        f"{cfg['escalate_after_working_days']} working days · escalations to {cfg['client_pm']}.",
        "",
        f"Waiting on the client {c['open'] + c['overdue']} (overdue {c['overdue']}) · going ahead on an assumption "
        f"{c['assumed']} · answered since {show(p['since'])} {len(p['answered'])} · withdrawn {c['withdrawn']}",
        f"Stories held up: {len(p['stories_held'])}{' (' + ', '.join(p['stories_held']) + ')' if p['stories_held'] else ''}"
        f" · cost of delay so far: {p['story_days']} story-days (stories held up × working days waiting)",
        "",
        f"## Escalate to {cfg['client_pm']}",
        "",
    ]
    if p["escalate"]:
        out += ["| ID | What we need | Client owner | Asked | Waiting (working days) | Needed by | Stories held up |",
                "|---|---|---|---|---|---|---|"]
        out += [f"| {r['id']} | {_cell(r['ask'] or r['title'])} | {_cell(r['owner'])} | {r['raised']} | {r['age']} | "
                f"{_cell(r['needed_by'])} | {_cell(', '.join(r['stories']))} |" for r in p["escalate"]]
    else:
        out.append(f"Nothing is past the agreed {cfg['escalate_after_working_days']} working days.")
    out += ["", "## Waiting on the client, by cost of delay", ""]
    if p["pending"]:
        out += ["| ID | Kind | What we need | Client owner | Asked | Waiting (wd) | Needed by | Status | Stories | Story-days | If unanswered, we assume |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in p["pending"]:
            kind = r["kind"] + (f" ({r['category']})" if r.get("category") else "")
            assume = "**none written: the stories stay held up**" if r["no_assumption"] else _cell(r["assumption"])
            out.append(f"| {r['id']} | {_cell(kind)} | {_cell(r['ask'] or r['title'])} | {_cell(r['owner'])} | {r['raised']} | "
                       f"{r['age']} | {_cell(r['needed_by'])} | {r['status']} | {_cell(', '.join(r['stories']))} | "
                       f"{r['story_days']} | {assume} |")
        out += ["", "**By age:** " + " · ".join(f"{k} working days: {', '.join(v) or '–'}" for k, v in p["by_age"].items())]
    else:
        out.append("Nothing is waiting on the client.")
    out += ["", "## Going ahead on the written assumption", ""]
    if p["assumed"]:
        out += ["| ID | Question | What we are building on | Since | Stories |", "|---|---|---|---|---|"]
        out += [f"| {r['id']} | {_cell(r['ask'])} | {_cell(r['assumption'])} | {_cell(r['since'])} | {_cell(', '.join(r['stories']))} |"
                for r in p["assumed"]]
    else:
        out.append("None.")
    out += ["", f"## Answered since {show(p['since'])}", ""]
    if p["answered"]:
        out += ["| ID | Question | Answer | Source | On | Change request? |", "|---|---|---|---|---|---|"]
        out += [f"| {r['id']} | {_cell(r['ask'])} | {_cell(r['answer'])} | {_cell(r['source'])} | {_cell(r['on'])} | "
                f"{'yes: it reverses the assumption already built on' if r['change_request'] else 'no'} |" for r in p["answered"]]
    else:
        out.append("None.")
    out += ["", "## The rule", "", RULE, ""]
    if p["escalate"]:
        out += ["## Draft escalation note (not sent)", "", f"To: {cfg['client_pm']}",
                f"Subject: {len(p['escalate'])} open item(s) holding up delivery – answers needed", "",
                f"These items have waited longer than the {cfg['escalate_after_working_days']} working days we agreed. "
                "Each holds up the stories listed; if we have no answer by its needed-by date we will go ahead on the "
                "assumption shown, and changing it afterwards would be a change request.", ""]
        for r in p["escalate"]:
            assume = r["assumption"] or "no workable assumption: the work stays on hold until we hear back"
            out.append(f"- {r['id']} – {r['ask'] or r['title']} (owner: {r['owner']}; asked {show(r['raised'])}; "
                       f"needed by {show(r['needed_by'])}). If unanswered we assume: {assume}.")
        out.append("")
    return "\n".join(out)


CSS = """
:root{--ink:#1f2933;--muted:#52606d;--line:#cbd2d9;--bg:#fff;--panel:#f5f7fa;--warn:#a61b1b;--ok:#0b6e4f}
@media (prefers-color-scheme:dark){:root{--ink:#e4e7eb;--muted:#9aa5b1;--line:#3e4c59;--bg:#1f2933;--panel:#28323d;--warn:#f29b9b;--ok:#3ebd93}}
*{box-sizing:border-box}body{margin:0;padding:24px 16px;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1100px;margin:0 auto}h1{font-size:22px;margin:0 0 6px}h2{font-size:17px;margin:28px 0 8px}
.meta{color:var(--muted);font-size:13px}.kpis{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px}.kpi b{display:block;font-size:20px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{background:var(--panel)}.warn{color:var(--warn);font-weight:600}.rule{border-left:4px solid var(--ok);padding:8px 12px;background:var(--panel)}
.draft{border:1px dashed var(--line);padding:12px;white-space:pre-wrap}
"""


def _table(head: list[str], rows: list[list[str]]) -> str:
    h = "".join(f"<th>{html.escape(x)}</th>" for x in head)
    body = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'


def pack_html(p: dict, project: str) -> str:
    e = html.escape
    cfg, c = p["settings"], p["counts"]
    parts = [f"<h1>Client decisions and dependencies – {e(project)}</h1>",
             f'<p class="meta">Week of {e(show(p["today"]))} · draft for the delivery lead to send (nothing has been sent '
             f"to the client) · agreed answer time {cfg['escalate_after_working_days']} working days · escalations to "
             f"{e(str(cfg['client_pm']))}</p>",
             '<div class="kpis">' + "".join(f'<div class="kpi"><b>{v}</b>{e(k)}</div>' for k, v in (
                 ("waiting on the client", c["open"] + c["overdue"]), ("overdue", c["overdue"]),
                 ("going ahead on an assumption", c["assumed"]), ("answered since " + show(p["since"]), len(p["answered"])),
                 ("stories held up", len(p["stories_held"])), ("story-days of delay", p["story_days"]))) + "</div>",
             f"<h2>Escalate to {e(str(cfg['client_pm']))}</h2>"]
    if p["escalate"]:
        parts.append(_table(["ID", "What we need", "Client owner", "Asked", "Waiting (working days)", "Needed by", "Stories held up"],
                            [[e(r["id"]), e(r["ask"] or r["title"] or ""), e(r["owner"] or ""), e(r["raised"] or ""),
                              f'<span class="warn">{r["age"]}</span>', e(r["needed_by"] or "–"), e(", ".join(r["stories"]))]
                             for r in p["escalate"]]))
    else:
        parts.append(f"<p>Nothing is past the agreed {cfg['escalate_after_working_days']} working days.</p>")
    parts.append("<h2>Waiting on the client, by cost of delay</h2>")
    if p["pending"]:
        parts.append(_table(["ID", "Kind", "What we need", "Client owner", "Asked", "Waiting (wd)", "Needed by", "Status",
                             "Stories", "Story-days", "If unanswered, we assume"],
                            [[e(r["id"]), e(r["kind"] + (f" ({r['category']})" if r.get("category") else "")),
                              e(r["ask"] or r["title"] or ""), e(r["owner"] or ""), e(r["raised"] or ""), str(r["age"]),
                              e(r["needed_by"] or "–"), e(r["status"]), e(", ".join(r["stories"])), str(r["story_days"]),
                              '<span class="warn">none written: the stories stay held up</span>' if r["no_assumption"]
                              else e(r["assumption"])] for r in p["pending"]]))
        parts.append("<p><b>By age:</b> " + " · ".join(f"{e(k)} working days: {e(', '.join(v) or '–')}"
                                                        for k, v in p["by_age"].items()) + "</p>")
    else:
        parts.append("<p>Nothing is waiting on the client.</p>")
    parts.append("<h2>Going ahead on the written assumption</h2>")
    parts.append(_table(["ID", "Question", "What we are building on", "Since", "Stories"],
                        [[e(r["id"]), e(r["ask"] or ""), e(r["assumption"] or ""), e(r["since"] or ""), e(", ".join(r["stories"]))]
                         for r in p["assumed"]]) if p["assumed"] else "<p>None.</p>")
    parts.append(f"<h2>Answered since {e(show(p['since']))}</h2>")
    parts.append(_table(["ID", "Question", "Answer", "Source", "On", "Change request?"],
                        [[e(r["id"]), e(r["ask"] or ""), e(r["answer"] or ""), e(r["source"] or ""), e(r["on"] or ""),
                          '<span class="warn">yes: it reverses the assumption already built on</span>' if r["change_request"] else "no"]
                         for r in p["answered"]]) if p["answered"] else "<p>None.</p>")
    parts.append(f'<h2>The rule</h2><p class="rule">{e(RULE)}</p>')
    if p["escalate"]:
        lines = [f"To: {cfg['client_pm']}", f"Subject: {len(p['escalate'])} open item(s) holding up delivery – answers needed", "",
                 f"These items have waited longer than the {cfg['escalate_after_working_days']} working days we agreed. Each holds "
                 "up the stories listed; if we have no answer by its needed-by date we will go ahead on the assumption shown, "
                 "and changing it afterwards would be a change request.", ""]
        lines += [f"- {r['id']} – {r['ask'] or r['title']} (owner: {r['owner']}; asked {show(r['raised'])}; needed by "
                  f"{show(r['needed_by'])}). If unanswered we assume: "
                  f"{r['assumption'] or 'no workable assumption: the work stays on hold until we hear back'}." for r in p["escalate"]]
        parts.append(f'<h2>Draft escalation note (not sent)</h2><div class="draft">{e(chr(10).join(lines))}</div>')
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>Client register {e(p['today'])}</title><style>{CSS}</style></head>"
            f"<body><main>{''.join(parts)}</main></body></html>\n")


def project_name(root: Path) -> str:
    path = root / ".ks" / "project.yaml"
    if path.is_file():
        m = re.search(r"^(?:client|project_key):[ \t]*(\S[^\n#]*)", path.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip().strip("'\"")
    return root.name


# ---- commands --------------------------------------------------------------------------------------------------

def summary(rec: dict) -> str:
    return (f"{rec['id']} [{rec.get('status')}] {rec.get('ask') or rec.get('title')} · owner {rec.get('owner') or '–'} · "
            f"needed by {rec.get('needed_by') or '–'} · stories {keys(rec)}")


def emit(a, payload, text: str) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False) if a.json else text)


def cmd_add(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    if a.kind == "dependency" and a.category and a.category not in CATEGORIES:
        raise RegisterError(f"category must be one of {', '.join(CATEGORIES)}")
    rec = {"id": next_id(root, data, a.kind), "kind": a.kind, "category": a.category if a.kind == "dependency" else None,
           "title": a.title.strip(), "ask": (a.ask or a.title).strip(), "owner": a.owner.strip(),
           "raised": (day(a.raised) or today).isoformat(), "source": a.source, "stories": [],
           "needed_by_given": day(a.needed_by).isoformat() if a.needed_by else None,
           "assumption": (a.assumption or "").strip(), "status": "open", "answer": None, "change_request": False,
           "marked_blocked": [], "history": []}
    merge_stories(rec, a.story, [])
    note(rec, today, "raised" + (f" ({a.source})" if a.source else ""))
    data["records"].append(rec)
    changes = refresh(data, today, cfg)
    if not a.dry_run:
        save(root, data, today, cfg)
    emit(a, {"record": rec, "changes": changes, "saved": not a.dry_run},
         ("Would add " if a.dry_run else "Added ") + summary(rec) + "".join(f"\n- {c}" for c in changes))


def cmd_update(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    rec = find(data, a.id)
    what = []
    for field in ("title", "ask", "owner", "assumption", "category"):
        value = getattr(a, field)
        if value is not None:
            if field == "category" and value not in CATEGORIES:
                raise RegisterError(f"category must be one of {', '.join(CATEGORIES)}")
            rec[field] = value.strip()
            what.append(field)
    if a.needed_by:
        rec["needed_by_given"] = day(a.needed_by).isoformat()
        what.append("needed-by date")
    if a.story or a.drop_story:
        merge_stories(rec, a.story, a.drop_story)
        what.append("stories")
    marked = set(rec.get("marked_blocked") or [])
    marked |= {parse_story(k)["key"] for k in a.marked or []}
    marked -= {parse_story(k)["key"] for k in a.unmarked or []}
    if a.marked or a.unmarked:
        rec["marked_blocked"] = sorted(marked)
        what.append("stories marked blocked")
    if a.withdraw:
        rec["status"], rec["withdrawn_on"] = "withdrawn", today.isoformat()
        what.append(f"withdrawn ({a.withdraw})")
    if a.reopen:
        rec["status"] = "open"
        rec.pop("assumed_on", None)
        what.append("reopened")
    if a.note:
        what.append(a.note)
    if not what:
        raise RegisterError("nothing to change")
    note(rec, today, "; ".join(what))
    changes = refresh(data, today, cfg)
    if not a.dry_run:
        save(root, data, today, cfg)
    emit(a, {"record": rec, "changes": changes, "saved": not a.dry_run},
         ("Would update " if a.dry_run else "Updated ") + summary(rec) + "".join(f"\n- {c}" for c in changes))


def cmd_answer(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    rec = find(data, a.id)
    if not (a.source or "").strip():
        raise RegisterError("an answer needs its source (an email, a call's SRC and time, a ticket comment)")
    was = rec.get("status")
    on = (day(a.on) or today).isoformat()
    rec["answer"] = {"text": a.answer.strip(), "source": a.source.strip(), "on": on}
    rec["status"] = "answered"
    rec["change_request"] = bool(a.differs and was == "assumed")
    note(rec, today, "answered" + (" – reverses the assumption already built on: change request" if rec["change_request"] else ""))
    refresh(data, today, cfg)
    if not a.dry_run:
        save(root, data, today, cfg)
    extra = ""
    if a.differs and was != "assumed":
        extra = "\n- The answer differs from the assumption, but nothing was built on it yet: no change request."
    elif rec["change_request"]:
        extra = f"\n- Change request: work went ahead on '{rec.get('assumption')}' since {rec.get('assumed_on') or 'its needed-by date'}."
    emit(a, {"record": rec, "was": was, "saved": not a.dry_run},
         ("Would record the answer to " if a.dry_run else "Answered ") + summary(rec) + extra)


def cmd_refresh(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    changes = refresh(data, today, cfg)
    if not a.dry_run and data["records"]:
        save(root, data, today, cfg)
    emit(a, {"changes": changes, "saved": not a.dry_run}, "\n".join(changes) or "No changes.")


def cmd_list(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    refresh(data, today, cfg)  # computed for the answer, not saved: list never writes
    recs = data["records"]
    if a.status:
        want = {s.strip() for s in a.status.split(",")}
        recs = [r for r in recs if r.get("status") in want]
    if a.story:
        key = parse_story(a.story)["key"]
        recs = [r for r in recs if any(s["key"].upper() == key.upper() for s in r.get("stories") or [])]
    emit(a, recs, "\n".join(summary(r) for r in recs) or "No records.")


def cmd_pack(a, root: Path, today: dt.date, cfg: dict) -> None:
    data = load(root)
    changes = refresh(data, today, cfg)
    p = pack_data(root, data, today, cfg)
    name = project_name(root)
    folder = root / PACKS
    folder.mkdir(parents=True, exist_ok=True)
    md = folder / f"{today.isoformat()}-governance-pack.md"
    page = folder / f"{today.isoformat()}-governance-pack.html"
    md.write_text(pack_markdown(p, name), encoding="utf-8")
    page.write_text(pack_html(p, name), encoding="utf-8")
    save(root, data, today, cfg)
    p.update(files=[md.relative_to(root).as_posix(), page.relative_to(root).as_posix(), VIEW.as_posix(),
                    REGISTER.as_posix()], changes=changes)
    emit(a, p, f"Wrote {p['files'][0]} and {p['files'][1]}\n"
               f"Waiting on the client {len(p['pending'])} · escalate {len(p['escalate'])} · assumed {len(p['assumed'])} · "
               f"answered since {p['since']} {len(p['answered'])} · {p['story_days']} story-days"
               + "".join(f"\n- {c}" for c in changes))


def cmd_settings(a, root: Path, today: dt.date, cfg: dict) -> None:
    print(json.dumps(cfg, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="register.py", description=__doc__.split("\n")[0])
    p.add_argument("--root", help="the master repo (default: the nearest folder above with .ks)")
    p.add_argument("--today", help="YYYY-MM-DD (default: today)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(s, write=True):
        s.add_argument("--json", action="store_true")
        if write:
            s.add_argument("--dry-run", action="store_true")
        return s

    s = common(sub.add_parser("add"))
    s.add_argument("--kind", required=True, choices=sorted(KINDS))
    s.add_argument("--title", required=True)
    s.add_argument("--ask", help="the question asked, or what is needed (default: the title)")
    s.add_argument("--owner", required=True, help="the named client owner")
    s.add_argument("--assumption", help="what we go ahead on if it isn't answered in time")
    s.add_argument("--category", help="for a dependency: " + ", ".join(CATEGORIES))
    s.add_argument("--story", action="append", default=[], help="KEY[=YYYY-MM-DD[:why]] (repeat)")
    s.add_argument("--needed-by")
    s.add_argument("--raised")
    s.add_argument("--source", help="where it came from (SRC-012 00:41:10, an email, a call)")
    s.set_defaults(fn=cmd_add)
    s = common(sub.add_parser("update"))
    s.add_argument("id")
    for f in ("title", "ask", "owner", "assumption", "category", "needed-by", "withdraw", "note"):
        s.add_argument(f"--{f}")
    s.add_argument("--story", action="append", default=[])
    s.add_argument("--drop-story", action="append", default=[])
    s.add_argument("--marked", action="append", default=[], help="a story now marked blocked in the tracker")
    s.add_argument("--unmarked", action="append", default=[], help="a story no longer marked blocked")
    s.add_argument("--reopen", action="store_true")
    s.set_defaults(fn=cmd_update)
    s = common(sub.add_parser("answer"))
    s.add_argument("id")
    s.add_argument("--answer", required=True)
    s.add_argument("--source", required=True)
    s.add_argument("--on")
    s.add_argument("--differs", action="store_true", help="the answer isn't the assumption written")
    s.set_defaults(fn=cmd_answer)
    s = common(sub.add_parser("refresh"))
    s.set_defaults(fn=cmd_refresh)
    s = common(sub.add_parser("list"), write=False)
    s.add_argument("--status")
    s.add_argument("--story")
    s.set_defaults(fn=cmd_list)
    s = common(sub.add_parser("pack"), write=False)
    s.set_defaults(fn=cmd_pack)
    s = sub.add_parser("settings")
    s.set_defaults(fn=cmd_settings, json=True)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a Windows console's code page can't print "·" or "–"
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        root = Path(a.root).resolve() if a.root else find_root(Path(os.getcwd()).resolve())
        today = day(a.today) or dt.date.today()
        a.fn(a, root, today, settings(root))
    except RegisterError as exc:
        print(f"register: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
