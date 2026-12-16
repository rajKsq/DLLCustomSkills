---
template: platform-zones
type: architecture-diagram
title: "Platform zones: left to right, people to data"
best_for: a platform or product read in one screen - who comes in, the edge, the core with its engines and controls, and where each data set lives (per tenant, agency or org); the usual choice
format: HTML page specs/architecture/architecture.html, in the K-Square architecture style
recommended: true
preview: ../diagrams/platform-zones.html
same_as: [architecture-government-ai-platform.html, architecture-government-ai-platform.drawio]
---
# Platform zones

One 1600 × 840 canvas, read left to right along a numbered request path. Open the preview: it's the layout and
the look, never the content.

## Sections (the page's zones)

1. **People and identity** (left column, top): each actor from the context view as a card (chips for the groups in
   it); the public, or anyone outside the organisation, in the warm card; the identity provider as a dashed card
   at the bottom, its line labelled with the protocol.
2. **Edge** (second column): the vertical bar for what every request passes (WAF, TLS, or the access model), and
   the gateway box with one row per thing it does.
3. **Shared services** (left, under the first two): the platform services every container uses (secrets,
   observability, backup and DR, the release pipeline, logging, encryption), four cards.
4. **The core** (the large blue frame, named for the system and where it runs): the brand line, then
   - the two **engines** (navy): the main containers or capabilities, their parts as chips;
   - the **async row**: what produces work, the queue or outbox (slate, its queues as chips), what consumes it;
   - the **controls box**: the cross-cutting decisions (`AD-n`: security, rules, approvals, AI guardrails,
     governance) as up to five columns, two lines each, and the product or engine that does it in the tags
     underneath (navy tag = our own code, slate tag = configuration or open source);
   - the **gateway row**: an outbound or AI gateway, with a side card for what it calls inside;
   - the **teal bar** on the right edge: the one route out to the data or external systems;
   - the **control plane bar**: what is configured rather than built.
5. **Data or external systems** (the teal dashed zone, right): a legend line at the top, then one card per tenant,
   agency or system of record with its stores as icons, or per external system with its interface and scope
   (`INT-05 · Could`).
6. **Bands** (bottom, two rows): standards and protocols, external systems (with migration sources marked
   retired), deployment; then security, governance and compliance (four cards), non-functional targets (`TBC`
   where not agreed).

## Lines and badges

- Solid line: live today or in the first release. Dashed: waits on a decision or an assumption (`ASM`), said in
  the legend or a label.
- Numbered badges (1-6) follow one request, and the header lists the same steps in words.
- Arrows run left to right and top to bottom; a line never crosses a card.

## Keep from the page

Its `<style>` and icon `<symbol>` set, the canvas and the scaling script, unchanged: that is the K-Square
architecture style. Only the content, the cards' positions and the zone names change.
