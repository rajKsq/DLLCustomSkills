# PRD outline and quality rubric

The PRD is the product view of the engagement: the bet, who it serves, the outcomes and how they're measured, what's in each release, and what's out. **It links requirements; it doesn't hold them.** Requirements are the BA's REQ files and the BRD (the write-brd skill). Technical design is the architect's (`specs/`).

## Essential spine

Present unless the product genuinely doesn't need a section; drop one only for a reason a reviewer would accept.

```markdown
# PRD: <product>

## 0. Purpose
One paragraph: who this is for, what it builds on (BRIEF, PRFAQ, BRD, REQ files, personas, journeys) and that it
links them rather than repeating them.

## 1. Vision
2–3 short paragraphs: what this is, what it does for the user, why it matters. The bet the product makes.

## 2. Users and their jobs
- Who it's for: link personas (PER-…). Jobs to be done, as bullets.
- Not for (v1): when the boundary isn't obvious.
- Key journeys: link JRN-… (UX owns them); one line each on the moment value lands.

## 3. Capabilities
One line per capability, grouped as BRD §3 groups them, each ending in its REQ IDs and MoSCoW priority:
"Submit a claim online within the allowed window – REQ-001, REQ-002 (must)".
A capability with no REQ yet is a gap: list it in §8 for the BA, don't write the requirement here.

## 4. Outcomes and success metrics
- SM-1 <metric>: definition, baseline if known, target, how it's measured, the capability it validates.
- Counter-metrics (don't optimise): SM-C1 <metric> – why, and which SM it balances.
Scale to the stakes: an internal tool may need one operational metric; a client launch needs a full set.

## 5. Release slices
Each slice is something a user can use and the client can accept:
### R1 – <name> (MVP)
- Outcome: what's true for which user when it ships.
- Capabilities: the BRD groups and REQ IDs in it.
- Exit criteria: 3–5 checks (including "in production, verified end to end").
- Measures: the SM-… it's expected to move.
- Depends on: other slices, client inputs, external systems.
### R2 – …
Every "must" REQ is in a slice, or the PRD says why not. Slices become Jira fix versions or GitHub milestones
when stories are created.

## 6. Non-goals
What this product is not, and won't do in these releases. Prevents "while we're at it" at every level.

## 7. Risks, constraints and dependencies
The concerns this product actually carries (pull in what applies from the menu below).

## 8. Open questions and assumptions
Numbered. Each with who answers it and what it blocks. ASM-… for material assumptions; gaps for the BA.
```

## Adapt-in menu

Add the clusters the product's concerns call for; invent a section when none fits.
- **Cross-cutting quality:** system-wide NFR targets (link the NFR REQs), safety, privacy, cost guardrails, why now.
- **Enterprise:** stakeholders and sign-offs, risk register, ROI or business case, operational needs (SLAs, support, RTO/RPO), integrations and upstream/downstream systems, rollout and change management, data governance (residency, retention, classification), audit trail.
- **Regulated:** the regulations that apply (GDPR, HIPAA, PCI-DSS, SOX, WCAG 2.2 AA…), each linked to the REQs that carry it.
- **Consumer or citizen-facing:** tone and voice, information architecture, channels and platforms, pricing or fees.
- **Developer products:** public surface and versioning policy, performance budgets.
- **Brownfield:** what exists today (cite the app repo), what changes, what must not.

## Length

Scales with stakes: an internal tool lands around 3–5 pages; a client launch as long as its slices and concerns need. Overflow belongs in the brief's "For the PRD" notes, a research note, or the architect's documents, not padding here.

## Quality rubric (validate mode, and self-review before showing a draft)

For each dimension, judge **strong / adequate / thin / broken** with specifics (section, quoted phrase); write findings only where they add information. Severity (critical / high / medium / low) ranks impact on usefulness, not ease of fixing.

1. **Decision-readiness:** decisions stated as decisions; trade-offs name what was given up; open questions genuinely open. Red flag: everything "balanced", every NFR "important".
2. **Substance over theatre:** personas that drive no decision; claimed novelty that isn't; boilerplate NFRs ("scalable, secure") without targets; a vision that fits any product in the category.
3. **Strategic coherence:** a thesis; slices ordered by it, not by what's easy; metrics that test the thesis, not just activity; counter-metrics named.
4. **Measurability:** each SM has a definition, target and method; each slice has exit criteria a client could check. No "reasonable performance" or "user-friendly".
5. **Scope honesty:** non-goals where they do real work; deferrals explicit; assumptions marked and indexed; open-item count fits the stakes (high on a go-to-build PRD is a blocker).
6. **Traceability:** every capability line ends in REQ IDs that exist; every "must" REQ sits in a slice or is explained; no requirement text restated; personas and journeys linked, not re-described; glossary terms used as `artifacts/glossary.md` defines them.
7. **Shape fit:** not over-formalised (heavy journeys for a single-operator tool) or under-formalised (a citizen service with no journeys).

Mechanical tail: broken links, unknown IDs, duplicate SM numbers, assumptions not indexed.

**Grade:** Excellent (all strong/adequate, no high or critical), Good (at most one thin, no critical), Fair (several thin or any high), Poor (any broken or any critical).
