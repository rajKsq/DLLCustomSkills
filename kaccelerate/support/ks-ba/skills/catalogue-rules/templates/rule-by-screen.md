---
template: rule-by-screen
type: rules
title: Rules by screen and section
best_for: rebuilding a multi-screen form or wizard - the rules grouped screen by screen and section by section in the order a user meets them, so designers, builders and testers walk the same path
format: Markdown (artifacts/rules/RUL-nnn-<screen-or-flow>.md) + Excel workbook with one sheet per screen
recommended: false
---
# Rules by screen and section

The same rows as the field rule catalogue (same IDs, columns and flags), arranged in the order the user meets
them: screen, then section, then field in tab order. Cross-field and save-time rules sit at the end of their
screen. Use it when one RUL covers a flow of several screens; one screen alone is the field catalogue.
Front-matter as the catalogue, `template: rule-by-screen`.

## Sections, in order

1. **Title, purpose and the flow** – the screens in order (`# | Screen | Purpose | Shown when`), linking the
   journey or UX spec.
2. **One section per screen** – `## S<n> <screen name>`, then for each form section `### <section name>`:
   `ID | Field | Label shown | Required | Rule | Condition | Message shown | Enforced | Source | REQ`.
   Then **On leaving this screen** (rules checked on Next or Save) and **Shown or hidden when** (conditional
   fields: `Field | Shown when | Source`).
3. **Across screens** – rules that compare values on different screens.
4. **Shared formats** – as the catalogue.
5. **Flags** – as the catalogue, plus **differs between screens** for the same field.
6. **Unresolved** · **Change log**.

Workbook: sheet About, one sheet per screen (`S1 Applicant`, `S2 Business` …) with a Section column, then Across
screens, Shared formats, Flags. Dropdowns on Required (Y/N) and Enforced.

## Worked fragment (invented)

```markdown
## S2 Business details
### Trading address
| ID | Field | Label shown | Required | Rule | Condition | Message shown | Enforced | Source | REQ |
|---|---|---|---|---|---|---|---|---|---|
| R12 | postcode | Postcode | Y | valid national format | always | "Enter a valid postcode" | both | `web/Business.tsx:41`, `api/business.py:30` | REQ-014 |
| R13 | premises_type | Type of premises | Y | one of the listed types | always | "Choose a type of premises" | UI only | `web/Business.tsx:55` | — |
**Shown or hidden when:** `food_hygiene_cert` shown when licence type = food (REQ-018).
```
