# The BA artifact standard

The floor every ks-ba artifact meets, whatever template it follows: a BRD, a requirement, a persona, a journey, a
process map, a rules catalogue, a decision table, a state model, a data mapping, a migration plan, a report spec.
A template decides the **shape** (sections, tables, depth); this standard decides the **quality** that every shape
keeps.

**What wins.** The project's conventions (`trace-conventions.md`: IDs, front-matter, folders) and the org's
standards (`standards/` in the master repo) come first. Then the project's own samples and team learnings: they set
the **style** (section names, tone, depth, look), and a sample's style beats anything below. This standard is the
**floor**: a sample or template may add to it, never drop below it. Where a sample breaks a rule here (no change
log, no terms table), keep the sample's shape and add what's missing under its nearest heading or at the end, and
say so in your summary.

## 1. Front-matter and IDs

- Every artifact has its trace front-matter (`trace-conventions.md` §2): `id` from `ks-trace next-id`, `type`,
  `title`, `owner`, `status` (never edited), `derived_from` at real versions (`ks-trace version`), `assumptions`.
- **`template: <id>`**: the template it was built from (a built-in template's id, or `sample:<path>` for a project
  sample, e.g. `sample:examples/brd/house-brd.docx`), chosen as `templates.md` says. Kept on every update, so the
  next update follows the same shape without asking.
- **Review fields** (section 6): `review`, `reviewed_by`, `reviewed_on`.
- Every row, step, rule and finding inside it has a **stable local ID** (`R1`, `G-3`, `PP-2`, `D4`, `E-7`): never
  renumbered, never reused. A removed row stays with "Dropped: <why>" or "Withdrawn – <source>".
- IDs that point elsewhere are **real**: every `REQ-`, `PER-`, `RUL-`, `ASM-`, `SRC-` cited exists
  (`ks-trace list --json`). No orphan IDs.

## 2. Purpose first

Under the title, **one paragraph** (two to four sentences): what this artifact is for, who reads it, what it covers
and what it doesn't, and the sources it is built from. A reader who stops there knows whether to read on.

```markdown
# Claim intake: business and validation rules
**Purpose:** every rule the online claim form applies, where it is enforced and what is missing, for the delivery
team rebuilding the form and the testers checking it. Covers the claim form only; payment rules are in RUL-004.
Built from REQ-001..006 and the current form's code.
```

## 3. Evidence on every line

- Every requirement, rule, step, figure, field and pain point cites **where it came from**: a `SRC-nnn` with its
  page, section or timestamp; a `REQ-nnn`; or a `file:line` for brownfield code. In a table, a **Source** column; in
  prose, a closing `– SRC-004 p. 12`.
- **Nothing invented.** A fact no source gives is an open question or an `ASM-nnn` assumption (clarification
  policy), marked where it is used: "(assumed, ASM-010)". Never a plausible number, owner, date, volume or field.
- A proposal of ours (a to-be step, a recommendation) is labelled **proposed** and cites the SOW, a REQ or an ASM.

## 4. Plain client language

- Short sentences, active voice, the actor named: "The claims handler approves late claims."
- **The client's own terms**, spelled as the client spells them; never swapped for a familiar word, never an
  acronym expanded by guessing. No "shall", "leverage", "seamless", "robust", "user-friendly".
- **Terms table:** every artifact longer than a page ends (or starts, if the sample does) with the terms and
  acronyms it uses, each meaning copied from `artifacts/glossary.md`, then a link to it. A term the glossary doesn't
  define is a question, not a definition you write.
- Roles, never people's names. No internal tooling terms in client-facing text.

## 5. Open questions and assumptions

Every artifact has an **Open questions and assumptions** section (its template may name it "Open items",
"Decisions needed", "Unresolved"), left in with "None open" rather than dropped:

| ID | Question or assumption | Why it matters | Owner (a role) | Needed by |
|---|---|---|---|---|
| ASM-012 | Who can grant a late-submission exception? | decides the approval rule R3 | the client's claims operations lead | sign-off of this catalogue |

