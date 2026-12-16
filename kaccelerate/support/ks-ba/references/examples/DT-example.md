---
id: DT-001
type: decision-table
title: Documents required for a claim
owner: ba
status: current
derived_from:
  - { id: REQ-003, version: <ks-trace version artifacts/requirements/REQ-003-….md> }
  - { id: REQ-005, version: <…> }
---
# Documents required for a claim

**Conditions:** claim type (motor, home, travel) × amount band (under 1,000; 1,000–10,000; over 10,000).
**Outcomes:** police report, repair estimate, adjuster review. 9 combinations; checked with
`decision_table.py`: complete, no overlaps.

| Rule | Claim type | Amount band | Police report | Repair estimate | Adjuster review |
|---|---|---|---|---|---|
| D1 | motor | under 1,000 or 1,000–10,000 | required | required | — |
| D1b | motor | over 10,000 | required | required | required |
| D2 | home | under 1,000 or 1,000–10,000 | — | required | — |
| D3 | home or travel | over 10,000 | — | — | required |
| D4 | travel | under 1,000 or 1,000–10,000 | — | — | — |

**Found and fixed:** the first draft had one motor row for every amount, so motor claims over 10,000 lost
their adjuster review (REQ-005). D1 is now split into D1 and D1b.

```csv
# values claim_type: motor | home | travel
# values amount_band: under-1000 | 1000-10000 | over-10000
rule,claim_type,amount_band,then:police_report,then:repair_estimate,then:adjuster_review
D1,motor,under-1000|1000-10000,required,required,-
D1b,motor,over-10000,required,required,required
D2,home,under-1000|1000-10000,-,required,-
D3,home|travel,over-10000,-,-,required
D4,travel,under-1000|1000-10000,-,-,-
```

## Acceptance hints

| Rule | Given / When / Then |
|---|---|
| D1 | Given a motor claim of 2,500, when it is submitted without a police report, then it is held with "Add the police report". |
| D1b | Given a motor claim of 12,000, when it is submitted with both documents, then it goes to an adjuster. |
| D2 | Given a home claim of 800, when it is submitted without a repair estimate, then it is held. |
| D3 | Given a travel claim of 15,000, when it is submitted, then it goes to an adjuster. |
| D4 | Given a travel claim of 300, when it is submitted with no documents, then it is accepted. |
