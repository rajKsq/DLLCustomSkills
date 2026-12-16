# BizTalk → Node.js migration skills (bt2node)

These are skills for **Claude Code** and **GitHub Copilot**, plus a small toolkit, for migrating BizTalk Server interfaces to Node.js. The method is: **record what BizTalk does, match it, then switch.** An interface is done when Node.js returns the same output as BizTalk for the same recorded input, errors included.

**This is a blueprint, not a one-click migration.** It gives the method, skills that guide an AI assistant, and tools for the mechanical work. Each team adapts it to its environments, constraints and delivery process. Skill wording, scoring, comparison rules, patterns and CI wiring are all meant to be edited. The installer keeps local edits when it upgrades.

Start with `VERIFY-ON-SITE.md`: what has been tested, and what must be confirmed on the client's environment.

## Scope: this pack, KAccelerate and KIT

The approved approach names 24 K-Square skills. They come from two places:

| Set | Skills | Who provides them |
|---|---|---|
| **KAccelerate** (20) | `ks-ba` (9): `map-data`, `catalogue-rules`, `map-states`, `write-decision-table`, `map-as-is-to-be`, `track-decisions`, `extract-requirements`, `create-stories`, `plan-data-migration` · `ks-fde` (8): `design-api-contract`, `design-solution`, `write-adr`, `design-deployment`, `review-security`, `build-story`, `review-code`, `audit-nfrs` · `ks-product` (1): `plan-waves` · `ks-ops` (2): `set-up-pipeline`, `plan-release` | KAccelerate (the K-Square delivery platform) |
| **KIT testing** (4) | `set-up-test-framework`, `design-tests`, `automate-tests`, `trace-coverage` (the approach lists them under `ks-fde`) | KAccelerate's `ks-fde`; the KIT team's `ks-kit` takes over in a KIT project |

Plugin assignments are as the approach document lists them.

**All 24 ship with this pack, adapted to run in GitHub Copilot** (and in Claude Code without the plugins). `kaccelerate/sync.mjs` pulls them from KAccelerate (`Ksquare-Solutions-And-Accelerators/KSquare-Delivery-Platform`) and makes only mechanical changes:
- the Claude-only `${CLAUDE_SKILL_DIR}` paths are rewritten to `tools/kaccelerate/<plugin>/`
- each skill gets a pointer to `tools/kaccelerate/COPILOT.md`, which maps the Claude-specific steps (hooks, subagents, connectors, Cowork, the platform) and says what each skill takes from the migration

The skill text itself stays KAccelerate's, so updates come from KAccelerate: re-run `node kaccelerate/sync.mjs <checkout>`, then reinstall. The pinned commit is in `kaccelerate/SOURCE.json`. Teams with the real KAccelerate plugins in Claude Code install with `--without-kaccelerate`.

**This pack's own skills** build what the approach marks *to build*, and hand the rest to those skills through a `handoff.md` per interface:

| Approach item | This pack |
|---|---|
| biztalk-extract | `survey-biztalk` (inventory, 1–5 scores) and `extract-biztalk` (facts, AsyncAPI from bindings, compiled map XSLT, functoid counts, component notes) |
| Payload capture | `capture-traffic` with `Export-BtTracked.ps1`, `record-proxy`, `cases-from-capture`, `mask` and `Get-BtBaseline.ps1` |
| Replay harness | `build-replay-suite` with `mock`, `Set-BtSendPorts.ps1`, `prove`, and `promote` / `approve` (an approval record with a hash) |
| Parity comparer | `check-parity` with `check --strict` (the CI gate) and `diff`; `run-side-by-side` with `pair-live` |
| Pattern-mapping reference skill | `map-biztalk-to-node` (the step 6 table, in `tools/bt2node/docs/node-patterns.md`) |
| Health report | `write-health-report` with `Get-BtHealth.ps1` (including the BizTalk Health Monitor run) and the KIT test results |
| Gaps for the client | `find-gaps` (hands decisions to `track-decisions`) |
| Across all steps | `migration-guide`: set-up checklist, status, who does what next |

People do what no skill can: grant access, approve expected results and designs, decide gaps, switch traffic.

## What's inside

```
skills/            10 migration skills, one source for Claude Code (.claude/skills) and Copilot (.github/skills)
kaccelerate/       the 24 KAccelerate and KIT testing skills, adapted (skills/, support/, COPILOT.md, sync.mjs, SOURCE.json)
tools/bt2node/     bin/bt2node.mjs (Node CLI, no dependencies) · powershell/ (BizTalk side) · docs/ · test/ (33 tests)
templates/         AGENTS.md block, migration/ workspace (STATUS, decisions, interface template), CI gate templates
playbook.html      the developer skill map (process, who does what, each skill and why)
install.mjs        installer
VERIFY-ON-SITE.md  what is tested, and what to confirm on site
```

## Install

```powershell
node install.mjs C:\path\to\migration-repo
npm test --prefix C:\path\to\migration-repo\tools\bt2node
```

**What the installer does:**
- Puts the 34 skills in `.github/skills/` (Copilot) and `.claude/skills/` (Claude Code), the toolkit in `tools/bt2node/`, the KAccelerate references and scripts in `tools/kaccelerate/`, and `ks-trace-lite` in `.ks/bin/` (kept if the repo has its own).
- Adds a block to `AGENTS.md`, and makes `CLAUDE.md` import it.
- Creates `migration/` without overwriting anything already there.
- Records what it installed in `.bt2node-install.json`. On upgrade it updates unchanged files, keeps files your team changed (use `--force` to overwrite them), and removes files the pack no longer ships.

