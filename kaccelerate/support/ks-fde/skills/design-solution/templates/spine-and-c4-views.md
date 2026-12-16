---
template: spine-and-c4-views
type: architecture
title: Decision spine with C4 views and transition
best_for: most engagements - the spine every builder follows, C4 context and container views, and the as-is to to-be transition
format: Markdown in specs/architecture/ (ARCH-nnn-decision-spine.md, -context-view.md, -container-view.md, -transition.md), and the architecture diagram page (specs/architecture/architecture.html) in the chosen layout
recommended: true
---
# Decision spine with C4 views

The skill's standing outputs (the Outputs table in SKILL.md).

## `ARCH-nnn-decision-spine.md` (`spine-template.md`)
Paradigm · Decisions (`AD-n`: Binds, Prevents, Rule, Trace) · Conventions · Stack (name, version) · Capability
map (REQ, lives in, governed by) · Deferred.

## `ARCH-nnn-context-view.md`
Mermaid `C4Context`: the system, actors (`PER-…`), external systems; a table of external systems with what
crosses the boundary.

## `ARCH-nnn-container-view.md`
Mermaid `C4Container` (≤ 15 elements), then:

| Container | Purpose | Technology | REQs |
|---|---|---|---|

## `ARCH-nnn-transition.md`

| As-is (PRC / G-n) | To-be container and capability | Migration note | Retired |
|---|---|---|---|

---
Worked fragment (invented), one spine decision:

### AD-3 – Every date-time is stored in UTC
- **Binds:** all
- **Prevents:** the portal storing site-local time while the API stores UTC
- **Rule:** Stored and transmitted date-times are ISO 8601 UTC with `Z`; conversion happens only in the UI.
- **Trace:** REQ-012 · adopted: SRC-004
