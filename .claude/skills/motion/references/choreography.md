# Choreography — the page's motion plan

Read before motion goes onto a whole page, or when someone asks to "plan the motion", "make it feel premium / alive", or says a page has "too much / too little motion". Per-section timing: `xo-motion.md` §16. Pinned rooms: `story-patterns.md` §2 beat grammar. Evidence for the numbers: `showcase-studies.md`.

## Contents

1. The design comes first
2. When a plan is needed
3. The motion law — ask what the product does
4. The plan table
5. Budgets
6. Roles — loud, breather, commerce, still
7. Merchant reality — plans that survive blocks and swapped images
8. Defaults to justify
9. Worked example — a store home
10. Where the plan lives in this repo

---

## 1. The design comes first

This repo ports a finished design. The motion the design ships — `xo-motion` / `xo-animate` / `xo-parallax-*` attributes in `design/src/**`, its section SCSS, and the per-section `Motion:` lines or a `## Choreography Plan` table in `design/blueprint-<page>.md` — is the source of truth. Port it faithfully first: same mechanism, same stops, same durations, wired the Liquid way (`motion_tag`, settings, blocks, static fallback). Do not "improve" a ported section with a second mechanism or retune its eases to this file's grammar; if a design choice breaks a rule below (two pins in a row, a looping grid), port it and flag it in the report instead of silently changing it.

## 2. When a plan is needed

- The design page gives no motion (older exports, Figma frames, a bare HTML page) and motion is wanted.
- The user asks to add, upgrade or reduce motion on a page ("make the home feel premium", "too much going on").
- A new section joins a page that already has a plan — re-check the budgets for the whole page, not just the section.

One section with no page context (a single `/motion` request) does not need a table — but still ask which role it plays on its page and keep it inside the budgets.

## 3. The motion law — ask what the product does

A page where every section moves reads as noise; one where nothing moves reads as a template. What separates the showcase sites from a stock theme is the pacing between effects, held together by one rule. Before picking mechanisms, ask what the product physically does or means, and write one law every move obeys:

| Showcase | The product does | Motion law | How it shows |
|---|---|---|---|
| isochron (watches) | a deadbeat second ticks | nothing glides; everything ticks | reveals on `steps(7)` at load, `steps(53)` on scroll |
| apogee (trainers) | foam bounces | gravity with loss | `power2.in` falls, `power2.out` rebounds to 87 / 76 / 66 % height |
| vigil (perfume) | a scent evolves over hours | scroll is time on skin | a 720vh room maps scroll to a clock; the grain never moves |
| halcyon (hotel) | the sea goes still | slow light, quick hands | WebGL strength 0 → 1 → 0 on the sea photo; hovers stay 0.4–0.5 s |

The law also says what not to do: an isochron section that floats in on a spring breaks it, however nice it looks. Pick ONE **signature moment** where the law is most literal and tie it to a product truth (the bounce height, the coats of seasoning, the silence in dB). Everything else on the page is quieter than it. When the design's brand has an archetype but no law, `animate.md`'s matrix fills the gap.

## 4. The plan table

One row per section, written before any markup. Columns:

| Column | What goes in it |
|---|---|
| Section | the `src/sections/<name>` (or design include) in page order |
| Role | `loud` (a mechanism the shopper notices), `breather` (head + one light move), `commerce` (calm: hover, light batch, feedback), `still` (nothing beyond feedback) |
| Mechanism | the ONE thing this section does; two mechanisms = two sections, or one too many |
| Trigger | `load` · `enter` · `batch` · `scrub` · `pin` · `hover` · `parent` (carousel / tab / modal state) · `velocity` / `pointer` · `global` (Theme settings reveal) |
| Room | pinned rooms only: height desktop / mobile (mobile 10–15 % shorter) |
| Stays still | what is never animated here (price, buy buttons, the photo inside a moving frame) — a decision, write it |
| Reduced / off | what the section shows under `prefers-reduced-motion` and with "Animate disabled" (end frame, un-pinned spread, poster) |

## 5. Budgets

