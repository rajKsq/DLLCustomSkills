---
template: arc42
type: architecture
title: arc42 architecture documentation
best_for: long-lived products or clients that standardise on arc42 - all twelve sections, with the spine as section 4 and 8
format: Markdown specs/architecture/ARCH-nnn-arc42.md, plus the decision spine and the C4 views it references
recommended: false
---
# arc42

The arc42 template's twelve sections. The decision spine and C4 view files are still written (builders and the
architecture checks read them); arc42 sections 3, 4, 5, 8 and 9 link or embed them instead of repeating them.
Sections that don't apply say so in one line.

## 1. Introduction and goals
Requirements overview (BRD capability IDs), the top 3–5 quality goals, stakeholders (roles).

## 2. Constraints
Technical, organisational and regulatory constraints, each cited (`SRC-…`, client standards).

## 3. Context and scope
Business and technical context: the C4 context view; external interfaces table.

## 4. Solution strategy
The paradigm and the load-bearing decisions: link the spine's Paradigm and key `AD-n`.

## 5. Building block view
Level 1: the C4 container view and table. Level 2 only for containers that need it.

## 6. Runtime view
2–4 key scenarios as Mermaid sequence diagrams (the riskiest flows, not every flow).

## 7. Deployment view
Environments and hosting; link the deployment view per environment if written.

## 8. Cross-cutting concepts
The spine's Conventions and the cross-cutting `AD-n` (auth, errors, logging, IDs and dates, eventing).

## 9. Architecture decisions
Index of ADRs: ID, title, decision status.

## 10. Quality requirements
Quality tree and scenarios: per NFR REQ, a stimulus, response and measure.

## 11. Risks and technical debt
Each with impact and mitigation; `ASM-…` links.

## 12. Glossary
Link `artifacts/glossary.md`; add only technical terms it lacks.

---
Worked fragment (invented), **10. Quality requirements**:

| ID | Quality | Scenario (stimulus → response) | Measure | REQ |
|---|---|---|---|---|
| QS-1 | Performance | 500 dealers search availability at 08:00 Monday → results return | p95 < 2 s | REQ-031 |
| QS-2 | Recoverability | the primary database node fails → service resumes on the replica | < 5 min, no confirmed booking lost | REQ-033 |
