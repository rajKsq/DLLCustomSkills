---
template: ieee-829-test-plan
type: test-plan
title: Formal test plan (IEEE 829 / ISO/IEC/IEEE 29119-3 headings)
best_for: clients or regulators who expect a formal, signed test plan document with the standard headings
format: Markdown in the app repo's docs/testing/, same file names as the mode's; exports cleanly to Word or PDF
recommended: false
---
# Formal test plan

The standard's headings, filled from the same analysis the risk-based design does (risk register, P0–P3
coverage, NFR evidence, gates), so nothing is lost; only the shape is formal. Sections that don't apply say
"Not applicable: <why>", never left out silently.

## 1. Test plan identifier and document control
Identifier, version, owner role, approvers and sign-off status.

## 2. Introduction and references
Purpose, the system under test, references (BRD, REQs, ARCH, ADRs, contracts, UX specs) by ID.

## 3. Test items
Components, services and versions under test (from the container view).

## 4. Features to be tested
Each REQ or capability with its priority and the P-level of its scenarios.

## 5. Features not to be tested
Each with why and how its risk is covered.

## 6. Approach
Test levels and types, risk-based prioritisation (the register, by band), automation, NFR evidence.

## 7. Item pass/fail criteria
P0 100 %, P1 ≥ 95 %, NFR thresholds, no open blocker or critical defects.

## 8. Suspension criteria and resumption requirements

## 9. Test deliverables
Plans, scenarios, test cases (the write-test-cases skill), reports, defect log, evidence pack.

## 10. Testing tasks
Task, depends on, owner role.

## 11. Environmental needs
Environments, synthetic test data, accounts, stubs, tools.

## 12. Responsibilities

| Activity | Delivery team | Client |
|---|---|---|

## 13. Staffing and training needs

## 14. Schedule
Milestones tied to the release plan; effort as ranges.

## 15. Risks and contingencies
The risk register (ID, category, description, P, I, score, mitigation, owner, date).

## 16. Approvals
Role, decision, date.

## Appendix A. Traceability matrix

| REQ | Priority | Story | Scenario | Level | Test case |
|---|---|---|---|---|---|

---
Worked fragment (invented), **8. Suspension criteria and resumption requirements**:

Suspend system testing when the test environment is unavailable for more than four working hours, or when more
than three P0 scenarios fail on the same build. Resume when the environment passes its smoke suite and the
failing P0 defects are fixed and re-verified on a new build.