| Rule | Number | Why |
|---|---|---|
| Pinned rooms on a store home | ≤ 4 in ~15–18 sections (dew: 4 in 17) | every room takes 3–5 screens of scroll from a shopper who came to buy |
| Pinned rooms on a campaign / landing page template | 7–9 in 15–18 sections | the page is the story; there is no grid to reach |
| Two rooms in a row | never on a store page | back-to-back rooms feel like scroll-jacking |
| Loud mechanism repeated | never on one page | the second iris wipe is a template; grammar moves (2-move head, batch, hover) repeat by design |
| After every loud section | one breather: a 2-move head + one batch, hover or marquee | the eye needs a flat beat to register the last scene |
| Commerce zones | hover + light batch + feedback only | the shopper is comparing prices; motion there competes with the decision |
| Theme section stack on (`html.xo-section-stack`) | the stack IS the page's signature: 0 pinned rooms inside stacked sections; a section that needs its own room passes `stack_ignore: true` | every stacked section is already a pinned panel — a room inside one is a pin inside a pin (`design-to-liquid/references/theme-features.md` §4) |
| Plain fades | ≤ 50 % of the moving steps; never one 0.6 s fade-up repeated down the page | a fade is the absence of a decision |
| Signature moments | one per page | it only reads as special if nothing else competes |

A light batch in a commerce zone: cards `y: 40–70 → 0`, `opacity 0 → 1`, 1.0–1.2 s `expo.out`, stagger 0.05–0.1, `xo-batch` (dew: `y: 70`, 1.2 s, stagger 0.08) — or the global-settings reveal when the merchant should tune it. Prices, buttons and badges ride their card, never their own step.

## 6. Roles — loud, breather, commerce, still

- **Loud** — one mechanism, given room. Pinned rooms follow the beat grammar (`story-patterns.md` §2); unpinned loud sections (scrubbed drift band, expand on enter, a GL transition in a carousel) still take one mechanism.
- **Breather** — the 2-move head (`motion-recipes.md` §23), then one batch, hover or marquee. Never add a subheading setting just so the head moves more.
- **Commerce** — product grid, collection list, reviews, PDP buy area, cart page and drawer, bundle builder: hover, a light batch, feedback 120–250 ms; a price may pop once on variant change (`back.out(2)`, ~0.4 s) because that motion carries information. Nothing pinned, scrubbed or looping over a price.
- **Still** — announcement bar, header beyond its own sticky state, FAQ beyond the collapse itself, footer unless it is the deliberate closing beat (`motion-recipes.md` §24).

## 7. Merchant reality — plans that survive blocks and swapped images

A design shows one arrangement; a merchant reorders sections, adds blocks and uploads their own photos. A plan that only works with the demo breaks the first week.

- **Block counts vary.** Rooms scale with blocks (`--beats` from `section.blocks.size`, windows computed in Liquid, `max_blocks` capped at what the grammar fits); staggers over big groups use `amount`, so total time does not grow with the count.
- **Images get swapped.** Effects act on the frame, masks, grading or editable `%` hotspots, never on geometry fitted to one photo (`image-effects.md` §1). The plan's "stays still" column names the photo when it sits in a moving frame.
- **Sections get reordered.** A seamless gate between two rooms (`story-patterns.md` §5) only holds while they stay neighbours and share an image setting — on a store page prefer colour floods. A section that is "loud" in the plan should still be acceptable if a merchant drops it right after another loud one: keep its room short and its exit calm.
- **Merchants turn things off.** Every row needs its reduced / off state; heavy signatures may get one "Enable motion" checkbox (`theme-integration.md` §6) — never per-tween settings.
- **Presets differ.** A theme with several presets (`preset-1…N`) shares section markup, so one section's motion serves every preset's brand. Keep the mechanism neutral enough for all of them, or put the brand difference in a setting the preset JSON sets (an effect `select`), not in forked markup.

## 8. Defaults to justify

These appear on almost every generated page. Each needs a reason from the law or the content, or it goes:

