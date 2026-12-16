---
template: wave-plan
type: migration
title: Migration wave plan
best_for: migrations done in several waves (by entity, region, office or customer segment) - each wave's scope, entry and exit criteria, predicted failures and reconciliation, with what stays in the old system between waves
format: Markdown (artifacts/migration/MIG-nnn-<name>.md); optional Excel workbook of the waves and register
recommended: false
---
# Migration wave plan

The readiness pack's analysis split into waves. Each wave is a small, provable move; the plan says what each wave
takes, what must be true before it starts, how it is proved, and how the old and new systems live side by side
until the last wave. Waves come from a source (the SOW, the client's rollout plan) or are **proposed** with an ASM.
Front-matter as the pack, `template: wave-plan`.

## Sections, in order

1. **Title, purpose and the wave strategy** – why waves, the split (by what), and the source or ASM for it.
2. **Waves at a glance** – `Wave | Scope (entities, segment) | Records (from the MAPs, or "not known") | Window |
   Depends on`.
3. **Binding data rules** – once for all waves, as the pack.
4. **Living with two systems** – `Data | Master during the waves | How the other side sees it | Until`; which
   integrations or reports read both.
5. **One section per wave** (`## Wave <n> – <scope>`):
   - **Entry criteria** – `Criterion | Evidence | Owner`.
   - **Load order** and **What fires on load** – as the pack, for this wave's entities.
   - **Predicted failures** – the four groups, for this wave's records.
   - **Reconciliation** – counts and samples for this wave.
   - **Exit criteria** – what proves the wave done, and who signs it off (role).
   - **Rollback** – for this wave alone.
6. **Not approved register** – across waves.
7. **Not verified** · **Change log**.

## Worked fragment (invented)

```markdown
## Wave 2 – Street-trading licences, north office
**Entry criteria**
| Criterion | Evidence | Owner |
|---|---|---|
| Wave 1 exit signed off | sign-off note | the Ministry's licensing manager |
| Street-trading crosswalk complete | MAP-002 XW Status has no unmapped code | ba |
**Exit criteria:** counts match within the follow-up list; 20 sampled licences checked field by field; the north
office works only in the new system from the next morning.
```
