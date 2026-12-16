# Templates: the person chooses the layout, then Claude builds

This is the single source, kept in `ks-core`. The plugin build copies it (and `templates.py`) into every plugin. **Every skill that builds an artifact** applies it at its "Choose the template" step, before drafting.

**Types** are the artifact's `type:` name (`brd`, `capability-matrix`, `contract`…), plus `brief`, `prd`, `prfaq` (product documents) and `deployment` (kept apart from `architecture`, so their choices don't collide); `templates.py` takes any kebab-case name.

**Candidates** for an artifact type are the skill's own built-in templates (`tools/kaccelerate/ks-product/skills/<the skill you are running>/templates/*.md`, one per file, front-matter `template`, `type`, `title`, `best_for`, `format`, `recommended`) and the project's **samples** for that type (found as `project-context.md`, "Samples and standards", says). List them with:

```
python3 tools/kaccelerate/ks-product/references/templates.py list --type <type> --skill-dir tools/kaccelerate/ks-product/skills/<the skill you are running> --json
```

Run it from the master repo folder (in an app repo it reads `.ks/master/`; in an existing product's own repo, which has no master repo, the repo itself, then its read-only `.ks/library/` copy of the platform's samples; elsewhere add `--repo <folder>`). It returns each candidate numbered, with `id`, `title`, `best_for`, `source` (`built-in` or `project sample`), `format`, `headings` and which one is `recommended` (the project's own sample when there is one, being the house style; otherwise the skill's recommended template), and the project's `saved` choice. Notes about unreadable templates are in `problems`: mention them only if nothing usable is left.

## Which template, in this order

1. **The person named one, or attached a format sample** ("use the master spec layout", "make it like this file"): use it. A file they attach is a style reference (`project-context.md`, "A sample the person gives you").
2. **Updating an existing artifact:** keep the template in its front-matter (`template:`; an API contract's top-level `x-template:`) unless the person asks to switch. An artifact with **no** `template:` (everything made before templates existed) counts as built to the skill's recommended template: don't ask, update it in its current shape, and add `template: <that id>` when it's saved.
3. **The project has a saved choice** for the type (`saved`, and still `available`): use it, and say so in one line with how to change it: "Using the master spec layout the team chose for BRDs (say 'show me the other BRD templates' to change it)."
4. **Only one candidate:** use it, without asking.
5. **Otherwise ask once, before drafting**, in this exact shape (plain business words; no file names, paths, IDs or tooling terms), the recommended one first:

```
### Pick a template for the BRD
1. **Lean functional BRD** (recommended) — most projects: a short BRD stakeholders read in 15 minutes. Markdown + web page. Sections: Purpose and scope, Stakeholders, Capabilities, Business rules, Non-functional requirements…
2. **Master spec (layered process spec)** — process-heavy work, each step as-is, to-be, rules and edge cases. Markdown + web page. Sections: How to read this document, Conventions, Personas and roles, The layered process…
3. **Your team's sample "House BRD"** — this project's own sample, its house style. Word document. Sections: Background, Scope…
Reply with a number, or "show 2" to see it first.
```

   - Up to 5 sections each (the first five of `headings`, then "…"). A sample's title is its file's title or name.
   - **A candidate with a `preview`** (a full page, such as an architecture diagram layout): show it before asking. Where the session can show a page (Cowork, the Claude app, a browser tool), open it; otherwise give its path, which opens in any browser.
   - "show 2": print it with `templates.py show --type <type> --template <id> --skill-dir tools/kaccelerate/ks-product/skills/<the skill you are running>` (a built-in's full outline; a sample's sections), then ask the same question again.
   - This question is allowed by `clarification-policy.md` §4 and doesn't count toward its 3 questions. Ask nothing else until it's answered.
6. **Headless** (`PE_HEADLESS=1`, `clarification-policy.md` §5): never ask; use the saved choice, else the recommended one, and say which in the run summary ("Template: Lean functional BRD (recommended; no choice saved)"). Don't save a choice headless.

## After the choice

- **Save it for the project** when the person picked it (step 5) or named it as the new default ("from now on"):
  `python3 tools/kaccelerate/ks-product/references/templates.py save --type <type> --template <id> --by <po|fde>`. It writes `docs/templates.yaml` (`<type>: {template, chosen_on, by}`) and nothing else. It goes in the same save as the artifact (`save-to-master.md`), listed as "the team's template choice". A one-off choice for this artifact only ("just this once") isn't saved. In an app repo, `.ks/master/` is read-only: the choice is saved from the master repo. An existing product's own repo (no master repo: `project-context.md`, "An existing product") is the record, so the choice is saved there, in `docs/templates.yaml`, and goes in the artifact's pull request (`save-to-master.md` §6).
- **Record it in the artifact's front-matter:** `template: <id>` (`trace-conventions.md` §2). HTML artifacts carry it in the leading comment; an OpenAPI or AsyncAPI contract as a top-level `x-template: <id>` key in the YAML.
- **Build to it:**
  - **A built-in template:** its outline is the artifact's outline: its sections in order, its table columns and labelled lines, its format (a companion it names, such as an Excel workbook or a web page, is built too). The skill's own rules (IDs, traces, checks) still apply inside it.
  - **A project sample:** follow it as `project-context.md`, "Samples and standards", steps 2–7 say: its shape, never its content.
  - The project's standards and team learnings still apply, and win over the template where they conflict; say where in the summary.
- **Name the template in the summary:** "Built with the Lean functional BRD template."

## Switching later

"Use the master spec layout for the BRD instead", "switch the capability matrix to the lean layout": rebuild the artifact's **structure** from the **same content**, nothing added or dropped (every ID, row, rule and open question carried over; something the new layout has no place for goes in a closing "Other content" section, and is named in the summary). Update `template:` in its front-matter and its companions, run the check-impact skill (`save-to-master.md` §1) and save. When the person says it's the new default, save the choice too. The pick-template skill lists, shows and sets choices without building anything.

## Without a repo folder (Cowork in the cloud)

Read `.ks/layout.yaml` and `docs/templates.yaml` from GitHub with the connector and write them, with the names of the files in the examples folders, into a scratch folder at their repo paths; run `templates.py` there with `--repo <folder>`. Save the choice by writing `docs/templates.yaml` in the same `push_files` as the artifact.
