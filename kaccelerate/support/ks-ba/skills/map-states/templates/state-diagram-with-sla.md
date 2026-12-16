---
template: state-diagram-with-sla
type: state-model
title: State diagram with service levels and escalation
best_for: case-handling and service operations where time matters - each state has an owner queue, a service level, the clock that measures it, what happens on breach and who is told, alongside the diagram
format: Markdown with Mermaid (artifacts/states/STA-nnn-<entity>.md); optional Excel sheet of the SLA table
recommended: false
---
# State diagram with service levels and escalation

The diagram comes first, then one card-like row per state that says who owns the item while it sits there, how
long it may sit, and what happens when that time passes. Built for the operations lead and the reporting team as
much as the builders. Every service level and escalation is cited or an `ASM-`; never a usual-looking number.
Front-matter as the default, `template: state-diagram-with-sla`.

## Sections, in order

1. **Title and purpose**.
2. **Diagram** – Mermaid `stateDiagram-v2`; transitions labelled with their trigger; states that carry a service
   level noted in the label (`Checking (5 wd)`).
3. **States and service levels** – `State | Meaning | Owner queue (role) | Service level | Clock starts | Clock
   pauses when | On breach | Who is told | Source`. "wd" = working days, stated once.
4. **Transitions** – `From | To | Trigger | Guard | Actor | Side effects`, as the default.
5. **Escalation ladder** – for each state with a service level: `Level | After | Action | To (role)`.
6. **Ageing and reporting** – the measures the states make possible (`Measure | Definition | From → to state`),
   for the report spec.
7. **Checks** – the default's four, plus **service level with no breach action** and **clock with no pause rule**
   where a state waits on the customer.
8. **Why is it stuck** · **Open questions** · **Change log**.

## Worked fragment (invented)

```markdown
| State | Meaning | Owner queue | Service level | Clock starts | Clock pauses when | On breach | Who is told | Source |
|---|---|---|---|---|---|---|---|---|
| Checking | an officer is checking completeness | Licensing officers | 5 wd | entering Checking | returned to the applicant | flagged red in the queue | the licensing supervisor | REQ-022; SRC-004 §6.1 |
| Returned | waiting on the applicant | Applicant | 30 days | entering Returned | – | closed as withdrawn (proposed, ASM-014) | applicant, by email | ASM-014 |
```
