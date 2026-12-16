# Salesforce stack: which ks-salesforce skill for each step

<!-- The source is ks-fde/references/salesforce.md; ks-core carries an identical copy for its skills (plugins/tools/test_repo_plugin_sets.py checks it). Edit ks-fde's, then copy it. -->

For app repos whose stack is **salesforce-mulesoft**: `.ks/app.yaml` says `stack: salesforce-mulesoft`, and the repo
has `sfdx-project.json` and `force-app/`. Those repos also enable **ks-salesforce**, Salesforce's own
plugin, mirrored into K-Square's marketplace and one of the organisation's plugins. Its skills do the Salesforce work. Our skills keep their
own job around it: the branch, the story key, test-first, the architecture check, the commit trailers, the handoff
note, deviations and skill tracking all stay as they are.

How to use it:

- **Claude runs the skills; people don't type commands.** Run each one with the Skill tool, by its full name
  (`ks-salesforce:platform-apex-generate`). When you tell the person what's next, say it in plain words
  ("I'll validate the deploy against your sandbox"). Never ask them to type a slash command.
- **Metadata generators need their schema companion.** Whenever you run a metadata generator (object, field, tab,
  app, permission set, flexipage, list view, validation rule, value set, custom metadata, custom setting, report
  type, report, flow), also run `ks-salesforce:platform-metadata-api-context-get` in the same turn. For
  standard objects' fields (Account, Opportunity…), run `platform-data-and-tooling-api-context-get`.
- **Plugin missing** (no `ks-salesforce:` skills in this session): the repo's first session installs it.
  Ask the person to restart Claude Code in the repo; if it's still missing, tell them the platform team enables it.
  Don't build Salesforce metadata by hand meanwhile.
- **The person's laptop** needs Node LTS, the Salesforce CLI (`sf`) and Python 3 (the plugin's hooks and servers run
  on them), and a sign-in to a sandbox: `sf org login web --alias <name> --instance-url <the sandbox's My Domain
  URL or https://test.salesforce.com>`. `platform-environment-validate` checks it all.

## Keep each session lean

Org output is large, and everything read stays in the conversation and is sent again with every later message.

- **`sf` with `--json`, filtered to the fields you need**: pipe it through `jq` (or a one-line `python -c`) and
  keep only those fields, e.g. `sf org display --json | jq '.result | {username, instanceUrl}'`. Never print a
  whole JSON result to read one value.
- **Retrieve only the components you're changing**: `--metadata ApexClass:LoanService` or `--source-dir` for that
  component, or a small manifest. Never retrieve the whole org, a whole type or a whole package.
