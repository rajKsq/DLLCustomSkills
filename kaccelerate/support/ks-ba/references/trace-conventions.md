# Trace conventions: IDs, front-matter, where files go

This is the single source, kept in `ks-core`, and follows `specs/00-conventions.md` §3. The plugin build copies it into every plugin. Every skill that writes a project artifact follows it.

## 1. IDs

| Artifact | ID | Folder in the master repo | File name |
|---|---|---|---|
| Raw input | `SRC-nnn` | `docs/raw/` | `SRC-007-workshop-transcript.vtt` + `SRC-007-workshop-transcript.meta.yaml` |
| Requirement | `REQ-nnn` | `artifacts/requirements/` | `REQ-014-claim-submission-window.md` |
| Persona | `PER-nnn` | `artifacts/personas/` | `PER-001-claims-handler.md` |
| Journey | `JRN-nnn` | `artifacts/journeys/` | `JRN-002-submit-claim.html` |
| Process map | `PRC-nnn` | `artifacts/processes/` | `PRC-003-claim-triage.html` |
| UX flow / screen | `UX-nnn` | `artifacts/ux/` | `UX-007-claim-form.md` |
| UI design (screens on the design system) | `UX-nnn` (`kind: design`) | `artifacts/ux/designs/UX-nnn-<slug>/` | `index.html` + `UX-012.md` (the design-screens skill; saved for review) |
| Assumption | `ASM-nnn` | sections inside `artifacts/assumptions.md` | — |
| Client decision / dependency | `DEC-nnn` / `DEP-nnn` | records in `docs/client-register/register.json` (the track-decisions skill allocates them) | — |
| Data mapping | `MAP-nnn` | `artifacts/data-mapping/` | `MAP-001-legacy-export-to-claim.md` (+ `.fields.csv` when large) |
| Data migration plan | `MIG-nnn` | `artifacts/migration/` | `MIG-001-claims-cutover.md` |
| Rules catalogue | `RUL-nnn` | `artifacts/rules/` | `RUL-001-claim-form.md` |
| Decision table | `DT-nnn` | `artifacts/decision-tables/` | `DT-001-required-documents.md` |
| Report spec | `RPT-nnn` | `artifacts/reports/` | `RPT-001-weekly-claims-ageing.md` |
| State model | `STA-nnn` | `artifacts/states/` | `STA-001-claim.md` |
| Capability matrix | `CAP-nnn` | `artifacts/capability-matrix/` | `CAP-001-claims-platform.md` + `CAP-001-claims-platform.xlsx` (its Excel companion) |
| Permission matrix | `PRM-nnn` | `artifacts/permissions/` | `PRM-001-claims-portal.md` + `PRM-001-claims-portal.xlsx` (its Excel companion) |
| User guide | `UG-nnn` | `artifacts/user-guides/` | `UG-001-claims-handler.md` (one per persona; a `.docx` copy offered) |
| Clickable prototype | `PRT-nnn` | `artifacts/prototypes/` | `PRT-001-claim-filing/index.html` (a folder: the pages and their assets; front-matter in `index.html`'s leading comment) |
| Architecture | `ARCH-nnn` | `specs/architecture/` | `ARCH-003-container-view.md` |
| ADR | `ADR-nnn` | `specs/adr/` | `ADR-012-event-bus.md` |
| Technical document | `TECH-nnn` | `specs/technical/` | `TECH-001-claims-intake-service.md` |
| Data-model entity | `DM-<Entity>` | `specs/data-model/` | `DM-Claim.md` |
| API operation | `API-<operationId>` | `specs/contracts/` | inside `claims.openapi.yaml` as `x-trace` |
| Whole documents | `BRD`, `GLOSSARY`, `ASSUMPTIONS` (`type: document`) | `artifacts/brd/BRD.md`, `artifacts/glossary.md`, `artifacts/assumptions.md` | — |
| As-is → to-be gap analysis | `GAP` (`type: document`, owner `ba`) | `artifacts/processes/GAP.md` | — |
| Product documents | `BRIEF`, `PRFAQ`, `PRD` (`type: document`, owner `pm`) | `artifacts/product/BRIEF.md`, `artifacts/product/PRFAQ.md`, `artifacts/product/PRD.md` | — |
| Story | Jira key, e.g. `CLM-123` | **Jira only.** Never a file. | — |

- **Allocate** every numbered ID with `ks-trace next-id <PREFIX>` (e.g. `ks-trace next-id REQ` → `REQ-017`). Never guess a number, and never reuse one.
- **`DM-` and `API-` IDs are names:** `DM-` + PascalCase entity; `API-` + the OpenAPI `operationId`.

## 2. Front-matter

**Markdown** artifacts start with:

```yaml
---
id: REQ-014
type: requirement   # source | requirement | persona | journey | process | ux | assumption
                    # | mapping | migration | rules | decision-table | report | state-model
                    # | architecture | adr | data-model | api | document
                    # | capability-matrix | permission-matrix | user-guide | technical-document | prototype
title: Claim submission window
owner: ba           # who approves changes: ba | pm (the PO) | solution-architect | ux-designer | qa (the FDE)
status: current     # NEVER edit this field. Tooling manages it.
derived_from:       # what this artifact was built from, and which version of it
  - { id: SRC-004, version: 9b1c0e7d55aa }
assumptions: [ASM-009]   # optional
template: lean-brd    # optional: the template it follows (templates.md); kept when it's updated
---
```

**Template.** `template: <id>` names the layout the artifact was built to: a skill's built-in template (`lean-brd`) or a project sample (`sample:examples/brd/house-brd.docx`). An API contract, which has no front-matter, records it as a top-level `x-template: <id>` key in its YAML (beside `openapi:` or `asyncapi:`). An update keeps it unless the person asks to switch; an artifact without one counts as built to its skill's recommended template. The project's choice per artifact type is in `docs/templates.yaml` (`brd: {template: lean-brd, chosen_on: 2026-12-03, by: po}`), written only by `templates.py save` and saved with the artifact; skills read it to skip asking again (`templates.md`).

**Showing an owner to a person:** the stored `owner` keeps its value (the tooling and the platform read it), but what a person sees names today's two project roles: `ba` and `pm` are the **PO**; `solution-architect`, `ux-designer`, `qa` and `tech-lead` are the **FDE**. Map it only when you show it (previews, tables, summaries); never rewrite the field.

**HTML** artifacts (journeys, process maps) put the same YAML inside a **leading comment**, so the page still renders cleanly:

```html
<!--
---
id: JRN-002
type: journey
title: Submit a claim (to-be)
owner: ba
status: current
derived_from:
  - { id: REQ-014, version: 7f3a9c1e02b4 }
---
-->
<!doctype html>
...
```

**Binary sources** (PDF, DOCX, audio) get a sidecar `<same name>.meta.yaml` (plain YAML, no `---` fences):

```yaml
id: SRC-004
type: source
title: Claim form (client-issued)
owner: ba
kind: form            # rfp | sow | transcript | form | email | other
issued_by: client     # client | ksquare
received_at: 2026-03-12
```

**Text sources** (`.md`, `.vtt`, `.txt`) also use a sidecar, so the original file stays untouched.

**Searchable text copies.** A `.pdf`, `.docx`, `.pptx` or `.xlsx` source also gets `SRC-nnn-<slug>.txt.md` beside it at intake: its extracted text, with an outline at the top and a `<!-- page 12 -->` (or `<!-- slide 3 -->`, `<!-- sheet 2: Fees -->`) marker where each page starts, so the source can be searched and read a few pages at a time. The copy is **derived from the SRC, not a new artifact**: no ID of its own, no front-matter, never in a `derived_from`, and never cited (cite the SRC and its pages). The SRC's sidecar lists it:

```yaml
id: SRC-011
type: source
title: Claims portal RFP (client-issued)
owner: ba
kind: rfp
issued_by: client
received_at: 2026-03-20
text: SRC-011-claims-portal-rfp.txt.md   # the searchable copy; regenerate it if the source file is replaced
```

**Transcript triage notes.** A transcript source also gets `SRC-nnn-<slug>.triage.md` beside it (the triage-transcript skill): what in the call matters, sorted into requirements and rules, decisions, assumptions, later phase, won't happen and open questions, each item numbered `T1`, `T2`, … with its timestamp. Like a text copy, it is **derived from the SRC**: no ID, no front-matter, never in a `derived_from`, never cited (cite the SRC and the timestamp). The sidecar lists it, and the PO's review of it:

```yaml
triage: SRC-012-scope-call.triage.md
triage_review: pending   # pending | approved: set to approved only on the PO's word
```

**Phase.** A requirement may carry `phase: 2` in its front-matter: wanted, but for a later delivery phase (a number, as in the project's phases and the `<n> - <Name>` milestones). No `phase` means the current phase, which is `current_phase` in `.ks/project.yaml` (a lead sets it; no setting: 1). Stories wait for a requirement's phase. Two more values: `phase: out` (ruled out of scope) and `phase: tbd` (no source places it yet: an open assumption with `needs_decision: true` asks which phase). Neither gets a story or an issue. `phase_from` says where the phase came from (`SOW module 3`, `SRC-012 00:44:50`).

**Superseded sources and artifacts.** When a newer document replaces an older one (a revised SOW, a spec that dropped a platform), add one line to the **old** one's front-matter or sidecar: `superseded_by: SRC-014` (the ID of what replaces it). This is the one status-like field a person sets; `status` stays the tooling's. The old file stays for the record. From then on: **never draw content from a superseded source or artifact** (use the one it names), say so when someone asks about it, and `ks-trace validate` warns about every artifact still built from it so each can be checked against the replacement. A person may say it in plain words ("the March SOW replaces the January one"): set the field for them and save.

## 3. Versions

- A version is a 12-character hash of the artifact body. **Never compute it yourself:** run `ks-trace version <file>`.
- `derived_from` records the version of each upstream artifact **at the time you used it.** Get it with `ks-trace version` on the upstream file, or from `ks-trace list --json`.
- When you update an artifact because its inputs changed, refresh its `derived_from` versions too.

### Documents stay in step (no stale artifacts)

When an upstream changes, everything built on it is stale until it is updated or its owner confirms it isn't affected.

1. **Automatic impact check.** After you edit a traced artifact in a master repo or an existing product's own repo, ks-core's hook lists everything built on it (generated companions first, with their rebuild command; then each artifact with its path and owner). Act on that list yourself in the same task. Never ask the person to run a check or a command. Use the check-impact skill when a change needs a closer look.
2. **For each listed artifact:** generated: rebuild it with the command given (edit its source, never the output); affected: update it; not affected: rebaseline it with a reason (the rebaseline skill). The reason goes into the save's trailers and the rebaseline log.
3. **Respect ownership.** An artifact whose `owner` is another role than the person's is flagged to that owner in your summary, not edited.
4. **Before saving,** the commit gate notes any document the save leaves stale (a note, never a block), and the repo's CI lists stale links with their owners on every change (`ks-trace-lite stale --ci`, warnings only).
5. Tell the person in one line what you updated, rebuilt, rebaselined or flagged.

**`.ks/drift.json`** (optional, for projects with their own generators), every key optional:

```json
{"scan": ["docs/testing"],
 "fixed_ids": {"artifacts/brd/BRD.md": "BRD"},
 "generated": {"MASTER-SPEC": "python3 tools/master_spec.py"},
 "untraced": [["specs/data-model/", "python3 tools/erd.py --pdf"]],
 "log": "docs/reviews/rebaseline-log.md"}
```

`scan`: more folders holding traced artifacts (besides `docs/raw`, `artifacts`, `specs`; in an existing product's repo, `docs/`). `fixed_ids`: an ID for a source written without front-matter (BRD, GLOSSARY, ASSUMPTIONS and GAP are known already). `generated`: artifacts rebuilt by a command, never edited. `untraced`: a path prefix and the command that rebuilds an untraced output (a diagram, a PDF) when a file there changes. `log`: where rebaselines are logged (default `docs/reviews/rebaseline-log.md`: date, document, the sources that moved, who and why).

## 4. Commands

| Command | Use |
|---|---|
| `ks-trace next-id PREFIX [--root DIR]` | Allocate the next ID |
| `ks-trace version FILE` | Version of a file (or of each operation in an OpenAPI file) |
| `ks-trace list [--type T] [--json]` | All artifacts with IDs, types, versions, paths |
| `ks-trace impacted ID [--depth N] [--json]` | What is built on this artifact (downstream) |
| `ks-trace drift [--json]` | Artifacts whose `derived_from` versions are out of date |
| `ks-trace validate [--json] [PATHS…]` | Check front-matter, IDs, links, `x-trace`. **Run before saving.** Exit 1 = fix errors first. |
| `ks-trace render` | Render Markdown artifacts marked `render: html` (e.g. the BRD) to HTML |
| `python3 .ks/bin/ks-sync pull` | Get the team's latest (runs automatically at session start) |
| `python3 .ks/bin/ks-sync pending` | What a save would include, with trace IDs: shown to the person before they confirm |
| `python3 .ks/bin/ks-sync push "<type>: <summary> [IDs]" [--only <folder/> …]` | Save and share. Data-model and contract changes automatically become a proposal for the FDE who owns the architecture to approve. `--only` saves just those folders (skills that save without asking always use it; `learnings/` only this way). |
| `python3 .ks/bin/ks-trace-lite next-id PREFIX` / `version FILE` | The same IDs and versions as `ks-trace`, for sessions without it (Claude Code on the web) |
| `python3 .ks/bin/ks-trace-lite stale [--json] [--ci] [--strict]` / `impact FILE\|ID` | Stale links with their owners (CI: warnings and a job summary; `--strict` exits 1), and everything built on an artifact; needs nothing installed |
| ks-core's `scripts/ks_trace_lite.py --root DIR next-id\|version\|rebaseline …` | The same, plus `rebaseline`, on files written to a scratch folder: Cowork in the cloud (`save-to-master.md` §1) |

`ks-trace` defaults `--root` to the current repo. In an app repo, the master repo is a read-only copy in `.ks/master/`: read from it, never write to it.

**No `ks-trace` on this machine** (`command -v ks-trace` finds nothing, as in Claude Code on the web): allocate IDs and get versions with `python3 .ks/bin/ks-trace-lite`, never by hand. `impact` and `stale` stand in for `impacted` and `drift`; `validate` and `list` aren't available then: read the front-matter of the files you need instead, and say once that the repo checks the files when they are saved. In Cowork in the cloud there's no repo folder either: `save-to-master.md` §1 says how to get IDs and versions there.

## 5. Finishing a task

1. `ks-trace validate`, and fix any errors.
2. Show what will be saved and get the person's yes (a skill that saves by design shows the list and saves only its own folders), then save with `python3 .ks/bin/ks-sync push "<type>: <summary> [IDs]"`, where type is one of `ba`, `arch`, `ux`, `delivery`. The steps, and what to tell the person afterwards, are in `save-to-master.md`.
3. Tell the user in plain words what changed. To the PO: "Saved for the team ✓" (or the message `ks-sync` prints). No Git terms.
