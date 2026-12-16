---
template: state-table
type: state-model
title: State and transition tables
best_for: most entities - a states table, a transitions table with trigger, guard, actor, side effects and time limit, a Mermaid diagram, the dead-end checks and a "why is it stuck" table
format: Markdown with Mermaid (artifacts/states/STA-nnn-<entity>.md)
recommended: true
---
# State and transition tables

The map-states skill's own sections, unchanged. Front-matter adds `template: state-table` and `review: draft`.

## Sections, in order

1. **Title and purpose** – `# <Entity>: status model`, the purpose paragraph.
2. **States** – `State | Meaning | Terminal?`.
3. **Transitions** – `From | To | Trigger | Guard | Actor | Side effects | Time limit`, each row cited (REQ,
   source passage or `file:line`).
4. **Diagram** – Mermaid `stateDiagram-v2`, every state and transition, `[*]` for start and terminals.
5. **Checks** – `Check | States or transitions | Why it matters`: dead ends, unreachable states, transitions with
   no trigger, time-outs with no owner.
6. **Why is it stuck** – `State | To move on, this must be true | Where to look`.
7. **Open questions** · **Change log**.

## Worked fragment (invented)

```markdown
| From | To | Trigger | Guard | Actor | Side effects | Time limit |
|---|---|---|---|---|---|---|
| Submitted | Checking | officer opens it | – | Licensing officer | applicant told "being checked" | within 5 working days (REQ-022) |
| Checking | Returned | officer returns it | at least one reason chosen | Licensing officer | email with reasons | – |
```
