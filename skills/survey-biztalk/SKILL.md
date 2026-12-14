---
name: survey-biztalk
description: List and score every BizTalk interface for the estimate (step 1) - export bindings, build the inventory with volumes, find what makes each interface hard, score 1-5 with reasons. Use when asked to inventory, list, score or size the estate.
---

# Survey the BizTalk estate

This is part of the approach's **biztalk-extract** item. Produce a list of every interface, scored 1–5 with reasons, that the estimate can be built on. The facts come from the tools. Grouping and scoring are your judgement, so explain both.

## What good looks like

- **`migration/inventory.json` and `inventory.md`:**
  - applications, receive ports and locations, send ports (address, adapter, retry, ordered delivery, decoded filter)
  - orchestrations: ports, maps used, called and started orchestrations, rule policies, shapes
  - maps, with scripting and custom functoid counts
  - schemas (promoted properties, distinguished fields, flat files, envelopes)
  - pipelines, with their stages and components
- **`migration/scores.md`:** one row per interface:
  - slug and application
  - entry port and adapter
  - what it does, in one line
  - targets
  - volume (or "unknown")
  - **score 1–5**, with reasons
  - functoid counts
  - shared maps and schemas
  - an estate summary at the top, with pilot candidates
- **A `migration/interfaces/<slug>/` folder per interface,** made by copying `migration/interfaces/_template/` and filling in NOTES.md.

## How

1. **Get the files.** Ask a person to run `tools/bt2node/powershell/Export-BtBindings.ps1 -OutDir migration/export/bindings` on the runner.
   - BizTalk blanks known password fields, but custom adapter properties and connection strings can still hold secrets. Run `node tools/bt2node/bin/bt2node.mjs scan migration/export` before committing.
   - Prefer source projects. If there is no source, unpack the MSI (see `tools/bt2node/docs/biztalk-facts.md`).
2. **Build the inventory:** `node tools/bt2node/bin/bt2node.mjs inventory <exports and source folders> --out migration`.
3. **Draw the interface boundaries.** An interface is receive → processing → send, as a business flow. Useful grouping rules (adapted from Microsoft's migration agent):
   - Everything that feeds the same orchestration belongs together.
   - Call and start chains (`callsOrchestrations` / `startsOrchestrations`) merge their orchestrations into one group.
   - Send ports subscribed by decoded filters (`BTS.ReceivePortName`, `BTS.MessageType`) join the flow they listen to.
   - Interfaces that share maps or schemas go in the same wave.
4. **Add volumes** from `Get-BtBaseline.ps1` (see `capture-traffic`), or write "unknown" and raise a request.
5. **Score each interface:**

   | Score | Typical interface |
   |---|---|
   | 1 | Messaging only, or field maps; one or two endpoints |
   | 2 | A simple orchestration; one map; standard retries |
   | 3 | Decisions or loops; structural maps; several endpoints; rules calls |
   | 4 | Correlation or convoys; long-running scopes; scripting or custom functoids; custom pipeline components; LOB adapters |
   | 5 | Several of the above, or atomic transactions and compensation, EDI, heavy custom C#, many callers |

   Every scripting or custom functoid is rewritten by hand, so the counts feed the estimate. Adapt the scale to the team's estimating model.
6. **Cross-check with Microsoft's Migration Agent** (discovery only, as the approach says). If someone has run its discovery in VS Code, compare its `.vscode/migration/discovery/flow-groups.json` (and each flow's `components.json`, `gaps.json`) with your interface list. Its grouping is model-made, so treat differences as questions, not corrections.
7. **Take the health snapshot,** including BizTalk Health Monitor (`write-health-report`).
8. **Suggest pilot candidates:** an interface with an orchestration, a map and an async endpoint, preferably with test-environment traffic.

## When something is off

- **Bindings and source disagree:** the bindings are what's deployed. Note the difference in NOTES.
- **Source is missing:** decompile with ILSpy, or ask for it.
- **Unclear boundaries:** draw the subscription chain in NOTES, make a choice, and say so.

## Finish

Report:
- interfaces by score
- functoid totals
- adapters
- the hardest five and why
- source gaps
- pilot candidates

Offer next: "Shall I extract the BizTalk facts for the pilot candidates?" (`extract-biztalk`).
