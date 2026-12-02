# Showcase studies — what the library team's art-directed sites teach a theme

Read when a page needs a signature moment, a motion law or a pacing model (`choreography.md`). These are condensed studies of the xo-webcomponents team's showcase sites (not distributed with this repo): the numbers and the lesson, not the code. Verify every attribute before use with `mcp__xo-components__get_component("Motion")`; the official demos are `get_component_example("Motion")`, `("Carousel")`, `("ScrollX")` and siblings. Liquid wiring for each technique lives in the reference named under "In this skill".

**Copy their motion, not their label density.** Most showcase sites put a numbered kicker, a mono caption or a "Fig. 01" tag on nearly every section. A Theme Store theme does not: keep the motion, drop the decorative labels, and never add a subheading setting to a section just to give a head something to animate. Lean copy models: isochron, apogee, halcyon.

## Contents

1. Reading these studies
2. The set at a glance
3. dew — botanical skincare (the most theme-like)
4. isochron — watchmaker
5. halcyon — boutique hotel
6. aether — headphones
7. apogee — bouncy trainers
8. sightline — museum
9. vigil — perfume house
10. Techniques that recur

---

## 1. Reading these studies

Each study gives the **motion law** (one rule from what the product does), the **pacing** (sections, pinned rooms, what stays calm), the **signature moment**, the **numbers**, and the **lesson for a theme**. Percentages are positions in a pinned room's scroll range. These are campaign-grade sites: their room counts are a ceiling, not a store budget — the two most store-like homes (dew, vigil) run 4 rooms. Store budgets: `choreography.md` §5.

## 2. The set at a glance

| Site | Type | Sections / rooms | Room heights | Scrub | Signature |
|---|---|---|---|---|---|
| dew | store | 17 / 4 | 300–440vh | 0.6 | bottle turntable in a viewfinder |
| isochron | store | 15 / 7 + one scroll-x | 300–380vh | 0.15–0.4 | cover revealed by a ticking seconds hand |
| halcyon | landing | 15 / 8 | 300–480vh | 0.5–0.6 | the sea roughens, then stills (in-frame GL) |
| aether | store | 17 / 9 | 260–400vh | 0.4–0.5 | a circle of silence grows from a focal point |
| apogee | store | 15 / 7 + one scroll-x | 300–380vh | 0.15–0.4 | the drop test: shoe bounces, letters squash |
| sightline | portfolio | 16 / 9 | 330–960vh | 0.4–0.5 | a CSS-3D corridor walk past paintings |
| vigil | store | 16 / 4 + a sticky stack | 300–720vh | 0.5–0.6 | twelve hours on skin, scroll as clock |

Phone rooms run 10–15 % shorter (dew 440 → 380vh, halcyon 460 → 420vh, aether 360 → 320vh). Every site sets its rooms to `height: auto` under `prefers-reduced-motion: reduce`.

## 3. dew — botanical skincare (the most theme-like)

- **Law**: things condense and settle; nothing snaps.
- **Pacing**: 17 sections, 4 rooms (ingredients 440vh, bottle anatomy 340vh, botanical ring 300vh, gift-set horizontal track 400vh). Manifesto, origin image and farm map scrub in place without pinning. Calm: the product grid (one batch), reviews, the press marquee, the newsletter. The ring and gift-set rooms run back to back — the one place dew breaks "never two rooms in a row", and the study's weakest stretch.
- **Signature — the bottle turntable**: a viewfinder frame grows (`scale 0.86 → 1`), corner brackets lock on, the figure turns `rotateY -28° → 0 → 18°` (with `perspective` in the keyframe), a scan line sweeps the frame, a ruler fills; a pointer host adds ±3° / ±10 px of sway (smooth 0.9). Specs sit in their own grid around the frame and light in turn (opacity 0.22 → 1), never with leader lines aimed at the photo.
- **Numbers**: room 340vh (300vh on phones), scrub 0.6; brackets 0–9 %; scan 6–86 %; four specs 20 points apart, each lit over 6 %. Grid batch: `y: 70`, 1.2 s `expo.out`, stagger 0.08.
- **Lesson**: put the story rooms around a calm commerce core, and build product effects on the frame (brackets, scan, ruler) so a merchant can swap the photo. In this skill: frame-level HUD and the merchant-image rule (`image-effects.md` §1), pointer tilt (`motion-recipes.md` §14), batch grids (§5).

