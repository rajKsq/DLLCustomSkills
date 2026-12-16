---
template: field-rule-catalogue
type: rules
title: Field rule catalogue
best_for: most projects - one table of every rule for one entity or screen, with where it is enforced, shared formats and flags for UI-only, unenforced and conflicting rules
format: Markdown (artifacts/rules/RUL-nnn-<entity>.md); optional Excel workbook of the rules table
recommended: true
---
# Field rule catalogue

The catalogue-rules skill's own sections, unchanged: the house example is
`tools/kaccelerate/ks-ba/references/examples/RUL-example.md`. Front-matter adds `template: field-rule-catalogue`
and `review: draft`.

## Sections, in order

1. **Title and scope** – `# <Entity or screen>: business and validation rules`, the purpose paragraph, and where
   as-is and to-be rules come from.
2. **Rules** – `ID | Label | Field | Rule | Condition | Message shown | Enforced | Source | REQ`; Enforced is one of
   `UI only / server only / both / none`.
3. **Shared formats** – `Format | Pattern | Message | Used by`.
4. **Flags** – `Flag | Rules | Why it matters`: UI-only, rule with no REQ, REQ with no enforcement, conflicting
   messages, differs between screens.
5. **Unresolved** – the questions and what was offered to the extract-requirements skill.
6. **Change log**.

Workbook (when asked, or when there are more than about 40 rules): sheets About, Rules, Shared formats, Flags;
dropdowns on Enforced and Flag (BA artifact standard §8).

## Worked fragment (invented)

```markdown
| ID | Label | Field | Rule | Condition | Message shown | Enforced | Source | REQ |
|---|---|---|---|---|---|---|---|---|
| R7 | Trading start date | start_date | not before the application date | always | "The start date can't be before today" | UI only | `web/ApplyForm.tsx:88` | REQ-014 |
```
