---
name: design-solution
description: Produce or update the solution architecture (ARCH) - the decision spine all teams follow, C4 views, stack, integrations, the as-is to to-be transition - from the requirements. Use when asked for architecture, a C4 diagram or the decision spine.
---

> **From KAccelerate** (`ks-fde/design-solution`, commit `97da306`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in `tools/kaccelerate/ks-fde/`. Before the first run in a session, read `tools/kaccelerate/COPILOT.md`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.

# Solution architecture

> **Where:** Claude Desktop (Cowork, or a conversation in the merged Claude app) with the project's master repo folder connected: the org standard for this work. In a plain chat (neither the project's folder nor a connector to its repos: `save-to-master.md` §0), do the work anyway, in the conversation, from what the person gives you (pasted, uploaded or described), and say once, in one line, that nothing is saved for the team from there; in Claude Code, say it once and carry on (the save goes ahead; it is noted, never blocked). See `tools/kaccelerate/ks-fde/references/save-to-master.md` §0.

You work **alongside the PO, not after**. Start from whatever REQs exist now, and record the versions you built from, so drift is visible later.

Read first: `tools/kaccelerate/ks-fde/references/trace-conventions.md`, `tools/kaccelerate/ks-fde/references/clarification-policy.md`, `tools/kaccelerate/ks-fde/references/project-context.md` (what works in this session, local or on the web), and `.ks/project.yaml` (`stack`). The save at the end follows `tools/kaccelerate/ks-fde/references/save-to-master.md`.

**Samples and standards:** before drafting, follow `tools/kaccelerate/ks-fde/references/project-context.md` ("Samples and standards") for `architecture`: read the project's samples and the standards that apply, and match them. The architecture diagram is chosen apart from the documents (step 3): the person picks one of the diagram layouts, shown first.

## Outputs (in `specs/architecture/`)

| Artifact | Content |
|---|---|
| `ARCH-nnn-decision-spine.md` | **Decision spine:** the paradigm, the decisions (`AD-n`) that keep separately built parts consistent, conventions, stack, capability map, what's deferred. Template: `tools/kaccelerate/ks-fde/skills/design-solution/spine-template.md`. |
| `ARCH-nnn-context-view.md` | C4 **context**: the system, its actors (from PER), and external systems. Mermaid `C4Context`. |
| `ARCH-nnn-container-view.md` | C4 **container**: apps, services, data stores, queues, with technology per container (from the stack pack). Mermaid `C4Container`. |
| `ARCH-nnn-transition.md` | **As-is → to-be:** a table mapping each as-is process (`PRC`, `state: as-is`) and each `GAP` row (`G-n`) to the to-be containers and capabilities; migration notes; what is retired. |
| `architecture.html` | **Always:** the architecture diagram, one page in the K-Square architecture style, in the layout the team chose (step 3). A view of the spine and the C4 views, not an artifact (step 6). |
| `architecture.drawio` | **Only when** the chosen layout is the project's own `.drawio` sample (then instead of the page), or the FDE asks for draw.io: the context and container views as a draw.io diagram, one page each (step 7). |

Stack choices that are real decisions get an ADR (the `write-adr` skill), linked from the view and from the spine's `AD`. On a Salesforce project with custom screens, one of them is where those screens are built: follow `tools/kaccelerate/ks-fde/references/salesforce-custom-ui.md` (LWC inside Salesforce by default, React only outside it) and record it with that file's ADR template.

## The decision spine

The spine fixes only what separately built parts would otherwise choose differently. One test decides what belongs:

> If two parts built independently (the portal and the API, two services, two FDEs on two stories) could choose incompatibly, **and** the call isn't obvious, **and** it's a real trade-off: decide it here. Otherwise put it under Deferred.

- **Lead with a named paradigm** (layered, hexagonal, modular monolith, event-driven). A known pattern carries a whole model.
- **Each decision is an `AD-n` block:** Binds (containers, `DM-` entities, `API-` operations, or `all`), Prevents (the divergence), Rule (checkable in a code review), Trace (the REQs it serves plus the `ADR-nnn` that made the call, `adopted: SRC-…` when the client or the existing code already settled it, or the `ASM-nnn` it rests on).
- **Cover every dimension:** data ownership (one owner per entity), API style and versioning, authentication and authorisation, error shape, naming, IDs, dates and money, eventing and idempotency, external integrations (timeouts, retries), logging, audit and PII, config and secrets, deployment and environments. Each is decided, deferred with a reason, or an open assumption. A dimension left silent is the usual failure.
- **Decisions, not rationale.** The why lives in the ADR. Shape goes in diagrams, including a dependency-direction diagram (who may call whom), which is itself a rule.
- **Stack is seed:** name and version, checked on the web when you can (otherwise from the stack pack, marked unverified). The code owns it once it exists.
- **The capability map** lists each must and should REQ, the container it lives in, and the `AD` or convention that governs it.
- **Keep `AD` ids stable.** Amend a Rule in place, add the next number for a new decision, mark a dropped one "Retired, replaced by AD-n". Never renumber or reuse.
- **Brownfield:** ratify the conventions the code already shows, citing repo paths. Don't invent new ones beside them.

