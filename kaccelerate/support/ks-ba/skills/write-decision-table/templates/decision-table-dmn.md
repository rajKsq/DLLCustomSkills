---
template: decision-table-dmn
type: decision-table
title: Decision table (DMN-style, unique hit)
best_for: most rules with three or more interacting conditions - condition columns, outcome columns, one row per rule, checked by the script for gaps, overlaps and unreachable rows
format: Markdown with a checked CSV block (artifacts/decision-tables/DT-nnn-<name>.md)
recommended: true
---
# Decision table (DMN-style)

The write-decision-table skill's own layout, unchanged: the house example is
`tools/kaccelerate/ks-ba/references/examples/DT-example.md`. In DMN terms it is a **unique** hit-policy table:
every combination matches exactly one row, which is what the script checks. Front-matter adds
`template: decision-table-dmn` and `review: draft`.

## Sections, in order

1. **Title and purpose** – the decision in one question ("Which documents does a claim need?").
2. **Conditions and outcomes** – the conditions with their full value lists, the outcomes, the number of
   combinations, and "Hit policy: unique – checked with decision_table.py".
3. **The table** – `Rule | <condition> … | <outcome> …`; a cell is a value, values joined by "or", or "any".
4. **Found and fixed** – what the check found and how each was resolved.
5. **The CSV block** – the same table as the script reads it (`# values` lines, then `rule,<cond>…,then:<out>…`).
6. **Acceptance hints** – `Rule | Given / When / Then`, concrete.
7. **Assumptions** – the ASMs behind any default row or unsourced value.
8. **Change log**.

## Worked fragment (invented)

```csv
# values licence_type: food | street | general
# values premises: fixed | mobile
rule,licence_type,premises,then:hygiene_cert,then:site_inspection
L1,food,fixed,required,required
L2,food,mobile,required,-
L3,street|general,*,-,-
```
