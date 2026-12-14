---
name: run-side-by-side
description: Compare BizTalk and Node.js on live inputs (step 9) - pick the safest way to run both, pair live outputs automatically, diagnose differences, hand cutover inputs to the release plan. Use after a replay check passes.
---

# Run both and compare live

The approach says: send the same live inputs to BizTalk and Node.js, and compare the outputs automatically. This skill sets up the comparison and works through the differences.

**The switch itself belongs to people and to KAccelerate:**
- `plan-release`: cutover and rollback
- `audit-nfrs`: load at production peak
- `plan-data-migration`: reference and in-flight data

## Choose the safest way to run both, per interface

The client agrees the mechanism. Raise it as a decision early, in step 0, because it shapes the plan.

| Interface kind | How Node.js gets the live input | Safety |
|---|---|---|
| One-way flows whose outputs go only to files, queues or archives | **Live copy:** a Service Bus shadow subscription, a copy of the dropped file, or an API Management one-way request | Node.js outputs go to **sinks only**, which collect and send nothing on. Enforce it three ways: configuration, no back-end credentials, network egress deny. |
| Flows that call back ends or have side effects | **Replay of fresh live exchanges:** captured on a schedule (`capture-traffic`) and checked with `check` | Node.js never calls a real system. The comparison is **delayed**, which differs from the approach's wording, so the client must agree it. |
| Every interface, before switching | One UAT run against the **real non-production back ends** | Catches problems mocks hide: authentication, certificates, firewalls, adapter behaviour |

## What good looks like

- **Automatic comparison** over the agreed window, which includes a month-end.
  - **Live copy:**

    `node tools/bt2node/bin/bt2node.mjs pair-live --left <BizTalk outputs> --right <Node sink outputs> --key <business key path> --channel <channel> --rules migration/interfaces/<slug>/rules.json --out migration/interfaces/<slug>/reports/live-<date>.md`

    It exits with code 1 on differences, missing pairs, or files without a key.
    In Git Bash, write the key as `$..Id`, or set `MSYS_NO_PATHCONV=1`, because Git Bash rewrites `//Id`.
  - **Replay:** run `check --strict` on fresh cases.
- **Every difference handled:**
  - fixed, through `check-parity`
  - turned into a new case, when it reveals a path that was never captured
  - or accepted by the client as a decision
- **Release-plan inputs** in `handoff.md` (`plan-release`, `audit-nfrs`):
  - the evidence summary
  - load needs from `baseline.md`
  - the cutover rules for this interface:
    - one owner at a time: BizTalk's receive is disabled and Node.js's entry enabled as one change, and both never poll the same source
    - long-running instances drain on BizTalk
    - schedules move with a high-water mark
    - reconcile counts, totals and keys after the switch, over T+1 and month-end
    - BizTalk stays disabled, not deleted, for the stability period
- **The approach's go-live conditions,** recorded in NOTES with dates:
  1. built
  2. replay tests pass
  3. live outputs match
  4. traffic moved, by people, following the release plan

## Ask a person before

- setting up the live copy
- changing routing
- any cutover or rollback action
- disabling anything in BizTalk

## When something is off

See `tools/bt2node/docs/diagnose-playbook.md` (Live running).

## Finish

Report per interface:
- days compared
- differences found, fixed, accepted
- go-live conditions met
- what has been handed to the release plan

Offer next: "Shall I update the migration status?" (`migration-guide`).
