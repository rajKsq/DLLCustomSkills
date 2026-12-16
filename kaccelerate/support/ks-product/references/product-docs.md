# Product documents: brief, PRFAQ and PRD

Where the product manager's documents live, what they carry, and how they're saved. Used by `write-brief`, `write-prfaq` and `write-prd`.

## Where

| Document | File | ID |
|---|---|---|
| Product brief | `artifacts/product/BRIEF.md` | `BRIEF` |
| Press release + FAQ | `artifacts/product/PRFAQ.md` | `PRFAQ` |
| Product requirements (PRD) | `artifacts/product/PRD.md` | `PRD` |

One of each per master repo, like the BRD. If `.ks/layout.yaml` names a section for product documents, that folder wins.

## Front-matter

```yaml
---
id: PRD
type: document
title: Product requirements – <product>
owner: pm
status: current          # only on a new file; never change it afterwards
derived_from:            # what it was built from, each at the version you read (ks-trace version)
  - { id: BRD, version: <…> }
  - { id: REQ-001, version: <…> }
assumptions: [ASM-012]   # optional
---
```

`derived_from` lists only trace artifacts you actually used: `BRD`, `REQ-…`, `PER-…`, `JRN-…`, `SRC-…` (client inputs and research notes), `BRIEF`, `PRFAQ`. That's how the platform knows to flag the document when one of them changes.

## Inputs to look for first

Read what exists before asking anything (find things with the find-context skill):
- client inputs and research notes: `docs/raw/` (`SRC-…`, with `.meta.yaml`);
- discovery notes, brainstorms and tested ideas: `docs/discovery/`;
- the BRD, requirements, personas, journeys, glossary and open assumptions under `artifacts/`;
- the other product documents in `artifacts/product/`;
- samples and standards for the type (`project-context.md`, "Samples and standards"; use `brd` samples if there are none for product documents);
- Jira or Confluence pages the manifest links, read live, never copied.

## Writing rules

- **Product view, not requirements.** These documents say why, for whom, what outcome and what's in or out. Requirements are the BA's REQ files: link them by ID (`REQ-014`), never restate them. A gap you find becomes a question for the BA (the intake skill takes in new input), not a requirement you write here.
- **Honest.** No invented figures, moats or quotes presented as real. Claims about the market or competitors cite a source (a research note `SRC-…`, or a link and date). An inference is marked as an assumption.
- **Assumptions** follow the clarification policy: material ones are `ASM-…` entries in `artifacts/assumptions.md`, listed in front-matter; minor ones are marked "(assumed)" inline and collected in the document's open-questions section.
- **Plain business language.** Roles, not people's names. No internal tooling terms.

## Saving

1. Changing an existing document: check what the change affects first (the check-impact skill) and include its plain-language summary.
2. `ks-trace validate`, and fix every error.
3. `.ks/bin/ks-sync push "delivery: <one-line summary> [PRD]"`, adding `--impact IMP-…` when step 1 wrote a preview.
4. Say "Saved for the team ✓" only after it succeeds; if it prints a plain-language message, relay that instead. Never mention Git.
