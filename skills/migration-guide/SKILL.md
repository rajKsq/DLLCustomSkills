---
name: migration-guide
description: Track the BizTalk to Node.js migration - set-up checklist, where each interface stands, what is blocked, and which skill (this pack, KAccelerate or KIT) moves it next. Use when starting, or asked where we are or what's next.
---

# BizTalk → Node.js migration guide

**The method:** record what BizTalk does, match it, then switch. An interface is done when Node.js returns the same output as BizTalk for the same recorded input, errors included.

**This pack is a reference, not a rulebook.** Adapt it to the project. It supplies the BizTalk-specific work and the parity evidence, and it works alongside two other sets of skills:
- **KAccelerate skills.** Twenty skills from the plugins `ks-ba`, `ks-fde`, `ks-product` and `ks-ops`. They cover contracts, specs, decisions, design, building and release.
- **KIT testing skills.** Four skills: `set-up-test-framework`, `design-tests`, `automate-tests` and `trace-coverage`. If the KIT team sets the repo up as a KIT project, their `ks-kit` skills take over.

This pack installs all 24, adapted from KAccelerate to run in Copilot; `tools/kaccelerate/COPILOT.md` says how they run here and what each takes from the migration.

People do what no skill can: grant access, approve, decide, switch traffic.

## Who does what, by step

| Step | This pack | KAccelerate | KIT testing | People |
|---|---|---|---|---|
| 0 Access and set-up | this skill: checklist, tool checks, project facts | | | Grant access, environments, a runner, credentials |
| 1 List and score | `survey-biztalk`, `write-health-report` (snapshot) | | | Agree grouping and scores |
| 2 Pull contracts | `extract-biztalk` | `design-api-contract`, `map-data`, `catalogue-rules`, `map-states`, `write-decision-table` | | |
| 3 Record traffic | `capture-traffic` | | `automate-tests` (UI journeys as HAR) | Switch tracking on, agree the window |
| 4 Tests and health report | `build-replay-suite`, `write-health-report` | | `set-up-test-framework`, `design-tests`, `automate-tests`, `trace-coverage` | Approve expected results |
| 5 Gaps and sign-off | `find-gaps` | `map-as-is-to-be`, `track-decisions`, `extract-requirements`, `create-stories` | | Decide gaps, sign off |
| 6 Target design | `map-biztalk-to-node` | `design-solution`, `write-adr`, `design-deployment`, `review-security`, `set-up-pipeline` | | Approve design and ADRs |
| 7 Pilot · 8 Waves | `check-parity` | `build-story`, `review-code`, `plan-waves` | | Go/no-go; staff the waves |
| 9 Run both, switch | `run-side-by-side` | `audit-nfrs`, `plan-release`, `plan-data-migration` | | Route traffic, roll back, switch BizTalk off at the end |

**How work moves between them.** When work belongs to a KAccelerate or KIT skill and that skill is available, hand it over with the inputs in the interface's `handoff.md`. When it isn't available, write the inputs there and say which skill should take them. Don't do that skill's job yourself.

## Step 0: set-up checklist

This step is **tracking, not granting**. Only people grant access.

1. **Check the installation.**
   - `tools/bt2node/` exists, and `node --version` is 20 or later.
   - `npm test --prefix tools/bt2node` passes.
   - `migration/` exists.
2. **Check the other skills.** The 24 KAccelerate and KIT skills in the table above should be in `.github/skills/` and `.claude/skills/`, with `tools/kaccelerate/`. If the team has the real KAccelerate plugins in Claude Code, they should use those and reinstall with `--without-kaccelerate`, so no skill is listed twice. If the repo is a KIT project (`kit.project.yaml`), the KIT team's skills take over testing.
3. **List what's still missing, once, in one list.**
   - BizTalk source and binding exports
   - read access to the management and tracking databases
   - a non-production BizTalk group we may replay against, and repoint send ports on
   - a **runner**: a machine inside the client network for the BizTalk-side scripts. Best is a non-production BizTalk server, because the instance and health scripts use local WMI.
   - test URLs and credentials for the consuming apps, held in their own secret store
   - decision owners
   - whether production traffic may be captured, and whether test data must be masked
   - the legal basis for masked production data in AI assistants
   - how step 9 will compare live traffic for interfaces that call back ends (see `run-side-by-side`). It changes the plan, so raise it now.
4. **Record facts** in `migration/README.md`. Record open requests in the decisions list: the KAccelerate register via `track-decisions`, or `migration/decisions.md` with `Q-nnn` IDs if that isn't available.
5. **Once access arrives, write the read-only commands for a person to run on the runner, and check the output:**
   - `Export-BtBindings.ps1 -OutDir <dir>`
   - `Get-BtHealth.ps1 -SqlServer <sql> -OutDir <dir>`
   - `Get-BtInstances.ps1`
   - `Set-BtSendPorts.ps1 -SqlServer <sql> -Map <map.json> -Snapshot <file> -WhatIf`

   Note anything version-specific; see the "confirm on site" items in `tools/bt2node/docs/biztalk-facts.md`.

**Done when:**
- the client has granted the access
- this skill has confirmed the tools run against it
- the KAccelerate and KIT skills load in the team's assistant

## Where things stand

Read the workspace:
- `inventory.md`, `scores.md`
- each interface's `NOTES.md`, `cases/`, `expected/APPROVAL.json`, `reports/`, `handoff.md`
- the decisions list

Describe each interface's stage **from that evidence**. The usual stages:
- listed
- facts extracted
- traffic captured
- proven on BizTalk (expected results approved)
- built
- passing on Node (`check --strict`)
- live-matched
- switched

These are a guide, not gates. Update `migration/STATUS.md` (template installed with the pack):
- what moved
- what's blocked, and on whom
- open decisions by owner
- the three most useful next requests

Two estate-level items belong there too:
- **After the pilot,** re-score and re-estimate the remaining interfaces (`survey-biztalk`), using the pilot's measured effort.
- **At the end,** switch BizTalk off only after the last interface has moved. That goes to `plan-release`.

## Working style for every skill in this pack

- Drive the work. Handle surprises with `tools/bt2node/docs/diagnose-playbook.md`.
- Ask people only for client decisions, missing access, or permission before touching production, a shared environment or a client system.
- **BizTalk-side scripts run only on the runner.** If you aren't on it, write the exact command for a person to run, and wait for the output folder.
- Never claim a match without a comparison that shows it. Never weaken a comparison without a written reason that a person approves.
