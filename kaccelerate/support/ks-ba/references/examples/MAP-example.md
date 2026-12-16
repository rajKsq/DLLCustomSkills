---
id: MAP-001
type: mapping
title: Legacy claims export to the new claim model
owner: ba
status: current
derived_from:
  - { id: SRC-007, version: <ks-trace version docs/raw/SRC-007-legacy-claims-export.csv> }
  - { id: SRC-009, version: <…> }      # the client's data dictionary
  - { id: DM-Claim, version: <…> }
  - { id: REQ-002, version: <…> }
assumptions: [ASM-004]
---
# Legacy claims export → Claim

**Scope:** the nightly legacy claims export (60-row sample, SRC-007) into the new claims service's `Claim`
(DM-Claim). Counts come from `profile_data.py` on SRC-007; no row values are copied here.

## Hops and keys

| # | Station | Join key to the next |
|---|---|---|
| 1 | Legacy export (SRC-007) | `CLAIM_NO` |
| 2 | Load script (to be built) | `CLAIM_NO` → `Claim.legacy_ref` |
| 3 | Claims service, `Claim` (DM-Claim) | `Claim.id` |

## Verified facts

| Fact | Number | How measured |
|---|---|---|
| Rows in the sample | 60 | profile_data.py |
| Rows with at least one failing field as mapped today | 34 (57%) | profile_data.py --target |
| Incident dates not in ISO form | 15 | profile_data.py --target (date formats) |
| Incident dates that are placeholders (`00/00/0000`, `1900-01-01`) | 10 | profile_data.py |
| Status codes with no meaning (`0`, `X`) | 4 | profile_data.py --codes STATUS_CD; SRC-009 |
| Names longer than the 80-character target | 2 | profile_data.py --target |

## Field table

| Target field | Source field | Transform | Required | Type/length | Fill % | Fails | Pattern | Decision |
|---|---|---|---|---|---|---|---|---|
| legacy_ref | CLAIM_NO | none | Y | text 20 | 100 | 0 | `AA-99999` | keep |
| incident_date | INCIDENT_DT | day/month/year → ISO | Y | date | 83.3 | 25 | `9999-99-99`, `99/99/9999` | normalise once in the load script (4); placeholders → null (3) |
| submitted_at | RECEIVED_DT | none | Y | date | 100 | 0 | `9999-99-99` | wrong meaning fixed (5): was ENTRY_DT |
| status | STATUS_CD | code → status | Y | code | 96.7 | 4 | `A` | keep the code, add the label (1); `0`, `X` → decision D2 |
| description | NOTES | none | N | text 500 | 71.7 | 3 | free text | keep raw; 3 over 500 → decision D3 |
| channel | — | constant `paper` | Y | code | — | — | — | every legacy claim was on paper (SRC-009) |

## Meaning conflicts

| Concept | Source says | Field spreadsheet says | Target reads | Decision needed |
|---|---|---|---|---|
| Submission date | `RECEIVED_DT` = arrival stamp; `ENTRY_DT` = keyed up to 3 weeks later (SRC-009) | `ENTRY_DT` → submitted_at | `submitted_at` drives the 60-day window (REQ-002) | D1 |

## Fixes in priority order

| Priority | Issue | Fix | Where | Fields |
|---|---|---|---|---|
| 1 | Submission date mapped from the keying date | map `RECEIVED_DT` instead | load script | submitted_at |
| 2 | Mixed date formats | parse day/month/year once | load script | incident_date |
| 3 | Placeholders loaded as data | null them; count them in the load report | load script | incident_date, amount, phone |

## Decisions needed

| # | Question | Recommendation | Owner |
|---|---|---|---|
| D1 | Which date is "submitted" for the 60-day window? | `RECEIVED_DT` (ASM-004) | ba |
| D2 | What happens to claims with status `0` or `X`? | load as `submitted`, list them for review | owner not known |
| D3 | Notes over 500 characters | keep the full text in an attachment | solution-architect |

## Not verified

- The full export's volumes (only a 60-row sample was profiled).
- Whether the claims service rejects the whole record or only the field on a bad value.
