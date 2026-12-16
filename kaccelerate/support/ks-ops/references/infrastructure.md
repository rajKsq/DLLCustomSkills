# Infrastructure as code: the ops team's rules

Every environment a project runs in is described in code in its app repo, reviewed in a pull request and applied
by the pipeline. The ops team keeps this page; projects follow it.

## Tool

- **Terraform** by default (any cloud, and for mixed estates). Pin the Terraform version (`required_version`) and
  every provider (`required_providers` with `~>` on a minor), and commit `.terraform.lock.hcl`.
- **Bicep** when the client is Azure-only and wants Azure-native tooling (their platform team runs Bicep, or policy
  requires deployment stacks). Pin the Bicep CLI and API versions on every resource.
- One tool per repo. Never mix them for the same resources. Something made by hand in a portal is imported into
  code (`terraform import` / `import` blocks, or exported and rewritten in Bicep) before anyone changes it.

## Layout (Terraform)

```
infra/
  modules/<name>/        # reusable pieces: main.tf, variables.tf, outputs.tf, versions.tf, README.md
  envs/uat/              # one root per environment: main.tf (calls modules), backend.tf, uat.tfvars.example
  envs/prod/
```

- Environments differ only by variables (`*.tfvars`), never by copied code. `*.tfvars` is git-ignored (the
  template's `.gitignore` does it); commit `*.example.tfvars` with placeholders.
- Bicep: `infra/main.bicep`, `infra/modules/*.bicep`, `infra/env/<env>.bicepparam`.

## State

- **Remote state with locking**, one state per environment: an S3 bucket with a DynamoDB lock table (or S3's
  native lock file), an Azure Storage container (blob lease locking), or a GCS bucket. Versioning and encryption
  on, public access off, and access only for the pipeline's identity and the ops team.
- Never commit state (`*.tfstate` is git-ignored), never edit it by hand. `terraform state mv` / `rm` and
  `force-unlock` are the ops team's call, with a note in the PR.

## Plan, then apply

1. `terraform fmt -check -recursive`, `terraform validate`, and a linter where the repo has one (`tflint`,
   `checkov` or `trivy config`). Bicep: `az bicep build` and `az bicep lint`.
2. **Plan** and keep it: `terraform plan -out=tfplan` then `terraform show -no-color tfplan` for people and
   `terraform show -json tfplan` for review tools. Bicep: `az deployment group what-if`.
3. A person reads the plan. Anything **destroyed or replaced** (`-/+`, `delete`) is called out by name, with why.
4. **Apply the saved plan**, not a fresh one: `terraform apply tfplan`.

**Where each runs:**

| Environment | Plan | Apply |
|---|---|---|
| A sandbox or the person's own dev environment | laptop or pipeline | laptop is fine, with their own credentials |
| UAT | pipeline (on the pull request) | pipeline, after the merge |
| **Production** | pipeline | **pipeline only**, from the reviewed plan, with the approval the environment requires. **Never from a laptop**, not even "just this once"; an emergency change is a hotfix PR through the same pipeline |

## Drift

- `terraform plan -detailed-exitcode` exits **0** (no changes), **2** (changes: drift or unapplied code) or **1**
  (error). Run it on a schedule per environment in CI (read-only credentials) and raise a task on exit code 2.
- Bicep: `what-if` with no code change should show no changes.
- Drift is fixed in code (adopt the change) or by applying the code (undo it), decided by the ops team, never by
  leaving it.

## Tagging

Every resource that takes tags carries these (Terraform: `default_tags` in the AWS provider, a `locals.tags`
merged everywhere on Azure and GCP):

| Tag | Value |
|---|---|
| `project` | the project key (`project_key` in `.ks/app.yaml`, e.g. `CLM`) |
| `environment` | `uat` or `prod` (or `dev`, `sandbox`) |
| `owner` | the team that answers for it (an email list or team name, never a person) |
| `cost-centre` | the client's or K-Square's cost code |
| `managed-by` | `terraform` or `bicep` |
| `repo` | `owner/name` of the app repo |

GCP labels use the same keys in lower case with `_` for `-`.

## Secrets

- No secret in code, variables files, outputs or state if it can be avoided: a vault holds them (AWS Secrets
  Manager or SSM Parameter Store, Azure Key Vault, GCP Secret Manager), and the code references them.
- Generated secrets (database passwords) are created into the vault (`random_password` → a secret resource) and
  marked `sensitive`; outputs that carry them are `sensitive = true`.
- The pipeline authenticates with OIDC federation scoped per environment; no long-lived cloud keys in GitHub
  secrets when OIDC is available.

## Security baseline

- Nothing public by default: storage private, databases on private networks, no `0.0.0.0/0` ingress except a
  load balancer's 443.
- Encryption at rest and TLS in transit everywhere; TLS 1.2 minimum.
- Least privilege: no `*` actions or `Owner`/`Contributor` on a subscription for an app identity.
- Logs on (load balancer, storage access, database audit where the client requires it) and kept as the client's
  retention says. Backups and point-in-time restore on for production data stores.
- Production in its own account, subscription or project where the client allows it.

## Cost

- Right-size from the requirements (NFRs: load, availability): no production-size UAT unless a test needs it.
- Autoscaling with sane minimums; schedules that stop non-production compute out of hours where the client agrees.
- Budgets and alerts per environment, on the `project` and `environment` tags.
- A plan that adds a resource over the client's agreed threshold (or a managed database, NAT gateway, large
  instance class) is called out in the review with its monthly estimate (`infracost` where the repo has it).
