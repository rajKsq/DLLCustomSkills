---
template: mapping-with-transformations
type: mapping
title: Mapping with transformation rules and code crosswalks
best_for: mappings with many transforms or code lists (a legacy system with its own codes, several sources merging) - each transform written once as a numbered rule, and every code list as a crosswalk table, so the load builder implements exactly what was agreed
format: Markdown (artifacts/data-mapping/MAP-nnn-<source>-to-<target>.md) + Excel workbook with the field table, transforms and one crosswalk sheet per code list
recommended: false
---
# Mapping with transformation rules and code crosswalks

Everything in the field mapping sheet, with the **Transform** column pointing to a numbered transformation rule
(`T-n`) instead of describing it inline, and every code list mapped value by value in a crosswalk. Counts-only
still applies: a crosswalk lists **code values** (which may be quoted), never row values from personal or free-text
columns. Front-matter as the default, `template: mapping-with-transformations`.

## Sections, in order

1. **Title, scope, hops and verified facts** – as the default.
2. **Field table** – as the default, Transform = `T-n` (or "none" / "constant <value>").
3. **Transformation rules** – one block per rule:
   `T-n <name>` · **Applies to:** fields · **Input → output:** types · **Logic:** numbered plain steps, or a short
   pseudo-code block · **Nulls and placeholders:** what happens · **Fails when:** and the count from the profile ·
   **Decided by:** source or decision `D-n` · **Runs at hop:** the station number.
4. **Code crosswalks** – one table per code list: `Source code | Source meaning | Count | Target code | Target
   label | Note`; unmapped codes listed with their count and a decision.
5. **Meaning conflicts** · **Fixes in priority order** · **Decisions needed** · **Not verified** – as the default.
6. **Change log**.

Workbook: About, Field table, Transforms, one `XW <list>` sheet per crosswalk (dropdowns on Target code from the
target list), Decisions.

## Worked fragment (invented)

```markdown
### T-3 Licence status code to status
**Applies to:** status · **Input → output:** 1-char code → status code
**Logic:** 1. Look up STATUS_CD in XW Status. 2. Not found: leave the record out and add it to the follow-up list.
**Nulls and placeholders:** blank → follow-up list (never defaulted)
**Fails when:** code not in the crosswalk – 4 of 60 sampled rows (profile_data.py --codes STATUS_CD)
**Decided by:** D-2 · **Runs at hop:** 2 (load script)

| Source code | Source meaning | Count | Target code | Target label | Note |
|---|---|---|---|---|---|
| A | Active | 41 | active | Active | – |
| S | Suspended | 9 | suspended | Suspended | – |
| X | not documented | 4 | – | – | decision D-2 |
```
