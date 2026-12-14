# Decisions and requests for the client (fallback list)

When the KAccelerate decision register (the `track-decisions` skill) is in use, record decisions there and use its `DEC-nnn` IDs. This list is only a fallback. It uses `Q-nnn` IDs so the two never clash; move items into the register when it becomes available.

Each item is one of:
- a decision only the client can make
- something the client must provide
- a suspected bug in today's behaviour (keep or fix)

<!-- Template:
## Q-001 <question in business words>
Status: open · Owner: <role> · Affects: <interfaces> · Raised: <yyyy-mm-dd>
Evidence: <files, cases, reports>
Options: <a / b / c> · Recommendation: <one, with why>
Answer: <who, when, what>
-->