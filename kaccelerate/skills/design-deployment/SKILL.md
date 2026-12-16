---
name: design-deployment
description: Design the deployment architecture for one target environment (on-prem, private cloud, air-gapped) - topology page, HA, DR, sizing, offline releases - and a register of decisions that gate further build. Use when asked how it runs at a client site.
---

> **From KAccelerate** (`ks-fde/design-deployment`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Deployment architecture for a target environment

The solution architecture (the design-solution skill) says **what** the system is. This says **how it runs in
one named environment**: a client's data centre, a private cloud account, an air-gapped site. Each environment
the product ships to gets its own view, because the hard constraints (no internet, the client's CA, their
Kubernetes version, no managed services, GPUs or none) are different every time, and finding one in week 10 is a
schedule slip.

Read first: `tools/kaccelerate/ks-fde/references/clarification-policy.md`,
`tools/kaccelerate/ks-fde/references/trace-conventions.md`, `tools/kaccelerate/ks-fde/references/project-context.md`
("Samples and standards", "Companion views"). The save at the end follows
`tools/kaccelerate/ks-fde/references/save-to-master.md`.

## Inputs

- The environment's name and kind, from the person (ask once if it isn't clear: which client, which site, which
  platform). One run covers one environment.
- The container view and the decision spine (`specs/architecture/`), the ADRs (`specs/adr/`), the network and
  security reviews if they exist (the review-network and review-security skills): this view must agree with them.
- NFR requirements (availability, RPO/RTO, retention, residency, volumes), and the SOW/RFP's hosting clauses.
- Client documents about the site (platform versions, network diagrams, security policies) in `docs/raw/`.
- The backlog (Jira, or GitHub issues), to find the issue keys each gate blocks. Never invent keys.

## Outputs

| Artifact | Content |
|---|---|
| `specs/architecture/ARCH-nnn-deployment-<env>.md` | Topology (a Mermaid flowchart with zones as subgraphs, and the tables below), sizing, the pre-build gates register. The source of truth. |
| A page in the project's **existing** `.drawio` | `Deployment - <env>`: the same topology, in that file's own style. Only when the project has an architecture `.drawio` or the person asks for one. |
| `ASM-…` in `artifacts/assumptions.md` | Every client-owned gate and every sizing assumption still to confirm, with owner and needed-by date. |
| `ADR-…` (status proposed) | Each gate that is a real choice with alternatives (the write-adr skill). |

## Steps

