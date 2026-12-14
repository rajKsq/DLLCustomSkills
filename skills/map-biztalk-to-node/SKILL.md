---
name: map-biztalk-to-node
description: The pattern-mapping reference (step 6) - which Node.js pattern builds each BizTalk part (orchestrations, ports, maps, correlation, pipelines, rules) and the decisions raised. Use when designing in Node.js.
---

# BizTalk part → Node.js pattern

This is the approach's **pattern-mapping reference**: the step 6 table packaged as a skill, and extended to every BizTalk part. The table is in **`tools/bt2node/docs/node-patterns.md`**. It includes libraries, the testability hooks each service needs, and the trade-offs.

The target design itself is owned by the KAccelerate skills:
- `design-solution`
- `write-adr`
- `design-deployment`
- `review-security`
- `set-up-pipeline`

This skill tells them which pattern applies to which BizTalk part, and which decisions those patterns raise.

## What good looks like

- **The patterns this interface uses**, recorded in NOTES under "Patterns". For each BizTalk part in `facts.md` (each orchestration, port, map, pipeline, correlation set and rule), give the Node.js pattern from the table and anything unusual.
- **Decisions raised**, as ADR inputs in `handoff.md` for `write-adr`, with options and a recommendation. Common ones:
  - storage for the outbox
  - SOAP callers: keep SOAP or move them
  - maps: SaxonJS (licence) or TypeScript
  - SAP connectivity
  - retry and backoff
  - ordering with Service Bus sessions
  - atomic scope or compensation redesign
- **Testability requirements** for whoever builds the service:
  - an injectable clock
  - configurable outbound endpoints (so the replay mock can stand in)
  - an entry point per trigger kind
  - correlation IDs
  - idempotency keys

## How

1. Read `facts.md` and the inventory signals for the interface.
2. Match each part to the table. Where the table doesn't fit, or the client prefers otherwise, write the options as an ADR input instead of improvising.
3. After the pilot, update `tools/bt2node/docs/node-patterns.md` with what the team learned. It's meant to change. Then add the lesson to `migration/LEARNINGS.md`.

## When something is off

- **A behaviour has no clean pattern** (an atomic scope across systems, compensation with no inverse operation): describe it, give options with trade-offs, and let the client decide.
- **The SaxonJS licence is refused:** maps move to TypeScript, or to a Saxon-HE (Java) sidecar. That's an ADR.

## Finish

Report:
- the patterns per part
- the decisions raised, and where they went
- the testability requirements

Offer next: "Shall I start the parity loop once the service is built?" (`check-parity`).
