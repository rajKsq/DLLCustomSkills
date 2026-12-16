---
name: audit-nfrs
description: Audit the NFRs against real evidence before a release (performance, security, reliability, maintainability), rating each PASS, CONCERNS or FAIL; no threshold or no evidence is never a PASS. Use when asked if we meet the NFRs before go-live.
---

> **From KAccelerate** (`ks-fde/audit-nfrs`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Audit the NFRs

You check each declared non-functional requirement against **evidence that exists**, and say plainly which pass, which are at risk and which fail. A requirement proves only the target; it is never evidence that the target was met.

Read first: `tools/kaccelerate/ks-fde/references/risk-and-priority.md`, `tools/kaccelerate/ks-fde/references/clarification-policy.md` and `tools/kaccelerate/ks-fde/references/project-context.md`.

## 1. Scope and thresholds

- **Scope:** a release, an epic or the system (ask once if unclear; headless: the system).
- **The NFRs,** in this order of preference: the test design's NFR plan (`docs/testing/test-design-*.md`), then the REQs (`.ks/master/artifacts/requirements/`, NFR-type requirements and NFR lines), the BRD's NFR section, the architecture and ADRs, the story. Only what a source **declares** is in scope; a checklist topic nobody asked for creates no finding.
- **Four audited domains:** **security**, **performance**, **reliability**, **maintainability**. Declared NFRs outside them (disaster recovery, accessibility, data retention, deployability, monitoring, quality of experience) are listed with their threshold and source, **recorded only**: no status.
- For each NFR record: an ID (domain plus label, kebab-case, for example `performance-page-load`), its exact label, its threshold, and where the threshold came from. **No threshold anywhere:** mark it **UNKNOWN**; it can't pass, and an effort-changing NFR without a target is a question for the BA (clarification policy).

Show the matrix (ID, domain, threshold or UNKNOWN, source) before gathering evidence.

## 2. Evidence

Look for evidence that exists in the repo, CI and the platform; never invent a path, figure or result.

| Domain | Where to look |
|---|---|
| Performance | load or performance test results (k6, JMeter, Locust, Playwright timings), CI artifacts, APM or monitoring exports, response times the person supplies |
| Security | SAST and dependency scans (`npm audit`, `pip-audit`, Dependabot or code-scanning alerts via `gh api`), the CI secret scan (gitleaks), auth and permission tests, a security review's findings (the review-security skill) |
| Reliability | CI run history (`gh run list --workflow ci.yml`: pass rate, flaky reruns), error-rate and uptime data, failover or retry tests, KAccelerate incidents for the project and their time to restore |
| Maintainability | coverage reports, duplication reports, dependency age and vulnerabilities, structured logging and error tracking in the code and config |

For each NFR, write down every observation that bears on it, with its file, URL or command and what it shows. A threshold document is not evidence. An NFR with no observation is an **evidence gap**: "<label>: no implementation evidence".

You may gather fresh evidence with the person's go-ahead: run the security scans the stack supports, read CI history, time the key pages or endpoints in a test environment. Never against production, and never with real personal data.

## 3. Rate

When subagents are available, rate the four domains in parallel (one context-free reviewer each, given the matrix and the evidence list for its domain, told to rate only the declared NFRs, from that evidence only); otherwise rate them yourself.

| Status | Meaning |
|---|---|
| **PASS** | evidence shows the threshold is met |
| **CONCERNS** | met with caveats, trending toward the limit, or evidence incomplete (no baseline, no monitoring, no owner); **any UNKNOWN threshold or evidence gap is at best CONCERNS** |
| **FAIL** | the threshold is breached, or a defect or vulnerability blocks confidence |
| **N/A** | doesn't apply to this system |

A result inside the threshold stays PASS even if it sounds bad (a moderate dependency finding passes a "no critical or high vulnerabilities" target). A domain's status is its worst NFR (any FAIL → FAIL; else any CONCERNS → CONCERNS; else PASS). The **overall status** is the worst domain. Every FAIL and CONCERNS gets an action: what to do, who owns it, and whether it must happen before release.

## 4. Report

Write `docs/testing/nfr-audit-<scope>.md` in the app repo:
1. Summary: the overall status, each domain's status, the release recommendation in one line.
2. The NFR matrix: ID, threshold and source, evidence, status, note.
3. One section per audited domain: each NFR with its evidence and reasoning.
4. Recorded-only NFRs: threshold and source, not rated.
5. Evidence gaps.
6. Actions: before release (FAIL and high-risk CONCERNS), next milestone, backlog; each with an owner.
7. Quick wins, and the monitoring and alert thresholds worth adding.

Then a small status block the release gate and the trace-coverage skill can read:

```yaml
nfr_audit:
  scope: release-1.2
  date: 2026-10-29
  overall: CONCERNS
  domains: {security: PASS, performance: CONCERNS, reliability: PASS, maintainability: CONCERNS}
  gaps: [performance-page-load]
```

Save it on a branch named with a story key (`chore/<KEY>-nfr-audit`; commits on branches without a key are refused), after the architecture check (the check-architecture skill; the commit hook requires it), and open a PR, or hand it over. Defects found (a vulnerability, a breached target) are raised in Jira, or GitHub issues when there's no Jira, through the triage-defect skill: preview, create on a yes.

## Rules

- **No evidence, no PASS.**
- **Never guess a threshold or a measurement.** Quote figures from the evidence.
- **No secrets or personal data** in the report: describe them ("an API key in the CI log").

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
