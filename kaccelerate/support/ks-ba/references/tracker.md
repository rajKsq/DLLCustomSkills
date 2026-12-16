# The tracker: Jira, or GitHub issues when the project has no Jira

Stories, bugs, spikes and epics live only in the project's tracker (decision D9). Never write them as files in a repo. Every skill that reads or writes tickets follows this page: ks-ba's create-stories and create-issues, ks-product's backlog skills, and ks-fde's triage-defect. ks-ba holds the original of this page; the others carry copies.

## 1. Which tracker

Read `.ks/project.yaml`. In an app repo, read `.ks/app.yaml` first, then `.ks/master/.ks/project.yaml`.

**The `tracker:` setting comes first.** Onboarding writes it in both files, and so does linking a tracker later in KAccelerate:

```yaml
tracker: {kind: jira, key: ABC}            # Jira project ABC
tracker: {kind: github, repo: owner/name}  # GitHub issues in that repo
tracker: {kind: none}                      # "Decide later": no tracker yet
```

- `kind: github` with a `repo`: **GitHub issues** in that repo.
- `kind: jira` with a `key`: **Jira**, project `<key>`, through the Atlassian connector. If the connector isn't on in this session, **still draft and preview**; only the write waits (see "The connector" below). Don't fall back to GitHub.
- **No tracker yet:** `kind: none`, `kind: jira` with no `key`, `kind: github` with no `repo`, or any other `kind`. Draft and preview only; never write. Say it in plain words, once: "This project has no tracker linked yet, so I can show you the draft but can't create anything. A delivery lead (or the platform team) links one in KAccelerate: the project's **Backlog** tab → **Link a tracker**. It arrives as a pull request on the master repo; once it's merged, ask me again and I'll create them."

**No `tracker:` setting** (projects onboarded before it existed): work it out from the rest of the manifest.

| The manifest says | Tracker |
|---|---|
| `integrations.jira` with `status: created` or `linked` and a `key`, or a top-level `jira_project` that isn't `null`/`CHANGEME` | **Jira**, project `<key>`, through the Atlassian connector |
| No Jira (missing, `null` or `skipped`), and `repos` lists an app repo (`role: app`) | **GitHub issues** in that repo: `full_name`, else `owner/name` from its `url` |
| Neither | **No tracker yet**: as above, draft and preview only, and say how a tracker gets linked. |

- Several app repos and no `tracker:` setting: put each ticket in the repo whose name or modules match its module. If one can't be told, ask once, as part of the preview.
- **The person names a Jira project or repo while the project has no tracker yet:** draft and preview for it (mark it "proposed: not linked yet"), and say the linking sentence above. Never write to it from here: the write waits until the link is merged.
- **The person names a different Jira project or repo from the one the setting names:** don't write there and don't draft for it. Say the project's tracker is `<key or repo>`, offer to use that instead, and say where it's changed: a delivery lead (or the platform team) changes it in KAccelerate, on the project's Backlog tab → **Link a tracker**, which arrives as a pull request on the master repo.
- **The connector.** There is one way to reach Jira: the person's **Atlassian connector in claude.ai** (claude.ai → Settings → Connectors → Atlassian, with their own work account). It works in Cowork, on the web and in Claude Code. App repos also carry Atlassian's own server in `.mcp.json` for Claude Code; it is the same Atlassian service, so use it only when the claude.ai connector isn't on there. When neither is on, say which one to turn on in one line, carry on with the draft and preview, and write once it's on. `gh` isn't signed in (`gh auth status`): say so in plain words; never print or look for tokens.

## 2. Writes are outward-facing

The client can see the tracker, so every write follows the clarification policy's outward-facing rule:

1. Draft, then show a **preview table** (action, key, summary, what changes, why). Always: with no connector, no tracker linked yet, or `PE_HEADLESS=1`, the preview still comes first; only the write waits.
2. Write only after an explicit "go ahead" / "yes" / "create them" in this conversation (or when the request already said so).
3. **Headless** (`PE_HEADLESS=1`): never write; list everything as proposed.

Never change statuses, story points, sprints or assignees unless the skill says so and the person confirmed that specific change. The client's process is theirs.

## 3. Shared conventions

| What | Jira | GitHub issues |
|---|---|---|
| Epic | issue type Epic | issue with label `epic` |
| Story / spike / bug | Story / Task + label `spike` / Bug | issue with label `story` / `spike` / `bug` |
| Story under epic | parent (epic link) | sub-issue of the epic (see §5) |
| Trace to requirements | label `trace-REQ-014` per REQ, plus `ks-generated`; custom field `jira.trace_field_id` if configured | the same labels |
| Last body line | `Trace: REQ-014@<version>[, REQ-017@<version>]` (from `ks-trace version`) | the same |
| Blocking | issue link "blocks / is blocked by" | blocked-by relation (see §5) |
| Release slice or sprint | fix version or sprint (only if asked) | milestone |
| Risk | label `risk-low` / `risk-medium` / `risk-high` | label `risk:low` / `risk:medium` / `risk:high` |
| Needs a person for part of the work | label `hitl` | label `hitl` |
| Done / dropped | Done / Done with resolution Won't Do | closed / closed as not planned |

