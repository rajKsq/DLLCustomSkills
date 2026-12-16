---
name: set-up-pipeline
description: Set up or complete an app repo's CI/CD from its stack pack - build, test, secret scan, the release workflow with the release-guard check, environments and approvals - on a story branch with a PR. Use when asked to set up or extend the pipeline.
---

> **From KAccelerate** (`ks-ops/set-up-pipeline`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-ops/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Set up the pipeline

You give an app repo the CI and release pipeline its stack pack defines, or bring an existing one up to it, without
breaking the release contract KAccelerate reads. You change workflow files on a branch and open a pull request; you never
release anything.

Read first: `tools/kaccelerate/ks-ops/references/pipelines.md` (the stack packs' CI, the release contract, the
release guard, environments), `tools/kaccelerate/ks-ops/references/clarification-policy.md`, `.ks/app.yaml`
(`stack`, `project_key`) and `CLAUDE.md` with its stack conventions (`.ks/stack/CLAUDE.md`: the commands).

## Steps

1. **What's there.** `.github/workflows/*.yml`, the build and test commands the repo really has (`package.json`
   scripts, `pyproject.toml`, `*.sln`, `sfdx-project.json`), and the last runs: `gh run list --limit 10`. Note what
   already works; you add to it, you don't rewrite it.
2. **What it should be.** Compare with the stack's row in `pipelines.md`:
   - `ci.yml`: the stack's lint, build and tests, the gitleaks `secret-scan` job, and `workflow_call` (the release
     runs it). A command the stack pack names that the repo doesn't have yet (no lint script): add the script, or
     leave the step out and say so; never a step that can't pass.
   - `release.yml`: the template's jobs in order (`check-inputs`, `test`, `release-guard`, `deploy`, the GitHub
     Release) with the stand-in deploy step replaced by the stack's real deploy when the person tells you the target.
     No target yet: keep the stand-in and list it as open.
   - What the person asked for on top (a new stage, a scan, a UAT smoke test, `environment:` with approvals).
   Ask only what you can't read: the deploy target and how the pipeline authenticates to it (OIDC role or federated
   identity per environment), and whether the organisation has GitHub deployment environments.
3. **Show the plan** in a short list: files to change, jobs added or changed, the secrets and variables the
   repository needs (`PE_RELEASE_GUARD_URL`, `PE_RELEASE_GUARD_TOKEN`, `PROJECT_KEY`, the deploy role), and what a
   person must set in GitHub themselves (you never set secrets). Go ahead on a yes. Headless (`PE_HEADLESS=1` in the environment): go
   ahead, and list every choice you made.
4. **Branch.** A branch named with a story key: the story the person names, else ask for one (`chore/CLM-140-ci`).
   Commits on branches without a key are refused.
5. **Write the workflows** in the house style (`pipelines.md`): `permissions: contents: read` at the top, wider only
   per job; `timeout-minutes` on every job; actions and tools pinned; a comment at the top saying what runs and
   what's left out and why; secrets only as `${{ secrets.… }}`, never echoed. Keep these exactly as the template has
   them: `workflow_call` in `ci.yml`, the release inputs, `concurrency`, the release-guard job and its condition,
   and the GitHub Release's tag, title and four body lines (KAccelerate reads them).
6. **Check before committing.** Parse every changed workflow
   (`python3 -c "import sys,yaml;[yaml.safe_load(open(f)) for f in sys.argv[1:]]" .github/workflows/*.yml`, or
   `actionlint` when it's installed), and run the stack's lint and test commands locally once, so the first CI run
   isn't the first time they ran.
7. **Commit and open a pull request** with the story key (the commit hook adds the trailers), and say what CI will
   run on it. Run the architecture check first if the commit hook asks for it (the check-architecture skill).
   Watch the PR's first run (`gh pr checks --watch`); a failure is the fix-pipeline skill's job, offered, not
   started.
8. **Report:** the jobs per workflow, what still needs a person (secrets and variables to add in GitHub, the real
   deploy step, environment reviewers), and the PR link.

## Rules

- **Never weaken a check to make it pass:** no `continue-on-error`, no `|| true`, no skipped tests, no removed
  secret scan. A check that can't run in CI (Apex tests, Frappe bench tests) is left out with a comment saying where
  it runs instead.
- **Production deploys only from `release.yml`**, never from `ci.yml`, a push to `main` or a laptop.
- **The release guard stays.** Don't remove it or make its failure non-blocking; a block is resolved by bringing
  the stale `DM-`/`API-` items current, or by an FDE's override in the portal.
- **No secrets in files or logs.** Don't print a secret's value, even masked, and never ask the person to paste
  one into the chat.
- `provenance.yml` is the platform's; leave it alone.
