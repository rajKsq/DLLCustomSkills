---
template: req-card
type: requirement
title: Requirement card
best_for: most projects - one feature-level requirement per file with its statement, rationale, actors, data, rules, acceptance hints and sources
format: Markdown, one file per requirement (artifacts/requirements/REQ-nnn-<slug>.md)
recommended: true
---
# Requirement card

The extract-requirements skill's own **REQ template**, unchanged (see the skill and
`tools/kaccelerate/ks-ba/references/examples/REQ-example.md`). Front-matter adds `template: req-card` and
`review: draft`.

## Sections, in order (labelled lines)

1. **Statement:** one testable sentence, the actor first, in the client's terms.
2. **Rationale:** why, with its source.
3. **Actors:** the roles involved.
4. **Data:** the business data it reads or changes (`Entity.field`, as the sources name it).
5. **Rules:** the limits, dates, money and approvals of this feature.
6. **Acceptance hints:** one or more Given / When / Then, concrete.
7. **Sources:** one line per source: the SRC · what it is · its date (and timestamp) · who said it, as a role.
8. **Open conflict:** (only when one is open) `ASM-nnn – <both statements>; <decision owner> decides.`

## Worked fragment (invented)

```markdown
**Statement:** An applicant can withdraw a licence application until an officer starts checking it.
**Rationale:** Applicants file twice by mistake and today must phone to cancel (SRC-002 00:21:10).
**Actors:** Applicant, Licensing officer
**Data:** Application.status, Application.withdrawn_at
**Rules:** Withdrawal is allowed only while the status is "Submitted". The fee is refunded in full.
**Acceptance hints:** Given an application in "Submitted", when the applicant withdraws it, then it shows
"Withdrawn" and the fee refund is started.
**Sources:**
- SRC-002 · kickoff call · 10 Mar 2026, 00:21:10 · said by the Ministry's licensing manager
```
