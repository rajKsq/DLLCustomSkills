---
template: solution-note
type: architecture
title: Solution note (small change or internal tool)
best_for: a small engagement, a single-service internal tool or one feature added to an existing system - the spine plus one overview page
format: Markdown specs/architecture/ARCH-nnn-decision-spine.md plus ARCH-nnn-solution-overview.md
recommended: false
---
# Solution note

For when separate context, container and transition files would be mostly empty. The decision spine is still
written in full (lint and the architecture checks need it), usually with fewer decisions. Everything else goes on
one overview page. Move to the standard template once the system grows past about five containers.

## `ARCH-nnn-decision-spine.md`
As the spine template: Paradigm · Decisions · Conventions · Stack · Capability map · Deferred.

## `ARCH-nnn-solution-overview.md`
- **Problem and scope:** two or three lines, REQ IDs.
- **Diagram:** one Mermaid `C4Container` that also shows the actors and external systems (≤ 10 elements).
- **Containers:**

  | Container | Purpose | Technology | REQs |
  |---|---|---|---|

- **What changes in the existing system** (brownfield): files or modules touched, cited by repo path; what must
  not change.
- **Transition:** a few lines, or "greenfield, nothing retired".
- **Follow-on work:** data model, contracts, ADRs, reviews.

---
Worked fragment (invented), **What changes in the existing system**:

- Adds a `notifications` module beside `src/booking/` (no change to booking's tables; reads `DM-Booking` through
  the Booking API only, AD-2).
- Must not change: the nightly export in `jobs/export_bookings.py`, which a partner consumes (SRC-006).
