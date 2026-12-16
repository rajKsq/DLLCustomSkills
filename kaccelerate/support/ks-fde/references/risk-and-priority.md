# Risk, test levels and priorities

Shared by ks-fde's testing skills (`design-tests`, `automate-tests`, `trace-coverage`, `audit-nfrs`), so a risk or a P0 means the same thing everywhere.

**The org's QA guidelines come first.** When the master repo (or its copy in `.ks/master/`) has `standards/qa-guidelines*.md` (the platform team's, sent to every project), its test levels, coverage rules, definition of done, defect severity scale, test-data rules and tooling for the stack override the defaults below where they differ. Say so in the output when they do.

## Risk register

**Find the risks from the sources, not from habit.** The same inputs should give the same register on every run.
1. List the **gap statements** in the sources (REQs, NFRs, BRD, ADRs, architecture, contract, stories, open assumptions, past incidents): a control that is absent, a behaviour known to be unsafe or destructive, a target unmeasured or unmet, an exposure unprotected, a release that can't be reversed.
2. Merge two statements only when they describe the **same** missing control.
3. One scored risk per merged gap. Acceptance criteria that only restate intended behaviour are covered by tests, not registered as risks.
4. No gap statement at all: one residual risk per story, from its most likely failure.
5. Nothing the sources don't support. A plausible concern with no source is an assumption or a question, not a risk. A control the sources say is already in place is a constraint you verify with a regression test, not a risk.

Each risk:

| Field | Values |
|---|---|
| ID | `R-001`, `R-002`, … in the order the gaps first appear in the sources |
| Category | `TECH` (architecture, integration), `SEC` (security, access, privacy), `PERF` (performance, capacity), `DATA` (integrity, loss, migration), `BUS` (business rule, money, compliance), `OPS` (deployment, monitoring, recovery) |
| Description | opens with the source's own words for the gap, then the consequence; cites the source (`REQ-002`, `ADR-001`, `SRC-006`) |
| Probability | 1 unlikely · 2 possible · 3 likely (a bare number in the cell) |
| Impact | 1 minor · 2 degraded · 3 critical (a bare number) |
| Score | Probability × Impact |
| Mitigation, owner, by when | for every score of 6 or more |

Bands: **high 6–9** (mitigate before release), **medium 3–4**, **low 1–2**. A band with no risks says so outside its table.

## Test levels

One level per scenario: **where the failure first becomes observable.** No duplicate coverage across levels.

| Level | When | Written with |
|---|---|---|
| Unit | the failure crosses no boundary: pure logic, rules, calculations | the build-story skill |
| Component | it lives in one rendered UI unit | the build-story skill |
| Integration | it crosses one owned store, queue, file or event boundary | the build-story skill |
| API | it crosses one service's HTTP or contract boundary | the automate-tests skill (the contract tests with the build) |
| E2E | it spans two or more deployables, a user journey, or a device | the automate-tests skill (ks-kit's on KIT projects) |

Decide by the component that lacks the control, as the sources describe it today. Accessibility, performance and security checks are types of check at one of these levels; say which in the scenario.

## Priorities

Decide on business impact, user reach and the workaround. The risk score supports the decision but doesn't make it.

| Priority | Meaning | Gate |
|---|---|---|
| **P0** | critical business, security, data-integrity or compliance impact **and** no safe workaround | must pass: 100 % |
| **P1** | core, frequent or complex behaviour with real user reach and a limited workaround | at least 95 % pass; 90 % covered for trace |
| **P2** | secondary behaviour, narrower reach, acceptable workaround | best effort |
| **P3** | rare, cosmetic or experimental, easy workaround | when time allows |

- A missing workaround alone doesn't make P0; both conditions must hold.
- A workaround is valid only if the business keeps working and the bad state is resolved. Pausing the system or hiding the symptom isn't one unless a source shows how to recover.
- A risk whose harm is only that another risk's harm lasts longer or reaches more people is P1 or lower; the risk that causes the harm carries the P0.
- For a latency or throughput target, say whether the source makes it a critical deadline or a recoverable degradation. Unstated: ask, don't guess.
- Without a test design, use the REQ's priority: `must` → P0 when it touches money, personal data, security or a regulatory rule, otherwise P1; `should` → P1; `could` → P2.

## Tagging

Tests carry the story key and, where the stack allows, the REQ and the priority, so trace and selective runs work: Playwright `test('submit claim @CLM-101 @REQ-001 @P0', …)`; pytest `@pytest.mark.story("CLM-101")` plus `@pytest.mark.p0`; Gherkin `@CLM-101 @REQ-001 @P0`. Follow the stack conventions (`.ks/stack/CLAUDE.md`) where they say otherwise.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
