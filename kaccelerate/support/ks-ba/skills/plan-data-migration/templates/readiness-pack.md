---
template: readiness-pack
type: migration
title: Migration readiness pack
best_for: most migrations - what loads in which order, what fires on load and must be switched off, the predicted failures from the mappings' counts, the pre-load checklist, reconciliation and rollback, and the register of choices not yet approved
format: Markdown (artifacts/migration/MIG-nnn-<name>.md); optional Excel workbook of the checklist and register
recommended: true
---
# Migration readiness pack

The plan-data-migration skill's own **Output sections**, unchanged. Front-matter adds `template: readiness-pack`
and `review: draft`.

## Sections, in order

1. **Title and scope** – `# Data migration: <name>` and a scope line (the MAPs it is built from, the target, the volumes or "not known").
2. **Binding data rules** – the guide's §6 rules and the project's own, each "proposed" until a source confirms it.
3. **Load order** – `# | Entity | Key / operation | Depends on | Notes`.
4. **What fires on load** – `Automation | Fires when | Switch off? | How | Who restores it`.
5. **Predicted failures** – the four groups (expected to pass · predicted to fail · fails if a rule is on · link
   later), each with numbers as measured and what they were measured on.
6. **Pre-load checklist** – `# | Check | Done by (role) | Evidence`, all unticked.
7. **Reconciliation and rollback** – counts per entity, sampled field checks, the follow-up list, the rollback
   plan.
8. **Not approved register** – `# | Choice | Where it applies | Source or "not known" | Owner`.
9. **Not verified** · **Change log**.

## Worked fragment (invented)

```markdown
| Automation | Fires when | Switch off? | How | Who restores it |
|---|---|---|---|---|
| Licence-issued email | a licence is created with status Active | yes | disable the email rule for the load user | the Ministry's system administrator |
```
