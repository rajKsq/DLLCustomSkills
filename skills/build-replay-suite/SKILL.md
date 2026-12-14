---
name: build-replay-suite
description: Turn recorded cases into the replay suite Node.js must pass (step 4) - replay on non-production BizTalk with back ends mocked, learn noise, cross-check production, approve expected results. Use to build or prove a suite.
---

# Build the replay suite (golden master)

This is the approach's **replay harness** item. Each case becomes a test:
1. Send the recorded input.
2. Simulate the back ends from the recorded responses.
3. Check the output.

First prove that the suite describes today's behaviour, by replaying it through **non-production BizTalk**. The approved result is what Node.js must reproduce.

**Not in this skill:** contract and UI tests belong to the KIT testing skills: `set-up-test-framework`, `design-tests`, `automate-tests`, `trace-coverage`. Give them the specs and case examples through `handoff.md`, and read their results back for the health report.

## What good looks like (per interface)

- **`interface.json` has a `biztalk` target.**
  - It says how to send the input and where the outputs appear.
  - Its `outcomeCommand` reports suspended instances (`Get-BtInstances.ps1 ... -AsOutcome`).
  - Error cases set `timeoutMs` longer than RetryCount × RetryInterval.
  - Paths and commands are relative to the interface folder (see `tools/bt2node/docs/formats.md`).
- **The suite has been replayed on BizTalk**, normally twice (A and B). Use `--once` when two runs are too costly, and say why in NOTES.
- **Run A is compared with what production produced.** Each difference is fixed, or recorded as a client decision. Run A comes from non-production, so an unexplained difference would make Node.js match non-production.
- **`expected/` is promoted from the reviewed run** with `promote --by --reason`. `expected/APPROVAL.json` records who, why, from what, and a hash. The report is kept in `reports/prove-<date>.md`.

## How

1. **Prepare non-production BizTalk.** Ask first: it's a shared environment.
   - Start the mock where BizTalk can reach it, in a background terminal: `node tools/bt2node/bin/bt2node.mjs mock --port 8099`. Add `--tls-cert/--tls-key` for HTTPS ports; the BizTalk host must trust the certificate.
   - Write `map.json`, which maps each send port name to a mock address, for example `{ "SP_SAP_Order": "http://runner01:8099/sap/orders" }`.
   - Ask a person to run `tools/bt2node/powershell/Set-BtSendPorts.ps1 -SqlServer <sql> -Map map.json -Snapshot ports-before.json -RetryIntervalMinutes 1` on the runner, with `-WhatIf` first. It changes addresses only, and snapshots the originals.
   - Point or stop **every** port that can fire for these messages, including other applications' subscribers.
2. **When the mock won't do:**
   - **LOB adapters** (SAP, SQL, Oracle): use a sandbox, or the production pair (lower confidence, noted).
   - **Dynamic ports:** use a proxy, or override the configuration that holds the address.
3. **Prove:** `node tools/bt2node/bin/bt2node.mjs prove --interface migration/interfaces/<slug>` (add `--once` for a single run).
4. **Work through the report** (`tools/bt2node/docs/diagnose-playbook.md`).
   - **Proposed rules** are scoped to the back end or channel where the difference was seen. Accept one only after checking the field really varies, and write the reason.
   - **For timestamps**, prefer a `pattern` rule (same format, any value) over `ignore`, so a format change is still caught. Then pin the Node clock in tests.
   - **A different number of calls or outputs** is never noise.
   - **A channel production can't see** (for example an HTTP response on a file receive) gets an `ignoreChannels` rule with `"when": "production"` and the reason, so it applies to the production comparison only.
5. **Clean up between cases.** If instances linger, ask for `Get-BtInstances.ps1 -Service <...> -Terminate` (non-production, with agreement).
6. **Approve.** Show a person the report and the rules. On their yes: `node tools/bt2node/bin/bt2node.mjs promote --interface ... --from biztalk-a --by "<name>" --reason "<what they reviewed>"`. When rules change later, use `approve`.
7. **Restore BizTalk.** Ask for `Set-BtSendPorts.ps1 -SqlServer <sql> -Restore -Snapshot ports-before.json`, then check the ports.

## The gate this creates

`node tools/bt2node/bin/bt2node.mjs check --interface ... --target node --strict` exits with code 1 in any of these cases:
- an unexplained difference
- a case without an expected result
- expected results or rules changed since approval

`check-parity` turns it into the CI gate.

## Finish

Report per interface:
- cases proven
- the A vs B result, or `--once` and why
- the production-vs-A result and any decisions raised
- rules added, with their reasons
- the approval record
- the KIT handoffs

Offer next: "Shall I look for gaps for the client to decide?" (`find-gaps`).