**Finding what exists (idempotency):** search by trace label before creating anything. A REQ that already has a ticket gets that ticket updated, never a second one. Jira: JQL `project = <KEY> AND labels = trace-REQ-014`. GitHub: `gh api "repos/<owner>/<repo>/issues?labels=trace-REQ-014&state=all"` (issues written by `create-issues` also carry a hidden `<!-- td-key: KEY -->` marker).

**Edited by a person:** if a ticket was changed by a person after its last `ks-generated` write (Jira: the changelog; GitHub: the body differs from what this skill would have written for the version in its Trace line, or, for issues written by `create-issues`, its `<!-- ks:sha … -->` marker no longer matches the body), propose a diff. Never overwrite it.

## 4. Jira

Use the Atlassian connector's search, read, create and update tools with the project key. Create epics first, then stories with the epic as parent, then links. Read the changelog before updating a `ks-generated` issue.

## 5. GitHub issues

In Cowork in the cloud, use §6 instead. Everywhere else: **REST only, through `gh api`.** In Claude Code on the web, `gh` is signed in through the session's GitHub proxy, which refuses GraphQL, so `gh issue create`, `gh issue edit`, `gh issue list`, `gh pr create` and `gh project` fail there. `gh api` with REST paths works there and locally alike. For a whole backlog, the create-issues skill does all of this with its publisher script.

Body text goes in a temporary file made with `mktemp` outside the repo, never a file in the repo. Write the request as JSON there and send it with `--input <tmp>`, or a single field with `-F body=@<tmp>`.

- **Labels** must exist before use. List them once (`gh api "repos/<owner>/<repo>/labels?per_page=100"`, every page) and, as part of the confirmed write, create the missing ones: `gh api -X POST repos/<owner>/<repo>/labels -f name=<name> -f color=<hex> -f description=<text>`. "Already exists" (422) is fine. Never change an existing label's colour.
- **Create** with content only: `gh api -X POST repos/<owner>/<repo>/issues --input <tmp.json>` with `{"title": …, "body": …, "labels": [...], "milestone": <number>}`. The reply's `number` is the issue (`#42`, or `<repo>#42` across repos). Its **key** for branches and commit trailers is `GH-42` (`feature/GH-42-claim-form`), so the commit hooks and the same-story warning work as they do with Jira keys. Add relations afterwards, so a failed relation step can't make a rerun file the issue twice.
- **A create that failed without a reply** may still have made the issue: list the newest issues (`gh api "repos/<owner>/<repo>/issues?state=all&sort=created&per_page=30"`) and match the title before trying again.
- **Sub-issues** (story under epic): `gh api -X POST repos/<owner>/<repo>/issues/<epic>/sub_issues -F sub_issue_id=<id>`, where `<id>` is the story's numeric id (`gh api repos/<owner>/<repo>/issues/<story> --jq .id`); list what's there first (`…/issues/<epic>/sub_issues`). If that fails, an Epic row or a task list in the epic body (`- [ ] #43`).
- **Blocked by:** `gh api -X POST repos/<owner>/<repo>/issues/<n>/dependencies/blocked_by -F issue_id=<id of m>` where the API offers it; always also a `Depends on #m` (or `Blocked by #m`) line in the body, which the platform and ks-team-delivery read. Adding a relation twice fails: check first.
- **Milestones:** `gh api -X POST repos/<owner>/<repo>/milestones -f title="<title>" -f due_on=<YYYY-MM-DDT23:59:59Z> -f description=<exit criteria>`; assign with `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -F milestone=<number>`. Leadership's progress view reads the app repo's next open milestone, so give milestones due dates.
- **Status:** open issues are to do or in progress (ks-team-delivery adds `status:in-progress` and `status:in-review`). Done: `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -f state=closed -f state_reason=completed`; dropped: the same with `state_reason=not_planned`, after a comment saying why.
- **Comments:** `gh api -X POST repos/<owner>/<repo>/issues/<n>/comments -F body=@<tmp>`.

## 6. GitHub issues in Cowork in the cloud

K-Square's Cowork runs in the cloud (the session start says so): the cloud shell has no GitHub sign-in, and raw `gh` is refused everywhere. Issues are read and written as the person, one of two checked ways: their **GitHub connector** (first choice), or **their own computer** through the device bridge (`python3 "<repo folder>/.ks/bin/ks-host" issues …`, the create-issues publisher run with their own sign-in), for when the connector is unavailable or doesn't reach the repo, or they prefer it. The person never has to type a command: Claude sends it.

