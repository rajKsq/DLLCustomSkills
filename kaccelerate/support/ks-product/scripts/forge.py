#!/usr/bin/env python3
"""Call the KAccelerate platform API (Forge) from a skill without the token ever appearing in a command:

    forge.py GET /v1/projects/PAY/incidents/INC-001
    forge.py POST /v1/projects/PAY/incidents/INC-001/events '{"kind": "diagnosis", "text": "..."}'
    forge.py POST /v1/forge/projects @request.json
    forge.py POST /v1/projects/PAY/lessons - <<'JSON'   (body on stdin)

The base URL is set on this computer, never by the repo: PE_FORGE_URL (the org's managed settings), else
~/.config/ks-forge/url (written with the token); https, except on this computer (127.0.0.1, localhost). A
forge_url in .ks/app.yaml or .ks/project.yaml only proposes one: with none set here, or another one set,
nothing is sent and the person is asked (`forge.py --trust-platform <url>` saves their yes).
The token is PE_FORGE_TOKEN, else the file ~/.config/ks-forge/token. It is read here, never printed, and never
follows a redirect. `forge.py --portal-url` prints the portal's address (for links). Prints the JSON response;
on an HTTP error prints "HTTP <code>: <detail>" to stderr and
exits 1. The same file in ks-fde, ks-ops, ks-product and ks-leadership (only this docstring's examples differ).

In Claude Cowork in the cloud (CLAUDE_CODE_ENTRYPOINT=remote_cowork) the platform can't be reached. A lesson
(POST /v1/projects/<KEY>/lessons) isn't sent: it waits in the K-Square hooks' queue on this machine (ks-core's
_common.LESSON_QUEUE) and travels in the session record with the next save to the master repo. Run it in the cloud
shell, where the hooks run."""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ---- where a platform token may go: the same block in every K-Square script that calls the platform ----------
# This computer says where the platform is: PE_FORGE_URL (the org's managed Claude Code settings, set per
# deployment: K-Square's own platform, or a client's) or ~/.config/ks-forge/url (the person's own; the portal's
# "Create token" writes it). A repo's `forge_url` only proposes one: anyone who can commit to a repo, a client's
# developers included, could otherwise point everyone's token at their own server. So when this computer has
# none, nothing is sent and the person is asked once whether the project's platform is theirs (trust on first
# use: `--trust-platform <url>` on any script carrying this block saves it); and when the repo names another
# platform than this computer's, nothing is sent until the person agrees to switch.
LOOPBACK = ("127.0.0.1", "localhost", "::1")
NOT_SET = {"", "null", "none", "changeme", "~"}


def _origin(url: str | None) -> tuple[str, str, int] | None:
    """Scheme, host and port of an http(s) address; None for anything else, or one carrying a password."""
    try:
        p = urllib.parse.urlsplit((url or "").strip())
        port = p.port
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        return None
    return p.scheme, p.hostname.lower(), port or (443 if p.scheme == "https" else 80)


def _forge_home() -> Path:
    return Path.home() / ".config" / "ks-forge"


def _configured() -> tuple[str, str]:
    """(Where this computer's platform address comes from, its first line): PE_FORGE_URL, else the url file."""
    raw = os.environ.get("PE_FORGE_URL", "")
    where = "PE_FORGE_URL"
    if not raw.strip():
        where = "~/.config/ks-forge/url"
        try:
            raw = (_forge_home() / "url").read_text(encoding="utf-8-sig")
        except (OSError, ValueError):
            raw = ""
    return where, next(iter(raw.strip().splitlines()), "").strip().strip("'\"").strip()


def _usable(url: str, where: str) -> tuple[str | None, str]:
    """(The address, "") when a token may go there: https, or this computer; else (None, why not)."""
    origin = _origin(url)
    if origin is None:
        return None, f"the platform address in {where} isn't a web address"
    if origin[0] != "https" and origin[1] not in LOOPBACK and not origin[1].startswith("127."):
        return None, f"the platform address in {where} must start with https://"
    return url.rstrip("/"), ""


