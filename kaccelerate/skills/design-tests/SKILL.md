---
name: design-tests
description: Design testing scaled to risk - a system-level test design, an epic test design with P0-P3 scenarios, or a release test plan - from the requirements, NFRs, architecture and stories. Use when asked for a test plan, strategy or design.
---

> **From KAccelerate** (`ks-fde/design-tests`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration. This is one of the four testing skills the approach lists under KIT. If the KIT team has set the repo up as a KIT project (`kit.project.yaml`), use their `ks-kit` skills instead.

# Test design

The test design says **what will be tested, at which level, how hard, and when it's done**, in proportion to the risk. It's for the delivery team and the client: short, specific, traceable.

Read first: `tools/kaccelerate/ks-fde/references/risk-and-priority.md` (risk scoring, test levels, P0–P3), `tools/kaccelerate/ks-fde/references/clarification-policy.md` and `tools/kaccelerate/ks-fde/references/project-context.md` (samples for `design-tests`, and standards).

## 1. Which design

From the request; ask once only if it's still unclear (headless: pick by the rule in brackets).

| Mode | When | Output |
|---|---|---|
| **System** | before or early in building: "test strategy", "what are the risks?" [no stories yet] | `docs/testing/test-design-system.md` |
| **Epic** | an epic is named, or "how should we test <feature>?" [an epic key is given] | `docs/testing/test-design-<EPIC-KEY>.md` |
| **Release** | "test plan for release 1.2", a sprint, a scope change [a release or sprint is named] | `docs/testing/test-plan-<release>.md` |

Outputs go in the app repo's `docs/testing/` (or the folder the stack conventions name). An existing file for the same scope is updated, not duplicated: keep its risk IDs.

## 2. Inputs

All modes: the BRD's scope (`.ks/master/artifacts/brd/BRD.md`), the REQs and their NFRs (`artifacts/requirements/`), open assumptions (`artifacts/assumptions.md`), the architecture, ADRs, contracts and data model (`specs/`), the UX specs for screens, and the project's past incidents and lessons in KAccelerate if you can reach them. Stories are read live: Jira through the Atlassian connector (`jira_project` in the manifest), or `gh issue list` when the project has no Jira. Epic mode: that epic's stories and acceptance criteria, plus the system design if one exists. Release mode: the release's or sprint's stories. Also read what's already automated (`tests/`, the CI workflow) so the plan builds on it.

Missing inputs you can't do without (system mode with no requirements or architecture; epic mode with no stories): say what's missing and stop.

## 3. Testability (system mode)

Review the architecture for:
- **Controllability:** can tests set up state (seed data, test accounts), stub external systems at their boundary, inject faults?
- **Observability:** logs, metrics, traces, error responses specific enough to assert on?
- **Reliability of tests:** isolation, repeatable environments, safe parallel runs?

Lead with the concerns, each with what's needed and who decides; then what's already good. Mark architecturally significant requirements (NFRs and rules that shape the design) as **actionable** or **for information**. Testability changes to the architecture go to the architect as a change request; `.ks/master/` is read-only.

## 4. Risks

Build the register with the reference's procedure: gap statements from the sources, one risk per gap, `R-001…` in source order, category, probability, impact, score, and mitigation with owner and date for every score of 6 or more. Release mode: start from the system or epic register if one exists and add what this release changes (new integrations, money or data changes, regulatory rules, areas with past incidents).

**NFRs:** for each one in scope (performance, security, reliability, accessibility, data retention, …), take its measurable threshold from the REQ or BRD. No threshold: mark it **UNKNOWN** and raise it (clarification policy; an effort-changing NFR is material). Plan the evidence that will prove it later (a load test, a scan, a monitor, a CI report). This skill plans NFR evidence; the audit-nfrs skill judges it once it exists.

## 5. Coverage

Break each requirement and each risk into atomic scenarios. For each: the test level (where the failure first becomes observable), the priority (P0–P3, with the consequence and the workaround in a note), how it gets written (unit, component and integration with the build-story skill; API, end-to-end, accessibility, performance and security with the automate-tests skill), and its link (the REQ, the story key, the `R-nnn`). Every scored risk gets exactly one primary scenario row; its other cases go in that row's notes. Every must-have REQ maps to at least one scenario. No duplicate coverage across levels.

Then, briefly:
- **Execution:** every PR (functional tests, if under about 15 minutes), nightly (slower suites), weekly or before release (performance, long-running).
- **Effort:** ranges per priority (P0 "~20–30 hours"), never false precision.
- **Gates:** P0 pass 100 %; P1 pass ≥ 95 %; high risks mitigated before release; evidence identified for each NFR; plus the project's own exit criteria (no open blocker or critical defects, accessibility review passed).
- **Entry and exit criteria:** entry from the dependencies and blockers (environments, seed data, test accounts, stubs); exit from the gates.
- **Not in scope:** each exclusion with why and how its risk is covered elsewhere.
- **Interworking and regression:** the neighbouring services and existing tests that must still pass.

## 6. Write it

**Choose the template** (`tools/kaccelerate/ks-fde/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `test-plan`. The layouts below are the recommended one's (risk-based test design); the formal and UAT templates reorganise the same analysis. Start the document with a short front-matter block holding `template: <id>`.

**System and epic designs:**
1. Summary: scope, the top risks, the gate.
2. Not in scope.
3. Testability concerns and what's good (system mode).
4. Risk register: high, medium and low bands (columns: ID, category, description, P, I, score, mitigation / owner / date).
5. NFR plan: each NFR, its threshold or UNKNOWN, the planned evidence.
6. Coverage plan: P0, P1, P2, P3 sections; columns: scenario, level, REQ / story, risk, owner, notes.
7. Execution, effort, gates, entry and exit criteria, interworking and regression.
8. Assumptions and open questions.
9. **Handoff:** the P0 and P1 scenarios worth adding to stories as acceptance criteria (a proposal for the product owner; never edit Jira yourself) and what developers must build for testability (test ids, seeding endpoints, stubs).

**Release plan:** scope and out of scope; the traceability table (REQ → stories → planned tests, with priority); risks and coverage; environments and test data (no real personal data); entry and exit criteria; roles; schedule.

Then save it: in the app repo, on a branch named with a story key (`chore/<KEY>-test-design`, using the epic's or a test task's key; commits on branches without a key are refused). Run the architecture check (the check-architecture skill) before the commit (the commit hook requires it), commit, and open a PR, or hand it to the person to save.

## 7. Summary

The top risks with their scores, coverage gaps (a must-have REQ with no scenario, an NFR with no threshold), the gate, and what's needed from whom (the FDE who owns the architecture, the PO, the FDEs building it). End with the clarification policy's count line.

## Rules

- **Trace everything:** a scenario without a REQ, story or risk is out of scope; a must-have REQ without a scenario is a gap you report.
- **Every risk from a source.** No risks "because systems like this usually have them".
- **No real personal data** in plans or test data.
- Stories and bugs stay in Jira or GitHub issues; read-only on `.ks/master/`.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
