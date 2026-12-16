---
template: y-statement-short
type: adr
title: Y-statement (one-paragraph decision)
best_for: small, low-risk or easily reversed decisions, and recording many decisions quickly (e.g. ratifying what brownfield code already does)
format: Markdown specs/adr/ADR-nnn-<slug>.md, under half a page
recommended: false
---
# Y-statement ADR

Zdun's Y-statement: the whole decision in one structured sentence, then two short lists. Same front-matter as
MADR (`decision_status`, `derived_from`, `template`). A decision that turns out contested is rewritten as MADR,
with `supersedes`.

## Decision
> In the context of **<use case or component, with REQ IDs>**,
> facing **<the concern or force>**,
> we decided for **<option>**
> and neglected **<the other options>**,
> to achieve **<the benefit>**,
> accepting **<the downside>**,
> because **<the deciding reason, citing a source or ASM>**.

## Consequences
- Follow-ups: the skills and artifacts this touches.
- Revisit when: the condition that would reopen it.

---
Worked fragment (invented):

> In the context of **the booking API's timestamps (REQ-012, DM-Booking)**,
> facing **sites in three time zones reading the same slots**,
> we decided for **storing UTC and converting at the edge**
> and neglected **storing site-local time**,
> to achieve **one unambiguous ordering of slots**,
> accepting **a conversion in every screen that shows a time**,
> because **the spine's convention already says UTC for all stored times (ARCH-001, AD-6)**.
