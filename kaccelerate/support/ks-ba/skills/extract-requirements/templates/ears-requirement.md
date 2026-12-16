---
template: ears-requirement
type: requirement
title: EARS-pattern requirement
best_for: regulated, safety or system-integration work where reviewers want each requirement in a fixed sentence pattern (EARS) with a verification method
format: Markdown, one file per requirement (artifacts/requirements/REQ-nnn-<slug>.md)
recommended: false
---
# EARS-pattern requirement

Same file, ID, front-matter and **Sources** lines as the req-card. The **Statement** follows one of the five EARS
patterns (Easy Approach to Requirements Syntax), so every requirement reads the same way and gaps (a trigger with
no response, a state with no exit) stand out. Front-matter adds `template: ears-requirement`, `review: draft` and
`ears: ubiquitous | event | state | unwanted | optional`.

| Pattern | Sentence |
|---|---|
| Ubiquitous | The `<system or role>` `<response>`. |
| Event-driven | When `<trigger>`, the `<system or role>` `<response>`. |
| State-driven | While `<state>`, the `<system or role>` `<response>`. |
| Unwanted behaviour | If `<unwanted condition>`, then the `<system or role>` `<response>`. |
| Optional feature | Where `<feature is included>`, the `<system or role>` `<response>`. |

Plain words still apply: present tense ("the portal refuses"), never "shall" unless the client's sample or
contract uses it. One pattern per REQ; a requirement that needs two is two REQs only if they need different tests,
otherwise the second goes in **Rules**.

## Sections, in order (labelled lines)

1. **Statement (EARS):** the one sentence.
2. **Rationale:** why, cited.
3. **Actors** · **Data** · **Rules** (as the req-card).
4. **Verification:** test | demo | inspection | analysis, and the acceptance hint (Given / When / Then).
5. **Sources** · **Open conflict** (as the req-card).

## Worked fragment (invented)

```markdown
**Statement (EARS):** If an applicant tries to withdraw an application that an officer has started checking,
then the portal refuses the withdrawal and shows who to contact.
**Rationale:** Once checking starts, the fee is spent (SRC-004 p. 6).
**Actors:** Applicant · **Data:** Application.status · **Rules:** Contact is the licensing office, not the officer.
**Verification:** test – Given an application in "Checking", when the applicant withdraws it, then it is refused
with "Contact the licensing office".
**Sources:**
- SRC-004 · fees policy, issued by the Ministry · 2 Feb 2026 · p. 6
```
