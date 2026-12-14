# BizTalk facts for migration work

These are researched facts. Items marked *(confirm on site)* depend on version and install.

## Where facts live in each artifact

| Artifact | File | What to pull out | Watch for |
|---|---|---|---|
| Bindings | `*BindingInfo.xml` | Receive locations (address, adapter, pipeline); send ports (address, adapter, retry, ordered delivery, backup transport, filter); send port groups; orchestration port bindings | Filters are XML inside an attribute (`bt2node inventory` decodes them). Addresses differ per environment. Passwords are never exported. |
| Orchestration | `*.odx` | Shapes: Receive (Activate starts it), Send, Construct/Transform, Decide, Loop, Listen, Parallel, Scope (none, atomic or long-running), Compensate, Throw/Catch, Call/Start, Delay, Call Rules. Also correlation sets, and port bindings (direct, specified, dynamic). | Convoys (Listen or Loop over receives following a correlation set). Direct binding means routing on promoted properties. Expression shapes hold C#. |
| Map | `*.btm`; compiled XSLT in the map assembly | Links, functoids, scripting functoids (inline C#, inline XSLT, external assembly), custom XSLT, database lookups, cross-reference | `Export-BtMapXslt.ps1` writes the compiled XSLT (`TransformBase.XmlContent`) and the extension objects (`XsltArgumentListContent`). Scripting functoid ID 260 *(confirm on site)*. |
| Schema | `*.xsd` | Roots, target namespace, promoted and distinguished fields, flat-file annotations, envelopes, imports | Property schemas define routing fields. |
| Pipeline | `*.btp` | Stages and components; custom components | Custom components are .NET: find the source, or decompile with ILSpy. |
| Custom code | helper `*.cs` / assemblies | Helpers called from expressions or functoids, custom functoids, custom adapters | Describe the behaviour, not the code. |
| Business rules | BRE export `.xml` | Policies, versions, rules, vocabularies, fact types | Database facts read live data. |
| Published services | `.svc`, `.asmx`, WSDL | Who calls in, and how | These are consumer entry points. |
| BAM, SSO config | Tracking profiles; SSO affiliate apps | Milestones people watch; runtime config values | SSO values may be secrets: record names only. |

## Exports

- `BTSTask ListApps`, `ExportBindings`, `ExportApp` (MSI). Passwords are stripped. `Export-BtBindings.ps1` wraps these.
- No source? Unpack the MSI:
  1. `msiexec /a App.msi /qb TARGETDIR=C:\unpacked` (an administrative install: it extracts files and registers nothing).
  2. In the output, `ApplicationDefinition.adf` (XML) lists every resource in the application: assemblies with their type (BizTalk, .NET), bindings, policies, pre/post scripts. Use it as the checklist of what to look at.
  3. Resources may sit in nested `.cab` files; expand them with `expand -F:* x.cab <dir>`.
  4. BizTalk assemblies hold the compiled maps, schemas and orchestrations. `Export-BtMapXslt.ps1` reads the map XSLT from them; use ILSpy (`ilspycmd -p -o out x.dll`) for orchestration and C# logic.

  Confirm the layout on site: it varies with how the MSI was exported.
- Microsoft's **Azure Logic Apps Migration Agent** (a VS Code extension; GitHub Copilot chat agents) parses BizTalk source or MSIs into an inventory and a dependency graph, with gap analysis. Use its **Discovery** as a cross-check: it writes `.vscode/migration/discovery/` (including `flow-groups.json`). Its conversion targets Logic Apps, not Node.js. Some ideas in this toolkit (grouping by orchestration and call chain, the MSI unpacking steps, reading `.odx` designer properties) were informed by studying it (MIT licence); no code was copied.

## Tracking and capture

- **Reading message bodies:** bodies sit compressed in BizTalkDTADb. Read them with `Microsoft.BizTalk.Operations.BizTalkOperations.GetTrackedMessage(Guid, TrackingDatabase)`, which `Export-BtTracked.ps1` wraps. Fallbacks:
  - WMI `MSBTS_TrackedMessageInstance.SaveToFile` (slow)
  - DtaSpy (raw SQL decode, unmaintained)
- **Finding message IDs:** query the `dtav_MessageFacts` view. Its columns differ by version *(confirm on site; the script checks and lists them)*.
- **Linking messages into an exchange:** use the interchange ID, the service instance, or the activity ID. A two-way send port pairs a request with its response.
- **What tracking misses:**
  - transport metadata (HTTP headers, SOAP envelope, MQ properties); some of it is in context
  - properties marked sensitive
  - failures before a tracking point
  - whether a tracking point sits before or after a map is ambiguous in the docs; check on one flow
- **Settings to ask for:**
  - per receive port: request before port processing (the wire input)
  - per send port: request after port processing (the wire output), and response before processing on solicit-response ports
  - message body tracking on the pipelines those ports use
  - group-level tracking on
- **Costs:** body tracking costs storage and throughput. Use a bounded window, and export before the DTA purge job (`dtasp_BackupAndPurgeTrackingDatabase`) removes data. Keep DTA well under 15–20 GB.
- **Other capture points:**
  - HTTP/SOAP: `bt2node record-proxy`, a recording reverse proxy that writes the same index as the tracking export
  - WCF: message logging in `BTSNTSvc(64).exe.config`
  - LOB adapters: their own tracing
  - HTTP: System.Net tracing
  - files and queues: an archive send port with the same filter
  - SQL: Extended Events

  Logs from production contain personal data.

## Replaying through BizTalk (non-production only, with the owner's agreement)

- **Repointing:** `Set-BtSendPorts.ps1` changes the **address only** and snapshots the originals first. `-Restore` puts them back exactly. Re-importing bindings would need passwords re-entered.
- **LOB adapters** (WCF-SAP, WCF-SQL, WCF-Oracle) raise their own fault types, and orchestrations catch them by type. A mock behind another transport changes that behaviour, so prefer a sandbox back end there.
- **Other subscribers:** other applications in a shared group may subscribe to the same messages. List every port that can fire, and control or stop each one.
- **Addresses the port doesn't control:** dynamic send ports and HTTP calls from code ignore port addresses. Use a proxy, or override the configuration that holds the address.
- **Speed:** `RetryInterval` is at least 1 minute, so lower it for replay and compare attempt counts. Delay and Listen shapes and batch windows can take a long time.
- **Leftovers:** terminate leftover instances between cases (`Get-BtInstances.ps1 -Terminate`). Sequential convoys leave zombies.

## Instances and health

- **WMI `MSBTS_ServiceInstance`:**
  - ServiceStatus: 2 active, 4 suspended (resumable), 8 dehydrated, 32 suspended (not resumable)
  - ServiceClass: 1 orchestration, 4 messaging
- **Baselines:** `Get-BtBaseline.ps1` gives volumes per port, durations (p50/p95) and final states per service, from event tracking.
- **Thresholds:** more than about 200k suspended is too many, and the MessageBox should stay around 5 GB or below.
- **SQL Agent jobs** that must run: TrackedMessages_Copy, the DTA purge and archive job, MessageBox cleanup, and Backup BizTalk Server. `Get-BtHealth.ps1` collects instance counts, sizes, jobs, event-log errors, and optionally a BizTalk Health Monitor run (`BHMCollect.exe`; *confirm switches on site*).

## Hidden behaviours to check on every interface

Ordered delivery and convoys · retries and backup transports · suspended vs failed · duplicates after host restarts · encoding and BOM · flat-file padding and trailing delimiters · culture and date formats in maps · debatching with partial failure · promoted-property routing · file rename and lock behaviour, zero-byte files · behaviour under month-end volume · DateTime.Now in maps and orchestrations.

## Support dates

- BizTalk 2016: extended support ends 11 Jan 2027.
- BizTalk 2020: mainstream support ends Apr 2028, and extended support ends Apr 2030.
