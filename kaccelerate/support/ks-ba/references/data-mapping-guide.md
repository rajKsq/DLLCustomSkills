# Data mapping guide

How `map-data` and `plan-data-migration` work: the hops a value travels, how to measure the source without
copying it, and the six decisions that settle almost every gap. Read it before writing a `MAP-` or `MIG-` file.

## 1. Hops and keys

A value rarely goes straight from A to B. Write down every **station** it passes, in order, and the **join
key** between each pair of stations: the column or field that says "this row here is that row there".

| # | Station | Example (claims demo) | Join key to the next station |
|---|---|---|---|
| 1 | Source export | the legacy system's claims export (CSV) | `CLAIM_NO` |
| 2 | Transform | the load script or integration mapping | `CLAIM_NO` → `legacy_ref` |
| 3 | Target | the new claims service (`DM-Claim`) | `Claim.id` |
| 4 | Downstream | the payments system that reads approved claims | `Claim.id` |

- Two stations is fine. Don't invent stations; ask, or list it under "Not verified".
- A value can be correct at one hop and wrong at the next. Find the hop where it goes wrong and fix it there,
  once.
- **The mapping that actually runs beats the analyst's spreadsheet.** When the transform code or the
  integration config says one thing and the spreadsheet says another, the running one is the truth; record
  the difference as a finding.

## 2. Measuring the source: counts, never values

Profile the data with `profile_data.py` (standard library, no install; the `map-data` skill gives the exact
command), first plain, then with `--codes` for the confirmed code columns and `--target` for the check:

- Per column: fill %, blanks, placeholder counts, distinct count, max length, format patterns (`AA-9999`).
- **Top values only for code or list columns**, and only when you name them with `--codes`. The script
  refuses for columns that look like names, emails, phones, identifiers or reference numbers, addresses,
  dates of birth or free text, and says why.
- `--target` checks every mapped field against the target's type, length, required flag and allowed values,
  and counts the rows that would fail, be truncated or be nulled. The target file is a scratch CSV you write
  from the data model or the target's field list:

  ```csv
  target_field,source_column,type,max_length,required,allowed
  status,STATUS_CD,code,,y,submitted|in_review|approved|rejected|paid
  incident_date,INCIDENT_DT,date,,y,
  description,NOTES,text,500,n,
  ```

  `type` is text, number, integer, date (ISO `YYYY-MM-DD`), email, code or boolean. Leave `source_column`
  blank for a target field with no source.
- XLSX is read directly (first sheet, or `--sheet`); `.xls` must be saved as `.xlsx` or CSV first.

**Personal data rules (hard):**
- No row value from a personal or free-text column goes into any artifact, summary or chat reply: no names,
  emails, phone numbers, identifiers, addresses, dates of birth or note text. Not even "for example".
- Describe such columns by counts and patterns only ("38 of 60 phones match `999-999-9999`").
- Code values (`O`, `MV`) and placeholder values (`N/A`, `000-000-0000`) are not personal and may be quoted.
- Never copy the export into the master repo's artifacts, and never write the profile's JSON next to the
  MAP. Keep scratch files outside the repo.

## 3. The six decision patterns

Every gap gets one of these decisions, in the field table's **Decision** column:

| # | Pattern | When | Decision |
|---|---|---|---|
| 1 | **Code → keep it, add its label** | the source holds codes (`O`, `C`, `MV`) | load the code as the value; put the words in the label. Map each code; list unknown codes. |
| 2 | **Messy text → keep raw, add resolved** | free text that should be a list (country, employer, cause) | keep the raw text in its own field; add a resolved field filled by a lookup; report the coverage. |
| 3 | **Placeholder → null** | `N/A`, `0`, `-`, `TBD`, `XX`, `1900-01-01`, `000-00-0000` | null it at one hop; count how many. Never invent a default. |
| 4 | **Format → normalise once, at one hop** | mixed case, mixed date formats, punctuation, aliases | normalise in one named station (usually the transform), never in two. |
| 5 | **Wrong meaning → fix the mapping, not the data** | the column means something else than the field it feeds | change which source column feeds the field; the data stays as it is. |
| 6 | **One bad value never sinks the record** | a load or copy that rejects a whole row on one field | map-or-skip per field and log the skip; the rest of the record still loads. |

## 4. Meaning conflicts

The same concept is often used differently at different hops: two address conventions (home vs postal), a
"submitted" date that is really the date someone keyed the record in, a status that means "open" in one
system and "received" in another. Write one row per concept:

| Concept | Source says | Transform writes | Target / downstream reads | Decision needed |
|---|---|---|---|---|

## 5. Decisions and owners

- Every open choice is a row in **Decisions needed**: question, your recommendation, owner (a role).
- **Never guess an owner.** If the role isn't known, write "owner not known" and add it to the questions.
- Follow the clarification policy (`clarification-policy.md`, next to this file): assume and record an `ASM-` where
  the policy allows; ask only what it says to ask.

## 6. Migration rules (for `plan-data-migration`)

Write these first in every `MIG-` file, and get them agreed with the client:
- **Load values as sent.** A value the target rejects fails its record; failures go to a business follow-up
  list. Nobody "fixes" data on the way in without a decision.
- **No normalising in production that a named role didn't decide.** Every normalisation in the plan points to
  its decision (a `MAP-` decision row or an `ASM-`).
- **Never match records by name.** Match on keys only.
- **Never guess an owner** for a record whose owner isn't in the data.
- Upsert on a key where one exists; never re-run a plain insert.
- Snapshot before, and reconcile after: counts per entity and sampled field checks.
