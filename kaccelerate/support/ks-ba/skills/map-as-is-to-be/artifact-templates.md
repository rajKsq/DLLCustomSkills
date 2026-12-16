# Templates: as-is process, to-be process, gap analysis, visual version

Fill every section. Write "None found in the inputs" rather than dropping a section, so a reader knows it was checked. Versions come from `ks-trace version` (or `.ks/bin/ks-trace-lite version`), never by hand.

## 1. As-is process: `artifacts/processes/PRC-004-claim-intake-as-is.md`

````markdown
---
id: PRC-004
type: process
title: Claim intake (as-is)
owner: ba
status: current
state: as-is
derived_from:
  - { id: SRC-001, version: 1a2b3c4d5e6f }
  - { id: SRC-002, version: 6f5e4d3c2b1a }
assumptions: [ASM-012]
---
# Claim intake (as-is)

**Trigger:** a policyholder reports an incident · **Outcome:** a claim is registered for assessment
**Actors:** Claimant, Claims handler · **Systems:** shared mailbox, legacy claims system (CLX)
**Volumes:** about 1,200 claims a month, 3 days from email to registration (SRC-002 00:14:05)

## Flow

```mermaid
flowchart LR
  subgraph Claimant
    A1["Emails claim form and photos"]
  end
  subgraph Claims handler
    B1["Reads mailbox"] --> B2{"Form complete?"}
    B2 -- "no" --> B3["Emails claimant for missing items"]
    B2 -- "yes" --> B4["Re-keys claim into CLX (PP-1)"]
  end
  subgraph CLX
    C1["Claim registered"]
  end
  A1 --> B1
  B3 --> A1
  B4 --> C1
```

## Steps

| # | Step | Actor / system | In → out | Evidence |
|---|---|---|---|---|
| 1 | Emails the claim form and photos | Claimant | incident → email | SRC-002 00:12:40 |
| 2 | Checks the form is complete | Claims handler | email → complete or chase | SRC-002 00:13:10 |
| 3 | Re-keys the claim into CLX | Claims handler | form → claim record | SRC-001 §2.1 |

## Pain points

| ID | Pain point | Impact | Severity | Evidence |
|---|---|---|---|---|
| PP-1 | Every claim is typed in twice | 20 minutes per claim; keying errors | high | SRC-002 00:15:30 |
| PP-2 | Missing items are chased by email | 3 days added to one claim in four | medium | SRC-002 00:16:02 |

## Notes
- Late claims (after 60 days) are accepted only by a team lead's exception (SRC-002 00:21:44).
````

## 2. To-be process: `artifacts/processes/PRC-005-claim-intake-to-be.md`

Same front-matter with `state: to-be`, `replaces: PRC-004`, and the as-is PRC and any REQs in `derived_from`. Sections:

- **Trigger, outcome, actors, systems** (as above).
- **Flow:** the Mermaid flowchart with the same lanes; new system steps in a lane named for the capability ("Claims platform"), not a product.
- **Steps:** `# | Step | Actor / system | Rule or REQ | Source` (the SOW section, a REQ or an ASM). Steps the inputs don't describe end with "(proposed)".
- **Changes from as-is:**

| Change | Type | Answers | Gap row |
|---|---|---|---|
| The claimant submits online; the form checks completeness before submission | automated | PP-1, PP-2 | G-1 |
| The policy is checked automatically against the policy system | new | PP-3 | G-3 |

- **How success is measured:** the measures the SOW names (or proposed ones, with an ASM): "claims registered within 1 hour of submission".

## 3. Gap analysis: `artifacts/processes/GAP.md`

````markdown
---
id: GAP
type: document
title: As-is to to-be gap analysis – <client>
owner: ba
status: current
derived_from:
  - { id: SRC-001, version: … }
  - { id: PRC-004, version: … }
  - { id: PRC-005, version: … }
