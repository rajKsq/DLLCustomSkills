# What belongs in an app repo's agent context

Rules for the `update-agent-context` skill: what goes in the repo block of `CLAUDE.md`, how to judge what's already there, and how to explain both.

## Where it sits

An app repo's `CLAUDE.md` comes from the platform's template. Its sections ("Shared project context is in `.ks/master/`", "Plugins", "Stories", "How to build", "Incidents and hotfixes", "Stack conventions" with the `@.ks/stack/CLAUDE.md` import) are the organisation's way of working, the same in every repo. **Leave them as they are.** The stack's conventions live in `.ks/stack/CLAUDE.md`, from the stack pack.

What this repo adds goes in **one managed block**, after the template's sections and before `## Stack conventions`:

```markdown
<!-- ks:repo-context -->
<!-- Verified 2026-10-29 against 3f2a9c1e…. Managed by the update-agent-context skill; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## This repo

Claims intake for Northwind Mutual: the claimant portal and the Claims API. Planning and specs live in `.ks/master/`; stories in Jira (CLM).

## Policy

- Never hand-edit `src/api/generated/`: run `npm run codegen` from the contract.
- Never log claimant names or emails; use the claim id.

## Where things are

- Policy-system client: `src/api/policy/client.js`; its retry rules are in the module docstring.

## Running and verifying

- Integration tests need `docker compose up -d db` first and fail with a confusing timeout without it.
- Run single test files while iterating; the full suite takes about 9 minutes.

## Conventions that differ from the stack

- Dates cross the API as `YYYY-MM-DD` strings, never timestamps: the 60-day window is in calendar days.

## Known pitfalls

- Agents keep adding `jest` matchers; this repo uses Node's built-in test runner (`node --test`).

<!-- /ks:repo-context -->
```

Sections in that order. Leave out any section with nothing that passes its rule; never write an empty one. Terse imperative lines under plain headings; no prose beyond "This repo", no introduction, no summary. A fact appears only as the reason for an instruction ("Exclude `vendor/` from searches: it is 60 % of the files"). A prohibition names the alternative. At most two bold phrases in the block.

## The test for a line

Not "could an agent work this out?" but "what does it cost when it doesn't?": how long finding it takes, how likely the agent is to look in the right place in time, and what getting it wrong costs (a wasted search, or corrupt data). A line that stops the same rediscovery every session earns its place. A copy of something the agent reads more accurately first-hand doesn't: it rots and is paid for in every session.

## Admit

- **Policy the code can't express:** frozen or generated paths, secrets, security and compliance, data handling. From a person or an enforcing config, never inferred.
- **What configs can't say about running the project:** a service that must be up first, a slow suite, the real entry point, a check CI runs that the test script doesn't. The command the obvious guess gets right is already in `package.json`, `pyproject.toml`, the `Makefile` or CI; the caveat and the right command earn a line.
- **Conventions that differ** from the stack's conventions or the ecosystem's defaults. Only the differences.
- **Pitfalls with observed evidence:** a mistake an agent made here (recorded with the skill's "record"), the maintainer's memory of one, the same fix repeated in history. A surprising scan finding is a question to ask, not a line to write.
- **Behaviour you can't see from the repo** (replayed webhooks, a lying health check), once a person confirms it.
- **Rules across components**, when getting one wrong in one file breaks something elsewhere: who owns what, how data must flow.
- **Required tool and runtime versions**, read from the files that declare them, never from this machine.
- **Entry points and pointers** to where work lands.

## Leave out

| | Why |
|---|---|
| What the template, `.ks/stack/CLAUDE.md` or `.ks/master/` already say | Two copies drift; the template and stack pack are maintained centrally |
| Overviews, directory trees, stack lists | Read fresh, more accurately |
| Style rules a formatter, linter or hook can enforce | Propose the check instead |
| Platitudes ("write clean code") | Already the default |
| Command lists the obvious invocation already gets right | They drift the moment a script is renamed |
| Pasted code, changelog content, fast-changing facts, plans | Stale at once; plans belong in Jira and `.ks/master/` |
| History and edit narration | Git has it |

## Retire

A policy or pitfall goes only when the thing it guards is gone, or a person retires it. "Nothing has failed lately" is not evidence: a working rule erases its own evidence. Any other existing line goes only on one of four grounds:

1. **Stale or wrong:** what it refers to is gone, or it was never true (name the evidence).
2. **Enforced:** a hook, linter, formatter or CI check already fails the violation it names (a tool that merely covers the same files doesn't count).
3. **Harmful or contradictory:** it points agents at the wrong thing, or contradicts another live instruction and loses.
4. **The person approved this deletion**, asked as its own line item, never implied by approving a new block.

Brevity is not a ground, and "it's discoverable somewhere in the repo" is never on its own a ground.

## Size

Every line is paid for in every session, and instruction-following gets worse as the loaded text grows. Count the template, the stack conventions and any other always-loaded file too. Over budget: move the weakest lines out (to a linked doc with an observable trigger, or a check that enforces them); never raise the budget. A pointer out of the block names a trigger the agent can see ("before editing `src/importer/`, read …"), never one it must judge ("when the task is complex").

## The ledger (adopt and refresh)

Every instruction a person wrote is presumed intentional. Give each existing section and each independently meaningful line an entry, opened at `retain` or `rewrite`, settled as evidence arrives: `retain | rewrite | relocate | automate | delete`, each with its reason, evidence, the risk if it goes, a destination for a relocation, and whether it needs the person's approval. A rewrite that weakens or narrows a rule is a deletion of the lost part and is listed separately. A relocation into a file nothing reads is a deletion. A declined deletion, relocation or automation reverts to `retain`.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
