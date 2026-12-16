# Reviewing a decision spine

Used by `design-solution` before it saves a spine (apply the clear fixes yourself) and by `validate-architecture`
(report only, change nothing).

## 1. The mechanical pass

Run `lint_spine.py` from the design-solution skill folder on the spine file (each skill's steps give the full
path). It catches placeholders, reused or out-of-order AD ids,
decisions missing Binds / Prevents / Rule / Trace, untraced decisions, and unpinned stack versions. Fix or report
every finding; judgement starts after this.

## 2. The reviewers

Run each as an **independent subagent** against the spine when subagents are available: a fresh reader finds the
gaps the author talks past. Each returns a verdict and its top findings only. Without subagents, run them one
after another yourself. Scale to the stakes: a small internal tool needs the checklist; a regulated or
multi-team system gets all three plus any lens it warrants (security, data integrity, integration seams).

**Checklist reader.** Judge the spine against:
- it fixes every point where two separately built parts could diverge, and misses none;
- each Rule is checkable in a code review and actually prevents the divergence it names;
- nothing under Deferred could let two parts build incompatibly;
- every AD traces to the REQs it serves, and every real trade-off has an ADR;
- brownfield: it ratifies the conventions the code already shows (cite repo paths), never contradicts them
  silently;
- every must and should REQ appears in the capability map;
- each dimension is decided, deferred with a reason, or an open assumption: data ownership, API style and
  versioning, authentication and authorisation, error handling, naming, IDs and formats, eventing and
  idempotency, integration with external systems (timeouts, retries), logging and audit, config and secrets,
  deployment and environments, operations. A whole dimension left silent is a finding.

**Adversary.** "Build two parts one level down, say the portal and the API, or two services, that each obey
every AD to the letter yet still don't fit together: two owners of one entity, clashing shapes for shared data,
two ways to change the same state, different error or date formats. Each such pair is a hole; say which AD to
add or tighten."

**Currency check.** Every named technology and version was checked against the web, the stack pack
(`.ks/project.yaml` `stack`) or the existing code, not asserted from memory. Flag anything that may be out of
date or end-of-life.

## 3. Findings

One-sentence verdict first, then blockers and high findings; the rest as "plus N more". For each: what, where
(AD id, REQ, container), the fix, and whether it's a clear fix, needs a decision (ADR or assumption per the
clarification policy), or can be deferred.
