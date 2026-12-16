---
template: uat-plan-for-client
type: test-plan
title: User acceptance test plan for the client
best_for: release mode when the client's business users test and sign off - plain-language scenarios, who tests what, and the acceptance decision
format: Markdown in the app repo's docs/testing/uat-plan-<release>.md
recommended: false
---
# UAT plan for the client

Written for the client's business testers, in their words: no test levels, no tooling names. Scenarios come from
the stories' acceptance criteria and the journeys (`JRN-…`), not from code. The delivery team's own risk-based
design still exists; this plan cites its top risks.

## 1. Purpose and scope
What the release delivers, in business terms; what is not part of this UAT.

## 2. Roles

| Role | Responsibilities | Who (role, not name) |
|---|---|---|
| UAT lead (client) | schedules, triages, signs off | |
| Business testers | run scenarios, record results | |
| Delivery support | fixes, environment, data | |

## 3. Schedule and environment
Dates, the UAT environment's address (placeholder), test accounts per role, synthetic data provided.

## 4. Entry criteria
System testing complete with P0 100 %; known defects listed; testers trained; data loaded.

## 5. Scenarios
One row per business scenario, grouped by journey.

| ID | Journey step | Scenario (plain words) | Steps | Expected result | Tester role | Result | Defect |
|---|---|---|---|---|---|---|---|

Result is one of: pass, fail, blocked, not run.

## 6. Defect handling
How to report, severity in business terms (stops work / workaround exists / cosmetic), turnaround per severity.

## 7. Exit and acceptance criteria
All scenarios run; no open "stops work" defects; agreed workarounds documented.

## 8. Sign-off

| Role | Decision (accept / accept with conditions / reject) | Conditions | Date |
|---|---|---|---|

---
Worked fragment (invented), **5. Scenarios**:

| ID | Journey step | Scenario (plain words) | Steps | Expected result | Tester role | Result | Defect |
|---|---|---|---|---|---|---|---|
| UAT-07 | JRN-002 step 3 | A dealer books a service slot that someone else takes at the same moment | 1. Open the 09:00 slot. 2. Confirm. | "That slot was just taken" and three nearest free slots are offered | Dealer service advisor | | |