## 4. isochron — watchmaker

- **Law**: nothing glides; everything ticks.
- **Pacing**: 15 sections, 7 rooms plus one `xo-scroll-x` run, with only 23 `xo-motion` hosts — the lowest count in the set. Calm: contents list (hover only), the collection, a masonry finale, the boutiques footer.
- **Signature — the minute**: the cover photo is revealed by a conic mask whose angle is `--sec × 6°`; a load timeline ticks the first 7 seconds on `steps(7)`, the scroll ticks the other 53 on `steps(53)`, and at 60 the plate grows to the viewport. Even the masthead letters tick in (0.16 s each, 0.15 s stagger).
- **Numbers**: cover room 380vh, scrub 0.3; `steps(7)` over 1.05 s at load; plate to full bleed 62–88 % on `power2.inOut`; title lines 84–96 %. Scrubs stay low (0.15–0.4) so ticks land crisp.
- **Lesson**: one rule applied to every section reads as a brand, not as a set of effects. A precision brand's reveals can step (`ease: 'steps(n)'`) instead of fading — a section that floats in on a spring would break the law. In this skill: ease roles (`xo-motion.md` §16), registered numbers as clocks (`story-patterns.md` §4 one number).

## 5. halcyon — boutique hotel

- **Law**: slow light, quick hands — scenes drift, hovers answer in 0.4–0.5 s.
- **Pacing**: 15 sections, 8 rooms, each a different mechanism (shutters, sea, plan to place, a day, a chart, a menu, a dive, an almanac). Calm: the manifesto, rooms (hover), material textures (one in-frame hover each), postcards dealt by a batch, the guestbook carousel, reserve.
- **Signature — the calm**: an in-frame `liquid` effect on the sea photo rises with the scroll, holds, then the sea stills and the title stands on its own waterline. The image stays the hero; the effect is a story beat.
- **Numbers**: room 460vh (420vh on phones), scrub 0.5; GL strength 0 → 1 over 4–20 % (`sine.in`), held to 36 %, back to 0 by 80 % (`sine.inOut`); copy lines enter at 0.02 / 0.38 / 0.6 of the room; title 80–90 %, waterline 81–93 %.
- **Lesson**: a GL effect that resolves to the merchant's untouched photo — reduced motion simply shows the still picture. In this skill: `image-effects.md` §10.

## 6. aether — headphones

- **Law**: noise calms to silence; one true number narrates the room.
- **Pacing**: 17 sections, 9 rooms (too many for a store home — read it for the mechanism, not the count). Calm: the manifesto, the range (cards dissolve to a second photo, quick add), compare, the configurator, press and reviews, the journal.
- **Signature — the quiet**: a circle of silence grows from an editable focal point while `liquid` noise outside calms; one scrubbed variable drives both the clip and a ring; the "quiet" layer is the same upload graded cool in CSS; a dB reading falls 94 → 0.
- **Numbers**: room 360vh (320vh on phones), scrub 0.4; the field holds closed to 10 %, opens to 5 % by 16 %, to 125 % by 76 %; noise calms 12–76 %; dB 94 → 0 over 14–76 %; title 74–86 %, copy 80–92 %.
- **Lesson**: anchor a product effect on a merchant-editable `%` point (a section setting, like an image focal point), never on the pixels of one photo, and let one real number narrate the room. In this skill: `image-effects.md` §10, `story-patterns.md` §4 one number.

## 7. apogee — bouncy trainers

