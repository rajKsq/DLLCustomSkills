---
template: layered-process-spec
type: process
title: Layered process spec (step by step, as-is beside to-be)
best_for: complex, document-heavy processes the client validates step by step - each stage of the process is one block with as-is, observations, pain points, to-be, requirement candidates, rules and open items, labelled so the client can accept our analysis separately from its own record
format: Markdown, one PRC file per process holding both states (artifacts/processes/PRC-nnn-<slug>.md) + GAP.md; optional HTML view as-is-to-be.html
recommended: false
---
# Layered process spec

Instead of separate as-is and to-be files, one PRC per process walks it **stage by stage**, and each stage shows how
it runs today and how it will run, side by side with the evidence. GAP.md is still written (its rows cite the stage
blocks), so the backlog and the architecture read the same gap table as with the default template.

Front-matter: `id: PRC-nnn`, `type: process`, `title: <process> (as-is and to-be)`, `owner: ba`,
`status: current`, no `state` (the file holds both), `template: layered-process-spec`, `review: draft`, `derived_from`,
`assumptions`.

## Sections, in order

1. **How to read this document** – the labels, kept on every block:

| Label | Means |
|---|---|
| AS-IS | the client's own process record (maps, SOPs, calls), cited |
| CLIENT NOTE | the client's own words: a clarification, definition or figure; not graded as a problem |
| PAIN POINT | a problem the client itself flagged, quoted with its source |
| OBSERVATION | our analysis, not stated by the client; accept or reject it separately |
| TIMING | a processing time, service level or deadline the source states |
| TO-BE | the target, agreed (SOW, REQ) or proposed (ASM) |
| OPEN | a question the sources don't answer |

2. **Sources** – `SRC | Document | Issued by | Pages or timestamps used`.
3. **Roles, systems and vocabulary** – three short tables (`Role | Does`, `System | Used for`, `Term | Meaning`).
4. **The process, stage by stage** – one block per stage, in order (`## Stage <n> – <name>`); variants and
   branches as `## Stage <n>A – <name> (variant)`. Each block, in this order:
   - **Entry and exit:** what starts the stage, what ends it, the decision points ("three-way fork at step 3.7").
   - **AS-IS:** numbered steps `<n.m> <actor> <action> (<system>)`, each cited; decision rules stated exactly.
   - **CLIENT NOTE / TIMING** lines where the source has them.
   - **PAIN POINTS:** `PP | Pain point (client's words) | Impact | Severity | Source`.
   - **OBSERVATION** lines.
   - **TO-BE:** numbered steps; "(proposed, ASM-nnn)" where the inputs are silent; **Changes from as-is** in one line
     each, naming the PP answered and the gap row (`G-n`).
   - **Requirement candidates:** an existing REQ, or "new:" plus one testable sentence.
   - **Rules at this stage:** `Rule | Applies when | Source` (exact dates, amounts, conditions).
   - **OPEN:** `Question | Owner (role) | Needed by`.
5. **Flow overview** – one Mermaid `flowchart` per state (as-is, to-be), stages as nodes (≤ 15), lanes by role.
6. **Pain-point register** – every PP across stages: `PP | Stage | Pain point | Severity | Answered by (G-n) or
   out of scope`.
7. **Open questions register** – every OPEN across stages, owner and date.
8. **Change log**.

## Worked fragment (invented)

```markdown
## Stage 2 – Initial triage
**Entry:** a new notice arrives in the shared inbox · **Exit:** the notice is routed to a team or escalated
### AS-IS
- **2.1** Intake clerk opens the notice from the inbox (Mail) – SRC-004 p. 4
- **2.2** Intake clerk keys the notice into the case system (CaseSys) – SRC-004 p. 5
> TIMING: same day for urgent notices, 2 working days otherwise (SRC-004 p. 5)
> CLIENT NOTE: "Only notices from the two partner agencies go to the holding queue" (SRC-004 p. 5)
| PP | Pain point | Impact | Severity | Source |
|---|---|---|---|---|
| PP-6 | "Notices are keyed twice when they come by post" | duplicate cases | high | SRC-004 p. 6 |
> OBSERVATION: the routing rule has a fallback the two map versions disagree on (p. 4 vs p. 5).
### TO-BE
- **2.1** The portal captures the notice and routes it by the partner-agency rule (G-5, answers PP-6)
**Requirement candidates:** new: Notices are captured once and routed automatically by source agency
> OPEN: Is the uncertain-case fallback the supervisor or the general queue? – the Agency's intake manager, before design
```