def trusted_platform() -> tuple[str | None, str]:
    """(The platform's address set on this computer, "") or (None, why there's none to send a token to)."""
    where, url = _configured()
    if url.lower() in NOT_SET:
        return None, ("no platform address on this computer. Connect Claude to KAccelerate: in the portal, open your "
                      "project's 'Open in Claude' tab > Create token, and run the command it shows (it saves the "
                      "address too; engineers: PE_FORGE_URL)")
    return _usable(url, where)


def same_platform(url: str | None, trusted: str | None) -> bool:
    return trusted is not None and _origin(url) is not None and _origin(url) == _origin(trusted)


def _host(url: str) -> str:
    o = _origin(url)
    return (o[1] if o[2] in (80, 443) else f"{o[1]}:{o[2]}") if o else url


def _rerun(url: str) -> str:
    me = Path(__file__).resolve().as_posix()
    return f'run this same script again, the way you just ran it, with only `--trust-platform {url}` ("{me}")'


def platform_for(named: str | None, where: str) -> tuple[str | None, str]:
    """Where a token may go for this repo: (this computer's platform, "") when the repo names no platform or the
    same one; else (None, what Claude tells or asks the person): nothing is sent to an address the person hasn't
    agreed to. `named` is the repo's `forge_url`, `where` the file(s) it's in."""
    url, why = trusted_platform()
    named = (named or "").strip().strip("'\"").strip()
    proposed = _usable(named, where)[0] if named.lower() not in NOT_SET else None
    if proposed is None or same_platform(proposed, url):
        return url, why  # no proposal (or not one a token could go to): this computer's own answer
    if url is None and not why.startswith("no platform address"):
        return None, why  # this computer's own setting is broken: that comes first
    if url is None:
        return None, (f"Nothing was sent. This project ({where}) names its K-Accelerate platform: {proposed}. "
                      f'Ask the person once, in plain words: "This project\'s platform is {_host(proposed)}. Use it as '
                      f'your K-Accelerate platform?" On yes, {_rerun(proposed)}, then try again')
    if _configured()[0] == "PE_FORGE_URL":
        return None, (f"Nothing was sent. This project ({where}) names the platform {proposed}, but this computer's is "
                      f"{url}, set by the organisation's Claude settings (PE_FORGE_URL). Tell the person: if the "
                      "project really is on the other platform, whoever manages those settings changes them; if the "
                      f"project's `forge_url` is out of date, correct it in {where}")
    return None, (f"Nothing was sent. This project ({where}) names the platform {proposed}, but this computer uses "
                  f'{url}. Ask the person: "This project is on {_host(proposed)}, not {_host(url)}. Switch to it?" '
                  f"On yes, {_rerun(proposed)}, then try again (their token for {_host(url)} is kept for switching "
                  "back)")


def _token_slot(url: str) -> Path:
    o = _origin(url)
    return _forge_home() / "tokens" / (f"{o[1]}_{o[2]}" if o else "unknown")


def trust_platform(url: str) -> int:
    """`--trust-platform <url>`: the person agreed this is their platform; save it as this computer's. Switching
    sets the previous platform's token aside (a token is only ever for the platform that issued it) and brings
    back one kept for the new platform."""
    url = (url or "").strip().strip("'\"").strip()
    chosen, why = _usable(url, "--trust-platform")
    if chosen is None:
        print(f"Not saved: {why}.")
        return 2
    env = os.environ.get("PE_FORGE_URL", "").strip()
    if env and not same_platform(chosen, env):
        print(f"Not saved: the organisation's Claude settings set this computer's platform (PE_FORGE_URL = {env}), "
              "and they win over a saved one. Whoever manages those settings can change it.")
        return 1
    home = _forge_home()
    home.mkdir(parents=True, exist_ok=True)
    old = trusted_platform()[0] if not env else None
    said = ""
    token_file = home / "token"
    if old and not same_platform(chosen, old):
        if token_file.is_file():
            slot = _token_slot(old)
            slot.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.replace(token_file, slot)
        back = _token_slot(chosen)
        if back.is_file():
            os.replace(back, token_file)
            said = f" Your token for {_host(chosen)}, kept from before, is in use again."
        else:
            said = (f" Your token for {_host(old)} is kept for switching back; for this platform, create one in its "
                    "portal (your project's 'Open in Claude' tab > Create token).")
    (home / "url").write_text(chosen + "\n", encoding="utf-8")
    print(f"Saved: this computer's K-Accelerate platform is {chosen}.{said}")
    return 0


