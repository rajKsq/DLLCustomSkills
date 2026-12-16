# Workspace and file formats

The migration's own material lives in `migration/` in the repository, as plain Markdown and JSON in git. The JSON files below are what the toolkit reads. Markdown files are for people and agents: keep them readable, and don't worry about exact layout.

Specs that the KAccelerate skills write (contracts, RUL/STA/MAP/DT files, ADRs, the decision register) stay in **their** folders and formats. See "Interop" below.

## Layout

```
migration/
  README.md                 project facts: environments, access, people, decisions on data (migration-guide)
  STATUS.md                 where every interface stands, what's blocked, what's next (migration-guide)
  inventory.json / .md      the BizTalk estate (survey-biztalk)
  scores.md                 interfaces with 1-5 scores and reasons (survey-biztalk)
  decisions.md              fallback decision list when the KAccelerate register isn't in use (Q-nnn IDs)
  LEARNINGS.md              lessons that will recur on other interfaces
  health/                   health snapshots, baselines, the health report (write-health-report)
  export/                   binding exports and map XSLT. Test-environment and masked captures only:
                            raw production data stays on the runner, never in the repo
  ci-templates/             CI gate templates (copy into your pipeline)
  interfaces/_template/     copy this to start a new interface
  interfaces/<slug>/
    NOTES.md                working notes (every skill that touches the interface)
    facts.md                BizTalk facts with citations (extract-biztalk)
    handoff.md              inputs prepared for each KAccelerate and KIT testing skill, and what came back
    gaps.md                 gaps for the client to decide (find-gaps)
    baseline.md             volumes, durations, final states (capture-traffic)
    interface.json          targets and capture mapping (toolkit)
    masking.json            masking rules, production data only (toolkit)
    cases/<id>/             replay cases (capture-traffic)
    expected/<id>/          approved expected results; expected/APPROVAL.json records who, why, from what, and a hash
    rules.json              comparison rules, each with a reason
    runs/                   replay runs (git-ignored)
    reports/                prove, check (--keep) and live comparison reports (committed; kept for sign-off)
docs/                       KAccelerate's specs (contracts in docs/api/, rules, ADRs, the client register): see Interop
```

An interface **slug** is short and stable, in kebab-case (`order-to-sap`). Use the same slug everywhere.

**Paths.** Relative paths in `interface.json` (folders, files) are resolved from the **interface folder**, and every `run` and `outcomeCommand` runs with the interface folder as its working directory. From `migration/interfaces/<slug>/`, the repository root is `../../../`.

## interface.json

```json
{
  "slug": "order-to-sap",
  "gate": false,
  "biztalk": { "application": "Orders", "receivePorts": ["RP_Orders"], "orchestrations": ["Contoso.Orders.Orchestrations.ProcessOrder"] },
  "capture": { "trigger": ["RP_Orders"], "backends": { "SP_SAP_Order": "sap" }, "outputs": { "SP_Archive": "archive" }, "groupBy": "interchange", "windowSeconds": 30 },
  "mock": { "admin": "http://localhost:8099" },
  "settleMs": 3000,
  "timeoutMs": 60000,
  "targets": {
    "biztalk": {
      "entry": { "kind": "file", "folder": "\\\\btsnp01\\in\\orders", "fileName": "{case}.xml" },
      "outputs": [ { "channel": "archive", "kind": "folder", "folder": "\\\\btsnp01\\out\\archive", "pattern": "*.xml" } ],
      "outcomeCommand": "powershell -NoProfile -File ../../../tools/bt2node/powershell/Get-BtInstances.ps1 -Service 'Contoso.Orders.*' -Since '{since}' -AsOutcome"
    },
    "node": {
      "entry": { "kind": "command", "run": "node ../../../scripts/sb-send.mjs orders-in {input}" },
      "outputs": [ { "channel": "archive", "kind": "command", "run": "node ../../../scripts/sb-drain.mjs archive-out {out}" } ],
      "outcomeCommand": "node ../../../scripts/dlq-outcome.mjs orders-in {case}"
    }
  }
}
```

- **`gate`:** `true` puts the interface in the CI gate (`ci-templates/`). Set it when the Node.js build starts, so interfaces that aren't built yet don't block merges.
- **`capture.groupBy`:** `interchange`, `service`, `activity` or `window:<seconds>`. `windowSeconds` (default 30) is the window used when exports are merged, or when a group can't be found by ID.

### Entry kinds

| Kind | How the input is sent |
|---|---|
| `http` | POST/PUT the input. For SOAP, set `trigger.soapAction` in `case.json`. |
| `file` | Write under a temporary name, then rename. |
| `command` | Run any command. Placeholders: `{input}`, `{case}`, `{caseDir}`, `{run}`. |

### Output kinds