- **create-issues** publishes with its publisher, either way: its connector mode (`publish_issues.py connector`: send each call it prints exactly as printed; the K-Square hook refuses an issue body carrying a `td-key` marker that the publisher didn't render), or `ks-host issues publish <plan folder> --repo <owner>/<repo>` on the person's computer (the hook lets it run from the create-issues skill, on the person's go-ahead). Both find what exists by the `td-key` markers, so a run that stopped part-way is finished by running it again, by either way.
- **Other issue skills** (create-stories, triage-defect, the backlog skills) write one issue at a time with the connector, after the preview and the person's yes (§2):
  - **Find what exists:** `search_issues` (`repo:<owner>/<repo> label:trace-REQ-014`) or `list_issues` with `labels`, every page, closed ones too. A REQ that already has an issue gets it updated.
  - **Create or update:** `issue_write` (method `create`, or `update` with `issue_number`) with title, body and labels. The reply's `number` is the issue (`GH-42`).
  - **Labels** need no step of their own: GitHub creates a label the first time an issue uses it (grey, no description). Don't recolour existing ones.
  - **Story under epic:** on create, `parent_issue_number` (the epic's number) files it under the epic in the same call. An existing story: `sub_issue_write` (method `add`, the epic's `issue_number`, the story's `sub_issue_id`: its numeric `id`, not its number). List the epic's sub-issues first.
  - **Blocked by:** the `Depends on #m` line in the body; the connector has no dependency call.
  - **Milestones:** no connector tool creates them, and they are never dropped. create-issues' connector mode reports them as pending and gives `docs/backlog/milestones.json` to save in the master repo; the K-Square platform reads it, creates each milestone with its due date and puts the issues with that `phase:<n>` label in it. Through the person's computer (`ks-host issues publish`) they are created at once. For a single issue, assign an existing milestone if asked.
  - **Close:** `issue_write` update with `state: closed` and `state_reason` (`completed` or `not_planned`, after a comment saying why: `add_issue_comment`).
- **A connector call was refused** (403, 404): don't retry it more than once. Tell the person once what failed (usually: the connector's GitHub account can't reach `<owner>/<repo>`; reconnect with the work account, or ask the repo's maintainer for access) and stop.
- **The connector doesn't answer** (a 502 or other gateway error, `CLIENT_HTTP_NOT_IMPLEMENTED`, a dropped connection): that is the connection, not their access. Try once more, then use their computer (`ks-host issues …`); if that can't be reached either, say so and keep the plan (create-issues step 8).
- **Assignees:** never assign or unassign an issue from Cowork. Taking an issue to work on starts in Claude Code (the start-work skill).

## 7. Talking to the person

BAs, product managers and delivery leads only chat. Show the preview and results as tables with ticket keys and links. Don't show `gh` or connector commands, and don't use Git terms.

## 8. Linking an existing backlog

Most client work already has tickets: a Jira project or a repo's issues that people wrote by hand, before these skills ran. Those carry no `trace-REQ-…` label and no `td-key` marker, so the skills' own search (§3) doesn't see them and would file the same work twice. Before creating anything in a tracker that already has tickets, and whenever the person asks to link, import or connect existing tickets to the requirements:

1. **Load the existing tickets** the skills didn't make: Jira, JQL `project = <KEY> AND labels != ks-generated AND statusCategory != Done` (and the done ones when the person asks); GitHub, the repo's open issues without the `ks-generated` label (`gh api "repos/<owner>/<repo>/issues?state=open&per_page=100"`, every page; in Cowork in the cloud, `list_issues`). At most a few hundred; say when there are more and work on the ones the person picks.
2. **Match each one to the REQs** by its title and text against each REQ's title, statement and acceptance hints: **match** (one REQ clearly), **several** (it covers more than one REQ: list them), **unsure** (say why), or **none** (work the requirements don't cover: leave it, and list it). A REQ with no ticket stays for the creating skill.
3. **Preview** one table and wait for a yes: `| Ticket | Title | Proposed REQs | How sure | What would change |`. "What would change" is only the trace: the `trace-REQ-nnn` label per REQ and a last body line `Trace: REQ-014@<version>` (from `ks-trace version`). Never retitle, rewrite, re-estimate, move or reassign a person's ticket, and never add `ks-generated` to it: a person wrote it.
4. **On the yes,** add exactly those labels and the Trace line (GitHub issues: the line goes at the end of the body; Jira: the labels and, if configured, `jira.trace_field_id`). Nothing else changes.
5. **Then** the creating skill (create-stories) proposes tickets only for the REQs that still have none. A ticket matched here is never created a second time.

Unsure and unmatched tickets are listed for the person; nothing is guessed into the tracker.

