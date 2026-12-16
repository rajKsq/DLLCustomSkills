---
name: extract-biztalk
description: Pull BizTalk-specific facts from an interface (step 2) - AsyncAPI from bindings, compiled map XSLT, functoid counts, pipeline and C# notes, handed to the KAccelerate skills. Use when asked to extract an interface.
---

# Extract BizTalk facts for an interface

This is the approach's **biztalk-extract** item. It turns BizTalk's own files into facts the KAccelerate skills can build specs from. Every fact cites where it came from: a file and element, an orchestration shape, or a binding.

**What this skill doesn't do.** It doesn't write contracts, mapping sheets, rules catalogues, state models or decision tables. The approach gives those to KAccelerate:
- `design-api-contract`: JSON Schema and OpenAPI
- `map-data`: MAP files
- `catalogue-rules`: RUL files
- `map-states`: STA files
- `write-decision-table`: DT files

This skill hands them what only the BizTalk files can tell.

## What good looks like (per interface)

| From | This skill produces | Where |
|---|---|---|
| Bindings | An AsyncAPI 3 draft: `node tools/bt2node/bin/bt2node.mjs asyncapi --inventory migration/inventory.json --app <app> --out docs/api/<app>.asyncapi.yaml`. Review the names, add payload references, keep the routing filters. | `docs/api/` (or the folder the repo already uses for contracts) |
| Maps | The compiled XSLT and extension objects, from `Export-BtMapXslt.ps1` run on the runner. Per map: kind; scripting and custom functoid counts; each inline script and external-assembly call; time-sensitive calls; database lookups and cross-reference. Functoids with no links are unused: note them, and don't port them. | `migration/export/maps/`, summary in `facts.md` |
| Orchestrations | The flow in plain words, citing shapes: decisions with conditions, maps used, called and started orchestrations, rule policies, correlation, transactions, error handling. Mark each fact **attested** (seen in captured cases) or **read from code only**. | `facts.md` |
| Pipelines, custom C# | What each component does (inputs, outputs, side effects, configuration). Decompile with ILSpy where there's no source. | `facts.md` |
| Schemas, published services | Where each schema and WSDL lives; root elements; promoted properties and distinguished fields; flat-file layout; which callers use SOAP. | `facts.md` |
| BRE policies | Rules in plain words, with their database facts | `facts.md` |

**Hand off.** Fill in the KAccelerate sections of `migration/interfaces/<slug>/handoff.md` with these inputs. Hand over now if the skill is available. Otherwise leave it for the team that runs it.

**NOTES:** record the functoid counts (they feed the estimate) and the open questions.

## How

1. **Maps.** Ask a person to run `tools/bt2node/powershell/Export-BtMapXslt.ps1 -Path <assemblies or unpacked MSI> -OutDir migration/export/maps` on the runner. Without BizTalk assemblies, work from the `.btm`: its links and functoids give the mapping, minus the exact XSLT.
2. **Orchestrations.** The shapes are in the `.odx` designer XML; the XLANG/s code sits below it. Some details aren't in the file, and live elsewhere:
   - Delay durations can be expressions, or come from configuration.
   - BRE policy contents are in the rules export.
   - Port binding types are in the bindings.
   - A one-way port type bound to a two-way send port is worth a note.
3. **Flag what matters later:**
   - time-sensitive logic: the clock gets pinned in tests
   - database lookups and cross-reference: reference data is needed in tests
   - context properties the logic reads: replay must supply them
   - atomic scopes and compensation: a design decision
4. **Open questions** go to NOTES. Anything for the client goes to the decisions list.

## When something is off

- **The compiled XSLT and the `.btm` disagree:** the compiled XSLT is what runs.
- **An external assembly is missing:** decompile it, or ask for it. Until then, describe its inputs and outputs from captured cases.
- **Imported schemas are missing:** find them in other projects or the MSI. Don't guess types.

## Finish

Report:
- the AsyncAPI drafted
- maps covered, and functoids to rewrite
- the facts captured
- handoffs made or pending
- open questions

Offer next: "Shall I record real traffic for this interface?" (`capture-traffic`).