Questions are for the client, in their words, answerable in a workshop. Each has an owner role; "owner not known"
is allowed, a guessed owner isn't.

## 6. Review status and change log

- **Review status** in the front-matter: `review: draft` (new, or changed since its last review) → `in-review`
  (sent to a named reviewer role) → `approved` (`reviewed_by: <role>`, `reviewed_on: <date>`). Claude writes
  `draft` on a new artifact; `in-review` and `approved` only on a person's word ("the claims lead signed it off").
  A material change to an approved artifact sets it back to `draft` and says so in the change log. This is not
  `status`, which the tooling owns.
- **Change log** at the end of every document-sized artifact (BRD, GAP, PRC, RUL, DT, STA, MAP, MIG, RPT):

| Version | Date | Change | By (role) | Sources |
|---|---|---|---|---|
| 0.1 | 2026-03-10 | First draft from the SOW and the kickoff call | ba | SRC-001, SRC-002 |
| 0.2 | 2026-03-24 | Late-claim rule added; payments moved out of scope | ba | SRC-009 |
| 1.0 | 2026-04-02 | Approved | the client's claims operations lead | — |

  Draft versions are `0.x`; approval makes the next whole number. One row per save that changed meaning, not per
  typo. A single-record artifact (a REQ, a PER) needs no change log: its **Sources** lines and history are its log.

## 7. HTML companions

When a template or sample asks for an HTML view (journeys, process maps, the as-is and to-be view, a BRD page):

- **Link the project's one stylesheet**, `artifacts/_shared/ks-pages.css` (copied once from
  `tools/kaccelerate/ks-ba/references/ks-pages.css` when the master repo has none); never paste the CSS into the
  page (at most about 30 lines of page-only rules). A sample with its own look gets its CSS saved once as
  `artifacts/_shared/<sample name>.css`.
- First line: `<!-- Generated by <skill> from <IDs>. Edit those files, not this page. -->`. The page adds nothing
  the Markdown doesn't have, and every ID in the Markdown is on the page.
- A header with the title, a state badge (`as-is`, `to-be`, `draft`, `approved`), a one-line meta (version, date,
  sources) and a legend when colours or icons carry meaning.
- Use the stylesheet's classes: `.lanes`/`.lane`/`.step` for swimlanes, `.stage` for journeys, `.cards`/`.card` for
  summary numbers, `section.block` + `table` for registers, `.chip` for IDs, `.sev-high|medium|low` for severity,
  `.pain`/`.opp` for pain points and opportunities.
- **Built from:** the page also carries `<!-- built from <ID>@<version>; content <fingerprint> -->` (the scripts
  that build pages write it; for a page you wrote, `python3 tools/kaccelerate/ks-ba/scripts/built_from.py stamp
  <page> --from <the Markdown>` after the last change), so `ks-trace validate` notices a page not rebuilt after the
  Markdown changed, or changed by hand. See §8, "Keeping companions in step".
- Self-contained: no external images, scripts or fonts (a CDN font only if the sample uses one, with a fallback);
  it opens from disk, in GitHub preview and in SharePoint.

## 8. Excel companions

When a template's format includes a workbook (catalogues, mappings, registers, a large requirements list), build it
with the session's spreadsheet skill; with none, offer one CSV per table instead and say so. The Markdown stays the
source of truth; the workbook is a view saved next to it with the same base name (`RUL-001-claim-form.xlsx`).

- **First sheet "About":** title, artifact ID, purpose paragraph, sources, template, review status, generated date,
  and "Generated from <ID>. Edit the Markdown, not this workbook."