assumptions: [ASM-012, ASM-013]
---
# As-is to to-be gap analysis

## 1. Summary
3 to 6 lines: the processes in scope, the biggest changes, what stays the same.

## 2. Processes

| Process | As-is | To-be | Change in one line |
|---|---|---|---|
| Claim intake | PRC-004 | PRC-005 | email and re-keying become online submission |

## 3. Gaps

| # | Area | As-is | To-be | Change | Answers | Requirement candidates | Priority | Source |
|---|---|---|---|---|---|---|---|---|
| G-1 | Intake | Claim emailed, re-keyed by a handler | Claimant submits online | automated | PP-1, PP-2 | new: A claimant can submit a claim online with the incident date, policy number and photos | must | SRC-001 §3.1 |
| G-2 | Intake | Late claims by a lead's exception | The same, recorded in the system (proposed) | changed | – | REQ-002 (covers it) | should | SRC-002 00:21:44, ASM-012 |

Change is one of: new, changed, automated, removed, policy. A candidate is an existing REQ that already covers the change, or "new:" plus one testable sentence.

## 4. Impacts
- **Roles and ways of working:** …
- **Data:** what is captured, kept or migrated (names, not schemas).
- **Systems and integrations:** the systems the to-be touches, retired or replaced (as-is system → to-be capability).
- **Policy, compliance and training:** …

## 5. For the architecture
What the FDE needs for the architecture's transition: systems retired, data to migrate, integrations to keep, constraints from the SOW. No design decisions here.

## 6. Out of scope
Processes and changes the inputs mention that the SOW excludes, with the source.

## 7. Open assumptions and questions
`ASM-012` – one line, owner. The questions asked in the run, with their recommended answers.
````

## 4. Visual version: `artifacts/processes/as-is-to-be.html`

Only when the sample you follow is HTML, or the PO asks for a visual or HTML version. It is a view of the PRC and GAP files, not a new artifact: they stay the source of truth.

- **Content:** only what the PRC and GAP files say. Every process, step, pain point and gap row, with its IDs shown (`PRC-004`, `PP-1`, `G-1`, `REQ-002`, `SRC-001 §3.1`, `ASM-012`). Nothing from the sample's text: no client names, figures or steps.
- **Look:** the sample's. Follow its section order, header and summary, swimlanes or step cards, tables, legend, colours, type and spacing. A section of the sample the analysis has nothing for is left out, not filled.
- **The stylesheet is shared, never copied into the page.** The page links one file, `<link rel="stylesheet" href="../_shared/ks-pages.css">`, and carries no `<style>` block beyond a few page-only rules (at most about 30 lines). `artifacts/_shared/ks-pages.css` is the project's one copy: when the master repo doesn't have it yet, add it to this same save, copied as it is from `tools/kaccelerate/ks-ba/references/ks-pages.css` (the house style: lanes, step cards, chips, badges, tables, light and dark). Following an HTML sample with its own look: put the sample's CSS once in `artifacts/_shared/<sample name>.css`, link that instead, and reuse it for every later page. A page with its CSS inlined is some 10 KB larger on every save, and every save sends the whole file.
- **Otherwise self-contained:** inline SVG or the stylesheet's classes for lanes and arrows; no other local files and no external images. A link to a well-known CDN (Google Fonts, a library on cdnjs, jsDelivr or unpkg) only if the sample uses it, with a fallback font stack. A small inline script is fine if the sample has one, but every step, ID and pain point is in the HTML itself, so the page reads and searches without it.
- **Compact markup:** class names from the stylesheet, no `style="…"` on elements where a class does it, no comments beyond the first line, no repeated wrappers. The page is a view: short is better.
- **No front-matter and no ID of its own.** Start the file with:

```html
<!-- Generated by map-as-is-to-be from PRC-004, PRC-005 and GAP. Edit those files, not this page. -->
```

- **Kept in step:** rebuild it whenever the PRC or GAP files change.
