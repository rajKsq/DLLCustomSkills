# Retrospective guide

An epic is many build sessions, each checked on its own. The retrospective reads the record the epic left and finds what no single ticket could show, then judges the epic against the criteria it set itself. **Every finding carries a source** (a ticket key, a change id or PR link, a file and line, an incident id). A claim you can't point at is not a finding: drop it.

## 1. Evidence inventory

Collect, noting the source of each, and record what's missing:

| Evidence | Where |
|---|---|
| The epic: description, outcome, done-when, boundaries, decisions | Jira epic or GitHub epic issue |
| Its tickets: criteria, status, Trace lines, comments, who and when | the tracker (children of the epic) |
| Requirements it covers, at the versions the stories traced, and now | `ks-trace list` / `ks-trace version`; REQ files |
| What shipped: PRs and changes per ticket key | `gh pr list -R <app repo> --state merged --search "<KEY>-"`, or `git log --grep <KEY>` in the app repo when it's local |
| Size of change per file over the epic | `git log --numstat` over the epic's changes, or the PRs' file lists |
| Reviews and checks | PR reviews and CI results on those PRs |
| Releases | KAccelerate `GET /v1/projects/<KEY>/releases` (or GitHub Releases) |
| Incidents and problems during or after the epic | KAccelerate `GET /v1/projects/<KEY>/incidents`, `/problems` |
| Lessons already captured | KAccelerate `GET /v1/knowledge/search?q=<area>` |
| Deviations recorded for the project | ask the person, or the portal's Deviations page |
| The previous epic's retrospective | `docs/retros/` in the master repo |

Missing evidence is never hidden. Each analysis says what it needed; when that's absent it records the narrower scope, so a reader can tell "checked and clean" from "never checked".

## 2. Analysis

**Aggregate views** (properties of the whole epic):
- **Requirements vs what shipped:** requirements silently dropped, behaviour nobody specified, intent reinterpreted between tickets, stories built against an old REQ version.
- **Duplication:** the same problem solved two ways in two tickets; a helper written twice.
- **Growth:** files that grew a lot over the epic though each change was small (rank by added lines, then open the top few before calling anything a problem).
- **Pattern drift:** naming, error handling, tests or module boundaries that diverge from the codebase's own conventions.
- **Architecture drift:** new dependencies across modules, layering the architecture (`specs/architecture`, ADRs) rules out; the check-architecture skill helps here.

**Delivery views** (for the delivery lead):
- flow: tickets reopened, long in review, blocked and why; scope added mid-epic; re-slices (`Decision:` lines);
- quality: incidents and defects traced to the epic's work; tests missing for criteria; deviations from the platform's rules;
- the split: were stories the right size; did the tracer bullet come first; what waited on whom.

**Behaviour:** if the epic changed what users can do and there is a running environment, check the main flows end to end and record what you saw; otherwise say they weren't exercised. Passing tests aren't a substitute.

Findings from helpers or discussion are reports, not facts: re-check each against its source before it drives an action.

## 3. Dispositions

Each finding gets two independent calls:
- **This instance:** fix now · defer (with enough context to act later) · accept as is (recorded so later retros stop flagging it).
- **Next time:** the upstream lesson (requirement wording, story size, a missing convention, check or template), or none.

## 4. Action items

Specific and owned (a role): what to change, by whom. Code fixes become proposed stories for the normal flow (the create-stories skill in ks-ba, or refine-backlog), never applied by the retro. Where what shipped differs from the requirement, propose the reconciliation to the BA (a requirement update through the intake skill) or a fix story; never edit a requirement or ticket from the retro.

**Previous retro follow-through:** for each action item of the previous epic's retro, say whether it landed, with the evidence. "No evidence found" is not "not done". No previous retro: say so.

## 5. Verdict

Judge against the epic's done-when and the requirements it covers (if the epic has neither, judge from the tickets and say the criteria were **profiled**, not declared):
- **accepted:** criteria met in the evidence, no blocking finding open, every ticket finished;
- **accepted-with-open-items:** criteria met, named findings deferred and tracked, every ticket finished;
- **rejected:** criteria not met, a blocking finding unresolved, or any ticket still unfinished.

Unfinished tickets always make the machine verdict **rejected**. A person's decision overrides it, and is recorded as theirs. An epic that fails its criteria with no decision is "not accepted", never silently accepted. If the tracker couldn't be read, say so rather than rendering a verdict from missing data.

## 6. The document

`docs/retros/<EPIC-KEY>-retrospective.md` in the master repo (a working record, not a trace artifact). A fixed name, so a later run finds and resumes it.

```markdown
---
epic: CLM-90
title: Submit a claim
date: 2026-11-14
verdict: accepted-with-open-items   # accepted | accepted-with-open-items | rejected
criteria: declared                  # declared | profiled
decided_by: delivery-lead           # or "machine" when no person decided
---
# Retrospective – CLM-90 Submit a claim

## Epic summary
Tickets and their status; unfinished ones; what evidence was available and what was missing.

## What went well
Sourced, specific.

## Findings
Grouped by view, each: finding · source · this instance · next time.

## Behaviour checked
What was exercised and what was seen, or "not exercised".

## Previous retro follow-through
Each item: landed / not landed / no evidence, with the source.

## Action items
| # | Action | Owner | Kind (fix, process, requirement) | Proposed as |

## Lessons
Lessons offered for the shared knowledge base, and whether they were saved (their KAccelerate ids).

## Verdict
The call, criteria declared or profiled, the evidence, and who decided.

## Open questions
What a person's answer would change.
```

No time estimates anywhere in it.
