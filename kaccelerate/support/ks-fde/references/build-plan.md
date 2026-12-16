# Build plan template

The `build-story` skill writes one plan per story to `<git dir>/ks-plans/<KEY>.md` (`git rev-parse --absolute-git-dir`): inside `.git`, so it is never committed and survives the session. ks-core shares a summary of it with teammates' sessions (spec S14): the title, the task being worked on (the first unticked one), the status, the files in `context:` and in the tasks, `decisions` and `blocked_on`; never the rest. Keep secrets out of it. The story itself stays in Jira or the GitHub issue; the plan is the developer's working copy of how to build it.

Aim for 900–1,600 tokens. Below that it is usually vague; above it, split the story or accept the risk out loud. Remove the comments when filling it in.

```markdown
---
story: CLM-123                # the Jira key, or GH-47 for GitHub issue #47
title: Submit a claim online
type: feature                 # feature | bugfix | refactor | chore
status: draft                 # draft | ready | in-progress | in-review | built
baseline: ''                  # full commit sha the work starts from, set before the first code change
risk: ''                      # low | medium | high: business impact if this change is wrong
route: ''                     # here | subagent
review_rounds: 0
context: []                   # files the implementer must read first (contract, DM, UX spec, standards)
assumptions: []               # ASM ids from .ks/master, or "new: <text>" for ones to raise in the PR
decisions: []                 # up to 5 one-line decisions teammates should know (shared live, S14)
blocked_on: ''                # what the work waits for, when it is blocked (shared live)
---

<!-- Everything inside the frozen block is the developer's intent. Once approved, only the developer changes it. -->
<frozen>

## Intent
**Problem:** one or two sentences: what is missing or broken and why it matters.
**Approach:** one or two sentences: the "what", not the "how".

## Boundaries
**Always:** invariant rules (implement to the contract, money in cents, …).
**Never:** out of scope and forbidden approaches.

## I/O and edge-case matrix
<!-- From the acceptance criteria, the contract's responses and error codes, and the data model's field rules.
     Delete the section when there are no meaningful inputs; never write "N/A". -->
| Scenario | Input / state | Expected | Error handling |
|---|---|---|---|
| Happy path | … | 201 with a claim reference | none |
| Window passed | incident 61 days ago | 422 "Outside the 60-day window" | message from the UX spec |

</frozen>

## Code map
- `src/claims/api.py`: the submitClaim route; reuse `validate_policy()`; don't touch the queue code.

## Tasks and acceptance
**Tasks:**
- [ ] `tests/test_claims.py`: failing tests for every matrix row, tagged `@CLM-123`
- [ ] `src/claims/api.py`: …

**Acceptance criteria** (from the story, Given/When/Then, each provable without pointing at code):
- Given …, when …, then …

## Verification
- `python3 -m pytest -q tests/test_claims.py`: all pass
- the stack's lint and full suite (from `.ks/stack/CLAUDE.md`): green

## Implementation notes
<!-- Append-only while building: decisions, surprises, files touched. -->

## Plan change log
<!-- Append-only. One entry per review loop that changed the plan: the finding, what changed, the bad state
     avoided, and what to KEEP from the first attempt. -->

## Review triage log
<!-- Append-only. One row per review finding: verdict (high | medium | low | false | maybe-false), route
     (patch | plan | intent | defer | rejected) and the evidence in a sentence. -->
```

## Ready to build

A plan is ready when every item holds:
- **Actionable:** every task names a file and a specific action.
- **Ordered:** tasks follow their dependencies.
- **Testable:** every acceptance criterion is Given/When/Then and can be proved without pointing at code.
- **Complete:** no placeholders or TBDs.
- **Settled:** no open requirement, dependency or design question; anything a person must decide is asked once (clarification policy) or recorded as an assumption.

## One goal per plan

A story should deliver one user-facing goal. It has more than one only when two parts could each be reviewed, tested and merged as separate PRs without breaking the other ("add dark mode and move auth to JWT"). Layers of one feature (database, API, UI) and several ways to do one thing ("drag-and-drop, paste and retry") are one goal.
