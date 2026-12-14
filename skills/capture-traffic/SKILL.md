---
name: capture-traffic
description: Record what BizTalk receives, sends and gets back (step 3) - tracking export, recording proxy or samples - turn it into replay cases, mask personal data, measure baselines. Use to record or capture traffic.
---

# Capture real traffic

This is the approach's **payload capture** item. The code shows what *should* happen; recorded messages show what *actually* happens. For each interface, collect real exchanges and turn them into replay cases:
- the input
- every back-end call and its response
- every output
- the error cases

**You can't switch tracking on.** The client does that. Ask, agree the ports and the window, and wait.

## Personal data

See `tools/bt2node/docs/data-protection.md`.
- **Production data** is masked **inside the client network** before it reaches the repo, CI or an AI assistant.
- **Test-environment data:** the approach says to always mask personal data when it's captured. A test-data exemption is the client's decision; record it.
- Exports are marked `raw: true`. `cases-from-capture` refuses them until `mask` has run, or until you pass `--allow-raw` because the client has exempted the test data.

## What good looks like

- **`migration/interfaces/<slug>/cases/<id>/`** for each exchange:
  - `input.*`
  - `case.json`: the trigger and the scripted back-end responses. Faults stay failures, and SOAP actions are kept as `match`.
  - `backend/*`
  - `observed/`: what BizTalk produced
- **Success and error cases.** Cover paths, not volume.
- **`baseline.md`:** for a stated period that includes a month-end:
  - volume per day and peak hour, per port
  - duration p50/p95 per service (orchestration or messaging instance), the closest measure tracking gives to response time
  - error rate from final states
- **NOTES updated:** sources, period, coverage by path, what's missing.

## Sources: pick what fits each interface

1. **The tracking database.** Ask a person to run `tools/bt2node/powershell/Export-BtTracked.ps1 -SqlServer <sql> -From <t1> -To <t2> -Port <ports> -OutDir <dir>` on the runner. The export layout is in `tools/bt2node/docs/formats.md` ("Capture export").
2. **Endpoint capture.** Use this where tracking can't see headers, faults or exact wire bodies.
   - On the runner, in a background terminal: `node tools/bt2node/bin/bt2node.mjs record-proxy --target <back end scheme+host> --port-name <send port> --out <dir> --role backend`.
   - With agreement, point the send port at the proxy, keeping the path.
   - A `--role backend` recording holds only the back-end calls. Pass it **together with** a tracking export (or a `--role receive` recording) to `cases-from-capture`, which merges them by time window. On its own it has no trigger, and makes no sensible cases.
3. **UI journeys.** Recording them belongs to the KIT testing skills (`automate-tests`). Use their HAR files only as evidence, matched to BizTalk messages by business key and time. Where none exist, list the journeys in `handoff.md` under "UI tests needed (KIT)".

## Turn exports into cases

1. **Mask production data first:** `node tools/bt2node/bin/bt2node.mjs mask <export> <masked> --rules migration/interfaces/<slug>/masking.json`, with the client-held key in `BT2NODE_MASK_KEY`.
   - Prefer `default: token`, with a keep-list for codes and the IDs the flow needs.
   - `mask` also masks file names and context values in the export, and marks the copy as masked.
   - Fix any scan hits before anything leaves the network.
2. **Map ports** in `interface.json` (`capture` section):
   - which receive ports are triggers
   - which two-way send ports are back ends, and their names
   - which one-way send ports are outputs
   - `groupBy`

   If grouping by `interchange` finds nothing, orchestration outputs may carry a different InterchangeID: use `window:<seconds>`.
3. **Build the cases:** `node tools/bt2node/bin/bt2node.mjs cases-from-capture <export> [<more exports>] --interface migration/interfaces/<slug>`.
   - It reports duplicates, unreadable messages and unmapped ports. Decide for each unmapped port whether it belongs to this interface.
   - **Cases with faults** get `path: error`, with an observed outcome of "unknown". Ask a person to check what BizTalk did (`Get-BtInstances.ps1 -Since <time> -AsOutcome`, or the history), and set it. Until then, mark the outcome as assumed in NOTES. Don't approve those expected results until the outcome is confirmed.
4. **Label each case's `path`,** and write synthetic inputs for branches nobody exercised.
5. **Baselines:** ask a person to run `tools/bt2node/powershell/Get-BtBaseline.ps1 -SqlServer <sql> -From <t1> -To <t2> -OutDir <dir>` on the runner. Copy the interface's rows into `baseline.md`.

## When something is off

See `tools/bt2node/docs/diagnose-playbook.md` (Capture). Typical causes:
- tracking was off, or the data was already purged
- grouping didn't match
- responses are missing because response tracking was off
- masking broke schema validation

## Finish

Report:
- cases per interface: success, error, synthetic
- paths covered
- baseline highlights
- what's missing
- behaviour the facts don't explain: add it to NOTES for `find-gaps`

Offer next: "Shall I prove these cases on BizTalk?" (`build-replay-suite`).
