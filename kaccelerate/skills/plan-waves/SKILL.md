---
name: plan-waves
description: Order the stories (Jira or GitHub issues) into dependency waves - data model, contracts, then API and UI in parallel against mocks - add blocks links, point UI at mocks, suggest owners. Use when asked what to build first or to sequence the work.
---

> **From KAccelerate** (`ks-product/plan-waves`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-product/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Task sequencing

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-product/references/save-to-master.md` §0.

The FDE owns a **module end to end** (API and UI). The order that removes blockers is:

1. **Data model** (schema stories, `DM-*` changes)
2. **Contracts** (`API-*` operations)
3. **API implementation** ∥ **UI implementation against mocks**
4. Integration (UI switches from mocks to the real API)
5. End-to-end tests

Read first: `tools/kaccelerate/ks-product/references/clarification-policy.md` (tracker writes are outward-facing: preview, then confirm), `tools/kaccelerate/ks-product/references/trace-conventions.md`, and `tools/kaccelerate/ks-product/references/tracker.md`. The stories live in the project's tracker, Jira or GitHub issues, as its `tracker:` setting says: the same steps apply to both, with blocked-by relations in GitHub where Jira has issue links (`tracker.md` §4–5).

## Steps

1. **Load:**
   - **the stories (Jira or GitHub issues)** from the tracker `tracker.md` §1 names: open ones, with labels `trace-REQ-*`. Jira: through the Atlassian connector, the `tracker.key` project. GitHub issues: the `tracker.repo` issues labelled `story` (and `epic` for parents), with their `Depends on #n` lines. **No tracker yet** (`tracker: {kind: none}`, or none set): there are no stories to load; say in plain words that a delivery lead links a tracker on the project's Backlog tab in KAccelerate → "Link a tracker" (it arrives as a pull request on the master repo), and offer a preview-only wave plan from the requirements, data model and contracts; write nothing;
   - from the master repo (`.ks/master/` in app repos): `DM-*`, `specs/contracts/*` (`x-trace`, `x-derived-from`) and the ARCH container view;
   - modules and owners from `.ks/project.yaml` and each app repo's `.ks/app.yaml` (`modules`, `owners.fde`).
2. **Classify each story:** `data-model` | `contract` | `api` | `ui` | `integration` | `e2e` | `other`.
   Use its REQs → DM / API links (`ks-trace impacted REQ-… --json`) and its wording.
3. **Build dependencies:**
   - UI story → the contract operations it calls (mocks available once the contract exists);
   - API story → the DM entities it writes and the contract it implements;
   - integration → both;
   - e2e → integration.
4. **Assign waves:** wave = 1 + the maximum wave of its dependencies. Mark stories in the same wave and different modules as **parallel**.
5. **Owners:**
   - suggest the FDE who owns the story's module; if none, leave it unassigned and flag it;
   - **reassign** only when asked ("reassign CLM-130 to <handle>"), and add a comment on the ticket with the reason.
6. **Mocks:**
   - for each UI story, add a description link to the contract operation's example payload (`specs/contracts/<service>.openapi.yaml#/paths/...`);
   - offer to generate a mock-server config in the app repo, e.g. `npx @stoplight/prism-cli@5.16.0 mock specs/contracts/<service>.openapi.yaml` run against the `.ks/master/` copy, documented in the app repo README.
7. **Preview:** the wave table plus the planned links. On confirmation:
   - create "blocks / is blocked by" links (Jira issue links; GitHub: the blocked-by relation and a `Depends on #n` line);
   - set assignees (if they were suggested and accepted);
   - add mock links.

## Preview format

```
| Wave | Key | Type | Module | Depends on | Parallel with | Owner |
|---|---|---|---|---|---|---|
| 1 | CLM-50 | data-model | claims-intake | – | CLM-51 | fde-a |
| 2 | CLM-52 | contract | claims-intake | CLM-50 | – | fde-a |
| 3 | CLM-53 | api | claims-intake | CLM-52 | CLM-54 | fde-a |
| 3 | CLM-54 | ui | claims-intake | CLM-52 (mock) | CLM-53 | fde-a |
Links to create: 4 · Assignees: 3 suggested · Mock links: 1. Reply "go ahead" to apply.
```

## Rules

- **Never invent dependencies.** Each one cites the DM / API / REQ link it came from.
- **Cycles:** report them, don't apply links.
- **Don't change sprints, milestones, statuses or story points.** The client's process is theirs.
