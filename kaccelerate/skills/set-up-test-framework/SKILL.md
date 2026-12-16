---
name: set-up-test-framework
description: Set up or complete an app repo's test framework per its stack pack - runner, folders, config, fixtures, a sample test per level, scripts, README and CI steps - then run the samples. Use when asked to "set up Playwright" or there's no harness.
---

> **From KAccelerate** (`ks-fde/set-up-test-framework`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration. This is one of the four testing skills the approach lists under KIT. If the KIT team has set the repo up as a KIT project (`kit.project.yaml`), use their `ks-kit` skills instead.

# Set up the test framework

You give the repo a harness that every later test copies from, so it must be **exemplary, not just runnable**. Build on what the stack pack and the repo already have; never replace a working setup.

Read first: `tools/kaccelerate/ks-fde/references/risk-and-priority.md` (levels and tagging), `tools/kaccelerate/ks-fde/references/clarification-policy.md`, `.ks/app.yaml` (`stack`) and `CLAUDE.md` with the stack conventions (`.ks/stack/CLAUDE.md`).

## 1. What's there

- **The stack:** `stack` in `.ks/app.yaml` (the archetype, such as `react-node-postgres`, `dotnet-react`, `python-ai`) and the manifests: `package.json` (React, Vue, Angular, Vite), `pyproject.toml`, `*.csproj`, `pom.xml`/`build.gradle`, `go.mod`, mobile manifests. Front end and back end both present: full stack.
- **What already exists:** test configs (`playwright.config.*`, `cypress.config.*`, `pytest.ini`/`[tool.pytest]`, `conftest.py`, test projects), test folders, the stack conventions' test commands and tagging rule, and the CI workflow's test steps.
- **Context:** the contract (`.ks/master/specs/contracts/`) for API tests, the architecture for what runs where (`specs/architecture/`), how auth works.

Summarise in a few lines: the stack, what's installed, what's missing. A level that's already set up is left alone (you may add a missing sample or doc). Everything present: say so and stop.

## 2. Choose

- **The stack pack's choice wins** where it names one (for example Node's built-in runner for the API in `react-node-postgres`).
- **Browser end-to-end:** Playwright by default (multi-browser, parallel, good API and UI together, traces). Cypress only when the team already uses it or asks.
- **API and unit,** by language: pytest (Python), xUnit (.NET), JUnit 5 (Java/Kotlin), `go test`, the stack's runner for Node; Apex tests and MUnit for Salesforce/MuleSoft and the framework's runner for ERPNext, as their stack packs say.
- **Mobile:** Maestro for device flows, plus the app's own unit runner.

State the choice and the reason in two lines, and the exact local and CI commands it will use. **Adding a dependency needs a yes** (headless: plan only, report "blocked pending decision").

## 3. Scaffold

Use the language's idiom for layout and naming.
- **Folders:** for browser tests `tests/e2e/`, `tests/support/fixtures/`, `tests/support/helpers/`; for Python `tests/unit/`, `tests/integration/`, `tests/api/` with `conftest.py`; .NET a test project with `Unit/`, `Integration/`, `Api/`; or the stack's layout.
- **Config:** for Playwright, timeouts (action 15 s, navigation 30 s, test 60 s), `baseURL` from the environment, trace, screenshot and video kept on failure, HTML and JUnit reporters, parallel workers, CI-tuned retries off by default (a flaky test is fixed, not retried). For pytest, markers (`story`, `p0`…`p3`, `integration`), test paths, coverage. Register the tags from the reference so tests can be selected by story, REQ and priority.
- **Environment:** `.env.example` with `TEST_ENV`, `BASE_URL`, `API_URL` and the test-account variable *names*; never a value. The runtime version file the stack uses (`.nvmrc`, `.python-version`, `global.json`), matching what the project declares.
- **Data:** factories that create invented data for the main entities in the data model (`DM-*`), with unique values per test and clean-up after; fixtures for auth that log in through the API, not the login form; stubs for external systems at their boundary, from the contract.
- **Samples:** one test per level you set up, tagged with a story key placeholder in the project's style, showing the patterns later tests copy: Given/When/Then structure, role, label or test-id locators, a factory, waiting on a response or state instead of a sleep, an assertion on the exact outcome. For API, one sample against a contract operation checking its status code and fields.

## 4. Scripts, docs and CI

- **Scripts:** `test:e2e`, `test:api`, and a P0 subset (`--grep @P0`, `-m p0`) in `package.json`, `pyproject.toml` or the `Makefile`, as the stack does it.
- **`tests/README.md`:** setup, running (all, one file, headed, debug), the structure (fixtures, factories, helpers), the tagging rule, the practices (stable locators, isolation, clean-up, no sleeps, no real personal data) and how CI runs it.
- **CI:** add the steps to the existing `.github/workflows/ci.yml` (keep its lint, test and secret-scan jobs): install the browsers or services, start the app as the harness expects, run the fast suites on every PR (functional tests under about 15 minutes), upload traces and reports on failure. Slow suites (performance, long journeys) go in a nightly workflow. Branch protection and the provenance check stay as they are.
- **Guard rails:** propose lint rules that fail a focused test (`.only`), a fixed sleep (`waitForTimeout`, `time.sleep`) or a skipped test without a reason (for example `eslint-plugin-playwright`), so these are caught when written rather than at review.

## 5. Check and save

Run each sample with the new scripts and show it passing; run the P0 subset command to show the tags work. A sample that can't run here (no browser, no database): say what's missing and how CI provides it.

Save on a branch named with a story key (`chore/<KEY>-test-framework`; ask for the key: commits on branches without one are refused). Run the architecture check (the check-architecture skill) before committing (the commit hook requires it), commit, and open a PR or hand it over.

Summarise: what was added (one line per area), the commands, what was left as it was and why, and offer the next step: automating tests (the automate-tests skill) or designing them (the design-tests skill).

## Rules

- **Never overwrite** an existing config or test; extend it, or say what you'd change and ask.
- **No secrets** in config, `.env.example`, fixtures or CI files; reference secrets by name.
- **No real personal data**; factories invent it.

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
