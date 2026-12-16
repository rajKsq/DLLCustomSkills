---
template: business-rule-register
type: rules
title: Business rule register
best_for: policy-heavy domains (benefits, licensing, lending, claims) where rules are policy, not field checks - each rule as one plain statement with its rationale, policy owner, source clause and every place it is enforced
format: Markdown (artifacts/rules/RUL-nnn-<policy-area>.md); optional Excel workbook
recommended: false
---
# Business rule register

One row per **policy rule** rather than per field check: the rule written once as a plain statement, with the
policy behind it and every screen, job or integration that enforces it. Field-level checks that implement a rule
are listed under it. Use it for a policy area (eligibility, fees, deadlines); a screen's validations are the field
rule catalogue. Front-matter as the catalogue, `template: business-rule-register`.

## Sections, in order

1. **Title, purpose and policy sources** – the policies, acts or manuals the rules come from (`SRC | Document |
   Issued by | Version`).
2. **Rules** – `ID | Rule statement | Type | Rationale | Policy owner (role) | Source clause | REQ | Decided in`.
   Type is one of `constraint` (must or must not), `computation` (a value is calculated), `inference` (a fact
   follows from others), `timing` (a deadline or period), `authority` (who may decide). Decided in: a DT or STA
   when the rule has interacting conditions or a lifecycle.
   Rule statements use the rule-speak form: `<subject> must | must not | may only … if | when …`.
3. **Where each rule is enforced** – `Rule | Where (screen, job, integration, manual check) | Enforced (UI /
   server / both / manual / none) | Evidence (file:line or source)`.
4. **Flags** – as the catalogue, plus **rule with no owner** and **rule enforced only manually**.
5. **Unresolved** · **Change log**.

## Worked fragment (invented)

```markdown
| ID | Rule statement | Type | Rationale | Policy owner | Source clause | REQ | Decided in |
|---|---|---|---|---|---|---|---|
| R3 | An application must be decided within 20 working days of being complete | timing | Licensing Act service standard | the Ministry's licensing manager | SRC-004 §6.1 | REQ-022 | STA-002 |
| R4 | A food-trade licence may only be issued if a hygiene certificate is on file | constraint | public health | the health inspector | SRC-004 §3.4 | REQ-018 | DT-002 |
```
