---
template: user-need-statement
type: requirement
title: User need statement
best_for: product-led or agile clients who think in user needs - each requirement as "As a <role>, I need <capability> so that <outcome>" with conditions of satisfaction
format: Markdown, one file per requirement (artifacts/requirements/REQ-nnn-<slug>.md)
recommended: false
---
# User need statement

Same file, ID, front-matter (`priority`, `phase`, `phase_from`, `nfr`, `derived_from`, `assumptions`) and
**Sources** lines as the req-card; the body leads with the user's need instead of a system statement. Still one
feature-level need per file, at the SOW's depth. Front-matter adds `template: user-need-statement`,
`review: draft`, and `persona: PER-nnn` when a persona fits.

## Sections, in order (labelled lines)

1. **Need:** `As a <role in the client's words>, I need <capability> so that <outcome>.` One sentence.
2. **Why it matters:** the pain or goal behind it, cited (the persona's pain, a pain point `PP-n`, a source).
3. **Conditions of satisfaction:** 2–5 bullet points, each testable, covering the rules and limits.
4. **Not included:** what a reader might assume is part of it but isn't (only when a source says so).
5. **Acceptance hints:** Given / When / Then, concrete.
6. **Data:** the business data it reads or changes.
7. **Sources:** as the req-card.
8. **Open conflict:** only when one is open.

NFRs keep the req-card shape (a measurable target), because "As a user I need it fast" can't be tested.

## Worked fragment (invented)

```markdown
**Need:** As an applicant, I need to withdraw my application before it is checked so that a mistaken
application doesn't cost me the fee.
**Why it matters:** Duplicate applications are common and today need a phone call (PP-3; SRC-002 00:21:10).
**Conditions of satisfaction:**
- Withdrawal is offered only while the application is "Submitted".
- The fee is refunded in full.
- The officer's queue no longer shows the application.
**Acceptance hints:** Given an application in "Checking", when the applicant opens it, then no Withdraw action is shown.
**Data:** Application.status, Application.withdrawn_at
**Sources:**
- SRC-002 · kickoff call · 10 Mar 2026, 00:21:10 · said by the Ministry's licensing manager
```
