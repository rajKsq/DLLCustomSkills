# What is tested, and what to confirm on site

This pack is a reference. Some parts are tested; others can only be confirmed on the client's environment. Read this before relying on any part.

## Tested (2026-12-10)

- **The toolkit's 33 automated tests pass** on Node.js 22, Windows (`npm test --prefix tools/bt2node`). They cover:
  - parsing of bindings, `.odx`, `.btm` (functoid types from `Functoid-FID`), `.xsd`, `.btp`
  - the AsyncAPI draft
  - comparison rules (including `pattern` and `ignoreChannels`)
  - masking of bodies, index and context files; the scan
  - capture → cases (faults, SOAP actions, merged exports, the raw-data guard)
  - the replay → prove → approve → `check --strict` cycle, with the mock and the recording proxy
  - live pairing
  - installer upgrades that keep the team's edits
- **A fresh install** into an empty repository works, and its tests pass (32, plus 1 installer test skipped inside an installed copy, by design).
- **The PowerShell scripts** pass a syntax check.
- **The skills' frontmatter** is valid, and every script, doc and command they name exists.

## Not yet tested: confirm on the client's non-production environment

**PowerShell scripts (never run against a real BizTalk group):**
- tracking view and column names (`dtav_MessageFacts`, `dtav_ServiceFacts`). The scripts check them and list what they find.
- `GetTrackedMessage` reading bodies, and the ExplorerOM bitness (use Windows PowerShell x86 if it won't load)
- BizTalk assembly versions for `Export-BtMapXslt.ps1`
- `Set-BtSendPorts.ps1` repointing and restoring exactly (run `-WhatIf` first)
- `Get-BtInstances.ps1` and `Get-BtHealth.ps1` on a BizTalk server (local WMI and event logs)
- BizTalk Health Monitor command-line switches
- the MSI unpack layout (`ApplicationDefinition.adf`, nested cabs)

**Parsing on real projects:**
- functoid type IDs (scripting 260, custom above 6000) were confirmed on public `.btm` files, not on the client's.
- `.odx` designer properties (maps used, calls, rule policies) were confirmed on public samples.

**Skills in use:**
- The skills have not yet been run by an assistant inside GitHub Copilot, nor alongside the KAccelerate and KIT testing skills.
- Copilot may list each skill twice (reading `.claude/skills` as well). Use `--copilot-only` if it does.
- The handoffs to KAccelerate and KIT (`handoff.md`) are untested. Check that each receiving skill can work from those inputs, and adjust the template.
- The KAccelerate plugin for each skill follows the approach document. Check it against the installed plugins.

**Process decisions to make early (step 0):**
- whether production traffic may be captured, and whether test data must be masked
- how step 9 compares live traffic for interfaces that call back ends (live copy vs. delayed replay)
- the go/no-go threshold for the pilot
