---
template: madr
type: adr
title: MADR (context, options, decision, consequences)
best_for: most decisions - real options compared with pros and cons, about a page
format: Markdown specs/adr/ADR-nnn-<slug>.md
recommended: true
---
# MADR

The skill's standing template (in SKILL.md). Front-matter: `id`, `type: adr`, `title`, `owner`, `status`,
`decision_status`, `derived_from`, `assumptions`, `template`, and `supersedes` when it replaces one.

## Context
What forces the decision: requirements, constraints, client standards (cited). 3–6 lines.

## Options considered
At least two real options, including "do nothing" when realistic; pros and cons each.

## Decision
"We choose X because …"

## Consequences
- Positive
- Negative / risks
- Follow-ups (the skill and artifact each touches)

---
Worked fragment (invented), **Options considered**:

1. **Managed message queue (cloud):** + no brokers to run; + dead-letter built in; − ties the event path to one
   cloud region (REQ-030 residency: allowed, SRC-004).
2. **Self-hosted broker (three-node quorum):** + portable; − the client's operations team has no broker skills
   (ASM-008).
3. **Do nothing (synchronous calls):** + simplest; − a slow partner system blocks claim submission (REQ-018).
