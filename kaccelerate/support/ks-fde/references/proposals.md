# Proposals: data-model and contract changes

Changes under `specs/data-model/` and `specs/contracts/` **never land directly**. `.ks/bin/ks-sync push` turns them into a proposal branch (`proposal/<ID>-<date>`) for the FDE who owns the architecture to approve (decision D12 builds on this). The skill writes the proposal body; the person signs off.

## Breaking-change classification

| Change | Data model | API contract | Class |
|---|---|---|---|
| Add optional field / property | ✓ | ✓ | additive |
| Add required field **with** a default | ✓ | — | additive |
| Add required field **without** a default | ✓ | request body: ✓ | **breaking** |
| Remove or rename a field / property / operation | ✓ | ✓ | **breaking** |
| Narrow a type or constraint (string → enum, max 100 → 50, nullable → not null) | ✓ | ✓ | **breaking** |
| Widen a type or constraint | ✓ | ✓ | additive (response widening: breaking for strict clients, so flag it) |
| Change cardinality (1–* → 1–1, optional → required relation) | ✓ | — | **breaking** |
| Change an error code or status code | — | ✓ | **breaking** |
| Add an operation or an optional query parameter | — | ✓ | additive |

The proposal is breaking if any single change is breaking.

## Proposal body (write to `.ks/proposal.md` before `ks-sync push`; ks-sync uses it as the PR body)

```markdown
## Proposal: DM-Claim  (breaking: no)
### Why
REQ-014 changed (SRC-009 confirms a 60-day window).
### Changes
+ Claim.submission_deadline: date, required, default incident_date + 60d   (additive)
### Assumptions (need confirmation)
- ASM-012 Exceptions are granted per claim, not per policy (confidence: medium)
### Dependencies
- API-submitClaim validation · UX-007 date hint · tests tagged CLM-123
### Affected consumers
claims-portal (module claims-intake)
### Built from
REQ-014@9b10ce77d031 · ARCH-003@21be04d9aa10
```

Always fill **Assumptions** and **Dependencies**, even if the answer is "none". People rubber-stamp bare artifacts, but they read the assumptions.