| Kind | What is collected |
|---|---|
| `http-response` | The HTTP response to the entry call. |
| `folder` | Only the files that appear during this run. |
| `command` | A command that writes files into `{out}`. |

### Outcomes

- **`outcomeCommand`** prints `{"status": "...", "detail": "..."}`. Placeholders: `{since}` (run start) plus the entry ones. A status of `running` is asked again until `timeoutMs`. Error cases need `timeoutMs` longer than RetryCount × RetryInterval.
- **BizTalk:** `Get-BtInstances.ps1 -AsOutcome` reports `suspended` when a matching instance is suspended.
- **Node.js:** where BizTalk suspends, Node.js dead-letters. The node target's `outcomeCommand` reads the dead-letter queue (or the service's error store) for this case and prints `{"status":"suspended","detail":"<reason>"}` when the message is there, `{"status":"completed"}` otherwise. Without it, error cases can't match.
- **Queues (Service Bus, MSMQ, MQ)** use `command` entries and outputs. Write small scripts in the project with the client library: `@azure/service-bus` for Service Bus, PowerShell for MSMQ. In CI, use the Service Bus emulator or a test namespace.

## Capture export (`index.json`)

`Export-BtTracked.ps1` and `record-proxy` write the same layout, and `cases-from-capture` reads it:

```
<export>/
  index.json                 { "raw": true, "masked": false, "messages": [ ... ] }
  msg/<id>.body              message body, bytes as received
  msg/<id>.context.json      context properties [{ "name", "namespace", "value" }] (tracking only)
```

Each message: `messageId`, `timestamp` (ISO), `direction` (`Receive` | `Send`), `port`, `adapter`, `url`, `interchangeId`, `serviceInstance`, `activityId`, `fileName`, `status` (recorded HTTP status), `headers` (content-type, soapaction, correlation IDs), `body`, `context`, `error`.

- **`raw: true`** means unmasked. `cases-from-capture` refuses it unless `--allow-raw` is passed (test data the client exempted). `mask` writes a copy with `raw: false, masked: true`.
- **Several exports** can be passed together, for example a tracking export plus a `record-proxy --role backend` recording: `cases-from-capture <exportA> <exportB> --interface <dir>`. Messages from the other exports join a group by time window.

## case.json (`cases/<id>/`)

```json
{
  "id": "X-0007",
  "source": "capture | sample | synthetic",
  "path": "happy | credit-limit-exceeded | error | ...",
  "tags": ["@REQ-021"],
  "trigger": { "file": "input.xml", "fileName": "orders_123.xml", "headers": {}, "soapAction": null },
  "backends": { "sap": [ { "match": { "soapAction": "urn:CreateOrder" }, "respond": { "status": 500, "file": "backend/sap-1.xml" }, "note": "back end answered with a fault" } ] },
  "faults": [ { "backend": "sap", "mode": "fail-first:2" } ],
  "timeoutMs": 600000,
  "notes": "why this case exists"
}
```

- **Fault modes:** `fail-first:N`, `status:CODE`, `delay:MS`, `drop`.
- **Mock routing:** point the port or client at `http(s)://<mock>:8099/<backend>/...`.
- **`observed/`** (from `cases-from-capture`) holds what production did, in the run format below. If it contains back-end faults, its outcome is `unknown` until someone confirms what BizTalk did.

## result.json (a run, expected result or observed result)

```json
{ "outcome": { "status": "completed | error | suspended | timeout | running | unknown", "detail": "..." },
  "outputs": [ { "channel": "archive", "file": "outputs/01-archive.xml", "meta": { "fileName": "SO-1.xml" } } ],
  "calls":   [ { "backend": "sap", "method": "POST", "path": "/orders", "soapAction": "urn:CreateOrder", "request": "calls/001-sap.req", "status": 200 } ] }
```

## rules.json (every rule needs a `why`; rules without one are refused)

```json
{ "ignore":          [ { "path": "//Header/MessageId", "why": "a new GUID per message (differed between two BizTalk runs)" } ],
  "pattern":         [ { "path": "//Header/CreatedAt", "regex": "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}", "why": "stamped at send time; the format must still match" } ],
  "unordered":       [ { "path": "/Order/Lines/Line", "key": "LineNo", "why": "receiver sorts lines (DEC-004)" } ],
  "numeric":         [ { "path": "//Amount", "why": "10.50 = 10.5 for the receiver" } ],
  "trim":            [], "caseInsensitive": [],
  "ignoreMeta":      [ { "field": "fileName", "why": "contains the message id" } ],
  "ignoreChannels":  [ { "channel": "http-response", "when": "production", "why": "production tracking didn't record the HTTP response" } ],
  "outputs":         { "unordered": true },
  "calls":           { "ignoreCrossBackendOrder": false } }
```

