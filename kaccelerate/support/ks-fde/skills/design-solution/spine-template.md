---
id: ARCH-nnn
type: architecture
title: Decision spine
owner: solution-architect
status: current
derived_from:
  - { id: REQ-001, version: <ks-trace version> }
assumptions: []
---
<!-- Template guide: act on these comments, then delete every one. Keep only the sections this project
needs; no empty headings. Decisions, not rationale: the why lives in the ADRs. Shape goes in diagrams. -->

## Paradigm

<!-- Name the pattern (layered, hexagonal, modular monolith, event-driven, pipes and filters…) and map its
layers to containers or folders. One short paragraph or a table. -->

## Decisions

<!-- The heart of the spine: calls a builder can't read off compliant code. One block per decision, ids
ascending and never reused. Binds = what it governs (containers, DM entities, API operations, REQs, or "all").
Prevents = the divergence it stops. Rule = what every builder must do, checkable in a review. Trace = the REQs
it serves plus the ADR that made the call, or "adopted: <source>" when the client or existing code already
settled it, or the ASM it rests on. Include a dependency-direction diagram (who may call whom): it is a rule. -->

### AD-1 – <decision>

- **Binds:** <containers, entities, operations, or all>
- **Prevents:** <the divergence>
- **Rule:** <the constraint>
- **Trace:** <REQ-…, ADR-… | adopted: SRC-… | ASM-…>

## Conventions

<!-- Defaults where separately built parts would drift. Cut rows that don't apply; add rows the project needs. -->

| Concern | Convention |
|---|---|
| Naming: entities, operations, files, events | |
| IDs, dates, money, time zones | |
| Errors: shape and codes | |
| Auth: who calls whom, how it is checked | |
| Logging, audit and PII in logs | |
| Config and secrets | |

## Stack

<!-- Seed only: name and version, verified current when written. The code owns it once it exists. -->

| Name | Version |
|---|---|
| | |

## Capability map

<!-- Each requirement: where it lives and what governs it. The validate-architecture skill checks this. -->

| REQ | Lives in | Governed by |
|---|---|---|
| | | |

## Deferred

<!-- What this spine deliberately doesn't decide, each with why it can wait, including whole dimensions
(deployment and environments, operations) that a later decision owns. -->