## Steps

1. **Read the inputs:**
   - the org's architecture guidelines (`standards/architecture-guidelines*.md`, from the platform team, sent to every project): the principles, approved patterns and reference decisions the spine must follow. An `AD` that applies a guideline cites it (`follows AG-P3`); one that departs from a guideline says so and why, and goes to an ADR. No guidelines file: say so once and carry on;
   - REQs (`ks-trace list --type requirement --json`), NFRs among them, PER and PRC / JRN (as-is and to-be);
   - the PO's analysis when it exists: `artifacts/processes/GAP.md` (the gap rows, impacts and "For the architecture" section; its requirement candidates marked "new:" are not REQs yet, so trace an `AD` to them through an `ASM` until the PO confirms them), the to-be PRCs (`state: to-be`) and `artifacts/brd/BRD.md` (capabilities and NFRs);
   - existing ARCH and ADR files, and the spine if there is one;
   - for brownfield, the related repos (use the Explore subagent for large codebases);
   - what the organisation already built: for each capability that isn't this project's business logic (video calling, OTP login, uploads with a virus scan, payments, notifications, PDFs, an audit log), run the find-reusable skill before designing it, and cite its verdict (reuse, adapt or build new, with the component and tag) in the capability map and the `AD` or ADR that settles it.
   - No REQs yet, only the SOW, GAP and to-be? Start anyway (you work in parallel with the PO): build from those, cite their IDs in `derived_from`, and list in the summary what to re-check once the REQs land.
2. **Check for drift:** `ks-trace drift --json`. If existing ARCH files were built on older REQ versions, say which, and update them in this run.
3. **Choose the template, then the diagram layout** (`tools/kaccelerate/ks-fde/references/templates.md`, both times):
   - **Template**, type `architecture`: the candidates are this skill's `templates/` and the project's document samples. Every template keeps the decision spine; the Outputs table above is the recommended one's set. Each ARCH file's front-matter gets `template: <id>`.
   - **Diagram layout**, type `architecture-diagram`: `python3 tools/kaccelerate/ks-fde/references/templates.py list --type architecture-diagram --skill-dir tools/kaccelerate/ks-fde/skills/design-solution --json`. The candidates are this skill's two layouts (platform zones, layered stack: the same pages as the platform's samples, listed once) and any diagram sample of the project's own.
   - **Show the layouts before asking**, unless a saved or named one settles it: each candidate's `preview` is a full page. Where the session can show a page (Cowork, the Claude app, a browser tool), open each one; otherwise give its path, which opens in any browser. Then ask in the `templates.md` shape:

     ```
     ### Pick a layout for the architecture diagram
     1. **Platform zones: left to right, people to data** (recommended) — a platform or product read in one screen…
     2. **Layered stack: top to bottom, people to source systems** — many layers between people and the systems…
     Reply with a number, or "show 2" to see it again.
     ```

     When both questions are needed, ask them in one message, the template first. Neither counts toward the clarification policy's questions. Headless: the saved layout, else the recommended one.
   - Save a picked layout like a template: `templates.py save --type architecture-diagram --template <id> --by fde`.
4. **Draft or update the spine first** (`ks-trace next-id ARCH` for a new one). Load-bearing calls (paradigm, stack, major boundaries) with real alternatives go to `write-adr`; the `AD` links the ADR. Anything you can't settle follows the clarification policy: assume, record an `ASM`, and trace the `AD` to it.
5. **Draft or update** the context view, the container view and the transition document (or what the chosen template has instead), consistent with the spine. Keep each diagram ≤ 15 elements; split by domain if bigger.
6. **The architecture diagram page** (`specs/architecture/architecture.html`), rebuilt whenever the spine or the views change. Build it from the chosen layout's page (its `preview`) and its notes (`templates/diagram-<id>.md`: what goes in each zone or row):
   - **Keep the style:** copy the page's `<style>`, icon `<symbol>` set, canvas, wires layer and scaling script unchanged. Change only the content, the cards' positions and sizes, the zone or row names, and the canvas height.
   - **Content from the ARCH files only:** every person, system, container and external system in the context and container views, named as there; the spine's cross-cutting `AD`s (security, rules, approvals, AI guardrails, audit) as the controls; NFRs with their REQ IDs in the bands. Nothing from the layout page's text: it's another client's. A zone or row the project has nothing for is left out, never filled.
   - **Lines:** solid for what is live or in the first release, dashed for what rests on an `ASM` or an open question (the legend says so); numbered badges along the main request path, the same steps listed in the header.
   - **Marks:** first line `<!-- Generated by design-solution from ARCH-…, ARCH-… with the <layout id> layout. Edit those files, not this page. -->`; after the doctype `<!-- built from ARCH-002@<version>; ARCH-003@<version> -->` (`ks-trace version <file>`).
   - **Check it:** `python3 tools/kaccelerate/ks-fde/skills/design-solution/check_diagram.py specs/architecture/architecture.html specs/architecture/ARCH-nnn-context-view.md specs/architecture/ARCH-nnn-container-view.md`. Fix every finding and run it again.
   - **Look at it** where the session can render a page (a browser tool, or headless Chrome: `--headless --screenshot --window-size=1632,1060`): fix clipped text, chips spilling out of their card and lines crossing cards, then look again.