- **Path syntax:** `/a/b/c` is exact, `//c` matches at any depth, `*` is one step, `@x` is an attribute, `$.a.b` is JSON-style. Names are local, so namespace prefixes don't matter.
- **`pattern`:** the values may differ, but both must match the regex. Prefer it to `ignore` for timestamps and generated IDs, so a format change is still caught.
- **`ignoreChannels`:** skips an output channel. With `"when": "production"` it applies only to `prove`'s production-vs-run-A cross-check, so `check` still compares that channel. Use it only for a channel one side can't observe.
- **`scope`** limits a rule to `calls/<backend>` or `outputs/<channel>`.
- **Approval:** changing `rules.json` or `expected/` makes `check --strict` fail until someone runs `approve --by --reason [--decision DEC-nnn]`.
- **Verdicts:**

| Verdict | Means |
|---|---|
| IDENTICAL | No differences. |
| EQUIVALENT | Every difference is allowed by a named rule. |
| DIFFERENT | Anything else. |

## masking.json (production data, and test data if the client decides so)

```json
{ "default": "token",
  "rules": [ { "path": "//OrderId", "method": "keep" }, { "path": "//Country", "method": "keep" },
             { "path": "//Customer/Email", "method": "email" }, { "path": "//Payment/CardNumber", "method": "luhn" } ] }
```

Methods: `token`, `luhn`, `email`, `redact`, `keep`. The last matching rule wins.

Prefer `"default": "token"` with an explicit keep-list, because names and addresses can't be detected by the scan. `mask` also masks file names and URLs in `index.json`, and context values in `*.context.json` (routing property names and their values are kept).

## Notes, facts, handoffs, gaps (Markdown)

- **NOTES.md:** what the interface does; how to run it; **Patterns** (from `map-biztalk-to-node`); quirks; what was tried and learned; open questions; **Pilot** measures. The "State" line is a summary of evidence (cases, approval, check results), not a field to set by hand.
- **facts.md:** BizTalk facts with citations (`file` + element or shape). Each fact is marked **attested** (seen in cases) or **read from code only**.
- **handoff.md:** one section per KAccelerate or KIT testing skill: the inputs prepared for it, and what came back. The template lists them by step.
- **gaps.md:** one entry per gap, each with its kind, both positions with sources, what it probably means, and a recommendation. The template has the shape.

## AsyncAPI

`bt2node asyncapi --inventory migration/inventory.json --app <app> --out docs/api/<app>.asyncapi.yaml` drafts an AsyncAPI 3.0 file: one channel per receive location and send port, with addresses, adapters and decoded subscription filters. Payload schemas are left as references to fill in.

## Interop with the other skills

**KAccelerate** (20 skills, from `ks-ba`, `ks-fde`, `ks-product` and `ks-ops`) and **KIT testing** (4 skills), both installed with this pack (see `tools/kaccelerate/COPILOT.md`): `set-up-test-framework`, `design-tests`, `automate-tests`, `trace-coverage`.

The KAccelerate skills save their files where `project-context.md` (in `tools/kaccelerate/<plugin>/references/`) says. A migration repo usually has **no KAccelerate master repo**, so it is its own record, and they use the folders below; when a folder for that kind already exists, they use it. If the team does run a master repo, the same files go to its `artifacts/` and `specs/` folders instead.

| Item | Where it lives (no master repo) | Rule |
|---|---|---|
| Contracts | `docs/api/` | AsyncAPI from this pack goes there too. JSON Schema and OpenAPI from `design-api-contract`. |
| Rules, states, mappings, decision tables | `docs/rules/RUL-*`, `docs/states/STA-*`, `docs/data-mapping/MAP-*`, `docs/decision-tables/DT-*` | KAccelerate writes them in its own formats. This pack never writes these files. |
| ADRs, architecture | `docs/architecture/adr/`, `docs/architecture/` | Written by `write-adr` and `design-solution`. This pack only writes ADR inputs in `handoff.md`. |
| Decisions | `docs/client-register/` (`track-decisions`) | Use its `DEC-nnn` IDs in `rules.json` reasons and approvals. `migration/decisions.md` is only a fallback, with `Q-nnn` IDs; move items to the register when it appears. |
| IDs | `ks-trace` when installed, else `python .ks/bin/ks-trace-lite next-id <PREFIX>` (installed with the pack) | Never invent RUL, STA, MAP, DT, DEC or ADR IDs. |
| Test tags | Replay case `tags` and the JUnit names from `check` | Carry story and requirement tags (`@<STORY> @REQ-nnn`), so `trace-coverage` (KIT) can count replay tests. |
| With a master repo | Specs live in the master repo; `.ks/master/` is a read-only copy | Propose changes there; never write into `.ks/master/`. |
