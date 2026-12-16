# Ticket quality: what a good story, bug, spike and epic look like

Used by ks-ba's `create-stories` (writing) and ks-product's `refine-backlog` (finding and fixing weak tickets), `replan` and `plan-sprint` (is it ready?). ks-ba holds the original of this page; ks-product carries a copy. The tracker mechanics are in `tracker.md`.

## 1. Story

Jira description or issue body, in this order:

~~~markdown
As a <role>, I want <capability> so that <benefit>.

<1–3 sentences: how this story moves its epic forward. Don't restate the criteria.>

**Acceptance criteria**
```gherkin
Scenario: <behaviour name> (REQ-014)
  Given <state before>
  When <the one action>
  Then <what is observable>
Scenario: <the failure path> (REQ-014)
  ...
```

**Boundaries** – behaviour next to this one that must not change (only when there is some).
**References** – REQ file, BRD §, journey `JRN-…`, contract operation `API-…`, design (`UX-…` or a link).
**Risk:** low | medium | high – <one-line reason>. High risk names one check beyond the criteria.
**Notes** – only lines that are unsettled here: `Assumption:`, `Open question:`, `Unknown:`, `Decision: (<date>)`.

Trace: REQ-014@<version>
~~~

## 2. Rules the template can't carry

- **Each fact lives in one place.** Point at the requirement; never copy it. The story says what changes and how to prove it.
- **Criteria** state a rule, not one example, and include the failure path. Each is provable without reading the code, and together they fail any wrong build. Each scenario names the REQ it proves.
- **Plain words.** Short sentences, the glossary's terms (`artifacts/glossary.md`), no invented terms, no people's names (roles only).
- **No code** paths or snippets, unless the snippet is the decision.
- **UI stories** link their design. With none, say in Notes that the builder will guess the layout, and offer to ask the UX designer for a UX spec (the write-ux-spec skill).
- **`hitl`** (a person does part of the work: a client sign-off, an account set-up, a data load) only when true; name the step.
- **Estimates** only when the person gives one. Never propose story points.
- **Size:** one story is one step toward the epic's done-when that one developer finishes in one build-story session. Too small (set-up outweighs the work): merge. Too big: split (see `slicing.md`).
- **Unknowns gate the start.** A story with an `Unknown:` isn't ready: settle it, or add a spike it waits on.

## 3. Bug

Title: what is wrong, from the user's view. Description: what the user sees and what should happen (2–4 sentences). **Reproduction:** exact steps, environment, actual vs expected, errors verbatim. **Cause hypothesis:** where it likely lives and why; never a prescribed fix. **Severity:** P0 outage, data loss or security exposure · P1 core function broken, no workaround · P2 impaired, workaround exists · P3 cosmetic. Criteria:

1. The expected behaviour holds when the reproduction is followed.
2. A test that fails on the defect and passes on the fix covers the reproduction.
3. **Or** no change is needed: the expected behaviour already holds (or the report was mistaken), with the evidence in Notes. This replaces 1 and 2.

Run the reproduction when it's cheap. If the behaviour already holds, show the evidence and create nothing.

## 4. Spike

Title: the question. Description: why it's open and which tickets wait on it. Approach: what to research or prototype, who signs off, the **time box**, what good enough looks like. Criteria: candidates compared on the deciding criteria; the chosen answer shown to work for the cases that matter; the answer recorded where waiting tickets find it (an ADR, a REQ, an `ASM-…` decision); the people who must accept it have. A question several epics wait on is a shared decision: one spike in the opening epic that the others wait on.

## 5. Epic

Description (what is true when it's done, and why), **Outcome** (for whom, what changes, the success signal), **Done when** (3–6 end checks, including "delivered to production and verified end to end"), **Boundaries** (what belongs to sibling epics; systems it only consumes, with their owner), **References** (BRD §, REQs, PRD release slice). Decisions about the split go in the epic as dated `Decision:` lines.

## 6. Checks

Run them before showing a draft, and in `refine-backlog`.

**Ticket**
- References resolve (the REQ exists; links open); no unfilled placeholders; assumptions marked.
- Nothing contradicts its epic, the BRD, the architecture (`specs/`) or a recorded decision.
- Has criteria a non-builder can run; the Trace line is at the REQ's current version.
- A story covering a requirement with an open conflict (an open `ASM-…` that `needs_decision`) isn't marked ready.

**Set** (an epic's stories)
- Every requirement the epic covers has a story, unless deferred with the person's agreement; stories sharing a REQ say which part each delivers.
- UX, architecture, integration and constraint work is covered even without REQ IDs; together the stories meet the epic's done-when. Citing an ID alone isn't coverage.
- Every "blocks" link is a real prerequisite, not just order; no cycles.
- The first story is the tracer bullet, and the epic records it as a decision.

**Dependencies**
- What each story needs to start and to run its check is built by it or by something it waits on.
- Stories with no dependency path between them share no code, config, schema or set-up; otherwise link or merge them.
- Shared set-up: the earliest story needing it owns it; the others wait on it.
- Hand-offs: when one story relies on another's output, both descriptions say so.

**Closure** (an epic before it's called done)
- Its done-when, requirements and constraints are met by what was delivered, not by a count of closed children. Dropped work is explained.

## 7. Weak-ticket signals

What `refine-backlog` looks for, with the usual fix:

| Signal | Fix |
|---|---|
| No acceptance criteria, or prose instead of Given/When/Then | Write scenarios from the REQ's acceptance hints |
| Vague words: fast, easy, user-friendly, intuitive, gracefully, appropriate, etc., and/or, TBD | Replace with a measurable bound from the REQ or an NFR REQ; else an `Assumption:` |
| Only the happy path | Add the failure path the REQ's rules imply |
| Two capabilities, two actors or "and" in the summary | Split (`slicing.md`) |
| A placeholder ("for now", "simplified", "wired later") | Split the rest into a second story |
| No `trace-REQ-…` label or Trace line | Link it to its REQ; if none fits, ask the BA whether a requirement is missing |
| Trace line behind the REQ's current version | Update the criteria to the REQ as it is now |
| Restates the requirement at length | Replace with a reference |
| UI story without a design link | Link the `UX-…` spec, or note that layout is the builder's guess |
| Bug without reproduction steps, or with a prescribed fix | Ask for the steps; turn the fix into a cause hypothesis |
| Spike without a question, time box or answer location | Add them |
| `Unknown:` or open question but marked ready | Settle it, or add a spike it waits on |
| Waits on another ticket with no link | Add the "blocks" link |
| Near-duplicate of another ticket | Merge, keeping the older key |
| A person's name instead of a role | Use the role |
| No risk | Propose one, with a reason |
