---
template: rules-matrix-plain
type: decision-table
title: Plain rules matrix (grid for business readers)
best_for: client sign-off of a rule with two main conditions (plus at most one more) - a grid with one condition down the side and one across the top, each cell the outcome in words, still backed by the checked CSV block
format: Markdown with a checked CSV block (artifacts/decision-tables/DT-nnn-<name>.md)
recommended: false
---
# Plain rules matrix

Business readers sign off a grid faster than a rule list. The grid shows the outcome for every pairing of the two
main conditions; a third condition, if any, gives one grid per value. The CSV block underneath is the same rules in
the script's form, and the script check must pass as for any DT. Front-matter as the default,
`template: rules-matrix-plain`.

## Sections, in order

1. **Title and purpose** – the decision in one question, and how to read the grid in one line.
2. **The matrix** – rows = values of condition A, columns = values of condition B, each cell the outcome in plain
   words with its rule ID in brackets ("Hygiene certificate and site inspection (L1)"). One grid per value of a
   third condition, headed with it.
3. **Notes under the grid** – any default and why (with its ASM).
4. **Found and fixed** – what the check found.
5. **The CSV block** – one row per cell (or per merged group of cells), as the script reads it.
6. **Acceptance hints** – `Rule | Given / When / Then`.
7. **Assumptions** · **Change log**.

Every cell of every grid is filled: an empty cell is a gap the script would also find.

## Worked fragment (invented)

```markdown
| Licence type ↓ / Premises → | Fixed | Mobile |
|---|---|---|
| Food | Hygiene certificate and site inspection (L1) | Hygiene certificate only (L2) |
| Street | Nothing extra (L3) | Nothing extra (L3) |
| General | Nothing extra (L3) | Nothing extra (L3) |
```
