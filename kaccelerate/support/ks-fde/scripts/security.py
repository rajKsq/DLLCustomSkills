#!/usr/bin/env python3
"""The project's Security center (Forge) from a skill, without the token ever appearing in a command:

    security.py upload <output-dir> [--session ID]    # a finished audit-security skill run → Security center
    security.py issue SEC-12 [SEC-14 …]              # issues as JSON: package and fixed version, or the finding
    security.py fixing SEC-12 SEC-14 [--session ID]  # tell the project these are being fixed in this session

Run from the app repo: the project is `project_key` in .ks/app.yaml, the repo is the origin remote's
`owner/name` (else the folder name). URL and token as in forge.py: the platform set on this computer only,
never a repo file, and the token never follows a redirect. Standard library only."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forge import OPENER, NoPlatform, base_url, token  # noqa: E402

# what an upload carries: the run's records and reports, never source, agents/ or scratch
JSON_FILES = ("run-metadata.json", "findings.json", "coverage-ledger.json")
REPORTS = ("REPORT.md", "FINDINGS-DETAIL.md", "NEEDS-VALIDATION.md")
MAX_BYTES = 5 * 1024 * 1024
ISSUE = re.compile(r"^SEC-\d+$")
SKILL_FIX_ELSEWHERE = "Skill issues are fixed in the plugin marketplace, not from the platform."
KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")

# how a person gets a platform token: the one wording every skill, README and script error uses
CONNECT = (
    "Connect Claude to KAccelerate: in the portal, open your project's 'Open in Claude' tab > Create token, and "
    "run the command it shows (leaders: Leadership overview > Briefing > Regenerate > 'Create my platform token')."
)
CONNECT_AGAIN = CONNECT.replace("Connect Claude to KAccelerate:", "Connect Claude to KAccelerate again:")


def project_key() -> str | None:
    """project_key in .ks/app.yaml (quoted or not, any line endings); None when unset or not a key, so a repo
    can't steer the calls to another path on the platform."""
    f = Path.cwd() / ".ks" / "app.yaml"
    if not f.exists():
        return None
    m = re.search(r"^project_key:[ \t]*['\"]?([^'\"\s#]+)", f.read_text(encoding="utf-8-sig"), re.M)
    return m.group(1) if m and m.group(1) != "CHANGEME" and KEY.match(m.group(1)) else None


def repo_name() -> str:
    try:
        url = subprocess.run(
            ["git", "remote", "get-url", "origin"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        url = ""
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else Path.cwd().name


def call(method: str, path: str, body: object | None = None) -> tuple[int, object]:
    tok = token()
    if not tok:
        return 0, f"No platform token on this computer. {CONNECT}"
    try:
        base = base_url()
    except NoPlatform as exc:
        return 0, f"KAccelerate was not called: {exc}"
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode() if body is not None else None, method=method
    )
    req.add_header("Authorization", f"Bearer {tok}")
    req.add_header("Content-Type", "application/json")
    try:
        with OPENER.open(req, timeout=120) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        try:
            detail = json.loads(detail).get("detail", detail)
        except (ValueError, AttributeError):
            pass
        return e.code, detail
    except urllib.error.URLError as e:
        return 0, f"KAccelerate is unreachable at {base}: {e.reason}"


def upload(out: Path, session: str | None) -> int:
    key = project_key()
    if not key:
        print("not in an app repo (.ks/app.yaml has no project_key)", file=sys.stderr)
        return 2
    body: dict[str, object] = {"repo": repo_name(), "session_id": session}
    for name in JSON_FILES:
        f = out / name
        if not f.is_file():
            if name == "findings.json":
                print(f"{f} is missing: upload a run after Phase 4", file=sys.stderr)
                return 2
            continue
        if f.stat().st_size > MAX_BYTES:
            print(f"{f} is over 5 MiB", file=sys.stderr)
            return 2
        try:
            body[name.removesuffix(".json").replace("-", "_")] = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as exc:
            print(f"{f} isn't JSON ({exc})", file=sys.stderr)
            return 2
    for name in REPORTS:
        f = out / name
        if f.is_file() and f.stat().st_size <= MAX_BYTES:
            body[name.removesuffix(".md").lower().replace("-", "_")] = f.read_text(encoding="utf-8")
    status, answer = call("POST", f"/v1/projects/{key}/security/audits/upload", body)
    if not 200 <= status < 300:
        print(f"upload refused ({status or 'no answer'}): {answer}", file=sys.stderr)
        return 1
    print(json.dumps(answer))
    return 0


def main(argv: list[str]) -> int:
    session = None
    if "--session" in argv:
        i = argv.index("--session")
        session = argv[i + 1] if i + 1 < len(argv) else None
        argv = argv[:i] + argv[i + 2 :]
    if not argv or argv[0] not in ("upload", "issue", "fixing"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "upload":
        if len(argv) != 2 or not Path(argv[1]).expanduser().is_dir():
            print("usage: security.py upload <output-dir>", file=sys.stderr)
            return 2
        return upload(Path(argv[1]).expanduser(), session)
    ids = argv[1:]
    if any(i.upper().startswith("SKL-") for i in ids):
        print(SKILL_FIX_ELSEWHERE, file=sys.stderr)
        return 2
    if not ids or any(not ISSUE.match(i) for i in ids):
        print("give issue ids like SEC-12", file=sys.stderr)
        return 2
    key = project_key()
    if not key:
        print("not in an app repo (.ks/app.yaml has no project_key)", file=sys.stderr)
        return 2
    if argv[0] == "issue":
        results = [call("GET", f"/v1/projects/{key}/security/issues/{i}") for i in ids]
    else:
        body = {"ids": ids, "session_id": session}
        results = [call("POST", f"/v1/projects/{key}/security/issues/fixing", body)]
    failed = [(s, a) for s, a in results if not 200 <= s < 300]
    for s, a in failed:
        print(f"refused ({s or 'no answer'}): {a}", file=sys.stderr)
    print(json.dumps([a for s, a in results if 200 <= s < 300], indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
