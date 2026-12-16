# Slicing: initiative → epics → stories

Used by ks-ba's `create-stories` (first slice) and ks-product's `replan` (re-slice) and `refine-backlog` (splits). ks-ba holds the original of this page; ks-product carries a copy. When the person already has a split in mind, use it and say where these rules would cut differently. The ticket shapes are in `ticket-quality.md`.

## Levels

- **Initiative:** the engagement, or one product outcome that spans several epics (a PRD release slice, a programme workstream). In Jira it is an Initiative only if the project has that level above Epic; otherwise it stays as the PRD release slice and a fix version. On GitHub it is a milestone.
- **Epic:** one capability, or a tightly coupled pair, delivered and deployed together. The default is one epic per BRD §3 capability group.
- **Story:** one step toward the epic's done-when, built in one build-story session.

## Initiative into epics

- Two epics need at most a contract between them. A module or service is an epic boundary only when it is also a deployment boundary.
- One epic, unless a distinct outcome or an early-usable part splits it. Offer to split an epic whose stories would pass about twelve.
- A system the work only consumes or configures is a **touch point**, not an epic: list it in the owning epic's Boundaries with its owner.
- The platform baseline (scaffold, CI, deployment) is the opening epic, or the first stories of the first epic. On a template-created project most of it exists; check the app repo before adding it.
- Every epic delivers to production; its done-when includes verifying it end to end.
- A decision several epics depend on (an auth approach, a shared data shape) gets one home: an ADR from the architect (the write-adr skill), or a spike in the opening epic the others wait on.

## Epic into stories

- **Tracer bullet first:** the thinnest path through every layer the epic touches (data model → contract → API → UI), something a person can see running. Then the story the team is least sure of.
- **Order that removes blockers** (as `plan-waves` sequences it): data model, then contract, then API and UI in parallel against contract mocks, then integration, then end-to-end.
- Stories touching the same code form one ordered lane. An interface two lanes share gets its contract or stub as an early story of its own.
- **Done is one runnable check.**
- **Split, never shrink.** "For now", "placeholder", "simplified" or "wired later" means a second story.
- Set-up and each step a person must do go on the first story that needs them.
- Tests go in every story. The only test-only story is a closing end-to-end suite, offered when there is a test plan (the design-tests skill) or the person asks.
- An epic with more than three stories closes with a **Refactor sweep** story that waits on the others: clean-up only, scoped at its start from what the epic deferred. Propose it; if declined, record the decision in the epic.
- Eight to twelve stories per epic is typical, not a limit. Past that, offer a split; the person decides.

## How to present a slice

One message, then revise in place until approved:

1. What the requirements, BRD, architecture and (brownfield) code show that shapes the split.
2. Each question that would change the split (first demo, least certain part, the team's own epic rule), each with your pick.
3. The draft in build order: epics with their boundary and touch points, then stories, naming the tracer bullet, what runs in parallel, and what is deferred.

Record each slicing choice, declined suggestions included, as a dated `Decision:` line in the epic.

## Re-slicing

When a change or finished work changes the picture, revise **unstarted** tickets in place and keep their keys. Never rewrite a ticket that is in progress or done: add a follow-up story instead. Run the Set check (`ticket-quality.md` §6) before showing the result, and record the reason in each touched epic.
