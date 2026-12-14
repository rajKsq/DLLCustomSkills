---
name: check-parity
description: Prove a Node.js interface matches BizTalk, errors included (steps 7-8) - replay the approved suite, diagnose every difference, repeat; supply the CI gate and measure the pilot. Use when comparing or a check fails.
---

# Check parity: Node.js against BizTalk

This is the approach's **parity comparer** in use. KAccelerate builds and reviews the Node.js service (`build-story`, `review-code`) and plans the waves (`plan-waves`). This skill runs the loop that proves the service matches BizTalk:
1. compare
2. **diagnose**
3. get it fixed
4. compare again

Keep going until nothing is left unexplained, errors included.

Before starting, read:
- the interface's NOTES (including its **Patterns** section) and `facts.md`
- `migration/LEARNINGS.md`
- `tools/bt2node/docs/diagnose-playbook.md`

## What good looks like

- **A `node` target in `interface.json`.** It feeds cases in and collects outputs; outbound clients point at the mock during checks.
  - **Error outcomes must be comparable.** When BizTalk suspended, Node.js dead-letters. Give the node target an `outcomeCommand` that reports a dead-lettered message as `{"status":"suspended"}`; see `tools/bt2node/docs/formats.md`.
  - Service Bus entries and outputs use `command` scripts.
- **The `build-story` handoff** in `handoff.md`. It gives the testability requirements (from `map-biztalk-to-node`), the `node` target and the acceptance criterion: `check --strict` passes.
- **`node tools/bt2node/bin/bt2node.mjs check --interface migration/interfaces/<slug> --target node --strict --require-error-cases --keep` passes.**
  - Every case is identical, or equivalent under rules with reasons.
  - At least one error-path case passes.
  - The approved expected results are unchanged.
  - The report is kept in `reports/`.
- **The CI gate.** This skill supplies the command and the template (`migration/ci-templates/`). KAccelerate's `set-up-pipeline` wires it into the pipeline, through `handoff.md`.
  - The gate is **opt-in per interface:** set `"gate": true` in `interface.json` when the build starts, so interfaces that aren't built yet don't block merges.
- **NOTES are current:** state, quirks, what was tried. Lessons that will recur go to `LEARNINGS.md`.
- **For the pilot (step 7),** record in the NOTES "Pilot" section:
  - match rate
  - effort by activity, against the estimate for its score
  - toolkit and playbook gaps
  - how often a person was needed

  The go/no-go threshold is agreed **before** the pilot starts; record it as a decision. Afterwards, the remaining interfaces are re-estimated (`survey-biztalk`).

## The loop

1. **Run `check`.** For each difference, start with the cheapest explanation:
   - **The code** (a misread rule, a missing step, formatting): the fix goes through `build-story` and `review-code`.
   - **The test setup:** mock wiring, clock, reference data, context.
   - **Today's behaviour looks wrong:** keep parity by default, and raise it through `find-gaps`.
   - **Receivers don't care** (encoding, order): only then propose a rule with a reason, and re-approve with `approve --by --reason`.
2. **Fix and rerun.** Cover the error paths: `faults` in case.json, and the outcomes BizTalk produced.
3. **When stuck** (3–5 genuinely different attempts, or going in circles): write up what you tried and know, then ask a person or raise a decision.
4. **Never edit `expected/` or `rules.json` just to pass.** `check --strict` fails while they differ from what was approved.

## Finish

Report:
- cases passing / total, errors included
- rules added and why
- decisions raised
- the gate status
- for the pilot, the measures above

Offer next: "Shall I set up the live comparison?" (`run-side-by-side`).
