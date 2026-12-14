# When something is off: the diagnosis playbook

**How to work through a problem:**
- Form hypotheses about the cause, and check the cheapest one first.
- Fix what you find, then rerun to confirm the fix.
- Write what you tried and what you learned in the interface's `NOTES.md`.
- If the fix is likely to come up on other interfaces, add it to `migration/LEARNINGS.md`.

**When you've tried enough:** after roughly 3–5 genuinely different attempts on one problem, or as soon as you notice you're going in circles, stop. Write up the problem, the evidence, what you tried and what you need. Then ask a person, or raise an item in `decisions.md`.

**Never make a comparison pass by weakening it silently.** A new ignore rule or a changed expected result always comes with a reason, and it shows in the change for a person to review.

## Replaying through BizTalk

| Symptom | Check (cheapest first) | Typical fix |
|---|---|---|
| Nothing comes out; the replay times out | Suspended instances (`Get-BtInstances.ps1 -Since <time>`); receive location enabled; the file was picked up; the subscription matches. Missing context is the usual cause of a subscription not matching. | Fix the trigger (file name, headers, SOAP action). Promote the context that's needed (see "context" below). Enable the location, with the owner's agreement. |
| An error case reports `running` or `timeout` | BizTalk is still retrying: RetryCount × RetryInterval is longer than the case's `timeoutMs` | Lower retry intervals for replay, and give error cases a longer `timeoutMs`. The replay keeps asking `outcomeCommand` until the time is up. |
| An HTTPS send port can't reach the mock | Transport security needs TLS | Start the mock with `--tls-cert/--tls-key`, using a certificate the BizTalk host trusts, or use a sandbox. |
| Replay is very slow | `RetryInterval` on send ports (at least 1 minute); Delay or Listen shapes; batching windows | Lower retry intervals for replay (`Set-BtSendPorts.ps1 -RetryIntervalMinutes 1`, then restore). Compare attempt counts, not timing. For long waits, use a different case or mark the case as manual. |
| BizTalk's output differs from production's (`prove` report) | 1) The non-prod group has drifted: export bindings from both and diff them; compare assembly versions, BRE policy versions and SSO values. 2) The mock answers differently from the real back end: compare `backend/*` with what production received back. 3) Missing context. 4) Time-dependent logic. 5) Reference data differs: lookup tables, cross-reference, DB facts. | Fix the drift, or record it as a client decision. Correct the mock response. Supply the context. Pin or record the time. Load the same reference data. |
| Runs A and B differ | Timestamps, GUIDs, sequence numbers; parallel branches producing a different order; leftover instances from an earlier case | Accept volatile fields as proposed rules (`runs/proposed-rules.json`) once you've checked each one is truly volatile. Clean instances between cases (`Get-BtInstances.ps1 -Terminate`). Treat order as unordered only when the receiver doesn't care. |
| A send port can't be pointed at the mock | LOB adapter (WCF-SAP, WCF-SQL, WCF-Oracle) with its own fault types; dynamic port; certificates | Use a sandbox back end, or a recording proxy. Or accept the production pair (`observed/`) as the expected result, with lower confidence, and say so in NOTES. |
| The mock journal shows `mismatch` | The request differs from what the case expected (match rule too strict, or behaviour really differs) | Look at the request in `runs/.../calls/`. Loosen the match if it's incidental, or investigate if it's real. |
| A call reaches a real system | A port wasn't repointed; a dynamic port; code-level HTTP | Stop and tell the person. Map every port that can fire for these messages (subscribers in other applications too) before the next run. |

## Context the trigger can't carry

A file drop doesn't carry HTTP headers, MQ properties or properties promoted by an upstream process. Filters, orchestrations and maps may read them. `cases/<id>/context.json` from a capture shows what production had.

**Options, simplest first:**
1. Use an entry that carries it: HTTP with the original headers, or SOAP with the action.
2. Use a pipeline in the receive location that sets the property: a small replay receive location built for testing, deployed to non-prod with agreement.
3. Change the case so the value is in the body, if the logic reads it from there.

## Comparing Node.js with the expected result

| Symptom | Check | Typical fix |
|---|---|---|
| Value differs | Read the original logic (map XSLT, functoid script, orchestration expression, BRE rule) for that field. Is it a misread rule, a formatting difference, or a missing step? | Fix the code. For XSLT on SaxonJS, check number and date formatting and whitespace against .NET. |
| Namespace prefix or element order differs | Prefixes are ignored already. Element order matters for receivers that validate the schema. | Fix the order to match the schema. Add an `unordered` rule only with a reason. |
| Encoding, BOM or line endings differ | What the receiver accepts | Match it, or `ignoreMeta` with the client's agreement. |
| Different number of back-end calls | Retries (count and conditions), idempotency, duplicate sends, a missing call | Match BizTalk's retry count unless decided otherwise. Add idempotency keys. |
| Different outcome (error vs completed) | Error-path logic: what BizTalk does on a fault (suspend, error message, retry, compensation) | Implement the same disposition. "Errors included" is part of done. |
| Output looks wrong, but BizTalk does the same | It's today's behaviour, possibly a bug | Keep parity by default. Raise it as a client decision: keep or fix. |
| Works on one case, fails on others | Different paths through the logic | Label cases by path (`case.json` `path`). Fix path by path. Add synthetic cases for paths with no coverage. |

## Live running (step 9)

| Symptom | Check | Typical fix |
|---|---|---|
| Differences that replay didn't show | Paths never captured; month-end; volume (ordering, throttling); a real back end's quirk | Turn the live exchange into a new case (`cases-from-capture`). Fix it, then add load or month-end cases. |
| Node.js can't reach a real back end in UAT | Authentication, certificates, firewalls, DNS, proxy | Fix the configuration. These problems are why the UAT run exists. |

## Capture

| Symptom | Check | Typical fix |
|---|---|---|
| No or few messages for an interface | Tracking switched on for its ports? Window long enough? Purged already? | Ask the owner to switch on tracking (body tracking on ports and pipelines). Export sooner. Use other sources: endpoint logs, samples, synthetic cases. |
| Bodies unreadable | Large or encrypted messages; version-specific views | Use other sources for that port. Adjust the column names in `Export-BtTracked.ps1`. |
| Masked data breaks the flow (production only) | A lookup key, enumeration, check digit or total was masked | Narrow the masking for that field (keep, or `luhn`). Or produce expected results on raw data inside the network, then mask the case and its result together. |
