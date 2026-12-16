---
template: cloud-landing-zone
type: deployment
title: Cloud landing zone design
best_for: a private cloud account or subscription the product lands in (AWS, Azure, GCP) - account structure, network, identity, guardrails and managed services
format: Markdown specs/architecture/ARCH-nnn-deployment-<env>.md, plus a page in the project's existing .drawio when there is one
recommended: false
---
# Cloud landing zone

Same file, sizing and pre-build gates register as topology-and-ops; the topology section is organised the way a
cloud platform team reviews it. Managed-service choices that are real decisions become proposed ADRs. Prices and
quotas come from the provider's current pages, cited with the date read.

## Environment
Provider, region(s) and why (residency REQ), accounts or subscriptions, who owns the organisation and billing.

## Account and resource structure
Organisation / management groups, one account or subscription per environment (production separate), shared
services and log-archive accounts; naming and tagging standard (owner, cost centre, data class, environment).

## Network
Hub-and-spoke or equivalent: address plan (placeholders), private subnets per tier, egress through a firewall or
NAT with an allow-list, private endpoints for managed services, connectivity to the client's network (VPN or
dedicated link), DNS.

## Identity and access
Federation with the client's IdP, role or group mapping, least-privilege roles per team and per workload
(workload identity, no long-lived keys), break-glass accounts.

## Guardrails
Preventive policies (deny public storage, allowed regions, required tags, encryption required) and detective
controls (config rules, security hub or equivalent); who is alerted.

## Workloads and managed services

| Container | Service (managed or self-run) | Tier / SKU | HA (zones) | Backup / DR | ADR |
|---|---|---|---|---|---|

## Security services
Key management (customer-managed keys or not), secrets store, certificate management, WAF, image scanning.

## Observability and cost
Central logs and metrics, alert routing, budgets and cost alerts per account.

## DR
Cross-zone by default; cross-region only if RPO/RTO requires it; the failover decision and runbook owner.

## Sizing
As topology-and-ops, plus the monthly cost range per environment with the pricing page and date.

## Pre-build gates

| Gate | Decision needed | Owner | Blocks | Due | Evidence to close | Status |
|---|---|---|---|---|---|---|

---
Worked fragment (invented), **Guardrails**:

| Guardrail | Kind | Scope | Effect |
|---|---|---|---|
| Only the two approved regions | preventive | organisation | resource creation elsewhere is denied (REQ-036 residency) |
| Storage must not be public | preventive | all accounts | public access blocked; exception needs an ADR |
| Untagged resources | detective | all accounts | daily report to the platform owner |