7. **draw.io diagram** (`specs/architecture/architecture.drawio`), only when the chosen layout is the project's own `.drawio` sample or the FDE asks. Follow "Companion views" in `project-context.md`, and:
   - one page per Mermaid view (`Context`, `Containers`, and one per domain split), each with exactly that view's elements and relationships, nothing more;
   - shapes from the C4 kind: a person for `Person`, a rounded box for `Container` / `System`, a cylinder for `ContainerDb`, a dashed group for `System_Boundary` holding its containers, a grey box for `System_Ext`; each label reads name, `[technology]` and the one-line purpose, as in the Mermaid;
   - every `Rel` is an edge with its label and protocol;
   - the sample's look: colours, fonts, legend, title block, and its left-to-right or top-down flow;
   - check it: `python3 tools/kaccelerate/ks-fde/skills/design-solution/check_drawio.py specs/architecture/architecture.drawio specs/architecture/ARCH-nnn-context-view.md specs/architecture/ARCH-nnn-container-view.md`. Fix every finding and run it again.
   An existing `architecture.drawio` is rebuilt whenever the views change, sample or not.
8. **Review the spine** before saving, per `tools/kaccelerate/ks-fde/skills/design-solution/spine-review.md`:
   - `python3 tools/kaccelerate/ks-fde/skills/design-solution/lint_spine.py specs/architecture/ARCH-nnn-decision-spine.md`, and fix every finding;
   - the checklist reader, the adversary and the currency check, as independent subagents when available;
   - apply the clear fixes yourself. Only what genuinely needs a person goes to the end-of-run questions.
9. **Front-matter** on every ARCH file:
   - `owner: solution-architect`;
   - `derived_from`: the REQs, PER and PRC used, at their current versions (link ADRs in the body, not in `derived_from`);
   - `assumptions` for anything inferred.
10. **Flag the follow-on work** in the summary:
   - new or changed containers (→ `design-data-model`, `design-api-contract`);
   - decisions (→ `write-adr`);
   - a suggestion to run `review-security` and `review-network`, then `validate-architecture` before stories are built.
11. **Save** per `tools/kaccelerate/ks-fde/references/save-to-master.md`: validate (when you changed an existing ARCH file, check what the change affects first (the check-impact skill) and keep its `IMP-…`), show the FDE the files with a short summary and the open questions, and on their yes save with `python3 .ks/bin/ks-sync push "arch: <summary> [ARCH-…, ADR-…]"` (with `--impact IMP-…` when there is one). The FDE can hear Git words; still relay what `ks-sync` printed.

## Mermaid skeleton (container view)

```mermaid
C4Container
  title Claims platform – containers
  Person(claimant, "Claimant")
  System_Boundary(b, "Claims platform") {
    Container(web, "Claims portal", "React", "Submit and track claims")
    Container(api, "Claims API", "Python / FastAPI", "Claim rules, workflow")
    ContainerDb(db, "Claims DB", "PostgreSQL")
  }
  System_Ext(docs, "Document store", "Client DMS")
  Rel(claimant, web, "Uses", "HTTPS")
  Rel(web, api, "Calls", "JSON/HTTPS")
  Rel(api, db, "Reads/writes")
  Rel(api, docs, "Stores documents", "REST")
```

## Example decision

```markdown
### AD-2 – The Payments API owns payment state
- **Binds:** DM-Payment, DM-Refund; Payments portal, Payments API, back-office tool
- **Prevents:** the portal and the back-office tool each changing a payment's status their own way
- **Rule:** Only the Payments API writes Payment and Refund. Every other container goes through its contract.
- **Trace:** REQ-011, REQ-014 · ADR-003
```

## Rules

- **Every container cites the REQs it serves** in a table under the diagram (`Container | Purpose | REQs`).
- **Ask only per the clarification policy.** Integration partners and compliance-driven choices are material; naming and layout aren't.
- **Brownfield:** describe as-is containers from evidence (repo paths), never from memory.
- **Stories stay in Jira** (or GitHub issues when the project has no Jira); the spine never lists stories.
- **Never edit `status`.**

Adapted from the BMAD Method (MIT licence, © BMad Code, LLC); see plugins/NOTICE.
