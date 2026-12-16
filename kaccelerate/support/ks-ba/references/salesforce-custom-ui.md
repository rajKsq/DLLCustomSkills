# Custom UI on a Salesforce project: LWC or React

<!-- The source is ks-fde/references/salesforce-custom-ui.md; ks-ba carries an identical copy for build-prototype (plugins/tools/test_repo_plugin_sets.py checks it). Edit ks-fde's, then copy it. -->

The K-Square standard for where a Salesforce project's custom screens are built. Read by **build-story** (an app repo
on the Salesforce stack), **build-prototype** (a prototype in the Salesforce look says how its real screens will be
built), **design-solution** and **write-adr** (the project's decision). A project's own standard wins: an accepted
ADR in `specs/adr/` that decides this, or a client UI standard in `standards/`. Then follow that, and name it.

## The rule

**Lightning Web Components (LWC) by default. React only for a UI that lives outside Salesforce.** Decide per
application or portal, not per screen: one user journey isn't split between the two.

| Build it as | When | Why |
|---|---|---|
| **LWC**, inside Salesforce (default) | The users work in Salesforce: Lightning record, app and home pages, utility bar, quick actions, the Salesforce mobile app, or an Experience Cloud site built in Experience Builder. The users have Salesforce (or Experience Cloud) licences. The screens read and write Salesforce records. | Lightning Data Service, sharing, field-level security and the platform's accessibility come with it; admins can place the components in Lightning App Builder; the look matches the rest of Salesforce (SLDS); one deployment pipeline. |
| **React**, outside Salesforce | A public or customer-facing site, portal or mobile web app that runs on its own hosting and its own sign-in, for people who won't have Salesforce licences; Salesforce is one back end among several (data reaches it through an API or integration layer); or the UI extends an existing React product. | Licence cost and reach for large external audiences; its own release cycle and hosting; freedom from the platform's limits where the experience needs it. |

**If in doubt, LWC.** React needs a reason from the right-hand column, written down (below).

## What goes with each choice

**LWC**
- SLDS markup and styles (the `salesforce-lightning` prototype template shows the look); base Lightning components
  before custom ones.
- Data through Lightning Data Service or the UI API first; Apex (with sharing, `WITH USER_MODE` or security checks)
  only where LDS can't do it. Access through permission sets, never profiles.
- Jest tests for each component; the Apex it calls tested as `salesforce.md` says (75 % coverage at least).
- No new Aura components and no new Visualforce pages. An existing Aura component is moved to LWC when its story
  changes it substantially; otherwise it stays.

**React**
- Never talks to Salesforce from the browser with stored credentials: through the project's API or integration
  layer (an `API-` contract in `specs/contracts/`), or OAuth for the signed-in user through a connected app or
  external client app the architect has approved.
- Its own sign-in (the project's identity provider), hosting, CI pipeline and security review, decided in the
  architecture (`ks-fde:design-deployment`, `ks-fde:review-security`).
- WCAG 2.2 AA by its own tests (`ks-fde:review-accessibility`): the platform's built-in accessibility doesn't apply.
- The SLDS look only if the client wants the portal to look like Salesforce; otherwise the project's design system.
- **Not inside Salesforce.** Don't put React inside Lightning pages (an iframe or a Lightning Container Component):
  it loses Lightning Data Service, the platform's security model and SLDS. A screen inside Salesforce is LWC.

## Record the decision once per project

The solution architect records it as an ADR (`ks-fde:write-adr`) when the first custom screen is planned, with the
template below, and links it from the architecture. build-story and build-prototype then cite it (`ADR-nnn`) rather
than this file. A change later (a new external portal) is a new ADR that names this one.

```markdown
---
id: ADR-nnn
type: adr
title: Custom UI on Salesforce – LWC inside Salesforce, React only outside it
owner: solution-architect
status: current
decision_status: proposed
derived_from:
  - { id: ARCH-nnn, version: <ks-trace version> }
  - { id: REQ-nnn, version: <ks-trace version> }   # the requirements with custom screens
assumptions: []
template: madr
---
## Context
The project needs custom screens for: <the journeys or modules>. Users: <who, and whether they have Salesforce or
Experience Cloud licences>. Where they work: <inside Salesforce / an external site or app>. Client standards:
<any, from standards/, or none>.

## Options considered
1. **LWC inside Salesforce** – platform data access, security and accessibility built in; admin-placeable; SLDS.
   Needs a licence per user; bound by the platform's limits and release cycle.
2. **React outside Salesforce** – own hosting, sign-in and release cycle; no Salesforce licence per user; reaches
   Salesforce only through <the API or integration layer>. More to build and secure ourselves.

## Decision
<For each application or portal:> <name> is built as **LWC** / **React** because <the rule from the K-Square
standard that applies: users and licences, where they work, how data is reached>.

## Consequences
- Positive: …
- Negative / risks: …
- Follow-ups: <for React: API contracts (design-api-contract), hosting (design-deployment), security review,
  accessibility tests; for LWC: permission sets, Jest tests>
```

## In a prototype

A prototype in the Salesforce look (build-prototype's `salesforce-lightning` template) says how its real screens
will be built, in the spec's `build_as`: `{"ui": "lwc" | "react", "why": "<the rule that decides it>", "standard":
"ADR-nnn" | "K-Square standard"}`. The record and the summary show it, so the client hears it with the screens.
A prototype is plain React with SLDS styles either way: what it shows is the look and the flow, not the build.
