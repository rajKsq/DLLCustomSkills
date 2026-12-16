---
id: RUL-001
type: rules
title: Claim form rules
owner: ba
status: current
derived_from:
  - { id: REQ-001, version: <ks-trace version artifacts/requirements/REQ-001-….md> }
  - { id: REQ-002, version: <…> }
  - { id: SRC-004, version: <…> }
---
# Claim form: business and validation rules

**Scope:** the online claim form, one screen. As-is rules come from the current code (cited `file:line`);
to-be rules from the REQs.

## Rules

| ID | Label | Field | Rule | Condition | Message shown | Enforced | Source | REQ |
|---|---|---|---|---|---|---|---|---|
| R1 | Policy number | policy_number | required; format `PL-999999` | always | "Enter your policy number" | both | `src/ClaimForm.js:21`, `server/claims.py:14` | REQ-006 |
| R2 | Incident date | incident_date | not in the future | always | "The incident date can't be in the future" | UI only | `src/ClaimForm.js:30` | REQ-002 |
| R3 | Submission window | incident_date | ≤ 60 days before today | always | — | **none** | — | REQ-002 |
| R4 | Amount | amount | > 0 | always | "Enter an amount" (UI) / "amount must be positive" (server) | both | `src/ClaimForm.js:38`, `server/claims.py:22` | REQ-001 |

## Shared formats

| Format | Pattern | Message | Used by |
|---|---|---|---|
| Policy number | `^PL-\d{6}$` | "Enter your policy number" | R1 |

## Flags

| Flag | Rules | Why it matters |
|---|---|---|
| UI-only | R2 | anything that bypasses the form (an API call, an import) skips it: a data-quality and security risk |
| REQ with no enforcement | R3 | REQ-002's 60-day window isn't checked anywhere |
| Conflicting messages | R4 | the person sees a different message depending on where it fails |
| Rule with no REQ | — | — |

## Unresolved

- Should R2 also be enforced on the server? Offered to `extract-requirements` as a security NFR, not
  invented here.
