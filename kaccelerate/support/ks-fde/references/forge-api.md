# Calling KAccelerate from an app repo

KAccelerate is the platform's UI and API (its service is called Forge in code: `forge.py`, `PE_FORGE_URL`). The contract is `specs/MVP-forge-demo.md` → "Contracts" in the platform repo; this page is the part ks-fde uses.

## Where and who

Call KAccelerate **only** through the helper `tools/kaccelerate/ks-fde/scripts/forge.py` (the skill's plugin ships it). It finds the base URL
(`PE_FORGE_URL`, set by the org policy, else `~/.config/ks-forge/url` on this computer; a repo's `forge_url` only
proposes one: when it names a platform this computer hasn't agreed to, nothing is sent and the error starts "Nothing
was sent": ask the person the question it gives, and only on their yes run the command it gives) and the token (`PE_FORGE_TOKEN`, else
`~/.config/ks-forge/token`) itself, so no command you run contains the token or a `$` expansion, which
Claude Code's permission check would refuse.

- **Project key:** `project_key` in `.ks/app.yaml` (for example `CLM`). Read the file and put the key into the path literally.
- It prints the JSON response; an HTTP error comes back on stderr as `HTTP <code>: <detail>` with exit code 1.

Check the setup once: `python3 tools/kaccelerate/ks-fde/scripts/forge.py GET /v1/projects/CLM/incidents` (a token problem shows as a clear message, never the token).

**No token yet** (the script says "No platform token on this computer"): tell the person, in these words: "Connect Claude to KAccelerate: in the portal, open your project's 'Open in Claude' tab → Create token, and run the command it shows (leaders: Leadership overview → Briefing → Regenerate → 'Create my platform token')." Never ask them to paste a token or set an environment variable; an engineer who prefers it can set `PE_FORGE_TOKEN` instead.

## Secrets

- **Never print the token** or look for it: no `echo`, `env`, `printenv`, `set -x`, and no `curl` with an `Authorization` header.
- Don't paste tokens, connection strings, customer data or personal data from logs into incident events, PRs or lessons. Describe them ("the DB password in the stack trace") and leave them out.

## Calls

Read:

```bash
python3 tools/kaccelerate/ks-fde/scripts/forge.py GET /v1/projects/CLM/incidents/INC-003
```

Write: JSON on stdin (`-`), so quotes in the text don't fight the shell. Escape `"` and use `\n` for line breaks inside JSON strings.

```bash
python3 tools/kaccelerate/ks-fde/scripts/forge.py POST /v1/projects/CLM/incidents/INC-003/events - <<'JSON'
{"kind": "diagnosis", "text": "Likely cause: …"}
JSON
```

| Route | Body | Returns |
|---|---|---|
| `GET /v1/projects/{key}/incidents` | | `[Incident]` |
| `GET /v1/projects/{key}/incidents/{inc}` | | `Incident & {timeline: [{at, actor, kind, text, url}]}` |
| `POST /v1/projects/{key}/incidents/{inc}/events` | `{kind: note\|diagnosis\|status\|hotfix, text?, status?, url?}` | 201 event |
| `POST /v1/projects/{key}/incidents/{inc}/resolve` | `{resolution, release_id?}` | `Incident` |
| `GET /v1/projects/{key}/releases` | | `[{id, repo, version, sha, env, kind, incident_id, deployed_at, url}]` |
| `POST /v1/projects/{key}/releases/dispatch` | `{repo, env, incident_id?}` | 202 `{url}` (runs the repo's `release` workflow) |
| `GET /v1/projects/{key}/problems` | | `[Problem]` |
| `POST /v1/projects/{key}/problems` | `{title, root_cause?, incident_ids: [str]}` | 201 `Problem` |
| `POST /v1/projects/{key}/lessons` | `{title, body, kind: lesson\|case-study\|pattern\|skill-feedback, skill?: "plugin:skill", tags?: [str], source_ref?}` (a `PRB-` source_ref links the lesson to that problem; a `skill` puts it on the platform team's learnings queue) | 201 `Lesson` |
| `GET /v1/knowledge/search?q=&archetype=&kind=` | | `[{type, id, project_id, title, snippet, score, tags, archetype}]` |
| `GET /v1/projects/{key}/overview` | | `{project: {archetype, stack, …}, …}` |

`Incident`: `{id, project_id, title, severity: critical|high|medium|low, status: open|investigating|mitigated|resolved, service, description, opened_at, resolved_at, reporter, caused_by_release, problem_id, hotfix_url, resolution, minutes_to_restore}`. `reporter` is `grafana` when a monitoring alert opened it.

Timeline `kind`s: the ones you post (`note`, `diagnosis`, `status`, `hotfix`) and the platform's own (`opened`, `release`, `resolved`, and `alert`: an alert firing or clearing in the project's Grafana, with the rule's link as `url`). Alert-raised incidents turn `mitigated` when their alerts clear; a person still resolves them.

Status changes are events: `{"kind": "status", "status": "investigating", "text": "…"}`.

## Errors

- **Connection refused or timeout:** KAccelerate isn't reachable. Carry on with what you can do locally, tell the user the step that didn't reach KAccelerate, and give them the exact command to run later (with the token by name).
- **401 / 403:** the token is missing, expired or lacks access to this project. Say so in plain words (an expired one: connect Claude to KAccelerate again, as above); don't retry with another token.
- **404:** wrong project key or incident id. Show the ids you used.
- **409 / 422:** show KAccelerate's `detail` message and fix the request; don't resend blindly.

## GitHub conventions

- Releases are GitHub Releases tagged `release-<env>-<run_number>` (`release-prod-12`), whose body has `Environment:`, `Kind: hotfix|normal`, `Incident: INC-…|none` and `Commit: <sha>` lines. `git log release-prod-11..release-prod-12` is what a release shipped.
- Hotfix branches are `hotfix/INC-003-<slug>`; the PR title contains `INC-003`. Commits there get an `Incident: INC-003` trailer from ks-core.
- Release: `gh workflow run release.yml -f environment=prod -f incident=INC-003`, or the Release button in the portal.
