# Pipelines: what every app repo's CI and release look like

The ops team keeps this page in step with the stacks K-Square's projects use and the app template
(`templates/app-repo/`). An app repo's `stack:` in `.ks/app.yaml` names its stack. GitHub
Actions is the only CI. Every workflow below is a file in the app repo's `.github/workflows/`.

## Two workflows, one contract

| File | Runs on | Does |
|---|---|---|
| `ci.yml` | `pull_request`, `push` to `main`, and `workflow_call` | The stack's lint, build and tests, and the secret scan. `workflow_call` is what lets `release.yml` run exactly these checks on the commit it releases: never remove it. |
| `release.yml` | `workflow_dispatch` (the portal's Release button, or `gh workflow run release.yml -f environment=uat`) | `check-inputs` → `test` (calls `ci.yml`) and `release-guard` → `deploy` → the GitHub Release. |
| `provenance.yml` | pull requests | The platform's skill-provenance check (ks-core). Not the ops team's: leave it alone. |

### `ci.yml` per stack pack

| Stack (`stack:`) | Jobs and steps |
|---|---|
| `react-node-postgres` | `build-and-test`: Node 24 (`actions/setup-node`, npm cache), `npm ci`, `npm run lint` (ESLint), `npm test` in memory, then `npm run migrate && npm test` against a `postgres:16` service container (`DATABASE_URL`), `npm run build` (the UI). `secret-scan`. |
| `dotnet-react` | `api`: .NET 10 (`actions/setup-dotnet`), `dotnet restore`, `dotnet format --verify-no-changes`, `dotnet build -c Release`, `dotnet test`. `web` (in `src/web`): `npm ci`, `npm run build`. `secret-scan`. |
| `python-ai` | `build-and-test`: `astral-sh/setup-uv` with cache, `uv sync --locked`, `uv run ruff check . && uv run ruff format --check .`, `uv run pytest -q`. `secret-scan`. |
| `erpnext` | `lint-and-test`: `uvx ruff` check and format, `pytest` on the plain business-logic modules, `python3 scripts/validate_doctypes.py`. Frappe's bench tests need MariaDB, Redis and a site: they run before a release on a bench, not in CI. `secret-scan`. |
| `salesforce-mulesoft` | `apex-static-analysis` (PMD Apex rules, `config/pmd-apex-ruleset.xml`), `metadata-and-specs` (`scripts/validate_metadata.py`, OpenAPI validation of `mulesoft/api/*.yaml`). Apex tests need an org: they run on deploy (`sf project deploy start --test-level RunLocalTests`). MUnit needs Anypoint credentials. `secret-scan`. |

Every stack's `secret-scan` job is the same: the **gitleaks CLI** (pinned `GITLEAKS_VERSION`, downloaded into
`$RUNNER_TEMP`, `gitleaks git --redact --no-banner --verbose .`, full history with `fetch-depth: 0`), not
`gitleaks-action`, which needs a paid licence on organisation repos.

House style the stack packs follow, and new jobs keep:
- `permissions: contents: read` at the top; widen per job only where a job needs it (`contents: write` for
  `gh release create`).
- `timeout-minutes` on every job (5 to 15).
- Actions and tools pinned to a version (`actions/checkout@v7`, `astral-sh/setup-uv@v10.3.2`, `ruff@0.17.3`,
  `GITLEAKS_VERSION`), never `@latest` or a moving branch.
- A comment at the top saying what the workflow checks, and why anything is left out (Apex tests, bench tests).
- No secrets in the file: `${{ secrets.NAME }}` and `${{ vars.NAME }}` only, and never echoed.

### `release.yml`: the release contract

KAccelerate's GitHub sync reads the GitHub Release it publishes, so these parts are fixed:

- **Inputs:** `environment` (`uat` or `prod`, choice) and `incident` (`INC-<n>` or empty; set means a hotfix).
- **`concurrency: release-<environment>`**, `cancel-in-progress: false`: one release per environment at a time.
- **`check-inputs`:** the incident id is `INC-<number>` or empty.
- **`test`:** `uses: ./.github/workflows/ci.yml` on the commit being released.
- **`release-guard`:** checks with the platform when the repository variable `PE_RELEASE_GUARD_URL` is set (the
  fallback for repos where the ks-platform GitHub App can't be installed); without it a UAT release goes ahead
  and a prod release fails. The step calls the guard inline (a short standard-library Python script, no separate
  action), with `secrets.PE_RELEASE_GUARD_TOKEN`, `vars.PROJECT_KEY` and the `environment` input. It calls
  `GET /v1/projects/<KEY>/release-check?ref=<sha>&env=<uat|prod>&repo=<owner/name>` and fails the job on
  `"decision": "block"`: a data-model (`DM-`) or contract (`API-`) item the release's stories depend on is stale
  (the log names each one, its state and its owner). `allow` and `allow_override` pass. Only the project's FDEs can
  override a block, with a reason, in the portal; nobody overrides it from a workflow.
- **`deploy`:** needs `test` and `release-guard` (`success` or `skipped`). The template's deploy step is a
  **stand-in**: the stack or project replaces that one step with the real deploy (`sf project deploy start`,
  `bench migrate`, a container push, `terraform apply` of a saved plan) and keeps everything after it.
- **The GitHub Release:** tag `release-<env>-<run_number>` (`release-prod-12`), title `<env> <run_number>`, and a
  body of exactly these four lines:

  ```
  Environment: uat|prod
  Kind: hotfix|normal
  Incident: INC-003|none
  Commit: <sha>
  ```

  `git log release-prod-11..release-prod-12` is what a release shipped. Don't add lines to the body; put release
  notes in the step summary or a linked document.

### Environments and approvals

- **UAT** first, then **prod**, the same commit: production releases the sha that passed UAT.
- Where the organisation's plan has GitHub deployment environments, add `environment: <uat|prod>` to the `deploy`
  job, with required reviewers on `prod` (and the ks-platform App's deployment protection rule, where installed).
  On a free organisation there are no protection rules: the approval is the person who presses Release in KAccelerate,
  and the release guard.
- Cloud credentials come from OIDC federation (`id-token: write` on the deploy job, a role or federated identity
  scoped to that environment), never a long-lived key in a secret when OIDC is available.
- **Nothing deploys to production from a laptop.** ks-core refuses a Salesforce production deploy from a local
  session (rule DEV-5); for every other stack the skills hold the same line: production goes through `release.yml`.

## After a release

- KAccelerate shows the release on the project's Releases page (`GET /v1/projects/<KEY>/releases`: id, repo, version,
  sha, env, kind, incident_id, deployed_at, url).
- An incident opened after a release is blamed on the service's latest prod release (`caused_by_release`).
  A project that linked its Grafana (`GET /v1/projects/<KEY>/grafana`: the dashboard link) gets an incident opened
  by each firing alert, with an `alert` event on the incident's timeline whose `url` is the alert rule.

## Running things locally

- `gh run list --workflow ci.yml --limit 10`, `gh run view <id> --log-failed`, `gh run rerun <id> --failed`.
- `gh workflow run release.yml -f environment=uat [-f incident=INC-003]` dispatches a release, the same as KAccelerate's
  button. It's outward-facing: only on the person's yes.
- Hooks in this repo run as `uvw` (uv's windowless launcher on Windows); a SessionStart hook runs as `uv`. That's
  the template's, not CI's: don't copy it into workflows.
