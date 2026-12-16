---
id: REQ-021
type: requirement
title: Library member can renew a loan online
owner: ba
status: current
derived_from:
  - { id: SRC-003, version: 0a1b2c3d4e5f }
assumptions: [ASM-004]
priority: must
nfr: null
---
<!-- SYNTHETIC EXAMPLE (fictional public library). House style only: copy the structure, not the content. -->
**Statement:** A library member can renew a borrowed item online up to two times, unless another member has reserved it.
**Rationale:** Reduces counter visits; renewal rules come from the lending policy (SRC-003 §4).
**Actors:** Library member, Librarian
**Data:** Loan.due_date, Loan.renewal_count, Reservation.status
**Rules:** Maximum two renewals per loan. Renewal is refused when an active reservation exists. Each renewal extends the due date by 14 days.
**Acceptance hints:**
- Given a loan renewed twice, when the member renews again, then renewal is refused with the reason "renewal limit reached".
- Given an item reserved by another member, when the member renews, then renewal is refused with the reason "item reserved".
**Sources:** SRC-003 (lending policy, §4), SRC-005 (workshop transcript, 00:12:40)