**Using it in each tool:**
- **GitHub Copilot.** Use Copilot Chat in **Agent** mode in VS Code, or the Copilot CLI. Allow terminal commands for `node` and `powershell`. If Copilot lists each skill twice (it may read `.claude/skills` as well), reinstall with `--copilot-only` on Copilot-only teams. Copilot's cloud agent can't run the BizTalk-side scripts. The skills tell it to hand those commands to a person.
- **Claude Code.** Open the repository. To cut down on permission prompts, allow `node tools/bt2node/bin/bt2node.mjs *` in the project's Claude Code permission settings.
- **KAccelerate and KIT skills** come with the pack. Use `--without-kaccelerate` if the team runs the real plugins. Their scripts need Python 3 (standard library).
- **Microsoft's Migration Agent** (VS Code) is optional, and used for discovery only. `survey-biztalk` uses it as a cross-check.

## Where things run

| Where | Runs |
|---|---|
| Developer machines and CI | The assistant, the `bt2node` CLI, the mock, the KAccelerate scripts (Python 3), and the Node.js services under test |
| A **runner** inside the client network | Windows PowerShell 5.1 with the BizTalk admin tools, plus Node.js 20+. Best is a non-production BizTalk server, because the instance and health scripts use local WMI and event logs. The BizTalk-side scripts run here: export, baselines, health, repointing send ports. Raw production data stays here and is masked before anything leaves. |

## Toolkit

Run `node tools/bt2node/bin/bt2node.mjs help` for full usage. Formats are in `tools/bt2node/docs/formats.md`.

| CLI | Purpose |
|---|---|
| `inventory <folders>` | Inventory and signals from bindings, `.odx`, `.btm`, `.xsd`, `.btp` (scripting and custom functoids, maps and calls per orchestration, pipeline stages) |
| `asyncapi` | AsyncAPI 3 draft from the inventory's bindings |
| `record-proxy` | Recording reverse proxy for HTTP/SOAP endpoints (payload capture) |
| `cases-from-capture` | One or more capture exports → cases: input, scripted back-end responses (faults stay failures), observed production result. Refuses unmasked exports unless `--allow-raw`. |
| `mask` / `scan` | Deterministic, format-keeping masking (bodies, file names, context), then a scan for personal data. The scan is a backstop, not proof. |
| `mock` | Scripted back-end mock (HTTP or HTTPS), fault injection, call journal. Runs in a background terminal. |
| `replay` | Replay cases against BizTalk or Node.js |
| `prove` | Replay on BizTalk twice (or `--once`), compare the runs and what production produced, propose scoped noise rules, keep the report |
| `promote` / `approve` | Make reviewed results the expected results, recording who, why and a hash |
| `check` | Compare Node.js with the approved expected results, writing JUnit and a report. `--strict` (the CI gate), `--require-error-cases`, `--keep` (report to `reports/`). |
| `diff` | Compare two payloads or runs (XML, JSON, text) semantically |
| `pair-live` | Step 9: pair BizTalk's live outputs with Node.js's by business key (`--channel` to scope) and compare |

| PowerShell (on the runner) | Purpose |
|---|---|
| `Export-BtBindings.ps1` | Bindings (and MSIs) for every application |
| `Export-BtMapXslt.ps1` | Compiled XSLT and extension objects for every map |
| `Export-BtTracked.ps1` | Tracked message bodies and context for a time window |
| `Get-BtBaseline.ps1` | Volumes per port; durations and final states per service |
| `Set-BtSendPorts.ps1` | Point send ports at the mock (address only), lower retries, restore exactly. Non-production only, with `-WhatIf`. |
| `Get-BtInstances.ps1` | Suspended or running instances; replay outcome; terminate leftovers (non-production) |
| `Get-BtHealth.ps1` | Health snapshot, including an optional BizTalk Health Monitor run |

## Safety lines (every skill follows them)

1. **No match without evidence.** Every difference is fixed, explained, or decided by the client.
2. **Ask first** before touching production, shared environments or client systems.
3. **Mask personal data** inside the client network before it reaches the repo, CI or an AI assistant. Test data is exempt only if the client decides so; scan it anyway.
4. **Expected results and comparison rules** change only with a named approver and a reason. `check --strict` fails otherwise. Protect `expected/**`, `rules.json` and `APPROVAL.json` with CODEOWNERS and branch protection (see the CI templates).

## Glossary

| Term | Meaning |
|---|---|
| **Expected result** (golden master) | What BizTalk produced for a case in a reviewed, approved replay. Node.js must reproduce it. |
| **Case** | One recorded exchange, ready to replay: an input plus scripted back-end responses. |
| **Mock** | A stand-in for a back end that answers from the recordings and can simulate failures. |
| **Prove** | Replay on non-production BizTalk to show the cases describe today's behaviour. |
| **Approval** | The record in `expected/APPROVAL.json`: who approved the expected results and rules, why, and a hash of them. `promote` creates it from a reviewed run; `approve` renews it after a reviewed change. |
| **Sign-off** | The client accepting an interface's evidence (step 5, and go-live in step 9). It's a people decision, recorded in the decisions list, not a command. |
| **Noise** | Fields that change on every run (timestamps, IDs), allowed by a rule with a reason. |
| **Gate** | `check --strict` in CI, for interfaces with `"gate": true`. |
| **Runner** | The machine inside the client network where the BizTalk-side scripts run. |
| **Sink** | A place that collects outputs during a live comparison and sends nothing on. |
| **High-water mark** | The last record a scheduled job handled, carried over at cutover so nothing runs twice. |
