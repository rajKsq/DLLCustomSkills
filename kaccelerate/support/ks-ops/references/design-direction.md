# Design direction: make it look designed, for this product and these people

Read by every skill that makes a screen (design-screens, prototype, polish-ui, build-prototype, write-ux-spec's
wireframes, create-design-system). The skills' checks keep a design accessible, traced and consistent; this file is
how it gets **good**. Nothing here locks the look: a design can follow the project's design system, a published one
the person picked, or a direction of its own (D40).

## 1. Where the look comes from: ask once, then commit

| Source | When | What adherence means | Record (`design_system:`) |
|---|---|---|---|
| **The project's design system** (`standards/design-system*.md`) | the project has one and the person wants it | strict: every value is a token, checked as errors | `{path: standards/…, version: …}` |
| **A published design system** (section 2) | the person names one ("use Carbon", "make it Material"), or the client runs on one | use its components, tokens and layout rules as its docs say, loaded from its official package or CDN; judged in review | `{mode: named, name: Carbon, version: "11"}` |
| **Its own direction** (section 3) | no system fits, a new product, or the person wants something distinctive | a token set the design declares itself (`:root { --brand: … }`) and keeps to; off-token values are hints, never errors | `{mode: own}` |

- The person's word wins. "Use Fluent", "make it feel like a private bank", "I want it bold": do that.
- Nothing said and the project has a design system: use it, and say in one line that a published system or an own
  direction is possible too.
- Nothing said and no design system: **never stop and never fall back to grey boxes.** Offer the choice in one
  question, with a recommendation from the domain (section 4): "No design system yet. I'd suggest an own direction:
  calm and precise, for people reviewing claims all day. Or name a system (Material, Carbon, Fluent…). Go with my
  suggestion?" Headless: take the recommendation and list it as an assumption.
- A project design system that is thin (a few colours, no type scale): use what it has, fill the gaps in its
  spirit, and list each gap for the platform team's create-design-system skill.

## 2. Published design systems

Load each from its **official** package or CDN, pinned to the current version from its own docs; never copy its
CSS by hand. Follow its own guidance on layout, density, type and components: the point of choosing one is that it
has already decided those.

