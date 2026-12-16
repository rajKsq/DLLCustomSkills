---
name: write-adr
description: Record one architecture decision as an ADR (MADR) in specs/adr/, linked to the requirements and architecture it decides, with options and consequences. Use when a technology, data or security choice is made, or to write an ADR.
---

> **From KAccelerate** (`ks-fde/write-adr`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# ADR writer

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-fde/references/save-to-master.md` §0.

An ADR captures **one** decision so that people joining later understand why. Short, specific, linked.

Read first: `tools/kaccelerate/ks-fde/references/trace-conventions.md` and `tools/kaccelerate/ks-fde/references/clarification-policy.md`.

**Samples and standards:** before drafting, follow `tools/kaccelerate/ks-fde/references/project-context.md` ("Samples and standards") for `adr`: read the project's samples and the standards that apply, and match them.

## Steps

1. `ks-trace next-id ADR` → `ADR-012` (no `ks-trace` in this session: `python3 .ks/bin/ks-trace-lite next-id ADR`).
2. **Choose the template** (`tools/kaccelerate/ks-fde/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `adr`. The MADR template below is the recommended one.
3. Write `specs/adr/ADR-012-<slug>.md` in the chosen template, with `template: <id>` in the front-matter.
   - `derived_from`: the REQs and ARCH the decision serves, at current versions; when the decision answers a gap or a to-be step before its REQ exists, the `GAP` document or the to-be `PRC`.
   - If it supersedes an earlier ADR, set `supersedes: ADR-007` and add `superseded_by: ADR-012` to the old one. Don't delete the old one.
4. **Status of the decision** (not the artifact `status` field): `proposed` until the FDE who owns the architecture accepts it, then `accepted`. Use the `decision_status` field.
5. Link the ADR from the ARCH view that it affects (a line under the diagram).
6. **Save** per `tools/kaccelerate/ks-fde/references/save-to-master.md`: `ks-trace validate`, show the ADR and the ARCH view you linked it from, and on the FDE's yes `python3 .ks/bin/ks-sync push "arch: ADR-012 <title> [ADR-012]"`. Called by `design-solution`: don't save here; it saves everything once.

## Template (MADR)

```markdown
---
id: ADR-012
type: adr
title: Use PostgreSQL for claim data
owner: solution-architect
status: current
decision_status: proposed      # proposed | accepted | rejected | superseded
derived_from:
  - { id: REQ-030, version: <…> }
  - { id: ARCH-003, version: <…> }
assumptions: []
template: madr
---
## Context
What forces this decision (requirements, constraints, client standards). 3–6 lines.

## Options considered
1. **PostgreSQL**: … pros / cons
2. **Document DB**: … pros / cons

## Decision
We choose PostgreSQL because …

## Consequences
- Positive: …
- Negative / risks: …
- Follow-ups: design-data-model skill to add audit columns (DM-Claim)
```

## Rules

- **One decision per ADR,** ≤ 1 page.
- **Real options only.** At least two, including "do nothing" when it's realistic.
- **Client constraints** (e.g. "client mandates Azure AD") are cited as sources in **Context**.
- **Never edit the artifact `status` field.** Decision status goes in `decision_status`.
