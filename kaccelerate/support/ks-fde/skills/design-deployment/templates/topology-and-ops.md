---
template: topology-and-ops
type: deployment
title: Deployment topology, sizing and pre-build gates
best_for: most target environments - the architect's view of how it runs in one named environment, and the decisions that gate further build
format: Markdown specs/architecture/ARCH-nnn-deployment-<env>.md, plus a page in the project's existing .drawio when there is one
recommended: true
---
# Topology and operations

The skill's standing output (steps 3, 4 and 7 of SKILL.md), one environment per file.

## Environment
Name, kind, sites (primary, DR), operator, what it may reach.

## Topology
Mermaid flowchart with zones as subgraphs, then a short table or list for each, nothing silent:
sites, zones and trust boundaries · perimeter (firewall, LB, TLS with the client's CA, DNS/NTP, IdP and role
mapping) · clusters and namespaces · workloads · HA per stateful component · storage classes · GPU pools ·
platform services (secrets, certificates, image signing, registry, observability, backups) · DR (RPO/RTO) ·
offline release and support path · integration rules.

## Sizing
Assumptions first (each cites `REQ-…`/`SRC-…` or is an `ASM-…`), then:

| Component | Replicas | vCPU | Memory | Storage (+ growth/yr) | GPU | Moves with |
|---|---|---|---|---|---|---|

## Consistency with the other views
Every container placed (or not deployed here, with why); contradictions raised as findings.

## Pre-build gates

| Gate | Decision needed | Owner | Blocks | Due | Evidence to close | Status |
|---|---|---|---|---|---|---|

---
Worked fragment (invented), one HA line and one gate:

- **HA – PostgreSQL:** operator-managed, one primary and two replicas across two racks, synchronous replication
  to one replica; failover automatic, RPO 0 within the site.

| Gate | Decision needed | Owner | Blocks | Due | Evidence to close | Status |
|---|---|---|---|---|---|---|
| AI data boundary | May document text leave the site for a hosted model, and to which region? | Client CISO | SR-31, SR-32 | before SR-31 starts | signed egress decision | open (ASM-017) |
