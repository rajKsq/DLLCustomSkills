---
template: on-prem-install-guide
type: deployment
title: On-premises installation and operations guide
best_for: handing the environment to the client's own operations team - the topology plus step-by-step install, upgrade, backup, restore and support procedures
format: Markdown specs/architecture/ARCH-nnn-deployment-<env>.md (the topology and gates) plus ARCH-nnn-install-guide-<env>.md
recommended: false
---
# On-premises install and operations guide

The topology-and-ops file is still written in full (gates and sizing live there and gate the build). This adds a
second ARCH file written for the client's operators: imperative steps, prerequisites they can check, and the
commands or screens they use, with placeholders for every site value (never real hostnames, IPs or CA names).
Steps not yet known (a gate still open) say "Blocked by gate <name>".

## 1. About this guide
Audience (roles), the release it covers, the topology file it implements (`ARCH-nnn`).

## 2. Prerequisites checklist

| # | Prerequisite | How to check | Owner | Done |
|---|---|---|---|---|

Platform and versions, nodes and storage, certificates from the client's CA, DNS names, IdP groups, firewall
flows, registry access, licences.

## 3. Install
Numbered procedures: import the release bundle into the private registry (verify signatures and checksums),
create namespaces and secrets, install operators and stateful services, run database migrations, deploy the
application, configure the IdP and role mapping, smoke test. Each procedure: purpose, steps, expected result,
what to do if it fails.

## 4. Verify
Health checks, the smoke-test script, the dashboards and alerts to confirm.

## 5. Upgrade and rollback
Bundle import, pre-upgrade backup, upgrade order, verification, rollback steps and the point of no return.

## 6. Backup and restore
What is backed up, schedule, where, retention; the restore procedure and how often it is tested.

## 7. Day-2 operations
Certificate and secret rotation, patching, scaling, log retention, user and role changes: each with owner and
frequency.

## 8. DR failover and failback
Who decides, the steps, the expected RPO/RTO.

## 9. Troubleshooting and support
Common symptoms and fixes; how to produce the redacted support bundle and send it out.

## 10. Contacts and escalation
Roles and hours.

---
Worked fragment (invented), **3. Install – import the release bundle**:

1. Copy `release-<version>.tar` and `release-<version>.sha256` to the transfer host.
2. Verify: `sha256sum -c release-<version>.sha256` → every line ends in `OK`. If not, stop and request a new bundle.
3. Import: `./import-images.sh --registry <registry-host>/<project> release-<version>.tar`.
4. Expected: the script lists every image as "signature verified, pushed". Any "unsigned" line: stop; the
   admission policy will reject it anyway.
