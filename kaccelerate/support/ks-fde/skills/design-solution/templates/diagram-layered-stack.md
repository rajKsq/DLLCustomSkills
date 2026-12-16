---
template: layered-stack
type: architecture-diagram
title: "Layered stack: top to bottom, people to source systems"
best_for: a solution with many layers between people and the systems it draws on - APIs, reasoning or rules, knowledge and data, pipelines, an integration gateway - one row per layer, the control plane down the side
format: HTML page specs/architecture/architecture.html, in the K-Square architecture style
recommended: false
preview: ../diagrams/layered-stack.html
same_as: [architecture-insurance-claims-to-be.html, architecture-insurance-claims-to-be.drawio]
---
# Layered stack

One 1600 × 1000 canvas: a rail of layer names on the left, one row per layer, the control plane on the right. The
request path runs down the centre and data comes up from the sources. Open the preview: it's the layout and the
look, never the content.

## Sections (the page's rows)

1. **Personas**: who operates (warm cards) and who authors the configuration (teal cards), from PER.
2. **Channels**: each way in, with who uses it.
3. **UI**: the main front end with its areas as chips; identity as a dashed card beside it.
4. **Experience API**: one navy bar, its stages as chips.
5. **System APIs**: one card per API, what it covers underneath.
6. **Reasoning or core logic**: the decision or business-logic box (up to four columns, tags for the engines) with
   its record strip, and the runtime box beside it (six services in two columns).
7. **Knowledge and data**: the stores (teal), one card each.
8. **Pipeline**: the data's stages in order, with arrows (landed, conformed, curated, published).
9. **Contract layer**: the gates data passes before it is trusted, with arrows.
10. **Gateway**: one slate bar: every integration goes through it.
11. **Sources**: the systems kept, dashed cards, two rows.
12. **Control plane** (right column): API catalogue, observability, delivery pipeline, governed change, AI
    governance, security and residency, availability and DR, migration.

A layer the project doesn't have is left out and the rows close up; never fill one to match the page.

## Lines and badges

- Numbered badges (1-6) follow the request down the centre, and the header lists the same steps in words; the last
  one shows the sources coming in.
- Solid line: live or in the first release. Dashed: waits on a decision or an assumption (`ASM`).

## Keep from the page

Its `<style>` and icon `<symbol>` set, the canvas and the scaling script, unchanged: that is the K-Square
architecture style. Only the content, the rows' heights and the layer names change.
