---
name: find-gaps
description: Find where BizTalk code, documents and recorded behaviour disagree (step 5) - dead-code candidates, undocumented behaviour, suspected bugs, with evidence for the client. Use to find gaps or prepare sign-off.
---

# Find the gaps for the client to decide

Each interface now has three views of the truth:
- **as-built:** what the code says (`facts.md`, and the KAccelerate specs)
- **as-documented:** what the documents say, if there are any
- **as-observed:** what BizTalk actually does (cases, expected results, production observations)

Find every place they disagree, say what each gap probably means, and attach the evidence. The client decides. Recording decisions, requirements and stories belongs to the KAccelerate skills: `map-as-is-to-be`, `track-decisions`, `extract-requirements`, `create-stories`.

## What each gap probably means

| You find | It probably means | Recommend |
|---|---|---|
| Logic in the code that never runs in any recording | Dead code, or a path the capture window missed (month-end, year-end, rare errors) | Confirm with the client before dropping. Check first that the window really covered it. |
| Behaviour in the recordings that the code or specs don't explain | Undocumented behaviour | Add it to the specs and the tests |
| Behaviour that breaks a known business rule | A bug | Keep it (parity, the default) or fix it as a visible change after parity. The client decides. |
| Documents say one thing; code or traffic another | Documents out of date, or a hidden change | Record both positions with sources. The client decides which one the target follows, or chooses to carry both and flag it. |
| Production output ≠ the non-prod BizTalk replay | The environment drifted, or a mock is unfaithful | Fix the replay. If that's impossible, the client decides which one Node.js should match. |

## What good looks like

`migration/interfaces/<slug>/gaps.md`, one entry per gap:
- **kind:** `doc-vs-code`, `practice-vs-doc`, `code-vs-code`, `dead-code`, `undocumented`, `suspected-bug` or `env-drift`
- **both positions,** each with its source: file and element, case IDs, document and page
- **what it probably means,** plus a recommendation and the interfaces it affects

**Hand them off.** List the gaps for `track-decisions` in `handoff.md`, to become DEC items in the client register. If that skill isn't available, add them to `migration/decisions.md` with `Q-nnn` IDs, and move them into the register when it becomes available.

**When an answer comes back:**
- Update the specs, cases and `rules.json`. A rule allowing an accepted difference names the decision: `"why": "DEC-012 …"`.
- Re-approve with `approve --decision DEC-012 --by … --reason …`.
- A decision to **fix** a bug means Node.js must behave differently from BizTalk. Edit the affected expected results by hand, cite the decision in the approval, and get them reviewed.

## How

1. Compare `facts.md` and the KAccelerate specs with the cases, the expected results and the production observations.
2. Look at expected results that seem wrong against known business rules or documents.
3. Group the gaps so a client reviewer can get through a batch in one sitting, starting with what blocks the pilot.
4. Keep a count of open gaps per interface in NOTES. Chasing and ageing decisions is `track-decisions`' job.

## Finish

Report:
- gaps by kind
- decisions requested and answered
- what blocks sign-off

Offer next: "Shall I apply the pattern table to this interface?" (`map-biztalk-to-node`).