1. **Pin the environment.** Name, kind (on-prem Kubernetes such as Nutanix NKP, OpenShift or Rancher; a private
   cloud account; air-gapped or connected), sites (primary, DR), who operates it day to day, and what it may reach
   (internet, the vendor's registry, a cloud AI region, nothing). Unknowns become gates (step 7), not guesses.
2. **Choose the template** (`tools/kaccelerate/ks-fde/references/templates.md`): the candidates are this skill's `templates/` and the project's samples for `deployment`. (`deployment` is the template type, kept apart from the solution architecture's choice; the file stays `type: architecture`.) The steps below are the recommended one's (topology and operations); every template keeps the sizing table and the pre-build gates register. The ARCH file's front-matter gets `template: <id>`.
3. **Topology.** Write each of these as a short table or list in the ARCH file; leave nothing silent (an item that
   doesn't apply says why):
   - **Sites and zones, trust boundaries:** primary and DR sites; zones (perimeter/DMZ, application, data, AI,
     management); what crosses each boundary.
   - **Perimeter:** firewall and allowed flows, load balancer, TLS with **the client's CA** (who issues, rotation),
     DNS and NTP (theirs), identity provider (OIDC/SAML, MFA) and group-to-role mapping.
   - **Clusters and namespaces:** which cluster, which namespaces, which workloads in each; separation of
     production from non-production.
   - **Workloads:** stateless (replicas, autoscaling, disruption budgets) versus stateful.
   - **HA for every stateful component**, named: for example a Postgres operator with a primary and replicas and
     synchronous or asynchronous replication; a message broker as a three-node quorum; an object store with
     versioning and object lock for records; search or vector indexes and how they rebuild. A stateful component
     without an HA line is a finding.
   - **Storage classes:** per stateful component (block, file, object), performance tier, encryption at rest,
     snapshot support.
   - **GPU pools** for in-boundary AI: node pool, GPU model and count, which models run there, what happens when it
     is busy (queue, degrade, never call out unless the AI data-boundary gate allows it).
   - **Platform services:** secrets (vault or sealed secrets), certificate management, image signing and the
     admission policy that enforces it, the private registry, observability (logs, metrics, traces, alerts and who
     receives them), backups (what, how often, where, restore tested).
   - **DR:** the DR site, what replicates and how (database streaming, object-store replication, backups shipped),
     RPO/RTO each meets, the failover decision and runbook owner.
   - **Offline release and support path** (air-gapped or restricted sites): the signed release bundle (images,
     charts, migrations, SBOM, checksums), how it crosses the air gap, the private-registry import, the upgrade and
     rollback steps; and the support bundle back out (logs and diagnostics, redacted, never client documents).
   - **Integration rules across clusters and systems:** other systems consume the product **only through its API or
     ingress, never its data stores**; events go out as webhooks or a broker topic the product owns; inbound
     integrations land on the API, not on the database.
4. **Sizing table** in the ARCH file: per component, replicas, vCPU, memory, storage (and growth per year), GPU,
   for the expected load and the peak. Above the table, the **assumptions it rests on** (documents or transactions
   per day, peak concurrency, users, retention years, average document size, model sizes): each one either cites
   its source (`REQ-…`, `SRC-…`) or becomes an `ASM-…` to confirm, and the table says which numbers move with it.
5. **Check against the other views:** every container in the container view is placed (or marked not deployed
   here, with why); flows match the network review; nothing here contradicts an `AD` or an ADR. A contradiction is a
   finding to raise, not to silently resolve.
6. **draw.io page** (when the project has an architecture `.drawio`, or the person asks). Edit **only** this page:
   - Find the file (`specs/architecture/*.drawio`, else any `*.drawio` in the repo; more than one: ask which).
   - **Back it up first:** `python3 tools/kaccelerate/ks-fde/skills/design-deployment/drawio_page.py backup <file>`; it prints the backup's path
     (outside the repo, so it's never saved). Tell the person where it is.
   - Read its look: `python3 tools/kaccelerate/ks-fde/skills/design-deployment/drawio_page.py style <file>` and the pages themselves. Reuse their
     style strings verbatim (fonts, fills, strokes, container and edge styles, icon shapes, legend, title block).
   - Write the page as one `<diagram name="Deployment - <env>">` element with a plain `<mxGraphModel>` in a temp
     file, ids prefixed with the page slug. Zones and sites as containers, trust boundaries dashed, stateful
     components with their HA shape (three broker nodes drawn as three), flows labelled with protocol and port, a
     legend if the other pages have one. Add it with `python3 tools/kaccelerate/ks-fde/skills/design-deployment/drawio_page.py put <file>
     <page.xml>`, which inserts it as text and leaves every other page byte for byte. **Never regenerate, re-save,
     re-compress or re-order the other pages**, and never rebuild the file from scratch.
   - Check: `python3 tools/kaccelerate/ks-fde/skills/design-deployment/drawio_page.py check <backup> <file> --page "Deployment - <env>"`. Fix every
     finding (other pages changed: restore from the backup and redo; edges through boxes: move boxes or add
     waypoints; style drift: use the existing styles) and check again.
   - **Look at it:** `python3 tools/kaccelerate/ks-fde/skills/design-deployment/drawio_page.py render <file> --page "Deployment - <env>" --out
     <temp>/deployment.png`, then open the PNG (the Read tool) and look: edges crossing boxes or labels, overlaps,
     clipped or unreadable text, a layout that doesn't read left to right (or top down, like the other pages). Fix and
     render again until it's clean. Exit code 2 means no renderer here (no draw.io desktop CLI, no Playwright): say
     so in the summary and ask the person to open the page and look.
7. **Pre-build gates register**, a table in the ARCH file: the decisions that must be made **before more is
   built**, because building first would mean rework.

   | Gate | Decision needed | Owner | Blocks | Due | Evidence to close | Status |
   |---|---|---|---|---|---|---|

   - **Owner:** client or vendor (us), with the role (client CISO, client infrastructure lead, our solution
     architect…). **Blocks:** the issue keys from the backlog it holds back (search Jira or `gh issue list --search`);
     no backlog yet: the containers or epics, marked "map to issues". **Due:** before the first issue it blocks
     starts (ask for the plan's dates once; headless: assume and record the assumption). **Evidence:** what closes it
     (a signed decision, a config export, a test result, a licence quote).
   - Always consider these, and keep each one that applies (drop one only with a reason):
     - **AI data boundary:** may any content leave the environment for a model? To which provider and region? Which
       regions actually offer the models needed? Who approves egress?
     - **Network and egress:** allowed outbound endpoints, proxies, the path for updates and releases.
     - **RPO/RTO and the DR site:** the targets, the site, who decides failover.
     - **Platform versions and certification:** Kubernetes and platform versions, the certification or conformance
       cluster to test on, operators allowed.
     - **Capacity:** nodes, storage, GPUs (model, count, lead time to procure).
     - **Identity:** the identity provider, protocol, MFA, group-to-role mapping, break-glass accounts.
     - **Licences:** open-weight models (code **and** weights; commercial-use clauses), platform and operator
       subscriptions. **Flag commercial thresholds** ("licence required above $X annual revenue", user or GPU caps)
       and who pays.
     - **Capture/scanner export contract:** the format, metadata and drop location from scanners or capture software.
     - **Data protection:** the lawful basis, the data protection impact assessment, the egress approver.
     - **Day-2 operations:** who patches, monitors, rotates certificates and secrets, restores backups, and on what
       support hours.
     - **Golden evaluation set:** the labelled sample that accuracy is measured on, who provides and labels it.
     - **Open ADRs** this environment depends on.
   - Each client-owned gate becomes an `ASM-…` (owner, needed-by date); each real choice between options becomes a
     proposed ADR (the write-adr skill). The gate row cites them.
8. **Front-matter and trace:** `ks-trace next-id ARCH`, `owner: solution-architect`, `derived_from` the container view
   and the NFR REQs at their current versions, `assumptions` the ASMs. Then `ks-trace validate`.
9. **Save** per `save-to-master.md`: show the files (the ARCH file, the `.drawio` with one page added, the
   assumptions, any ADRs), the gates due soonest, and the backup path; save on the person's yes.

## Rules

- **One environment per view.** A second client site is a second ARCH file and a second page.
- **The other pages of a `.drawio` are the person's work:** never regenerated, reformatted or re-laid-out. Only the
  page for this environment changes, and only after a backup.
- **Nothing silent:** every stateful component has an HA line, every gate has an owner and a due date, every sizing
  number has an assumption or a source.
- **Never invent client facts:** IP ranges, hostnames, versions, CA names or capacity come from the client's
  documents or become gates. No real values from client documents in examples or other projects.
- **Prices and licence terms** come from the vendor's current page, cited with the date read; never from memory.
- **The view doesn't decide alone:** it records decisions as ADRs and open questions as gates, and raises
  contradictions with the spine or the ADRs instead of resolving them quietly.
