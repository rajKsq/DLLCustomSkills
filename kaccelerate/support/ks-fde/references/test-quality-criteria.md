# Test quality criteria

The one list `review-tests` scores against, so the same tests get the same score from any reviewer.

## When a criterion applies

- **Always:** correctness and stability. A repo where every test sleeps still gets a finding on every file that sleeps; how common a bad habit is never excuses it.
- **When relevant:** only if the file does the thing the criterion protects (a navigation race can't fire in a file that never navigates). Decided by reading the file.
- **By convention:** only if the repo demonstrably has the convention. Measure it on the tests **outside** the review set (for example, test ids used in most UI tests, a priority tag on most tests, one assertion style). No convention: the criterion doesn't fire.

## Critical: the test can't fail, or never reaches the code under test

| ID | Criterion | Fires when | Applies |
|---|---|---|---|
| C1 | Disabled test | skipped or excluded (`.skip`, `xit`, `@Disabled`, `pytest.mark.skip`, `test.fixme`) without a documented reason that still holds. An ATDD test marked as not yet built, with the story key as reason, is documented. | always |
| C2 | Focused test | `.only`, `fit`, `fdescribe` committed: every sibling test is silently off | always |
| C3 | Tautology | an assertion that can't differ (`expect(true).toBe(true)`, `assert x == x`) | always |
| C4 | No assertion | the test only sets up and acts, asserting nothing | always |
| C5 | Mock tests itself | the only assertion is on a mock the test configured, with no call into the code under test in between | always |
| C6 | Unreachable assertion | after an unconditional return, in a catch the happy path never enters, or in a callback never awaited | always |

## High: the test can pass while the behaviour is broken, or fails at random

| ID | Criterion | Fires when | Applies |
|---|---|---|---|
| H1 | Hard wait | `waitForTimeout`, `sleep(`, `time.sleep(`, `Thread.sleep(`, `cy.wait(<number>)`: a timer used to order steps | always |
| H2 | Wall-clock data | a fixture from the live clock (`Date.now()`, `datetime.now()`) drives an expiry, deadline or window without a fake clock (the 60-day claim window is exactly this) | the file builds or asserts a time-bounded value |
| H3 | Conditional assertion | an `if`, `try/catch` or loop lets some path assert nothing, or picks the expected value from the system's own output | always |
| H4 | Shared state | module- or suite-level state written in a test with no reset, so order changes the result | always |
| H5 | Oversize file | more than 1,000 lines | always |
| H6 | Shape-only assertion | every assertion on a produced value checks its type or presence (`toBeDefined`, `toBeTruthy`, `is not None`) and none checks the value. Not when the value can't be predicted (a server id, a timestamp) and the line says so, or for UI visibility checks where being shown is the behaviour | always |
| H7 | Secret in a test | a real password, token or key as a literal instead of an environment variable | always |

## Medium: works, but diagnoses poorly or will erode

| ID | Criterion | Fires when | Applies |
|---|---|---|---|
| M1 | Race on navigation | navigates, then reads data-dependent content with no wait on the response or a ready signal registered before the navigation | the file navigates then reads data |
| M2 | Repeated payload | the same domain payload built inline three or more times, or a factory exists and is bypassed | the file builds domain payloads |
| M3 | Several concerns | one test asserts on three or more unrelated subjects, so a failure doesn't localise (three assertions on one response are one concern) | always |
| M4 | Ungrouped | three or more tests with no `describe`/class grouping | always |
| M5 | Raw events | `fireEvent` or a raw dispatch where the project already uses a user-level API (`userEvent`) | the project depends on one |
| M6 | Unawaited async | a promise-returning call not awaited or returned | always |
| M7 | Deep nesting | grouping or blocks nested more than three levels | always |
| M8 | Untraceable | no story key (or incident id) in the name or tags, so trace can't map it | by convention: the project tags tests |

## Low: real, cheap to fix, harmless on its own

| ID | Criterion | Fires when | Applies |
|---|---|---|---|
| L1 | Fragile locator | CSS id or class, XPath, or copy text likely to change, where a role, label or test id would do | the file locates elements |
| L2 | No priority tag | missing the priority tag the repo uses | by convention |
| L3 | No test id | neither a test id nor a role/label locator, where the repo uses test ids (report once if L1 fired on the same line) | by convention |
| L4 | Magic value | an unexplained literal with domain meaning | always |
| L5 | Mixed assertion style | two assertion dialects against the repo's house style | by convention |

## Score and verdict

Count findings by severity across the reviewed files. Then, without adjusting by judgment:

- **Deductions:** critical × 10 + high × 5 + medium × 2 + low × 1.
- **Bonuses,** 5 each, only when true across **every** reviewed file: setup through fixtures; data from factories; waits registered before the action that triggers them; full isolation (any test runs alone or in parallel); every element located by test id, role or label.
- **Raw score** = 100 − deductions + bonuses, clamped to 0–100.
- **Cap** by the worst finding: critical 69, high 79, medium 89, low 99. **Score** = min(raw, cap).
- **Grade:** A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, else F.
- **Verdict:** any critical → **Block**; any high → **Request changes**; score under 70 → **Request changes**; other findings → **Approve with comments**; none → **Approve**.

Show the arithmetic in one line so anyone can check it.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