- **Debug logs are searched, not read**: save the log to a file (`sf apex get log ... > <file>`), then
  `grep -nE 'EXCEPTION|FATAL_ERROR|LIMIT_USAGE' <file>` (or the method you're after) and read a few lines around
  the hits (`sed -n`, `tail`). Never print a whole log.
- **SOQL selects only the fields needed, with a `LIMIT`**: no `FIELDS(ALL)`, and `LIMIT 20` or less unless the
  count is the point (then `SELECT COUNT()`).
- **Heavy exploration goes to a subagent** (the Agent tool): a broad search of the org's metadata, a large log, a
  describe of many objects. It works in its own context and hands back only its findings, so the output stays out
  of this conversation.

## Never production from here

Production changes go through the **release pipeline**: merge, then the release workflow for prod (KAccelerate's
Release button), after its approval. A local Claude session deploys only to a **sandbox or scratch org**.

- ks-core's hook refuses `sf project deploy start|quick|resume`, `sf project delete source` and the legacy sfdx
  deploys when the target org is production, or can't be classified (rule **DEV-5**, no override). Don't work
  around it, don't retry with another command form, and don't ask for production credentials.
- The same rule refuses anything else that changes a production org, or one it can't classify: anonymous Apex
  (`sf apex run`), record writes (`sf data create|update|upsert|delete|import …`, bulk too), `sf org delete`,
  permission, user and package changes. Only the person may go ahead: they give their reason (the hook's message
  says how), then confirm a permission dialog, and it's logged for the leads. Never add that override yourself.
  Deleting a sandbox always asks the person.
- Before any data change, even in a sandbox: show the org, the object, the exact filter and the record count, and
  wait for the person's yes. Never export real personal data from a client org to a local file: counts and record
  IDs only, unless the person confirms it's allowed.
- Telemetry is off in these repos (`SF_DISABLE_TELEMETRY`, `DO_NOT_TRACK`) and in K-Square's build of the plugin
  itself; turn it on only if the person asks. The plugin doesn't install other plugins and its suggestions to are
  off: plugins come only from the K-Square marketplace. Never set `SFDX_AUTO_DEPLOY`: nothing deploys on save.
- Read-only in production is fine when someone needs it for a diagnosis (a SOQL query, a debug log), with the
  person's own sign-in.

## The steps

| Step | Skill (`ks-salesforce:`) | Notes |
|---|---|---|
| Org setup | `platform-environment-validate`, then `dx-org-manage` | Sandbox or scratch org only (`config/project-scratch-def.json`; a scratch org needs a Dev Hub). Set the repo's default org to it (`sf config set target-org <alias>`). |
| Custom object | `platform-custom-object-generate` | From a `DM-<Entity>`: see the mapping below. |
| Custom field (picklist, lookup, master-detail, formula, roll-up) | `platform-custom-field-generate` | A picklist several objects share is a global value set instead. |
| Global or standard value set | `platform-value-set-generate` | |
| Custom tab | `platform-custom-tab-generate` | |
| Custom app (tabs, navigation, branding) | `platform-custom-application-generate` | A whole app across many types at once: `platform-lightning-app-coordinate`. |
| Permission set, field-level security | `platform-permission-set-generate` | Every new object and field gets access through a permission set, never a profile. |
| Lightning page (FlexiPage) | `platform-flexipage-generate` | |
| List view | `platform-list-view-generate` | |
| Validation rule | `platform-validation-rule-generate` | Data-model constraints the `DM-` spec states. |
| Custom metadata type and records | `platform-custom-metadata-type-generate` | Configuration that changes without a deploy (no hard-coded ids or endpoints). |
| Custom setting (per-user config, kill switch) | `platform-custom-setting-generate` | |
| Custom report type, report | `platform-custom-report-type-generate`, `platform-report-generate` | |
| Org-wide defaults, sharing rules | `platform-sharing-owd-configure`, `platform-sharing-rules-generate` | Only what an ADR decided (see below). |
| Apex classes and triggers | `platform-apex-generate` | Bulkified, `with sharing`, `WITH USER_MODE`; triggers call a handler (`.ks/stack/CLAUDE.md`). |
| Flow | `automation-flow-generate` | |
| Apex tests | `platform-apex-test-generate` (write), `platform-apex-test-run` (run, coverage) | Test-first: write and run them red before the code. Coverage at least **75 %** per class and org-wide (the deploy minimum); aim for 85 %. |
| Deploy-validate | `platform-deploy-validate` | Against the sandbox, with `--test-level RunLocalTests`. Before every deploy. |
| Deploy to a sandbox or scratch org | `platform-metadata-deploy` | After the validation passes. |
| Quick deploy | `platform-quick-deploy` | Of a validation that passed, to the same sandbox. |
| Destructive deploy | `platform-destructive-deploy` (manifest: `platform-manifest-generate`) | **Only after a ks-team-delivery approval gate** of kind `destructive` (the gate skill) was approved. Sandbox only. |
| Retrieve from an org | `platform-metadata-retrieve` | Changes someone made in the sandbox's Setup: retrieve them into `force-app/` so they're in the PR. |
| Debug logs, governor limits | `platform-apex-logs-debug` | |
| SOQL | `platform-soql-query` | **Read-only** in a diagnosis: queries only, no DML, no data changes. |
| Test data in a sandbox or scratch org | `platform-data-manage` | Invented data only; never production data. |
| Anonymous Apex | `platform-apex-anonymous-run` | Sandbox or scratch org only, never to change data in a diagnosis. |
| Apex and SOQL language servers | `platform-lsp-integrate` | Diagnostics before a deploy. |
| A new SFDX project | `dx-project-create` | Not in an app repo: the stack pack already made it. |
| Which capability or plugin fits | `platform-capability-search` | Plugins come only from the K-Square marketplace: don't install what it proposes. |

## Our specs as Salesforce metadata

| Spec | Salesforce |
|---|---|
| `DM-<Entity>` | A custom object `<Entity>__c` (API name from the entity name, `Loan_Application__c`; label the entity's name), or the standard object the data model names (`DM-Account` extends Account). Its description cites the `DM-` id. |
| A `DM-` field | A custom field, by type: text → Text (length from the spec) or Long Text Area; enumeration → Picklist (a global value set when several entities share it); number → Number (precision and scale from the spec); money → Currency; percentage → Percent; boolean → Checkbox; date → Date; timestamp → Date/Time; email, phone, URL → those types; a unique business key → Text, External ID and Unique. |
| A `DM-` relationship | Lookup; Master-Detail when the child can't exist without the parent (ownership, cascade delete, roll-up summaries). Many-to-many: a junction object with two master-details. |
| A `DM-` constraint (required, range, format, a rule across fields) | Required on the field when it's always required, otherwise a validation rule; the error message says what to do. |
| `API-<operation>` called on Salesforce | Apex REST: a `@RestResource(urlMapping='/<path>')` class with the operation's method, path, fields and status codes exactly as the contract says (contract-first). |
| `API-<operation>` for an integration between systems | A MuleSoft API: its contract in `mulesoft/api/` first (the project's contract format: OpenAPI 3.0 in the stack pack, or RAML where the project's ADR chose it), then the Mule implementation, built with the build-mule-integration skill (its check script included). Salesforce reaches it through a Named Credential. |
| Sharing, organisation-wide defaults, who sees which records | **ADRs** (`specs/adr/`, written by the FDE who owns the architecture, with the write-adr skill). Build only what an ADR decided; no ADR yet: ask that FDE for one, don't decide it in code. The `DM-` entity's `sharingModel` follows the ADR. |

The architecture check reads the same mapping: a custom object or field the `DM-` spec doesn't have, a field whose
type or relationship differs, an Apex REST resource the contract doesn't have, or a sharing setting or OWD no ADR
decided, is a finding.

## Tests and coverage

- Every class has `<Name>Test` with assertions that carry a message; never `SeeAllData=true`. Put the story key, or
  a hotfix's incident id, in the test method's name or a comment above it (`// CLM-123`).
- Run them with `platform-apex-test-run` against the sandbox or scratch org, with code coverage. Its results (pass,
  fail, coverage per class) are the evidence the coverage gate (the trace-coverage skill) uses: a criterion counts only when its Apex test
  ran and passed, and a class under 75 % is a gap.
- CI can't reach an org (it runs PMD, the metadata checks and spec validation): say in the PR which Apex tests you
  ran, where, and the coverage.