- **Law**: gravity with loss — falls ease in, rebounds ease out, each bounce lower.
- **Pacing**: 15 sections, 7 rooms plus one `xo-scroll-x` run, broken up by hands-on sections (toss the lineup, squeeze the foam, swipe a colour). Exactly one camera move on the page.
- **Signature — the drop test**: scroll drops the shoe onto giant letters; every impact squashes the letters in a wave from the centre (`stagger: { each: 0.009, from: 'center' }`).
- **Numbers**: hero room 380vh (340vh on phones), scrub 0.25; impacts at 20.4 / 46.4 / 70.6 / 85.8 %; rebound heights −103 / −89 / −36 %; letter squash decays `scaleY` 0.56 → 0.68 → 0.8 → 0.92. The ease is set per keyframe (`power2.in` on the way down, `power2.out` on the way up) — that is what makes the bounce physical.
- **Lesson**: physics as voice, spent once. Springs live on stickers, chips and price pops; loud rooms alternate with hands-on sections so the shopper plays instead of watching. A playful brand earns one bouncing hero, not bounce everywhere. In this skill: ease roles and springs (`xo-motion.md` §10, §16).

## 8. sightline — museum

- **Law**: camera grammar on an eye line — every move is a dolly, a head turn or a glide.
- **Pacing**: 16 sections, 9 rooms (330–960vh). Calm: an index with a frameless cursor preview, the collection (in-frame hovers), tabs, membership, visit.
- **Signature — the walk**: a hairline CSS-3D corridor; the camera dollies forward, turns its head to each painting, and the work dissolves to its detail while the camera holds.
- **Numbers**: room 960vh, scrub 0.5; an 18 % beat per painting — about 10 % travel and 8 % hold; head turns ±80° in 4.5 % on `sine.inOut`; the detail dissolve sits inside the hold; each stop creeps 2vh during its hold so the camera never freezes dead.
- **Lesson**: a lookbook or collection walk with one camera move and a strict travel / hold rhythm. The shopper reads during the holds, never during the travel. In this skill: beat grammar (`story-patterns.md` §2), seamless gate (§5).

## 9. vigil — perfume house

- **Law**: scroll is time on skin — the page runs from 19:00 to dawn; the film grain never moves.
- **Pacing**: 16 sections, 4 rooms (hero 300vh, a horizontal night 440vh, the drydown 720vh, a 3D ring of raw materials 400vh) plus a sticky panel stack with no room. Calm: two opposing marquees, scent-finder tabs, a discovery set built with checkboxes and CSS `:has()`, quotes, boutiques, the journal.
- **Signature — the drydown**: twelve hours in one room — three chapter images cross-fade (each settling from `scale 1.14`), a clock follows a non-linear map (each third of the room = 15 min, 3 h, 12 h), a botanical line morphs, an intensity curve draws with a drop of light riding it.
- **Numbers**: room 720vh (640vh on phones), scrub 0.6; chapters hand over at 27–37 % and 60–71 %.
- **Lesson**: a store can carry one long signature room when the room explains the product and the rest of the page stays quiet. A non-linear map from scroll to the product's real timescale is reusable: a fragrance drydown, a skincare routine, a coffee brew. In this skill: pinned steps (`story-patterns.md` §3), sticky stack (§4), `draw` / `morph` (`motion-recipes.md` §17).

## 10. Techniques that recur

- **Frame-level decoration** (dew, vigil): brackets, rulers, scan lines live in the frame's own coordinates; nothing is aimed at the photo, so the merchant can swap it.
- **Editable focal points** (aether): effects anchor on `%` variables a section setting writes.
- **Hold, then move**: every signature room spends most of its range holding a readable state and short windows moving (sightline 8 % hold / 10 % travel; state holds 17–20 %, transitions 4–8 %).
- **Scrub by job**: 0 for video and direct manipulation, 0.15–0.3 for ticks, impacts and counters, 0.4–0.6 for camera moves and GL.
- **Commerce stays calm**: grids batch once, reviews and press barely move, the buy area never pins.
- **Reduced motion**: rooms fall back to `height: auto` with a static stage, and each room's end state is designed to read on its own.
