---
template: field-mapping-sheet
type: mapping
title: Field mapping and fit-gap sheet
best_for: most source-to-target mappings - hops and keys, verified facts from the counts-only profile, one row per target field with fill, fails and a decision, meaning conflicts, prioritised fixes and the decisions needed
format: Markdown (artifacts/data-mapping/MAP-nnn-<source>-to-<target>.md), plus .fields.csv over about 80 fields; optional Excel workbook
recommended: true
---
# Field mapping and fit-gap sheet

The map-data skill's own **Output sections**, unchanged: the house example is
`tools/kaccelerate/ks-ba/references/examples/MAP-example.md`. Front-matter adds `template: field-mapping-sheet`
and `review: draft`.

## Sections, in order

1. **Title and scope** – `# <Source> → <Target>` and a scope line (what was profiled, on how many rows; counts only).
2. **Hops and keys** – `# | Station | Join key to the next`.
3. **Verified facts** – `Fact | Number | How measured`.
4. **Field table** – `Target field | Source field | Transform | Required | Type/length | Fill % | Fails | Pattern |
   Decision`.
5. **Meaning conflicts** – `Concept | Source says | … | Target reads | Decision needed`.
6. **Fixes in priority order** – `Priority | Issue | Fix | Where | Fields`.
7. **Decisions needed** – `# | Question | Recommendation | Owner`.
8. **Not verified** · **Change log**.

Workbook (when asked): About, Field table (dropdown on Decision with the six patterns), Facts, Conflicts, Fixes,
Decisions.

## Worked fragment (invented)

```markdown
| Target field | Source field | Transform | Required | Type/length | Fill % | Fails | Pattern | Decision |
|---|---|---|---|---|---|---|---|---|
| licence_type | LIC_CD | code → type | Y | code | 100 | 6 | `AA` | keep the code, add the label (1); `ZZ` → decision D1 |
```