- **One sheet per table**, named for it (≤ 31 characters), the artifact's local ID in column A.
- **Header row:** bold, white text on dark navy (`#1F3A5F`), centred vertically, wrapped, height to fit.
- **Freeze** the header row (and column A when the sheet is wider than a screen). **Filters** on the header row.
- **Widths:** IDs 10–12, short codes 14–18, text 40–60, wrapped; no column wider than 80.
- **Dropdowns** (data validation, list) on every closed column: status, phase, priority (MoSCoW or P0–P3),
  severity, enforced (UI / server / both / none), decision, yes/no. The lists live on a hidden "Lists" sheet.
- **Banding:** a light fill (`#F5F7FA`) on alternate rows; thin borders (`#CBD2D9`); no merged cells in data.
- Dates as ISO `YYYY-MM-DD`; numbers as numbers; no formulas that reach outside the workbook; no macros.
- Conditional fill for severity or status columns (high/blocked in red text on light red) **plus** the text itself:
  colour is never the only signal.

### Keeping companions in step

Every companion (a workbook, a Word file, an HTML page, a JSON export) is a view of one Markdown artifact, so:

- **A save of the Markdown rebuilds its companions in the same save.** Never save the Markdown with its workbook,
  Word file or page left as it was, and never save a companion without the Markdown it came from.
- **Each companion says what it was built from:** `built from CAP-001@<version>; content <fingerprint>` in its
  document properties (Word and Excel show it as Comments), an HTML comment or a JSON `built_from` field. The
  skills' scripts write it; for a copy made another way (the session's Word or spreadsheet skill), stamp it after
  the last change: `python3 tools/kaccelerate/ks-ba/scripts/built_from.py stamp <copy> --from <the Markdown>`.
  `ks-trace validate` then warns, naming the rebuild command, when the Markdown changed and the companion wasn't
  rebuilt, or when the companion was changed after it was built.
- **Never hand-edit; a returned copy is an input.** A companion is never edited to change content, and a copy the
  client sends back with edits or comments (a workbook with changed cells, a Word file with comments) is never
  pasted over the artifact or its companion. It is a client input: the intake skill files it as a `SRC`, the
  extract-requirements skill takes the changes in, conflicts with other sources are raised as usual, the
  artifact's own skill carries the settled changes into the Markdown, and the companion is rebuilt from it.

## 9. Accessibility

- Text contrast ≥ 4.5:1 in light and dark; colour never the only signal (every badge and status has text).
- HTML: `lang` and `<title>`; headings in order (one `h1`); tables with `th` headers; SVG with a `<title>`;
  Mermaid diagrams followed by a step table that says the same thing in words.
- Markdown: one `#` title, headings in order, tables with header rows, alt text on any image.
- Workbooks: the "About" sheet explains every colour and abbreviation used.

## 10. Naming

- Files follow `trace-conventions.md` §1: `<ID>-<slug>.md`, the slug in lower-case kebab words of the business
  name (`RUL-003-claim-form.md`, `MAP-001-legacy-export-to-claim.md`). Whole documents keep their fixed names
  (`artifacts/brd/BRD.md`, `artifacts/processes/GAP.md`).
- A companion has the same base name and its own extension (`.html`, `.xlsx`, `.fields.csv`); one companion for a
  set of files gets a plain set name (`as-is-to-be.html`).
- Titles in the business's words: "Claim intake (to-be)", never "PRC-005 v2 FINAL".

## 11. Check before saving

Before showing the files for saving, check and fix:

- every cited ID exists; every table row has as many cells as its header; every local ID is unique;
- every row that needs an owner has one (a role, or "owner not known"); every open item has an owner;
- every line in a requirement, rule or step section has a source or is marked assumed or proposed;
- the purpose paragraph, the open questions section, the terms table (if longer than a page) and the change log (if
  document-sized) are there; `template:` and `review:` are in the front-matter;
- the companion (HTML or workbook) shows every ID the Markdown has and nothing it doesn't, and was rebuilt from the
  Markdown being saved (`ks-trace validate` gives no "rebuild it" warning for it).

Report the result in one line: "Standard check: passed" or "Standard check: 2 rows had no owner – marked
'owner not known' and listed in open questions".
