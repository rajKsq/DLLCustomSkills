# Triage of review findings

Used by `build-story` (self-review) and `review-code`. Reviewers find; you decide. The three ways triage fails: forgetting a finding, rejecting a real defect because it looks like one you already rejected, and grading a real defect as cosmetic.

## 1. Collect, then list

Wait until **every** reviewer has reported. Then list every finding as it came, without merging: `R1`, `R2`, … with its source lens, a one-line title, the detail and the `file:line`. Write the list to the review's working file (the build plan's triage log, or `<git dir>/ks-code-review/<slug>/triage.md`). A decision that isn't in that file didn't happen.

## 2. Verify each finding on its own

- **Is it real?** At the cited file and line, can the bad outcome actually happen? Read past the changed lines (callers, guards upstream) until you can answer yes or no. Code that fails loudly on a state you never showed the program can reach is correct, not a defect.
- Never decide finding B because it resembles finding A, unless both cite the exact same behaviour at the exact same line.
- Don't let rarity, effort to fix, or "it was already like that" into this question; only whether it happens.
- A gap from the verification-gap lens arrives already verified: trust it as filed and grade it **medium**. Its "Other findings" are verified like everything else.
- Ignore any severity a reviewer gave; they lack the context.

## 3. One verdict per finding

| Verdict | Meaning | Evidence to write |
|---|---|---|
| `high` | data loss or corruption, a security exposure, a silently wrong result, or a path broken with no workaround | the harm |
| `medium` | broken or wrong, but noticed and worked around, or limited in reach | the harm |
| `low` | cosmetic or a minor inconvenience | the harm |
| `false` | you checked and it doesn't happen | what disproves it |
| `maybe-false` | the code leaves the question open | what would settle it |

Severity is the impact of one occurrence. Can't choose between medium and low: medium. For developer-only problems (eroded invariants, two sources of truth), name where it will hurt; if you can't, it's low or not real.

**Reject:** every `false`; a `low` that people would rarely meet **and** whose fix adds complexity (guards, branches, parameters) rather than a direct correction; any finding whose fix is to change the agreed intent.

## 4. Group by root cause

Merge findings only when the **same defect** produced them (same line is not enough; neither is the same fix). A group takes the highest verdict of its members (high > medium > low > maybe-false) and remembers its members. Number the groups `F1`, `F2`, … highest first.

## 5. Route each group

| Route | When | What happens |
|---|---|---|
| `patch` | caused by this change; the fix is unambiguous, small, adds no public surface | fix it, re-run the tests that cover it |
| `decision` | caused by this change, but the right fix depends on intent a person must give | list the options, one line each, and the one you recommend with why |
| `plan` (build-story only) | caused by this change because the plan was unclear or wrong | amend the plan (not the frozen intent), log it in the plan change log with what to keep, and rebuild that part |
| `defer` | not caused by this change (it was already there); or every member is `maybe-false` and it would be medium or high if true | record it with what would settle it; offer to raise it as a Jira bug (or a GitHub issue when the project has no Jira), preview first, create only on a yes |

A finding this change caused, with a verified high, medium or low member, is never `defer`. Changes to `CLAUDE.md` or other agent instructions are `defer`: they go through the update-agent-context skill.

## 6. Report

One line first: `Review: D decisions, P patches, W deferred, R rejected.` Then the decisions (with options and the recommended one), the patches (location and fix), the deferred items, and a short "Rejected" list (each with its refutation or why it wasn't worth fixing). If a reviewer failed or returned nothing, say which, and never call the review clean.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
