# BizTalk part → Node.js pattern

The first rows (orchestration, receive location, send port, correlation set, map, suspended message) are the approach's step 6 table, which the client approved. The rest are extensions, to be agreed in the design. The project's own design and ADRs (`docs/architecture/adr/`) override this table where they differ. Update both after the pilot.

**Error outcomes.** Where BizTalk suspends a message, the Node.js service dead-letters it. For parity checks, the `node` target's `outcomeCommand` reports a dead-lettered message as `{"status":"suspended"}`, so `check` can compare error outcomes (see `formats.md`).

| BizTalk part | Build it in Node.js as | Notes |
|---|---|---|
| Orchestration, short-lived | A **Service Bus consumer** that sends through an **outbox** | Receive (peek-lock), validate, transform, then write the result and the outgoing messages to the outbox in **one DB transaction**. A relay sends them. Make it idempotent on the message id (an inbox table). |
| Orchestration, long-running (waits, timers, correlation) | A **Durable Functions orchestrator** (`durable-functions` 3.x, Node v4 model) | Activities do the work. `waitForExternalEvent` raced against `createTimer` replaces Listen and timeouts. Orchestrator code must be deterministic (`context.df.currentUtcDateTime`, no I/O). Pass blob references, not big payloads: large payloads aren't supported for JavaScript. Use `continueAsNew` for long loops. |
| Receive location | A **queue consumer** or an **API endpoint** | Keep the caller's protocol unless the client decides otherwise. SOAP callers get a SOAP endpoint (`soap` 1.x, or an API Management SOAP facade). File/FTP receive becomes a blob or SFTP trigger feeding the queue. |
| Send port | An **outbound client** that sends **through the outbox** | A timeout on every call. Use **BizTalk's retry count** (`RetryCount` + 1 attempts) unless a decision says otherwise. A backup transport becomes a fallback client. Log each call in business terms (operation + key parameters). |
| Correlation set | The **orchestration's instance ID** | Derive the instance ID from the correlation values (`order-<no>`) so the next message finds it with `raiseEvent`. |
| Sequential convoy / ordered delivery | **Service Bus sessions** keyed by the correlation value | Session state holds convoy state. Watch lock renewal on long work. |
| Map | **The same XSLT on SaxonJS**, or rewritten in **TypeScript** | Compile at build time: `npx xslt3 -xsl:map.xslt -export:map.sef.json -nogo`. Inline C# (`msxsl:script`, the userCSharp functoids) can't run, so replace it with an imported `bt-compat.xsl` of `xsl:function`s, or move the logic to TypeScript. External-assembly calls (`ScriptNS0`) go to TypeScript. Check `msxsl:node-set()` (XSLT 3 temporary trees make it unnecessary). Expect small .NET vs Saxon differences in number and date formatting and whitespace, and cover every map with cases. SaxonJS is free but proprietary, so get legal sign-off. Very large maps can use a Saxon-HE (Java) sidecar. |
| Flat-file pipeline (disassemble/assemble) | A small parser/serializer generated from the flat-file XSD annotations (`b:recordInfo`, `b:fieldInfo`) | No npm library handles tagged multi-record layouts. Test byte for byte against captured files, including padding and line endings. |
| Envelope / debatching | Split in the consumer; one message per body | Outputs are compared as a set. Handle partial failure the way BizTalk does. |
| Custom pipeline component | A function in the consumer, or a pre-processing step | Port the behaviour, not the code. Decompile with ILSpy where there's no source. |
| Business rules (BRE) | A TypeScript rules module; decision tables as data | Database facts mean the rule reads live data: keep that dependency explicit. |
| Promoted-property routing (pub/sub) | A Service Bus topic plus subscriptions with SQL filters | The filters come from the binding filters in the inventory. |
| Atomic scope | One DB transaction inside one handler, or a redesign | Never span a transaction across a queue. Write an ADR. |
| Long-running transaction / compensation | A saga in the Durable orchestrator with explicit compensating activities | Name and test every compensation with a fault case. |
| Suspended message | A **dead-letter queue** plus a **replay tool** (list, inspect, fix, resubmit, audit) | The tool replaces resume in the admin console. |
| SSO config store | App settings plus Key Vault references | Only names go in the repo. |
| BAM / tracking | OpenTelemetry with the business keys, sent to Application Insights | Keep the milestones people watch today. The Node OpenTelemetry setup for Functions is preview, so check correlation early. |
| SQL back end | `mssql` / `tedious` | |
| SAP back end | The client's chosen route: HTTP/OData gateway, a BAPI service, or a sidecar | Check `node-rfc`'s maintenance status before relying on it. |

## Libraries

| Need | Use | Avoid / watch |
|---|---|---|
| XML DOM, XPath | `@xmldom/xmldom` + `xpath`; `fontoxpath` for XPath 3.1 | `libxmljs2` (unmaintained). `fast-xml-parser` drops namespaces, so it's fine for simple reads only. |
| XSD validation | `libxml2-wasm` | XSD 1.0 only, which matches BizTalk |
| Canonical XML | `xml-crypto` exclusive C14N | |
| Encodings | `TextDecoder('utf-16le')`, `iconv-lite` | BizTalk often sends UTF-16 with a BOM. Encoding is part of the output. |
| Service Bus | `@azure/service-bus` 7.9.x | No cross-entity transactions in JavaScript, which is why the outbox exists. Derive `messageId` from the outbox row so duplicate detection works. |
| Long-running work | `durable-functions` 3.x on the Durable Task Scheduler | Temporal is an alternative if the client prefers it. |
| Contract tests | Schemathesis (OpenAPI), Pact JS v16 (message pacts) | |
| Load tests | k6, or JMeter on Azure Load Testing | Azure Load Testing doesn't run k6 natively. |

## Every service is built to be testable

- **An injectable clock.** Replays set it to the time the expected result was produced.
- **Configurable outbound endpoints**, so replays can point them at the mock (`http://<mock>/<backend>/...`).
- **An entry point per trigger kind**, so a case's input can be fed in directly (HTTP, queue, file).
- **A correlation ID** taken from the input and passed on every call and log line.
- **Idempotency keys** on every side effect.
- **Structured logs** without personal data.