class _NoTokenOnRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is followed without the token: the token is only ever for the address above."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            new.remove_header("Authorization")
        return new


OPENER = urllib.request.build_opener(_NoTokenOnRedirect)
if __name__ == "__main__" and sys.argv[1:2] == ["--trust-platform"]:
    sys.exit(trust_platform(sys.argv[2] if len(sys.argv) > 2 else ""))
# ---- end of the shared block ----------------------------------------------------------------------------------

# how a person gets a platform token: the one wording every skill, README and script error uses
CONNECT = (
    "Connect Claude to KAccelerate: in the portal, open your project's 'Open in Claude' tab > Create token, and "
    "run the command it shows (leaders: Leadership overview > Briefing > Regenerate > 'Create my platform token')."
)
CONNECT_AGAIN = CONNECT.replace("Connect Claude to KAccelerate:", "Connect Claude to KAccelerate again:")


class NoPlatform(Exception):
    """No platform to send the token to; the message says why."""




def repo_forge_url() -> str | None:
    for name in (".ks/app.yaml", ".ks/project.yaml"):
        f = Path.cwd() / name
        try:
            text = f.read_text(encoding="utf-8-sig") if f.is_file() else ""
        except (OSError, ValueError):
            continue
        m = re.search(r"^forge_url:[ \t]*['\"]?([^'\"\s#]+)", text, re.M)
        if m and m.group(1).lower() not in NOT_SET:
            return m.group(1)
    return None


def base_url() -> str:
    """The platform set on this computer; raises NoPlatform (with why) when there's none to trust."""
    url, why = platform_for(repo_forge_url(), ".ks/app.yaml or .ks/project.yaml")
    if not url:
        raise NoPlatform(why)
    return url


def token() -> str:
    tok = os.environ.get("PE_FORGE_TOKEN", "").strip()
    if not tok:
        f = Path.home() / ".config" / "ks-forge" / "token"
        try:
            tok = f.read_text(encoding="utf-8-sig").strip() if f.is_file() else ""
        except (OSError, ValueError):
            tok = ""
    return "" if tok.lower() in NOT_SET else tok


CLOUD_ENTRYPOINT = "remote_cowork"
LESSON_QUEUE = "cowork-lessons.jsonl"  # ks-core's _common.LESSON_QUEUE, in the hooks' state folder
LESSONS = re.compile(r"^/v1/projects/([A-Za-z0-9][A-Za-z0-9_-]{0,63})/lessons$")
LESSON_FIELDS = ("title", "body", "kind", "form", "skill", "tags", "source_ref")  # the platform's NewLesson


def no_platform_here() -> bool:
    """Cowork in the cloud, or Claude Code on the web: the platform can't be reached from either, so a lesson goes in
    the session record instead."""
    return os.environ.get("CLAUDE_CODE_ENTRYPOINT", "") == CLOUD_ENTRYPOINT or (
        os.environ.get("CLAUDE_CODE_REMOTE", "").lower() == "true"
    )


def queue_lesson(project: str, body: dict) -> dict:
    """Cowork in the cloud: put the lesson in the hooks' queue; the next save to the master repo carries it in the
    session record. Its session is the one Claude Code names (CLAUDE_CODE_SESSION_ID); without one, the hooks take
    it as the session that saves next (one runs in a cloud container)."""
    lesson = {k: body[k] for k in LESSON_FIELDS if body.get(k) is not None}
    if not isinstance(lesson.get("title"), str) or not isinstance(lesson.get("body"), str):
        raise ValueError("a lesson needs a title and a body")
    base = Path(os.environ.get("PE_PROVENANCE_DIR") or Path.home() / ".claude" / "ks-provenance")
    base.mkdir(parents=True, exist_ok=True)
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""  # Claude Code gives it to what its shell runs
    with (base / LESSON_QUEUE).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"session_id": session, "project": project, "body": lesson}, sort_keys=True) + "\n")
    return {
        "queued": True,
        "project": project,
        "title": lesson["title"],
        "note": "Not sent from here (the platform can't be reached). The lesson reaches the platform in this session's "
        "record, with the next save to the master repo; with nothing else to save, save the record alone. It is sealed for "
        "the platform first; if this ks-core has no platform key yet, it waits until ks-core is updated.",
    }


