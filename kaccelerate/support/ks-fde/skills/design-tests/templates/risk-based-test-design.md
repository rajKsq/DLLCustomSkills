---
template: risk-based-test-design
type: test-plan
title: Risk-based test design (system, epic or release)
best_for: the delivery team's own plan - risks scored, P0-P3 scenarios at the right level, NFR evidence and gates, scaled to the mode
format: Markdown in the app repo's docs/testing/ (test-design-system.md, test-design-<EPIC>.md or test-plan-<release>.md)
recommended: true
---
# Risk-based test design

The skill's standing output (§6 of SKILL.md), by mode.

## System and epic designs
1. **Summary:** scope, top risks, the gate.
2. **Not in scope:** each exclusion, why, where its risk is covered.
3. **Testability** (system mode): concerns first (controllability, observability, reliability), then what's good.
4. **Risk register** in high / medium / low bands.

   | ID | Category | Description | P | I | Score | Mitigation / owner / date |
   |---|---|---|---|---|---|---|

5. **NFR plan:** each NFR, its threshold or UNKNOWN, the planned evidence.
6. **Coverage plan:** P0, P1, P2, P3 sections.

   | Scenario | Level | REQ / story | Risk | Owner | Notes |
   |---|---|---|---|---|---|

7. **Execution, effort, gates, entry and exit criteria, interworking and regression.**
8. **Assumptions and open questions.**
9. **Handoff:** P0/P1 scenarios proposed as acceptance criteria; what developers build for testability.

## Release plan
Scope and out of scope; traceability (REQ → stories → planned tests, priority); risks and coverage; environments
and test data (synthetic only); entry and exit criteria; roles; schedule.

---
Worked fragment (invented), a P0 coverage row:

| Scenario | Level | REQ / story | Risk | Owner | Notes |
|---|---|---|---|---|---|
| A request raised on day 11 is refused with the window message | API | REQ-022 / SR-14 | R-003 (score 9) | FDE building SR-14 | Also day 10 at 23:59 site time (boundary), public holiday skipped |
