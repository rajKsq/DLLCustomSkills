# Handoffs: <slug>

The inputs this pack prepared for each KAccelerate and KIT testing skill, and what came back. If a skill isn't available in your assistant, the team that runs it picks up from here. Fill in only the sections that apply.

For each section, write:
- **Inputs:** files and facts, with paths
- **Status:** not started / handed over <date> / done, with a link to what came back

## KAccelerate: specs (step 2)

### design-api-contract
Inputs: schemas, WSDLs and callers (facts.md); the AsyncAPI draft in specs/contracts/. Status:

### map-data
Inputs: compiled XSLT (migration/export/maps/), map facts, functoids to rewrite. Status:

### catalogue-rules · map-states · write-decision-table
Inputs: orchestration and BRE facts (facts.md), with attested / code-only marks. Status:

## KAccelerate: gaps, requirements, stories (step 5)

### track-decisions
Inputs: gaps.md entries to raise as DEC items (move any Q-nnn items from migration/decisions.md). Status:

### map-as-is-to-be · extract-requirements · create-stories
Inputs: facts.md, gaps.md and the decisions taken; the approved replay suite as acceptance evidence. Status:

## KAccelerate: design (step 6)

### design-solution · write-adr
Inputs: the NOTES "Patterns" section and the ADR inputs from map-biztalk-to-node. Status:

### design-deployment · review-security
Inputs: adapters and endpoints (inventory.md), credentials needed, data classes from masking.json, load from baseline.md. Status:

### set-up-pipeline
Inputs: the CI template in migration/ci-templates/; the gate command `check --interface migration/interfaces/<slug> --target node --strict`; set `"gate": true` in interface.json when the build starts. Status:

## KAccelerate: build (steps 7-8)

### build-story · review-code
Inputs:
- the testability requirements (injectable clock, configurable outbound endpoints, an entry point per trigger, correlation IDs, idempotency keys)
- the `node` target in interface.json, including an outcomeCommand that reports dead-lettered messages as suspended
- acceptance: `check --strict --require-error-cases` passes

Status:

### plan-waves
Inputs: scores.md, shared maps and schemas, the pilot measures from NOTES. Status:

## KIT testing skills

### set-up-test-framework · design-tests · automate-tests · trace-coverage
Inputs: specs/contracts/, case examples from cases/ (masked), the replay case tags for trace-coverage. Status:

Where the KIT reports live (for write-health-report):

### UI tests needed
<!-- journeys where a front end calls BizTalk; automate-tests records them as HAR -->

## KAccelerate: go-live (step 9)

### plan-release · audit-nfrs · plan-data-migration
Inputs: the evidence summary, cutover rules (run-side-by-side), baseline.md peaks, reference and in-flight data. Status:
