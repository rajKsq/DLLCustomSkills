# Saving to the master repo: show, confirm, save

This is the single source, kept in `ks-core`. The plugin build copies it into every plugin. **Every skill that writes to the master repo** (the PO's discovery, requirements and product skills, and the FDE's architecture and UX-spec skills) ends with it, instead of its own save step. The platform's lifecycle reads the master repo's **default branch**, so work counts once it is saved there.

## 0. Where this work is done: Claude Cowork

The org standard: master-repo work (requirements, design, architecture) is done in **Claude Cowork** (Claude Desktop), with the project's master repo folder connected to the session.

**Tell where you are by what this session can reach, not by what the app calls it.** The Claude app merged chat and Cowork into one conversation (2026), so the screen may say neither: a conversation in the merged app is Cowork for everything here whenever it has the project's folder or the GitHub connector, and the K-Square hooks run in it. Never refuse or stop because the screen doesn't say "Cowork".
- **The project's folder is connected** (a trusted folder in Claude Desktop; the session start names the project): **Cowork on the person's computer** below.
- **No folder, but the GitHub connector reaches the project's repo** (the session start says "running in the cloud", or the folder simply isn't attached): **Cowork in the cloud** below.
- **Neither** (no folder, no GitHub connector, no K-Square session start): **a plain chat** below.

**An existing product has no master repo, and needs none** (`.ks/app.yaml` has `master_repo:` with nothing after it; the session start says "this repo is its record"). Its own repo is the place for this work: in Claude Code in that repo, or in Cowork with that repo's folder connected (or, in the cloud, that repo on GitHub). Nothing below about connecting or saving to a master repo applies: never ask the person to connect, create or open one, never stop for want of one, and save as §6 says, on a branch by pull request.

- **In Cowork in the cloud** (K-Square's organisation: the session start says "running in the cloud"): the project's master repo on GitHub is the team's copy, and there are **two checked ways** to it, both as the person, held to the same rules by the K-Square hook:
  1. **the person's GitHub connector** (first choice): read with it, save with one `push_files`;
  2. **the person's own computer**, through the device bridge (`device_bash`): `python3 "<repo folder>/.ks/bin/ks-host" …`, which runs with their own Git and GitHub sign-in. Use it when the connector is unavailable (it failed, and failed again on one retry), when a save is large or has a binary file, or when the person prefers it.

  Raw `git push`, `git commit`, `gh` and `ks-sync push` are refused in every shell there, because the hook can't check them. The person's sign-in stays on their computer: never read, print or copy a token, a credential file or the environment. **Draft in the session's outputs folder**, not at the file's path inside the person's master repo folder (a draft there collides with the team's copy after a connector save); the folder gets the approved files only right before a save through their computer. **A connected master repo folder may be behind:** run `… ks-host status` before relying on its files, and `… ks-host pull` when it says so. §1 and §3 each say what to do there; §2 is the same.
- **In Cowork on the person's computer:** everything below works as written. Run `ks-sync` alone in the shell, from the repo folder (`cd <repo's sandbox path> && python3 .ks/bin/ks-sync …`). The K-Square hook runs it on the person's computer with their GitHub sign-in, and gives you its output as the hook's message right after; the shell itself only says it ran there. Never `git push`, `pull`, `fetch`, `clone` or `gh` in Cowork's sandbox: they're refused, as it has no GitHub sign-in. Write the artifacts in the repo folder (its real path with Write and Edit), never in the session's outputs folder. If `ks-sync` answers `command not found` or nothing comes back from the hook, the K-Square hooks aren't running on this computer: say so, and stop before saving.
- **In a plain chat** (claude.ai or a chat Project with neither the folder nor the GitHub connector): nothing can be saved for the team from there, but the work itself still happens. **Never refuse or stop the work for want of a folder, a connector or a master repo**: a skill's value (testing an idea, a draft, an analysis) is in the conversation as much as in the save. Do the work from what the person gives you (pasted, uploaded or described; with no project at all, from the idea itself), show the result in the conversation, and say once, in one line, that it isn't saved for the team from there: to save it, in Claude Desktop add the project's master repo folder to the conversation (a trusted folder) or turn on the GitHub connector, and ask to save it. Skip §1–§6 until then.
- **In Claude Code** (the Code tab, the CLI or an IDE): say once, at the start, that this work belongs in Cowork. With a person in the session, the save goes ahead; where the org's policy blocks it (`surfaces.master.enforce: block`), it is refused unless they give a reason (it's logged). **Headless** (`PE_HEADLESS` is `1`, §2) is exempt: don't ask for a reason; save as §2 says. Backlog work (the create-stories and create-issues skills) is at home in Claude Code too: a developer runs them from an app repo or the master repo without being sent to Cowork.

**Running the repo's tools:** always through Python, `python3 .ks/bin/ks-sync …` (and `ks-trace-lite`, `ks-context` alike), never `.ks/bin/ks-sync` on its own: Windows can't run it that way. No `python3`? Use `python`, or `uv run --no-project python`.

## 1. Check before you show

1. **Validate:** `ks-trace validate`, and fix every error. No `ks-trace` in this session (`command -v ks-trace` finds nothing, as in Claude Code on the web): skip it and say once that the repo checks the files when they are saved. Use `python3 .ks/bin/ks-trace-lite next-id <PREFIX>` and `python3 .ks/bin/ks-trace-lite version <file>` for IDs and versions (same results as `ks-trace`); for a rebaseline, ks-core's `scripts/ks_trace_lite.py rebaseline <ID>` (below).
2. **Impact:** when you changed an existing artifact and `ks-trace changed --json` shows dependents, follow the check-impact skill first. It never blocks the save; keep its `IMP-…` ID.
   **Documents stay in step** (`trace-conventions.md` §3): after you edit a traced artifact, the hook lists what is built on it. Handle every item in the same task without asking the person to run anything: rebuild a generated one with its command, update one the change affects, rebaseline one it doesn't with a reason (the rebaseline skill), and flag one owned by another role to its owner instead of editing it. `python3 .ks/bin/ks-trace-lite stale` should then list nothing you could have handled; tell the person in one line what you updated or rebaselined.
3. **What would be saved:** `python3 .ks/bin/ks-sync pending` lists every new, changed or removed file under `docs/`, `artifacts/` and `specs/`, with its trace ID. Files you didn't mean to change: put them back before showing anything.

**In Cowork in the cloud** the cloud shell has no `ks-sync` or `ks-trace` (the person's folder has them, behind `ks-host`):

1. **Current versions:** before changing a file that exists, read it from GitHub with the connector; a copy in a folder the person connected may be older.
2. **IDs:** list the artifact's folder on GitHub with the connector and take the next free number for the prefix (`REQ-014` after `REQ-013`), or run `ks_trace_lite.py --root <scratch folder> next-id <PREFIX>` on the files you fetched (below). Never reuse one. Both count from the team's copy, as `ks-trace-lite next-id` does in the person's folder: a number given out for a draft that was never saved doesn't count anywhere. Someone else may take the same number meanwhile: §3 lists the folder again just before the save.
3. **Versions** (`derived_from`, a story's `Trace:` line, a rebaseline): never work one out by hand. Use ks-core's `ks_trace_lite.py` in the cloud shell (Bash, not `device_bash`); it gives exactly what `ks-trace` gives. The session start names ks-core's folder; otherwise `find / -name ks_trace_lite.py -path '*ks-core*' 2>/dev/null | head -1`.
   - Write each file you need, as read from GitHub, into a scratch folder at its repo path (`$TMPDIR/ks/artifacts/requirements/REQ-003-….md`), then:
   - `python3 <ks-core>/scripts/ks_trace_lite.py --root $TMPDIR/ks version <ID>` (or the file's path): the version to record for that upstream. For a client input in `docs/raw/`, put its sidecar and its file there (a binary file as the bytes the connector returns, decoded from base64); when only its text copy was saved, the copy stands in, as in the repo's own check.
   - `python3 <ks-core>/scripts/ks_trace_lite.py --root $TMPDIR/ks rebaseline <ID>`: with the artifact and every upstream it names in the folder, moves its `derived_from` versions to the current ones and sets `status: current`; save the file it rewrote.
   - Contract operations (`API-…`) need PyYAML in that shell; without it the script says so: leave those versions as they are and say so.
4. **Impact:** the check-impact skill, reading the dependents from GitHub.
5. **What would be saved:** the files you wrote or changed in this session under `docs/`, `artifacts/`, `specs/` and `learnings/`, each with its trace ID. Nothing else. They are drafts in the session's outputs folder until the person says yes.
6. Say once that the repo checks the files when they are saved (its validate workflow).

## 2. Show, then ask

Show the person, in one message:

```
Ready to save to the project's master repo (4 files):
| File | ID | Change |
|---|---|---|
| artifacts/processes/PRC-004-claim-intake-as-is.md | PRC-004 | new |
| artifacts/processes/PRC-005-claim-intake-to-be.md | PRC-005 | new |
| artifacts/processes/GAP.md | GAP | new |
| artifacts/assumptions.md | ASM-012, ASM-013 | updated |

