---
template: migration-runbook
type: migration
title: Cutover runbook
best_for: a migration that runs in a fixed cutover window - the readiness pack's content turned into a timed, step-by-step runbook with owners, durations, go/no-go checkpoints and rollback triggers, ready for a rehearsal
format: Markdown (artifacts/migration/MIG-nnn-<name>.md) + Excel workbook of the runbook steps for the cutover call
recommended: false
---
# Cutover runbook

The same analysis as the readiness pack (binding rules, load order, what fires, predicted failures), arranged as
the sequence people follow on the night. It is still a **plan**: nothing here is run by Claude. Times are relative
(`T-2d`, `T-0 +01:30`) unless a source gives the window. Durations and owners come from a source or are "not
known"; never estimated as if agreed. Front-matter as the pack, `template: migration-runbook`.

## Sections, in order

1. **Title, purpose and the window** – what moves, the cutover window (or "not set"), the decision makers (roles).
2. **Roles on the call** – `Role | Responsible for | Backup`.
3. **Readiness summary** – the readiness pack's predicted failures and not-approved register, one line each,
   linking the detail sections below.
4. **Runbook** – one table, in order:
   `Step | When | Action | Owner (role) | Duration | Depends on | Done when (evidence) | If it fails`.
   Phases as sub-headings: Before (T-minus: freeze, snapshot, switch-offs, reference data), Load (per load-order
   entity), Verify (reconciliation), Switch on, Hand over.
5. **Go / no-go checkpoints** – `Checkpoint | At step | Go when | Decided by (role)`.
6. **Rollback** – triggers (`Trigger | Detected by | Decision by`), the rollback steps (from the snapshot), the
   latest time it can start.
7. **Reconciliation** – counts per entity, sampled field checks, the follow-up list's owner.
8. **Binding data rules** · **What fires on load** · **Load order** · **Not approved register** – as the pack.
9. **Rehearsal log** – `Rehearsal | Date | Steps run | Issues | Changes made` (empty until one is run).
10. **Not verified** · **Change log**.

## Worked fragment (invented)

```markdown
| Step | When | Action | Owner | Duration | Depends on | Done when | If it fails |
|---|---|---|---|---|---|---|---|
| B4 | T-0 −00:30 | Disable the licence-issued email rule for the load user | the Ministry's system administrator | not known | B3 | a test record sends no email | stop: no-go at G1 |
| L2 | T-0 +00:45 | Load licences (upsert on legacy_ref) | migration engineer | not known | L1 | counts logged | follow-up list; continue if < agreed threshold (ASM-031) |
```
