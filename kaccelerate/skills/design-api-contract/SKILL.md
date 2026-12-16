---
name: design-api-contract
description: Write or change OpenAPI 3.1 (or RAML for MuleSoft) contracts in specs/contracts/ with trace links, entity-named schemas and mock payloads, as proposals classed breaking or not. Use when asked to design or update an API, endpoint or contract.
---

> **From KAccelerate** (`ks-fde/design-api-contract`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# API contract

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-fde/references/save-to-master.md` §0.

Contracts let UI and API work run **in parallel**: the UI builds against the examples, the API implements the contract. Every operation traces to the requirements and entities it serves.

Read first:
- `tools/kaccelerate/ks-fde/references/proposals.md`;
- `tools/kaccelerate/ks-fde/references/trace-conventions.md`;
- `tools/kaccelerate/ks-fde/references/clarification-policy.md`;
- `.ks/project.yaml` (`stack`; MuleSoft stacks use RAML).

**Samples and standards:** before drafting, follow `tools/kaccelerate/ks-fde/references/project-context.md` ("Samples and standards") for `contract`: read the project's samples and the standards that apply, and match them.

## Steps

1. **Load** REQs and stories context, `DM-*` entities, the ARCH container view (which container owns the API), and existing contracts.
2. **Choose the template** (`tools/kaccelerate/ks-fde/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `contract`. The steps below are the OpenAPI (recommended) one's; an event or GraphQL template keeps the same trace keys and adds the traced index file it describes. Record the choice as a top-level `x-template: <id>` in the contract (YAML contracts have no front-matter).
3. **Design the operations:**
   - one `operationId` per operation, camelCase, verb first (`submitClaim`, `getClaim`);
   - `components.schemas` reuse DM entity names (`Claim`, `Policy`);
   - a project sample's conventions carry over too: its extension keys, tags, naming and layout, next to `x-trace` and `x-derived-from`.
4. **On every operation, set:**

```yaml
operationId: submitClaim
x-trace: API-submitClaim                 # must be "API-" + operationId
x-derived-from:
  - { id: DM-Claim, version: <ks-trace version specs/data-model/DM-Claim.md> }
  - { id: REQ-014,  version: <…> }
  - { id: PRM-001,  version: <…> }   # when its roles come from the permission matrix
```

5. **Examples:** at least one example per response and request body, realistic and synthetic (no real people). Include the business-rule error case (e.g. 422 "submission window exceeded").
6. **Errors:** use a shared `Problem` schema (RFC 9457 style: `type, title, status, detail`).
7. **Changes to an existing contract:**
   - classify each one additive or breaking (`tools/kaccelerate/ks-fde/references/proposals.md`);
   - write `.ks/proposal.md` with dependents from `ks-trace impacted API-<op> --json`;
   - list affected consumers (app repos and modules).
8. **Validate:** `ks-trace validate`, which checks `x-trace`. If an OpenAPI linter is available (`npx @stoplight/spectral-cli@6.17.1 lint <file>`), run it and fix errors.
9. `python3 .ks/bin/ks-sync push "arch: propose <api> contract change [API-…]"`. It becomes a proposal for the FDE who owns the architecture.

## File layout

- `specs/contracts/<service>.openapi.yaml`: one file per service or container from the ARCH view.
- File-level front-matter isn't used for YAML contracts. Traceability lives in `x-trace` / `x-derived-from` per operation, and the version is per operation (`ks-trace version` prints them).

## Rules

- **No operation without `x-trace` and `x-derived-from`.**
- **Permissions:** when `artifacts/permissions/PRM-*.permissions.json` (in the master repo; `.ks/master/` in an app repo; in an existing product's own repo, where it keeps its permission matrix, by default `docs/permissions/`) exists and is approved, the roles and each operation's authorisation (its `security` and the roles allowed) come from it, never re-derived; a mismatch with the requirements or the model is raised to the BA, not resolved here. Its resource and action keys match the contract's resources and operations, and anything not listed is denied: record the roles and scopes on the operation (`x-roles`, or the contract's security requirement) and record the matrix in the operation's `x-derived-from` as `{ id: PRM-nnn, version: <…> }` at its current version (`ks-trace version PRM-nnn`; the export's `built_from.version` is the same number), naming its revision in the operation's description or `x-roles` (never in `x-trace`, which is the operation's own ID): a change to the matrix then marks the operation for review; a `with_approval` scope needs the approval step in the contract. An export not yet approved is provisional: flag it as an open item.
- **Validation rules mirror the data model.** If the DM says 60 days, the contract's description and the 422 example say 60 days too.
- **Versioning:** a breaking change means a new major path version (`/v2/…`) or an explicit migration note in the proposal. Never break silently.
- **Mocks:** the delivery plugin points UI stories at these examples. Keep them valid against the schema.
