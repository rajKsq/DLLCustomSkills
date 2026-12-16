---
name: write-decision-table
description: Write or check a decision table (a DT file) for a rule with three or more interacting conditions, with a script check for gaps, overlaps and unreachable rows. Use when asked who is eligible, "what happens when X and Y", or to check a table.
---

> **From KAccelerate** (`ks-ba/write-decision-table`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-ba/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Decision table

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-ba/references/save-to-master.md` §0.

Turn a rule with interacting conditions into a table that covers every combination exactly once. The
result is `artifacts/decision-tables/DT-nnn-<name>.md`: the table in Markdown, the same table as a fenced
CSV block the script checks, and acceptance hints.

Read first:
- `tools/kaccelerate/ks-ba/references/trace-conventions.md`;
- `tools/kaccelerate/ks-ba/references/clarification-policy.md`;
- the example `tools/kaccelerate/ks-ba/references/examples/DT-example.md`;
- `tools/kaccelerate/ks-ba/references/ba-artifact-standard.md` (the floor every BA artifact meets, whatever its template).

**Samples and standards:** before drafting, follow `tools/kaccelerate/ks-ba/references/project-context.md` ("Samples and standards") for `decision-table`: read the project's samples and the standards that apply, and match them.

## Steps

1. **Load what the rule comes from:** the REQs (`ks-trace list --type requirement --json`) and the sources
   they cite, plus any existing DT for this rule (`ks-trace list --type decision-table --json`): update it
   rather than starting another. Then **Choose the template** (`tools/kaccelerate/ks-ba/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `decision-table`. An existing DT keeps the template its front-matter names (`template:`) without asking. Every template keeps the CSV block the script checks.
2. **List the conditions and their values** (claim type × amount band × channel …) and the **outcomes**
   (required, visible, allowed, route to …). Every condition gets its full list of values, from a source or
   a REQ. A value with no source is an assumption: record an `ASM-`.
3. **Fill the table.** One row per rule; a cell is a value, several values separated by `|`, or `*` for
   any. A stated default row (all `*`, or rule `default`) covers what no other row covers. Write the CSV
   block in the form the script reads:
   ```csv
   # values claim_type: motor | home | travel
   # values amount_band: under-1000 | 1000-10000 | over-10000
   rule,claim_type,amount_band,then:police_report,then:adjuster_review
   D1,motor,*,required,-
   ```
4. **Check it** and fix what it finds, then check again until it passes:
   ```bash
   uv run --no-project tools/kaccelerate/ks-ba/scripts/decision_table.py artifacts/decision-tables/DT-nnn-<name>.md
   ```
   - **Gaps:** combinations no row covers. Add the row the sources support, or a default; if no source says,
     record an assumption.
   - **Overlaps:** two rows that give different outcomes for the same combination. Decide which one the
     sources support (precedence in the clarification policy); never keep both.
   - **Unreachable rows:** a value outside the condition's list, or a row earlier rows already cover.
   Say what you found and how you resolved it in a **Found and fixed** line.
5. **Acceptance hints:** one Given/When/Then per row, concrete (amounts, types), so
   the create-stories and write-test-cases skills can reuse them.
6. **Write the file** in the chosen template's sections. `ks-trace next-id DT` for a new one; front-matter adds `template: <the chosen id>` and `review: draft`; `derived_from` the REQs (and SRCs) at their
   current versions (`ks-trace version <file>`). Keep the Markdown table and the CSV block the same.
7. **Before saving a change to an existing DT**, run `ks-trace changed --json`; if it has dependents, follow
   the `check-impact` skill (plugin `ks-core`) and keep its `IMP-…` ID.
8. **Validate and save.** The standard's check (`ba-artifact-standard.md` §11), `ks-trace validate`, then
   `python3 .ks/bin/ks-sync push "ba: decision table <name> [DT-nnn]"` (add `--impact IMP-…` after step 7). Say
   "Saved for the team ✓" only after it succeeds.
9. **Summarise:** the DT ID, conditions × values = combinations, rows, what the check found and how it was
   resolved, and the assumptions made.

## Rules

- **Complete and unambiguous:** the saved table passes the script (no gaps, overlaps or unreachable rows).
  If a gap can only be closed by a client decision, close it with a default marked as an assumption and say
  so.
- **Evidence or nothing:** every row traces to a REQ or source passage.
- **No stories here.** Acceptance hints only; stories are written in Jira by the product plugin.
- **Roles, not names** of people.
- **Headless** (`PE_HEADLESS=1` in the environment): same steps; questions become open assumptions (policy §5).
- **No Git terms** with the PO. Saving for the team is automatic.
