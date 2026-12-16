# BRD outline (lean, functional)

The `lean-brd` template of the write-brd skill (its recommended one). The other BRD templates (`master-spec`,
`consolidated-master-spec`, `functional-spec-ieee`) are in the write-brd skill's `templates/` folder.

Target: ≤ 6 rendered pages. Each section's length guide is in brackets.

```markdown
---
id: BRD
type: document
title: Business requirements – <client / project>
owner: ba
status: current
render: html
template: lean-brd
review: draft          # draft | in-review | approved (ba-artifact-standard.md §6)
derived_from:
  - { id: REQ-001, version: <…> }
  # … every REQ the BRD lists
---
# Business requirements – <client / project>

## 1. Purpose and scope            [½ page]
What problem this solves, for whom, and the business outcome. In scope (bullets). Link to §6 for out of scope.

## 2. Stakeholders and actors      [table]
| Actor | Role in the process | Persona |
|---|---|---|
| Claimant | Submits claims and documents | PER-002 |

## 3. Capabilities                 [one line per capability, grouped; this phase only]
### 3.1 <Capability group>
- <Capability in business words> – REQ-nnn (must|should|could)

## 4. Business rules summary       [bullets]
- <Rule in one line> – REQ-nnn
Detailed data and rules analysis (if any): <MAP-nnn, RUL-nnn, DT-nnn, STA-nnn IDs, one line, no content copied>

## 5. Non-functional requirements  [table]
| Area | Target | REQ |
|---|---|---|
| Performance | Claim submission responds in < 2 s (p95) | REQ-030 |

## 6. Scope by phase (in and out of scope)   [one table, built from the REQs' phase tags]
| Capability | Phase | From |
|---|---|---|
| <capability in business words> | 1 | REQ-014 (SOW module 2) |
| <capability> | 2 | REQ-021, REQ-022 |
| <ruled out, in business words> | Out | SRC-012 (24 Mar call, 00:44:50) |
SOW modules with no requirement yet are listed below the table as gaps.

## 7. Open questions and assumptions
### Open questions       [REQs with `phase: tbd`, open conflicts, discovery coverage gaps]
### Proposed, no source yet   [anything asked for in the BRD with no REQ behind it]
### Contradictions to resolve [what the consistency pass found that the REQs can't settle]
### Open assumptions     [table, from artifacts/assumptions.md where status is open]
| ID | Assumption | Owner |
|---|---|---|
| ASM-010 | Exceptions are approved per claim | ba |

## 8. Terms used          [table: the glossary terms this BRD uses]
| Term | Meaning |
|---|---|
Full list: [glossary](../glossary.md).

## 9. Change log          [table, ba-artifact-standard.md §6]
| Version | Date | Change | By (role) | Sources |
|---|---|---|---|---|
| 0.1 | <date> | First draft from <sources> | ba | SRC-001 |
```

Rules:
- Capabilities are business outcomes, not features or screens.
- Every line in §3–§5 ends with REQ IDs; a line with none goes to §7 "Proposed, no source yet".
- Plain words: short sentences, active voice, the client's own terms; no "shall".
- Updating a BRD edits rows in place: nothing is renumbered, and a new row takes the next free number.
- Journeys and process maps are linked from §3 group headings, e.g. `(journey: JRN-002)`.