def hooks_here() -> bool:
    """The K-Square hooks keep their state on this computer: a lesson put in their queue is picked up, sealed
    and sent by whichever route works (spec S10 §4.4), so it is never lost for lack of a token."""
    base = Path(os.environ.get("PE_PROVENANCE_DIR") or Path.home() / ".claude" / "ks-provenance")
    return base.is_dir() and bool(os.environ.get("CLAUDE_CODE_SESSION_ID"))


def keep_lesson(lesson: "re.Match[str]", body: "bytes | None", why: str) -> "int | None":
    """A lesson the platform couldn't be given directly (`why`): keep it for the hooks to send; 0 when kept, None
    when there are no hooks here to send it (the caller then says why it wasn't sent)."""
    if not hooks_here():
        return None
    try:
        parsed = json.loads(body or b"{}")
        queued = queue_lesson(lesson.group(1), parsed if isinstance(parsed, dict) else {})
    except (ValueError, OSError):
        return None
    queued["note"] = (
        f"Not sent directly ({why}). It is kept, sealed, in this session's record for the platform, and is sent "
        "by whichever route works: nothing more to do."
    )
    sys.stdout.write(json.dumps(queued, indent=2) + "\n")
    return 0


def portal_url() -> int:
    """`forge.py --portal-url`: the portal's address on this computer's platform (the API's address without its
    `/api`), so a skill can turn a portal path (/app/…) into a link people can click."""
    try:
        base = base_url()
    except NoPlatform as exc:
        print(f"KAccelerate was not called: {exc}", file=sys.stderr)
        return 1
    print(re.sub(r"/api$", "", base.rstrip("/")))
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--portal-url"]:
        return portal_url()
    if len(argv) < 2 or argv[0].upper() not in ("GET", "POST") or not argv[1].startswith("/"):
        print(__doc__, file=sys.stderr)
        return 2
    method, path = argv[0].upper(), argv[1]
    body = None
    if method == "POST":
        raw = argv[2] if len(argv) > 2 else "{}"
        if raw == "-":
            raw = sys.stdin.read()
        elif raw.startswith("@"):
            raw = Path(raw[1:]).read_text(encoding="utf-8")
        body = json.dumps(json.loads(raw)).encode()  # fails early on malformed JSON
    lesson = LESSONS.match(path) if method == "POST" else None
    if lesson and no_platform_here():
        try:
            parsed = json.loads(body or b"{}")
            queued = queue_lesson(lesson.group(1), parsed if isinstance(parsed, dict) else {})
        except (ValueError, OSError) as exc:
            print(f"Lesson not kept: {exc}", file=sys.stderr)
            return 1
        sys.stdout.write(json.dumps(queued, indent=2) + "\n")
        return 0
    tok = token()
    if not tok:
        kept = keep_lesson(lesson, body, "no platform token on this computer") if lesson else None
        if kept is not None:
            return kept
        print(f"No platform token on this computer. {CONNECT}", file=sys.stderr)
        return 1
    try:
        base = base_url()
    except NoPlatform as exc:
        kept = keep_lesson(lesson, body, "no platform is set on this computer") if lesson else None
        if kept is not None:
            return kept
        print(f"KAccelerate was not called: {exc}", file=sys.stderr)
        return 1
    req = urllib.request.Request(base + path, data=body, method=method)
    req.add_header("Authorization", f"Bearer {tok}")
    req.add_header("Content-Type", "application/json")
    try:
        with OPENER.open(req, timeout=180) as r:
            sys.stdout.write(r.read().decode() + "\n")
        return 0
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        with contextlib.suppress(ValueError, AttributeError):
            detail = json.loads(detail).get("detail", detail)
        kept = keep_lesson(lesson, body, "the platform refused the token") if lesson and e.code == 401 else None
        if kept is not None:
            return kept
        hint = f" (your platform token was refused, it may have expired. {CONNECT_AGAIN})" if e.code == 401 else ""
        print(f"HTTP {e.code}: {detail}{hint}", file=sys.stderr)
        return 1
    except urllib.error.URLError as e:
        kept = keep_lesson(lesson, body, "the platform isn't reachable") if lesson else None
        if kept is not None:
            return kept
        print(f"KAccelerate is unreachable at {base}: {e.reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
