---
name: plan-data-migration
description: Write the data migration readiness pack (a MIG file) from the mappings - load order, what to switch off, predicted failures, checklist, reconciliation, rollback, open choices; never loads. Use when asked to plan a migration or what will fail on load.
---

> **From KAccelerate** (`ks-ba/plan-data-migration`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-ba/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Data migration readiness pack

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-ba/references/save-to-master.md` §0.

Turn the mappings (`MAP-nnn`) into a plan someone can approve and run: what loads in which order, what
will fail and why, what must be switched off first, and how to prove it worked. The result is
`artifacts/migration/MIG-nnn-<name>.md`.

Read first:
- `tools/kaccelerate/ks-ba/references/data-mapping-guide.md` (§6 migration rules, and the personal-data rules);
- `tools/kaccelerate/ks-ba/references/trace-conventions.md`;
- `tools/kaccelerate/ks-ba/references/clarification-policy.md`;
- `tools/kaccelerate/ks-ba/references/ba-artifact-standard.md` (the floor every BA artifact meets, whatever its template).

**Samples and standards:** before drafting, follow `tools/kaccelerate/ks-ba/references/project-context.md` ("Samples and standards") for `migration`: read the project's samples and the standards that apply, and match them.

## Steps

1. **Load the inputs.**
   - The MAPs (`ks-trace list --type mapping --json`), with their field tables, decisions and failure counts.
     No MAP yet: map the data first (the map-data skill), or say that it's needed.
   - The target's automations and rules: RUL catalogues (`ks-trace list --type rules --json`), STA models,
     the architecture (`specs/`), and anything the client said about notifications or integrations.
   - Volumes: from the client's sources or the MAP's verified facts. If none are given, say "not known".
   - An existing MIG for the same cutover: update it (same ID).
   - **Choose the template** (`tools/kaccelerate/ks-ba/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `migration`. An existing MIG keeps the template its front-matter names (`template:`) without asking. **Output sections** below are `readiness-pack`'s; `migration-runbook` turns them into a timed cutover runbook and `wave-plan` splits them into waves. Every template is a plan only.
2. **Binding data rules first** (guide §6): load values as sent, failures go to a business follow-up list; no
   normalising in production that a named role didn't decide; never match records by name; never guess an
   owner. Add the project's own rules from its sources. These are proposed until the client agrees: list
   them in the register (step 8) until a source confirms them.
3. **Load order:** `# | Entity | Key / operation | Depends on | Notes`. Parents before children; upsert on a
   key wherever one exists.
4. **What fires on load:** every automation, notification, integration and scheduled job the target runs
   when a record is created or changed, with `Switch off? | How | Who restores it`. A welcome email or a
   payment call on 10,000 migrated records is the classic accident.
5. **Predicted failures,** from the MAPs' counts, in four groups with numbers. Use the counts exactly as the
   MAP measured them and say what they were measured on ("4 of the 60 sampled claims"). Never scale a
   sample up to the full volume: the full-volume figure is "not known until the full export is profiled".
   - **expected to pass;**
   - **predicted to fail,** with the reason in plain words ("4 claims have a status code with no meaning");
   - **fails if a rule is on** (a validation or required field in the target that the data breaks);
   - **link later** (records whose parent arrives in a later step or isn't in the data).
6. **Pre-load checklist:** snapshot of the target taken and kept read-only; communications blocked and proved
   blocked; automations off (step 4); reference data present (codes, lists, users); load files checked by a
   dry run where the target allows one.
7. **Reconciliation and rollback:** before and after counts per entity; sampled field checks (which fields,
   how many records); the follow-up list's format and owner; the rollback plan (from the snapshot, who
   decides, by when).
8. **"Not approved" register:** every choice in the plan made without a client decision: `# | Choice |
   Where it applies | Source or "not known" | Owner`. A choice that cites a source isn't in the register.
9. **Write the file** in the chosen template's sections. `ks-trace next-id MIG` for a new one; front-matter adds `template: <the chosen id>` and `review: draft`; `derived_from` the MAPs (and any RUL or STA you
   used) at their current versions (`ks-trace version <file>`).
10. **Before saving a change to an existing MIG**, run `ks-trace changed --json`; if it has dependents, follow
    the `check-impact` skill (plugin `ks-core`) and keep its `IMP-…` ID.
11. **Validate and save.** The standard's check (`ba-artifact-standard.md` §11), `ks-trace validate`, then
    `python3 .ks/bin/ks-sync push "ba: migration plan <name> [MIG-nnn]"` (add `--impact IMP-…` after step 10).
    Say "Saved for the team ✓" only after it succeeds.
12. **Summarise:** the MIG ID, the four failure groups as numbers, what must be switched off, and the size of
    the "not approved" register.

## Output sections

`# Data migration: <name>`, a scope line, then: **Binding data rules** · **Load order** · **What fires on
load** · **Predicted failures** (the four groups) · **Pre-load checklist** · **Reconciliation and rollback**
· **Not approved register** · **Not verified**.

## Rules

- **Plan only.** Never run a load, a delete or an update against any system, and never write load files into
  the master repo.
- **Cite a source or say "not known".** No invented volumes, owners, automations or dates.
- **Counts, never values,** as in the guide: no personal values in the plan.
- **Never match records by name, and never guess an owner.**
- **Roles, not names** of people.
- **Headless** (`PE_HEADLESS=1` in the environment): same steps; open choices go to the register and open assumptions.
- **No Git terms** with the PO. Saving for the team is automatic.
