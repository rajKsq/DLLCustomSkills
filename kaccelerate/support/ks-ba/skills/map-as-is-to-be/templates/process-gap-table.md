---
template: process-gap-table
type: process
title: As-is and to-be processes with a gap table
best_for: most projects - one as-is and one to-be PRC file per process (Mermaid swimlanes, steps, pain points, changes) and one GAP.md gap table that feeds requirements and the architecture
format: Markdown with Mermaid (artifacts/processes/PRC-nnn-<slug>-as-is.md, -to-be.md, GAP.md); optional HTML view as-is-to-be.html
recommended: true
---
# As-is and to-be processes with a gap table

The map-as-is-to-be skill's own files, unchanged: the full templates are `tools/kaccelerate/ks-ba/skills/map-as-is-to-be/artifact-templates.md`
(§1 as-is, §2 to-be, §3 GAP, §4 the visual version). Each file's front-matter adds `template: process-gap-table`
and `review: draft`.

## Sections, in order (files)

1. **As-is process** (`PRC-nnn-<slug>-as-is.md`, one per process) – trigger · outcome · actors · systems · volumes;
   **Flow** (Mermaid `flowchart`, one `subgraph` lane per actor or system, ≤ 15 nodes); **Steps** `# | Step |
   Actor / system | In → out | Evidence`; **Pain points** `ID | Pain point | Impact | Severity | Evidence`; **Notes**.
2. **To-be process** (`PRC-nnn-<slug>-to-be.md`) – the same header and lanes; **Steps** `# | Step | Actor / system
   | Rule or REQ | Source` ("(proposed)" where the inputs are silent); **Changes from as-is** `Change | Type |
   Answers | Gap row`; **How success is measured**.
3. **Gap analysis** (`GAP.md`) – 1 Summary · 2 Processes `Process | As-is | To-be | Change in one line` · 3 Gaps
   `# | Area | As-is | To-be | Change | Answers | Requirement candidates | Priority | Source` · 4 Impacts · 5 For the
   architecture · 6 Out of scope · 7 Open assumptions and questions · Change log.
4. **Visual version** (`as-is-to-be.html`, only when the sample is HTML or the PO asks) – a view of the files
   above, linking ks-pages.css.

## Worked fragment (invented)

```markdown
| # | Area | As-is | To-be | Change | Answers | Requirement candidates | Priority | Source |
|---|---|---|---|---|---|---|---|---|
| G-4 | Checking | Officer checks a printed form against a paper checklist | The portal enforces the checklist at submission | automated | PP-4 | new: An applicant can't submit until every required document for the licence type is attached | must | SRC-003 §4.2 |
```
