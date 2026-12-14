---
name: write-health-report
description: Write the health report of today's BizTalk system (steps 1 and 4) - Health Monitor findings, suspended and failed messages, error trends, test results and coverage per interface. Use for the step 1 snapshot or the step 4 report.
---

# Health report of today's BizTalk

Give the client an honest picture of the system being replaced. Some findings become requirements; others become things deliberately not carried over.

## What good looks like

`migration/health/health-report.md`, covering the items the approach lists for step 4:
1. **Summary:** the overall state, the biggest risks, and what they mean for the migration.
2. **Health Monitor findings:** critical and warning items grouped by area, with one line each on whether it matters for the migration. The approach runs BizTalk Health Monitor in step 1. If it can't be run, say why and what was used instead.
3. **Suspended and failed messages:** counts by application, service and error, the oldest items, and repeat offenders.
4. **Error trends:** per interface and over time, from the baselines (final states per service), with month-end spikes.
5. **Test results:** the replay suite on BizTalk per interface (from `reports/prove-*.md`), plus the KIT testing skills' contract and UI test results, read from their reports.
6. **Test coverage per interface:**
   - replay cases by path (success, error and synthetic)
   - contract and UI tests (from the KIT testing skills, for example `trace-coverage`)
   - branches with no case: candidates for dead code, for `find-gaps`
7. **What this means:** behaviour to carry over, suspected bugs, dead-code candidates, and operational risks (database sizes, failing SQL jobs).

## How

1. **Snapshot.** Ask a person to run this on the runner. The runner should be a BizTalk server, because the script uses local WMI and the local event log: `tools/bt2node/powershell/Get-BtHealth.ps1 -SqlServer <sql> -OutDir migration/health/<date> -BhmPath <BHMCollect.exe>`. It's read-only. It covers instances, suspended items by error, database sizes, SQL Agent jobs and event-log errors on that machine. Run it on each BizTalk server, or collect the event logs centrally.
2. **Baselines:** `Get-BtBaseline.ps1` gives volumes, durations and final states per port and service.
3. **Results and coverage:** read each interface's `reports/`, `cases/*/case.json` (`path`), `expected/APPROVAL.json`, and the KIT testing skills' reports. Ask the KIT team where those live, and note the location in `handoff.md`.
4. **Dead code:** a branch no case reaches is a candidate, not a fact. Confirm it with orchestration shape tracking in non-production during replay, or by review with the client. Say which.
5. **Cite every figure:** its snapshot or query, and the period it covers.

**Without a runner yet:** write the report skeleton with every section, fill in what the inventory, cases and prove reports already show, and mark the rest "not run yet: needs Get-BtHealth.ps1 / Get-BtBaseline.ps1 on the runner".

## When something is off

- **WMI or SQL unreachable:** run on a BizTalk server, as a BizTalk admin.
- **Huge suspended counts:** report them. Clearing them is the client's operations decision.
- **Failing purge or cleanup jobs:** report them prominently. They threaten both capture and production.

## Finish

Summarise the top risks and the decisions they raise. Offer next: "Shall I collect the gaps for the client to decide?" (`find-gaps`).
