---
template: nygard-classic
type: adr
title: Nygard classic (context, decision, status, consequences)
best_for: teams or clients already using Michael Nygard's original ADR form; narrative decisions where the options are covered in the context
format: Markdown specs/adr/ADR-nnn-<slug>.md, about a page
recommended: false
---
# Nygard ADR

The original 2011 form. Same front-matter as MADR; the decision's state lives in `decision_status`, so the
**Status** section only explains it (who accepted it, what superseded it). The skill's rule of at least two real
options still holds: they are named in Context.

## Title
"ADR-nnn: <short noun phrase>".

## Context
The forces at play, value-neutral: technical, political, the client's constraints (cited), and the options
being weighed.

## Decision
Active voice, full sentences: "We will …".

## Status
Proposed / accepted / rejected / superseded by ADR-nnn, with who decided and when (mirrors `decision_status`).

## Consequences
Everything that follows, good and bad: what becomes easier, what becomes harder, follow-up work.

---
Worked fragment (invented), **Context**:

The service-request portal must authenticate citizens and staff (REQ-040, REQ-041). The Ministry mandates its
existing identity provider for staff (SRC-003). For citizens we weighed the national digital-ID service, which
needs an onboarding agreement of about eight weeks (ASM-015), against local accounts with email verification,
which would put password storage and recovery in our scope.
