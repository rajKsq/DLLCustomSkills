---
name: trace-coverage
description: Trace requirements and stories to the tests that prove them, class each criterion fully, partly or not covered, list gaps by priority and give a PASS, CONCERNS or FAIL gate. Use when asked "are we covered?" or "can we release?".
---

> **From KAccelerate** (`ks-fde/trace-coverage`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration. This is one of the four testing skills the approach lists under KIT. If the KIT team has set the repo up as a KIT project (`kit.project.yaml`), use their `ks-kit` skills instead.

# Trace coverage

You build the line from **requirement → story → acceptance criterion → test → result**, and decide from it whether the scope is ready. Coverage counts only what a test's assertions actually establish; a test that merely names a criterion doesn't count.

Read first: `tools/kaccelerate/ks-fde/references/risk-and-priority.md` (priorities, tagging), `tools/kaccelerate/ks-fde/references/trace-conventions.md` (IDs) and `tools/kaccelerate/ks-fde/references/clarification-policy.md`.

If the repo has `kit.project.yaml`, use KIT's link-criteria-to-screens skill instead (and KIT's trace matrix); KIT writes and validates the links.

**Salesforce stack** (`stack: salesforce-mulesoft` in `.ks/app.yaml`): also read `tools/kaccelerate/ks-fde/references/salesforce.md`. Apex tests run only in an org, so their results and coverage come from `ks-salesforce:platform-apex-test-run` against a sandbox or scratch org (CI can't run them): each test's outcome, and the coverage per class and org-wide. They count like any other test result (section 2), and Apex coverage is part of the gate (section 5).

## 1. Scope and the oracle

- **Scope:** a release or sprint, an epic, a story, or the whole project (ask once if unclear; headless: the open release, else the project).
- **Requirements:** the REQs in `.ks/master/artifacts/requirements/` that the scope's stories trace to (or all `status: current` REQs for the project), with their `priority` (must, should, could).
- **Stories:** read live: Jira through the Atlassian connector (`jira_project` in the manifest), or `gh issue list --label … --json number,title,body,labels,state` when the project has no Jira. Each story's `trace-REQ-nnn` labels link it to REQs; its acceptance criteria (Given/When/Then) are numbered `<KEY>-AC1…` in story order. Neither reachable: ask for an export (a JSON file) and say which you used. **Never copy stories into the repo.**
- **Priority** of each criterion: from the test design if one exists (`docs/testing/test-design-*.md`), else from the REQ (the reference's rule: must → P0 or P1, should → P1, could → P2).
- **Not traced:** a REQ in scope with no story is itself a gap (report it; the PO creates stories, with the create-stories skill in ks-ba). A story with no REQ label is listed as untraced.

## 2. Find the tests

Search every test file (unit, integration, API, end-to-end, `.feature`) for the story keys and REQ IDs in the scope, in the tag forms the stack uses (`@CLM-101`, `@pytest.mark.story("CLM-101")`, `@REQ-001`). Also read the test names and assertions near the code the criteria describe, to find tests that cover a criterion without the tag (report them as "untagged" so they get tagged). For each test note its file and line, level, priority tag, and whether it's active, skipped or marked as a known failure.

**Results:** the latest CI run on the default branch or the release branch (`gh run list` / `gh run view --log` or the uploaded JUnit reports), or run the mapped tests locally with the stack's commands if the person agrees. A test that failed, was skipped or didn't run is listed with the criterion but **doesn't count as coverage**.

## 3. Map and classify

For each acceptance criterion (and each REQ with no story):

| Status | When |
|---|---|
| **FULL** | every scenario the criterion states is established by active, passing tests, at one level or several |
| **PARTIAL** | part of it is established; an edge case, a negative path or a needed level is missing |
| **UNIT-ONLY** | only unit tests, and the criterion states something they can't reach (an HTTP status, a screen state, a path across components) |
| **INTEGRATION-ONLY** | only API or component tests, and the criterion states branch logic that needs unit proof |
| **NONE** | no test |

Decide by what the assertions establish, not by how many levels there are. Cite each counted test as `` `path:line` `` at the assertion that establishes the criterion. A test whose title claims the criterion but whose assertions don't establish it goes in a **rejected** list with the reason. Also note, per criterion: the contract's error responses tested or not, permission (allowed and refused) tested or not, happy path only.

A REQ's coverage is the weakest of its criteria.

## 4. Gaps

By priority: **critical** (any P0 below FULL), **high** (P1 below FULL), medium (P2), low (P3). For each: what's missing, the test to add (level, scenario) and how it gets written (unit and integration through the build-story skill; API and end-to-end through the automate-tests skill). Also list: duplicated coverage that adds nothing, untagged tests, rejected tests, failing or skipped tests.

## 5. Gate decision

Coverage % = criteria at FULL ÷ criteria in that group. Apply in order; the first rule that fires decides:

1. **P0 coverage below 100 %** → **FAIL**.
2. **Overall coverage below 80 %** → **FAIL**.
3. **P1 coverage below 80 %** → **FAIL**.
4. **P1 coverage 90 % or more** (or no P1 criteria) → **PASS**.
5. **P1 coverage 80–89 %** → **CONCERNS**.

On a Salesforce stack, before rule 1: **Apex coverage below 75 %**, org-wide or for an Apex class the scope changed → **FAIL** (production refuses the deploy). No coverage run to show: the gate can't be PASS; say so and ask for a `platform-apex-test-run` with coverage.

Then: any mapped P0 or P1 test currently **failing**, or coverage resting on a manual check with no re-runnable test, lowers a PASS to **CONCERNS** (never raises a FAIL). If `docs/testing/nfr-audit-*.md` exists for the scope, quote its overall status beside the decision; an NFR FAIL is a release blocker in its own right.

**WAIVED** is a person's decision, never yours: a named owner accepts a specific FAIL with a reason and an expiry. Record a waiver if one is given; it doesn't change the gaps or the percentages.

## 6. Write it

`docs/testing/trace-<scope>.md` in the app repo:
1. The decision and why in one line (`FAIL: P0 coverage 83 % (required 100 %); CLM-102-AC1 has no test.`), with P0, P1 and overall coverage.
2. Coverage summary by priority and by level.
3. The matrix: REQ → story → criterion → status → tests (`path:line`) → last result.
4. Gaps by priority, with the test to add and the owner.
5. Untraced REQs and stories, untagged and rejected tests, failing or skipped tests.
6. Actions: before release, this milestone, backlog.

Then a block other tools can read:

```yaml
trace_gate:
  scope: release-1.2
  date: 2026-10-29
  decision: FAIL
  p0: {total: 6, full: 5, pct: 83}
  p1: {total: 4, full: 4, pct: 100}
  overall: {total: 12, full: 10, pct: 83}
  critical_gaps: [CLM-102-AC1]
  apex_coverage: {org: 82, below_75: []}   # Salesforce stack only
```

Save it on a branch named with a story key (`chore/<KEY>-trace`; commits on branches without a key are refused), after the architecture check (the check-architecture skill; the commit hook requires it), and open a PR, or hand it over. Don't create or edit stories; propose missing ones and acceptance-criteria changes for the product owner.

## Rules

- **Only passing, active tests count.** A skipped, failing or unrun test is listed, not counted.
- **Every count can be checked:** each counted test is cited at its assertion.
- **The decision is computed by the rules above,** never adjusted by judgment. Disagreeing with it is a reason to ask for a waiver, not to change it.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