| System | Best for | Notes |
|---|---|---|
| **Material 3** (Google) | consumer and Android-adjacent apps, broad familiarity | Material Web components; dynamic colour from one seed; `--md-sys-*` tokens |
| **Carbon** (IBM) | enterprise, data-dense, technical and regulated tools | Carbon web components or `@carbon/styles`; IBM Plex type; 2x grid; `--cds-*` tokens |
| **Fluent 2** (Microsoft) | apps living next to Microsoft 365 or Teams, internal tools | Fluent UI web components; Segoe UI Variable on Windows; `--colorNeutral…` style tokens |
| **Salesforce Lightning (SLDS)** | anything inside or beside Salesforce | SLDS CSS and styling hooks (`--slds-*`); the ks-ba build-prototype skill has its look built in |
| **GOV.UK Design System** / **USWDS** | public-sector services, citizen-facing forms | `govuk-frontend` / USWDS packages; one thing per page; plain English; very strong accessibility patterns |
| **Atlassian Design System** | work-management and collaboration tools | its tokens are `--ds-*` (the same prefix as K-Square's project tokens: keep them apart) |
| **Primer** (GitHub) | developer tools, code-adjacent products | `@primer/css` or Primer React; functional, dense, monospace where it means code |
| **Polaris** (Shopify) | commerce back-offices, merchant admin | Polaris React or web components; calm, card-based admin |
| **Ant Design** | dense enterprise admin, forms and tables at scale | strong table and form components; restrain its defaults or it reads generic |
| **Apple Human Interface Guidelines** | iOS, macOS and Apple-feeling web | guidelines, not a web library: the ks-ui-craft apply-apple-design skill; SF Pro isn't licensed for the web, use `system-ui` |

A system not listed is fine: name it, find its official docs, and follow them.

## 3. An own direction: decide it before drawing

Write the direction down first, in 5 lines, in the design record (and show it with the first preview):

1. **Who and when:** the persona, how often they use it, under what pressure (a claims handler, all day, against a
   service level; a customer, twice a year, anxious about money).
2. **Register:** three adjectives the screens must earn, and one they must avoid ("calm, exact, trustworthy; never
   playful").
3. **Type:** a display face and a text face (at most two families), the scale ratio (1.2 dense tools, 1.25 most
   products, 1.333 editorial), body size (15–16px for apps, 17–18px for reading). Use faces licensed for the web
   (Google Fonts, Fontshare, or the client's own licensed brand fonts).
4. **Colour logic:** one dominant brand hue used sparingly for action and identity; neutrals tinted toward it (never
   flat grey); semantic colours (success, warning, danger, info) that pass contrast on every surface they sit on;
   a dark mode designed, not inverted, when the product needs one.
5. **Signature:** the one move people will remember (a confident editorial headline, a precise data ribbon, an
   unusual but useful layout, a distinctive shape language). One, not five.

Then declare it as tokens on the page (`:root { --brand: …; --ink: …; --paper: …; --space-1…; --radius: …;
--display: …; --text: …; }`) and use them everywhere: that is what makes an own direction feel designed rather than
assembled, and what lets a developer build it.

**New product or a big flow:** show **two or three genuinely different directions** on the key screen first (a
different register, layout or density each, not three tints), recommend one, and build the whole flow in the one
chosen. The ks-ui-craft prototype skill does this for a single component.

## 4. The domain: what good looks like here

These are starting points, not rules; the persona and the brand decide.

| Domain | What its people need | Direction that usually works | Watch for |
|---|---|---|---|
| **Banking, wealth, payments** | trust, precision, speed on money tasks | restrained palette with one confident brand hue; exact numerals (tabular, aligned decimals, currency always shown); generous whitespace on customer screens, density on operations screens; strong confirmation and receipt moments | decorative gradients on money; hiding fees; ambiguous dates; colour as the only sign of debit and credit |
| **Insurance** | clarity through stressful moments (a claim, a renewal), confidence in what's covered | warm, plain-spoken, human; progress always visible in multi-step journeys; documents and evidence easy to upload and see; status explained in the customer's words | jargon from the policy wording; dead ends; asking for what the insurer already has |
| **Healthcare** | safety, calm, legibility, fewer errors | high legibility (17px+ body for patients), strong hierarchy for clinical data, unmistakable alerts with restrained use of red | alarm fatigue; dense tables without grouping; small targets |
| **Public sector** | anyone can finish, first time | one question per page, plain English, the GOV.UK or USWDS patterns, maximum accessibility | cleverness; anything that needs instructions |
| **Technical: developer tools, ops consoles, data platforms** | density, speed, keyboard, scanning | compact type scale (13–14px body), monospace only for code, IDs and logs, tight but consistent spacing, dark mode, command palette | wasted space; slow motion; hiding the raw value behind a pretty one |
| **Enterprise and back-office (case work, approvals, admin)** | throughput over a full day | dense, predictable layouts; tables that sort, filter and bulk-act; keyboard paths; persistent filters; status by text and colour | dashboard theatre; cards where a table works; modal chains |
| **B2B SaaS and analytics** | a quick read of what changed and what to do | a clear focal metric per view, real charts with labelled axes, comparisons over decoration | the hero-metric template on every page; sparklines everywhere |
| **Consumer, retail, travel** | delight, momentum, brand | expressive type and imagery, bigger touch targets, confident motion moments | slow pages; dark patterns |
| **Field and mobile workers** | one-handed, outdoors, interrupted | large targets, high contrast, offline states, progress saved at every step | hover-only actions; long forms on a phone |

## 5. Craft: what makes a screen look designed

- **Hierarchy first.** Each screen has one focal point and one primary action. Squint: the most important thing
  should still stand out. Size, weight, colour and space make hierarchy, in that order of strength.
- **Layout.** A real grid; everything aligned to it; related things close together, groups clearly apart (more
  space between groups than inside them). Left-align text; centre only short, isolated things.
- **Type.** Few sizes, clear steps between them. Headings tighter, body comfortable (1.4–1.6 line height), lines
  of 45–75 characters. Tabular numerals for money and figures. Weight changes do more than size changes.
- **Colour.** Mostly neutrals, a little brand, semantic colours only for meaning. Text on colour uses a shade of
  that colour or white, never mid-grey. Contrast is designed in, not checked afterwards.
- **Surfaces and depth.** Pick one way to separate things (space, a hairline, a tint or a shadow) and use it
  consistently. Shadows come from one light source, soft and offset.
- **Components that do the work.** Tables for comparable records (numbers right-aligned, sticky headers, row
  actions); forms in one column with labels above and errors beside the field; navigation that shows where you are.
- **Data.** Charts with a takeaway as the title, labelled axes, direct labels instead of legends where possible,
  colour only to encode. For any chart, follow the dataviz skill when it's available.
- **Icons and imagery.** One icon set, one stroke and size. Illustration or photography only when it carries
  meaning or brand; never stock filler.
- **Motion.** One considered moment per flow (a confirmation, a status change), quick and eased out; respect reduced
  motion. The ks-ui-craft animation skills decide the details.
- **Content.** Real copy in the client's words, at real lengths: the longest name, the largest amount, 200 rows,
  nothing at all. Every state designed: empty, loading, error, success, no permission.

## 6. AI slop: defaults nobody chose

A generated interface looks generic when it is built from defaults instead of decisions. The look:
- a purple-to-blue gradient hero, a glow behind it, a pill label above the headline;
- the same font everywhere at the same weight, centred text, three identical icon-heading-text feature cards;
- every card rounded, white and softly shadowed, on a flat grey page; cards inside cards;
- a giant metric with a tiny label and a sparkline on every page;
- emoji as icons, buzzword copy ("Supercharge your workflow"), em dashes everywhere;
- glassmorphism, stripes, marquees, bounce easing, side-stripe borders.

The full list, and what the check flags as `craft` warnings, is in the ks-ui-craft `design-critique.md` §3. **Any
of these is fine when it's chosen on purpose**, for a reason you can say in one line, by the design system, the
brand or the direction. The test is never "is it on the list" but "did someone decide this".

## 7. Before you show it

1. **Render it and look at it** at phone (375px), tablet (768px) and desktop (1280–1440px), with a browser tool when
   the session has one; judge the screenshot, not the code.
2. **The five-second test:** what is this screen, and what do I do next? Both obvious.
3. **The squint test:** the hierarchy survives blurring.
4. **The domain test:** put it next to the best products in its domain (section 4). Would it hold its own?
5. **The slop test:** list every choice from section 6 you made and the reason for each; change the ones without one.
6. **The direction test:** do the screens earn the three adjectives you wrote down?

Then run the skill's own checks (accessibility, traces, tokens) and fix what they find: a beautiful screen that a
keyboard user can't finish isn't done.