| Default | Keep it when | Otherwise |
|---|---|---|
| A lone hero split-text (the headline splits and nothing else in the hero has a role) | the split IS the law, or the headline is the product (a type-led brand) | give the hero's one move to the image, frame or colour, and let the headline rise as lines |
| A bouncing "scroll to explore" chevron | the first screen gives no hint that more follows | crop the next section into the fold, or drop it; a loop past 5 s needs a pause control |
| A logo grid or logo marquee | the logos are real press or stockists the merchant has | real quotes with their source, a rating, or nothing |
| A read-along manifesto paragraph | the sentence is the brand's real claim | a plain 2-move head |

## 9. Worked example — a store home

Brand: a cast-iron cookware maker. Motion law: **heavy things land and stay; only heat rises** — masses settle on `power3.out` with no overshoot, nothing floats or bounces. Signature: section 8, where the pan darkens coat by coat and one number counts the coats.

| # | Section | Role | Mechanism | Trigger | Room | Stays still | Reduced / off |
|---|---|---|---|---|---|---|---|
| 1 | announcement-bar | still | none | — | — | everything | same |
| 2 | header | still | sticky show on scroll-up | state | — | logo, cart count | no transition |
| 3 | hero | loud | a cut-out pan layer lands `y: '-10vh' → 0`, 1.1 s `power3.out`; headline lines rise 0.07 at `-=0.8` | load | — | background image (LCP), button position | pan in place, copy visible |
| 4 | featured-collection | commerce | light batch | batch | — | price, badge, quick add | cards visible |
| 5 | image-with-text (the pour) | loud | expand to full + pour video scrubbed (`story-patterns.md` §4) | pin, scrub 0 | 340vh / 290vh | frame edges after 60 % | poster full-bleed, caption visible |
| 6 | multicolumn | breather | 2-move head + batch | enter, batch | — | icons | visible |
| 7 | collection-list | commerce | hover: image `scale 1.04`, 0.45 s `expo.out` | hover | — | titles | hover colour only |
| 8 | seasoning (signature) | loud | photos cross-fade while `--coat` counts 1 → 7 (`story-patterns.md` §4 one number) | pin, scrub 0.3 | 320vh / 280vh | heading, frame | last photo, "7 coats", copy visible |
| 9 | testimonials | commerce | each quote rises on its slide | parent | — | stars, names | first slide static |
| 10 | featured-product | commerce | feedback only; price pops once on variant change | state | — | gallery, buy buttons | instant swap |
| 11 | recipes | loud | horizontal film strip, photos counter-drift ±8 % (`story-patterns.md` §4) | pin, scrub 0.5 | 340vh / 290vh | card titles, linked prices | stacked column |
| 12 | press quotes | breather | marquee of real quotes, visible pause button | loop | — | sources | paused |
| 13 | image-banner | breather | image drift `y: ±6 %` | scrub 0.6 | — | copy | still image |
| 14 | faq | still | collapse (component default) | state | — | questions | instant |
| 15 | newsletter | breather | 2-move head | enter | — | field, button | visible |
| 16 | footer | still | none | — | — | everything | same |

Check against §5: 3 rooms (5, 8, 11) in 16 sections, never adjacent, each followed by a breather or a calmer commerce section (6, 9, 12); no loud mechanism repeats; commerce zones (4, 7, 9, 10) only batch, hover or give feedback; one signature (8).

## 10. Where the plan lives in this repo

- **Design-provided**: if `design/blueprint-<page>.md` has a `## Choreography Plan` or per-section `Motion:` lines, that is the plan — port it and cite it.
- **Authored here**: show the table to the user before writing markup (user's language, `AskUserQuestion` for the open choices — law, signature, which sections pin). Once approved, hand it to `planner`: the table goes into the session's `.agent-state/PROGRESS.md` entry under **Decisions** (append-only, so it survives sessions) and the page's row in `.agent-state/PLAN.md` notes "motion plan: PROGRESS <date>".
- **In the markup**: each section's `.liquid` carries its row as a one-line comment above the first motion host — `{%- comment -%} Motion: film strip, pin 340vh · still: titles, prices {%- endcomment -%}` — so a later pass does not add a second mechanism.
- Changing a row (a new room, a mechanism moved) re-checks §5 for the whole page.
- After building: the motion review (`theme-integration.md` §9) judges the page against this table.
