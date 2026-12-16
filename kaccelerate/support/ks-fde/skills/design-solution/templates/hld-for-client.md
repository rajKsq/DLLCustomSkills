---
template: hld-for-client
type: architecture
title: High-level design document for the client
best_for: a client architecture board or procurement that expects one signed HLD document, on top of the spine the team builds from
format: Markdown specs/architecture/ARCH-nnn-hld.md, plus the decision spine and the C4 views it assembles and the architecture diagram page in the chosen layout
recommended: false
---
# High-level design (HLD) for the client

The decision spine and the C4 views are still written exactly as in the standard template: builders and the
architecture checks read them. The HLD is one more ARCH file, written for the client's reviewers, that **embeds
or links** those views and never contradicts them: a decision is stated once (in the spine) and summarised here
with its `AD-n` and `ADR-nnn`.

## 1. Document control
Version, owner role, reviewers, approval status per reviewer role.

## 2. Executive summary
What the solution is, the main choices, the open decisions, in half a page.

## 3. Scope and requirements summary
Capabilities and NFRs in scope (BRD §3 and NFR REQ IDs); out of scope.

## 4. Architecture principles
The org's guidelines that apply (`AG-…`) and any departure with its ADR.

## 5. Context
The C4 context diagram; actors and external systems.

## 6. Solution overview
The container diagram and the container table (purpose, technology, REQs).

## 7. Key design decisions
Table of `AD-n` / `ADR-nnn`: decision, alternatives rejected, status.

## 8. Data
Main entities (`DM-…` links), ownership, classification, retention, residency.

## 9. Integration
Each interface: partner system, direction, style (REST, events, file), contract link, error handling.

## 10. Security
Identity, authorisation, data protection, the threat-model summary (the review-security skill's findings).

## 11. Non-functional design
Per NFR: target (from the REQ) and how the design meets it.

## 12. Deployment and environments
Environments, hosting, the deployment view per environment if written (the design-deployment skill).

## 13. Transition
As-is to to-be, migration, what is retired.

## 14. Risks, assumptions and open decisions
`ASM-…` and proposed ADRs, each with an owner and needed-by date.

## 15. Approvals

---
Worked fragment (invented), **7. Key design decisions**:

| Decision | Summary | Alternatives rejected | Status |
|---|---|---|---|
| AD-2 / ADR-004 | The Booking API alone writes booking state | each channel writing its own | accepted |
| AD-5 / ADR-006 | Partner notifications go out as signed webhooks | partner polling | proposed – client security review due |
