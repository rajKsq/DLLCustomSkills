---
name: review-security
description: Review the architecture for security - a light STRIDE threat model per container, PII and residency, authn/authz, secrets, supply chain - with findings as ADRs, assumptions or tasks. Use when asked for a threat model or security review.
---

> **From KAccelerate** (`ks-fde/review-security`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Security architecture review

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-fde/references/save-to-master.md` §0.

A **light, repeatable** threat model. It surfaces risks early; it never blocks work. Findings become decisions (ADRs), assumptions (ASMs) or follow-ups.

Read first: `tools/kaccelerate/ks-fde/references/clarification-policy.md`, `tools/kaccelerate/ks-fde/references/trace-conventions.md`.

## Inputs

- ARCH container view (containers, data stores, flows) and the transition doc;
- `DM-*` (the `pii`, `retention` fields);
- `specs/contracts/*` (auth schemes);
- the permission matrix export, when there is one (`artifacts/permissions/PRM-*.permissions.json`; in an existing product's own repo, where it keeps its permission matrix, by default `docs/permissions/`): check the authorisation design against the approved one (default deny, `own` scopes enforced on the server, its segregation-of-duties findings handled);
- NFR requirements (`nfr: security | compliance`);
- for brownfield, the related repos.

## Steps

1. **For each container and each data flow crossing a trust boundary,** walk STRIDE:

| Threat | Ask |
|---|---|
| **S**poofing | How is each caller authenticated (users, services)? |
| **T**ampering | Is data integrity protected in transit and at rest? Input validation at boundaries? |
| **R**epudiation | Are security-relevant actions audit-logged with actor and time? |
| **I**nformation disclosure | Where does PII flow? Encryption, masking, least-privilege access, logs free of PII? |
| **D**enial of service | Rate limits, quotas, timeouts on public endpoints and integrations? |
| **E**levation of privilege | Authorisation model (roles, ownership checks), admin paths, secrets handling? |

2. **Data protection:**
   - every `pii` field has an owner container, encryption and retention;
   - data residency matches the client's constraints (from SOW / NFR REQs).
3. **Supply chain:** dependency scanning, secret scanning, container image scanning planned in CI (the platform's security pipeline covers these, so confirm they're switched on in the app repos).
4. **Classify each finding:**
   - **Decision needed:** draft an ADR (`write-adr`) with options.
   - **Assumption:** record an ASM (e.g. "client IdP supports OIDC").
   - **Follow-up:** list it for the delivery plugin to turn into a Jira task.
5. **Write the review** to `specs/architecture/ARCH-nnn-security-review.md`:
   - `ks-trace next-id ARCH`;
   - `derived_from` = the ARCH, DM and API files reviewed, at current versions.
6. `ks-trace validate`, then `python3 .ks/bin/ks-sync push "arch: security review [ARCH-…]"`.

## Output table

```markdown
| # | Container / flow | STRIDE | Finding | Severity | Action |
|---|---|---|---|---|---|
| 1 | Claims API ← Portal | S, E | No per-claim ownership check on GET /claims/{id} | High | Follow-up: add ownership check (API-getClaim) |
| 2 | Claims DB | I | claimant_email stored in clear | Medium | ADR: column encryption vs disk encryption |
```

## A weakness in existing code

The review is about the design, but brownfield code gets read on the way, and a design finding can turn out to be exploitable in code that runs today (an injectable query, a missing ownership check, a committed secret). That is not an ordinary follow-up. Follow the audit-security skill's "When you find a security weakness" (`tools/kaccelerate/ks-fde/skills/audit-security/SKILL.md`), in short:

- **Tell the person now**, in this conversation, with the file and line. Don't fix it silently, and keep the details out of chat channels, email threads, commits, PRs and ordinary issues.
- **Severity** with that skill's anchors (critical, high, medium, low).
- **Record it privately** in the project's Security center (a scoped audit of the affected path, uploaded; on the person's yes, from the app repo in Claude Code).
- **Tell the tech lead and the delivery lead directly** (the delivery lead is the project's security owner); they're in the project's team on the platform, or `lead` and `owners` in `.ks/project.yaml`. The client's security contact hears it through the delivery lead.
- **High and critical:** a private security advisory on the repo or a restricted Jira issue, never a public one. **SLA:** critical told the same day and fixed in 7 days; high told within a working day and fixed in 30; medium 90 days; low 180 days or accepted as a risk.

In the review document (the master repo, read by the whole team) such a finding is one line without how to exploit it: "Injection weakness in the legacy claims lookup; recorded privately as SEC-7 (high)", with the action "Follow-up: fix SEC-7 (the fix-security skill)".

## Rules

- **Never paste secrets, keys or real credentials** found in brownfield code. Cite the file path and line instead, and say to rotate it **and** remove it from the code (load it from the secret manager instead).
- **Severity:** High (exploitable, PII exposure), Medium, Low. No numeric scores needed. An exploitable weakness in running code uses audit-security's anchors and the private path above.
- **Never block.** Report and route.