<2 to 4 lines: what this adds or changes, in the person's words>
Assumptions: ASM-012 (…), ASM-013 (…) · Needs your decision: 1 (below)

Save these for the team? Reply "yes", or tell me what to change first.
```

- **Wait for an explicit yes** ("yes", "save", "go ahead", "looks good, save it"). A reply that asks for changes: make them, then show the list again. That yes is the confirmation: save right after it, in the same turn, and the hook lets the save run without a second question. A save started without it (or after other talk) makes the hook ask the person in a dialog instead.
- **Don't ask again** when the person already said to save in this request ("…and save it for the team"), or confirmed exactly these files earlier in this conversation. Show the list in your summary instead.
- **Skills that save by design** say so in their own steps (`intake`: a new client input is the go-ahead to file it and update discovery). They skip the question, not the list (the save itself still shows the person a permission dialog: the repo allows only `ks-sync pull` and `pending` without one, and in Cowork the hook asks before a save runs on their computer), and they save **only their own folders**, with `--only` (§3): never `docs/backlog/`, and never a file you didn't write in this run. When `ks-sync` lists other pending files it left unsaved, name them to the person in one line ("Not saved: 2 other changed files, docs/backlog/…; they weren't part of this input"), and save them only through the skill that owns them, which asks first. A save by design never creates issues: that is the create-issues skill's, after the person's yes.
- **Headless** (`PE_HEADLESS=1` in the environment, `clarification-policy.md` §5): don't ask, for a yes or for a reason, in any surface; save, and list the files in the run summary. The master repo is the team's working copy, and every save can be undone.
- Files under `specs/data-model/` or `specs/contracts/` go to the FDE who owns the architecture as a proposal (`pending` marks them). Say so in the list.
- Designs (`artifacts/ux/designs/`, the design-screens skill) go to the PO or the delivery lead for review on a `design/…` branch with a pull request (`pending` marks them). Say so in the list. The platform never merges it: a person does.

## 3. Save

```bash
python3 .ks/bin/ks-sync push "<type>: <one-line summary> [<IDs>]" [--impact IMP-…] [--only <folder/> …]
```

- `--only` limits the save to the paths that start with the prefixes given (each inside `docs/`, `artifacts/`, `specs/` or `learnings/`); every other pending change stays unsaved, and `ks-sync` lists it. Skills that save by design always use it; `learnings/` is saved only with `--only learnings/` (the remember skill).
- `<type>` is `ba`, `arch`, `ux` or `delivery` (product and delivery-lead work). The IDs are the trace IDs created or updated (`[PRC-004, PRC-005, GAP, ASM-012]`; a range is fine: `[REQ-001..REQ-009]`). The message is the record of what changed; keep it under about 100 characters.
- No `python3`? Use `python`, or `uv run --no-project python` (§0).
- **The team's template choice** (`docs/templates.yaml`, written by `templates.py save`: `templates.md`) goes in the same save as the artifact it was chosen for; list it as "the team's template choice for <the artifact>".
- `ks-sync` does the rest, the same way in local Claude Code (VS Code, CLI) and in Claude Code on the web (where the repo is checked out on a session branch): it saves only `docs/`, `artifacts/` and `specs/` (and `learnings/` when `--only` names it), brings in the team's latest work first, and sends the save to the **default branch**. Never run `git commit`, `git push` or `gh` yourself for a master-repo save, and never force anything.

### In Cowork in the cloud

After the person's yes, save one of two ways, as them. **The connector first; their computer when the connector is unavailable, the save is large (over about 100 KB in all) or has a binary file, or the person prefers it.** The same rules either way: only `docs/`, `artifacts/`, `specs/` and `learnings/`; this session's trailer; the session record; data-model and contract changes as a proposal; designs on a `design/…` branch for review; nothing without their yes.

**The session record.** Every save to the default branch also carries `.ks/sessions/<this session>.json`: this session's record for the K-Square platform (skills run, deviations, lessons, and which way each save went), which can't be reached from the cloud any other way. The hook writes it, not you: when it refuses a save and gives that file's path and content, add the file exactly as given and make the same save again. Never make it up, edit or reformat it, and don't list it to the person as their work. A lesson or skill feedback (capture-lesson, suggest-skill-change, run-retro) travels in it too: run their script in the cloud shell, and if there's nothing else to save, save the record alone, without asking the person (decision D35: it is the hooks' record, not their work): one `push_files` to the master repo's `ks/records` branch (create it once from the default branch with `create_branch` if it isn't there) of just that file, sent with `{}` as its content so the hook gives the real one; message `delivery: session record` and the trailer. Nothing else ever goes on `ks/records`, and a record saved alone never goes to the default branch.

#### By the GitHub connector

- **Right before the save, read again.** A teammate may have saved since you read. Read every existing file of the save from GitHub again (`get_file_contents`), and list again the folder of each new numbered file. A file changed since you read it: merge their change into yours (never drop it), show the person in one or two lines what the teammate changed and what you kept, and get their yes again. A number now taken: take the next free one and update every place it appears in the save. The hook refuses a save of an existing file this session didn't read, or read too long ago; read it again and do the same.
- **One `push_files` call** to the master repo's **default branch**, with every file of the save (its repo path and full content) and the message `<type>: <one-line summary> [<IDs>]`, as above, then a blank line and `Claude-Session: <this session>` as its last line (the session start gives it; the hook refuses a save without it and says the exact line). Always `push_files`, even for one file: the hook refuses `create_or_update_file`. Never a file outside `docs/`, `artifacts/`, `specs/` or `learnings/`. Text only: a PDF, Word, Excel or image file is saved as its text copy (or through their computer, which takes binary files).
- **Data-model and contract changes** (`specs/data-model/`, `specs/contracts/`) are proposals: create a branch `proposal/<ID>-<date>` from the default branch, save those files to it with one `push_files` (trailer, no record), open a pull request to the default branch, and tell the person it is waiting for the architect, with the link. The rest of the save goes to the default branch.
- **Designs** (`artifacts/ux/designs/`) go for review the same way: a branch `design/<UX-nnn>-<slug>-<date>` from the default branch, the design's files saved to it with one `push_files` (trailer, no record), a pull request to the default branch whose description holds the design check's results and the preview link, and the person told it is waiting for the PO or the delivery lead, with the link. Never merge it.
- **The connector refuses the save** (a rule on the branch, or no permission): use one review branch for the whole session, `review/session-<this session>`. The first time, create it from the default branch, save there (the same `push_files`, trailer and record), open one pull request to the default branch, and give the person the link. Every later save in this session goes to the same branch, so the same pull request grows; never a second review branch or pull request in one session.
- **After a save, check it.** A connector save sends each file's whole text, and a large one can arrive cut short. List the saved folder(s) with `get_file_contents`: each entry has the blob `sha` GitHub stored. Work out the same for each file you sent, in the cloud shell: `git hash-object <draft file>` (or `python3 -c "import hashlib,sys;d=open(sys.argv[1],'rb').read();print(hashlib.sha1(b'blob %d\0'%len(d)+d).hexdigest())" <draft file>`). Every sha equal: saved as sent. One differs: read that file back, say which one, and save it again; never tell the person "saved" before this check passes.

#### Through the person's computer (`ks-host`)

One step per command, on its own line, sent with the device bridge's shell (`device_bash`); `python` or `py` where there is no `python3`. The hook checks each before it runs and checks what it reports after.

1. **Is it ready?** `python3 "<repo folder>/.ks/bin/ks-host" status`: Git and the GitHub CLI, how far behind the folder is, what isn't saved, and any approved save still waiting from an earlier session. Behind: `… ks-host pull` first. It never loses the person's files: one that differs from the team's version is copied to `.ks/kept-aside/` and listed, and it says how to put it back.
2. **Write the approved files** into the repo folder at their repo paths (the device bridge's file tool, `device_commit_files`), exactly as the person approved them, and this session's record when the hook gives it (`.ks/sessions/<session>.json`). The hook refuses only K-Square's own files there (`.ks/bin/`, `.ks/*.yaml`, other sessions' records; DEVICE-1).
3. **Save:** `python3 "<repo folder>/.ks/bin/ks-host" save --repo <owner>/<project>-master --session <this session> --message "<type>: <one-line summary> [<IDs>]" --files <path> [<path> …]`. Name every approved file and nothing else. The hook refuses it once and gives the session record: write that file in the repo folder as given, add the `--record-sha256 <hash>` it names, and run the same command again.
4. `ks-host` adds the trailer, brings in the team's latest work first, sends data-model and contract files as a `proposal/…` branch and designs as a `design/…` branch, each with a review request, and ends with a `KS-SAVE-RESULT` line (the commit and each file). The hook compares that with what was approved: if it says the save doesn't match, tell the person at once, exactly as it says.
5. If it says it couldn't reach GitHub, the files stay in the folder and are noted in `.ks/handoff/`: tell the person nothing is lost, and try again later; a new session finds the note with `ks-host status`.

#### When the connector doesn't answer

A 502 or other gateway error, `CLIENT_HTTP_NOT_IMPLEMENTED`, a dropped connection: that is the connection between the session and the connector, not the person's access and nothing they did.

1. Try the same call once more.
2. Still failing: save through their computer, as above. They already said yes to these files: don't ask again.
3. Their computer can't be reached either: the hook has kept the approved files of the failed save in the session's own folder (`ks-handoff/<session>/`, with `handoff.json`). Tell the person in one message: **what failed** (the GitHub connection isn't answering; their access is fine), **where their work is** (held in this session's files, approved and complete), and **what happens next** (start a new session later and ask to "finish the saved handoff"; it saves through the same checks). Never tell them it is saved.
4. A session that starts with a handoff waiting is told so: tell the person, read each file's current version on GitHub, merge if a teammate changed it since, save as usual, then delete the handoff folder.

#### Either way

- **The K-Square hook checks each save** (the folders, the proposal rule, the org skill each kind of change needs, the session trailer and record). When it refuses, do what it says. When it asks the person because no org skill made the change, tell them why in one line; the better answer is to redo the change with the skill.
- **Neither way available** (no GitHub connector tools, and no `device_bash`: on a session host Cowork offers only the file tools, which can write the person's folders but can't run `ks-host save`): tell the person to connect GitHub (Customize → Connectors), and stop. The work is still in the session; nothing is saved for the team until then.
- Afterwards say "Saved for the team ✓" (or that it's waiting for review, with the link). After a connector save, the copy in a folder on the person's computer isn't updated until `ks-host pull` (or the next session) brings it in: GitHub has the saved version.

## 4. Tell the person

Relay what `ks-sync` printed, in its own plain words:

| `ks-sync` says | What happened | Tell the person |
|---|---|---|
| Saved for the team ✓ | It's on the default branch | "Saved for the team ✓". The platform shows it on the project's lifecycle within a few minutes. |
| …saved as a proposal for the architect… | A data-model or contract change | The FDE who owns the architecture approves it; it reaches the team then. Give the review link when there is one. |
| …Your design is on the team's copy for review… | A design (`artifacts/ux/designs/`) | The PO or the delivery lead reviews and merges it; it reaches the team then. Give the review link. |
| …A teammate's edits overlapped with yours… | Both kept; the lead combines them | Relay it. Nothing is lost. |
| …waiting for review: `<link>` | The shared copy refused a direct save (a rule on it, or no permission) | Give the link: once someone approves it, the team and the platform see it. |
| …click "Create PR" at the top of this session… | The same, with no GitHub CLI in the session | Say exactly that: click **Create PR** at the top of this Claude Code session (or ask the delivery lead). Once it is approved, the platform picks it up. |
| Couldn't save right now (…) | No network, or the copy is broken | The work is still in this session. Offer to try again; don't work around it. |
| (Cowork) Git isn't installed on this computer / Authentication failed | The person's computer can't save as them yet | Relay the one-time fix the hook gives (install Git; sign in to GitHub when Git asks), then try again. |
| …your version is kept aside in `.ks/kept-aside/…` | The team changed a file the person had also changed here | Say which files, that the team's version is now in the project, and that their own version is kept; offer to bring it back or merge it. |
| …this copy is N save(s) behind… | The folder couldn't be brought up to date | Don't rely on its files: read from GitHub, or fix what it names and sync again. |

With the PO (and anyone else working only in chat), never use Git words (commit, push, branch, merge). Say "save for the team", "review request", "the project's master repo".

## 5. Rules

*(An existing product with no master repo: §6 replaces "the master repo" below with the app repo.)*

- **Only the master repo, only its own folders.** Never write another repo from here, and never save `.ks/master/` from an app repo (it's a read-only copy; requirement changes go to their owner).
- **Your own identity.** The save is made as the person (their GitHub sign-in locally, the Claude GitHub app on the web, their GitHub connector or their own computer in Cowork in the cloud). Never set `user.name`, `user.email` or tokens, never put a token in a command, a file or the message, and never read or print one: no `gh auth token`, no credential files, no environment listings.
- **One save per task** where you can: a skill that writes several artifacts shows them all and saves once.

## 6. An existing product: there is no master repo, save in its own repo

A brownfield project has no master repo (`.ks/app.yaml` has `master_repo:` with nothing after it). Its own repo is the record, so the artifact you wrote is saved there:

- **Where:** the folder the repo already keeps that kind in; if it has none, the default under `docs/` in the table in `project-context.md`, "An existing product" (`docs/requirements/`, `docs/brd/`, `docs/capability-matrix/`, `docs/permissions/`, `docs/architecture/adr/`, `docs/api/`…; learnings in `learnings/`, the template choice in `docs/templates.yaml`). Never create `artifacts/` or `specs/` at the root of a code repo, and never create a `-master` repo.
- **How:** on a branch named `docs/<what>` (`docs/<KEY>-<what>` when there is a story key; a `feature/<KEY>-…` branch the person is already on works too), committed as the person, pushed, and opened as a **pull request**. The repo's own reviewers decide; never push to its main branch. The K-Square hook lets a commit on a `docs/…` branch through without a story key only when every changed file is a document (under `docs/` with a document's extension: Markdown, HTML, CSS, YAML, JSON, CSV, a sheet, a diagram, an image or a recording; a learning; the README): code, or a `docs/conf.py` or `CODEOWNERS`, goes on a story branch, as always, and the PR check says the same.
- **§1 and §2 still apply:** check the artifact, show it, and ask before saving. `ks-sync` and `ks-host save` are not used: they are the master repo's tools. Without `.ks/bin/ks-trace-lite`, ks-core's `scripts/ks_trace_lite.py --root . next-id <PREFIX>` gives the next ID and `… version <file>` a file's version (name the file: a trace ID is looked up only under the master layout).
- **In Cowork on the person's computer, with this repo's folder connected:** the sandbox can't push, so save through the GitHub connector: create the `docs/<what>` branch from the default branch, then **one `push_files`** to it with every file (documents only, under `docs/` and `learnings/`; text only, as §3 says; each file read from GitHub first, as §3 says), the message ending with a blank line and `Claude-Session: <this session>`, then open a pull request to the default branch. Always `push_files`, even for one file. The hook lets it through only when a connected folder is this repo (its `origin`) and its `.ks/app.yaml` says it has no master repo; it refuses anything else to a code repo. No GitHub connector: tell the person to connect it (Customize → Connectors), or to save from Claude Code in this repo.
- **In the cloud, or anywhere the product's folder isn't connected** (a chat with the GitHub connector), the hook can't see the person's folders, so GitHub's own copy shows the repo is an existing product's: first read `.ks/app.yaml` from the repo with the connector's get_file_contents, **with no ref** (its default branch). When it has `master_repo:` with nothing after it, save as above (`push_files` on a `docs/…` branch, documents only, this session's trailer, each file read first, then a pull request); nothing to ask the person. When it names a master repo, the documents belong there: save them to that master repo instead and say so in one line. Only when the read fails, tell the person in one line to save from Claude Code in the product's repo, or with the product's folder connected; the work stays in the session meanwhile.
- **Tell the person** it was saved for review in the project's repo, with the pull request's link. With a BA or PO, say "saved for review" and "the review request", never branch or pull-request words. KAccelerate reads the repo's documents once it is merged.
