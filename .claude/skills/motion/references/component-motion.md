# Component motion — hooks the xo-* components expose

Read when a section uses a carousel, marquee, collapse, tabs, scroll-x / -y, counter, range, masonry, dark mode, typing, image comparison or cursor and the motion should be driven by the component instead of sitting beside it — and whenever markup is inserted after page load. Exact attributes: the `xo-components` MCP (`get_component` per tag). Items marked (V1.9.29) need at least that bundle (`theme-integration.md` §1).

## Contents

1. Formula sections — give them a motion role
2. Hooks components expose
3. Per component — what to wire (incl. centre-card-grows carousel, peek rows, PDP media, cursor, sticky)
4. Component defaults — duration and easing
5. DOM inserted after load — `xo:dom:load`, `window.xoGlobal.init`, `[xo-measure]`
6. Pitfalls
7. Gotchas — component edge cases

---

## 1. Formula sections — give them a motion role

Stock themes ship the same kit in its default form: a manifesto paragraph, a stats row, a press-logo marquee, a reviews carousel, journal cards, an FAQ accordion. Build them, but give one per page a motion idea so the page does not read as a template:

| Formula | Reinvent as |
|---|---|
| Stats row (`xo-countto` × 4) | one counter driving an instrument (`--xo-value` pans a photo, sweeps a needle) |
| Press-logo marquee | vertical marquee columns in 3D that stand up on scroll; a curved `xo-svg-marquee` framing a hero |
| Reviews carousel | quote cards fanning in 3D under the finger with `xo-position-vars`; each slide's quote rising by `parent` |
| Journal cards | titles as `xo-carousel-trigger xo-type="hover"` for one large fade carousel whose slides burn in with GL dissolve |
| FAQ / specs | collapse panels whose open content deals in (`parent`) |
| Image grid | masonry that reflows on filter chips |

## 2. Hooks components expose

| Channel | How | Sources |
|---|---|---|
| Parent state | `xo-motion xo-trigger="parent"` inside plays forward when the container turns on, reverses when it turns off | `xo-carousel-slide` (and (V1.9.29) `xo-item` / `[xo-carousel-slide]` in a `xo-carousel-list`), `xo-tabs-pane`, `xo-modal`, `xo-popover`, `xo-toggle`, `xo-scroll-scene-item`; (V1.9.29) `xo-collapse` panel while open, `xo-scroll-x-item` / `-y-item` / `-xy-item` (current chapter) |
| CSS variables written by the component | read with `calc()`, `mod()`, `color-mix()`, counters | `--xo-value` (countto, image-comparison), (V1.9.29) `--xo-slide-offset` / `--xo-carousel-position` / `--xo-carousel-progress` (carousel `xo-position-vars`), `--xo-autoplay-progress` / `--xo-autoplay-progress-raw` (0..100, carousel `xo-progress`), (V1.9.29) `--xo-range-start` / `--xo-range-end`, `--xo-progress` (circle-bar), `--xo-cursor-vx` / `-vy` (cursor), `--xo-marquee-scroll` |
| State attributes | CSS transitions, `:has()`, registered `@property` numbers with a transition | `xo-active` / `xo-prev` / `xo-next` / `xo-center` on slides, `xo-active` on collapse, `xo-dragging` on the carousel list, `html[xo-dark-mode]`, (V1.9.29) `xo-state` on typing |
| Position in a moving track | per-item `xo-motion xo-axis="x" xo-scrub="0" xo-start="left right" xo-end="right left"` | any transform-dragged track (`xo-scroll-carousel`, `xo-carousel`) |
| Public API bridge | component event → `motionEl.timeline.progress(v)` on an `xo-trigger="manual"` host | last resort, needs theme JS |

## 3. Per component — what to wire

**`xo-carousel`** — `xo-position-vars` (V1.9.29) writes `--xo-carousel-position` on the carousel (the fractional index of the slide in the frame's **first slot**, continuous while dragging, seamless across the loop seam) and `--xo-carousel-progress` (position ÷ max, 0..1); each slide gets `--xo-slide-offset` = its index − position (the library CSS computes it from `--xo-slide-index`). So **0 = the first slot of the frame, not the centre**: with `xo-per-view="1"` (incl. the `xo-overflow="visible"` centre rows below) that is the active slide; with N per view the middle slide sits at `(N − 1) / 2` — subtract it. All are registered `<number>`s, 0 rAF when still. Coverflow in plain CSS:

```scss
// xo-per-view="1": the active slide is 0
.xo-reviews__card { transform: rotateY(calc(var(--xo-slide-offset) * -32deg)) translateZ(calc(max(var(--xo-slide-offset), var(--xo-slide-offset) * -1) * -120px)); }
// xo-per-view="3": re-centre first (the middle slide has offset 1)
.xo-reviews__card { --d: calc(var(--xo-slide-offset, 1) - 1);
  transform: perspective(1200px) rotateY(calc(clamp(-1, var(--d), 1) * -38deg)) scale(calc(1 - min(1, max(var(--d), -1 * var(--d))) * 0.18)); }
```
Pose an inner card, never `xo-carousel-slide` itself (the loop moves slides with `translate`).

Keep prev / next inside the `xo-carousel` element. `xo-type="fade"` + `xo-carousel-trigger xo-type="hover"` = hover projector. Autoplay pauses itself on hover, touch, focus inside, off-screen, hidden tab and reduced motion — still add the visible pause control (`theme-integration.md` §3). Frameless capsule strip with lensing edges: `image-effects.md` §8.

**Centre card bigger, growing with the drag** (V1.9.29, `carousel.html` §10b) — the centre card is 1.54× the side cards and its size follows the finger mid-drag while gaps stay equal. Build every card at the big size (sharp image), shrink with `transform` from `--xo-slide-offset`, shift side cards by half the extra width; `xo-per-view="1"` + `xo-overflow="visible"` (the frame is one small card wide, the rest overflow); `xo-carousel-trigger` so a click on a side card goes to it (lives in `xo-extras.lazy.min.js`):

```liquid
<div class="xo-centre" style="overflow-x: clip">
  <xo-carousel class="xo-centre__rail" xo-position-vars xo-loop xo-overflow="visible" xo-per-view="1" xo-gap="28" xo-speed="550"
               xo-breakpoints="{ 575: { gap: 12 }, 991: { gap: 20 } }" aria-label="{{ section.settings.heading | escape }}">
    <xo-carousel-inner><xo-carousel-list>
      {%- for block in section.blocks -%}
        <xo-carousel-slide {{ block.shopify_attributes }}>
          <xo-carousel-trigger class="xo-centre__card" xo-index="{{ forloop.index0 }}" xo-carousel-selector=".xo-centre__rail">
            {% render 'image', image: block.settings.image, aspect_ratio: 'none' %}
            <{{ motion_tag }} class="xo-centre__quote" xo-trigger="parent">
              <p class="rte" xo-motion-preset="text-rise-lines">{{ block.settings.quote }}</p>
            </{{ motion_tag }}>
          </xo-carousel-trigger>
        </xo-carousel-slide>
      {%- endfor -%}
    </xo-carousel-list></xo-carousel-inner>
    <xo-carousel-prev><button type="button" aria-label="{{ 'sections.slideshow.previous_slideshow' | t }}">…</button></xo-carousel-prev>
    <xo-carousel-next><button type="button" aria-label="{{ 'sections.slideshow.next_slideshow' | t }}">…</button></xo-carousel-next>
  </xo-carousel>
</div>
```
```scss
.xo-centre__rail { --w: clamp(16rem, 14.5vw, 30rem); --k: 1.54; width: var(--w); margin-inline: auto; }
.xo-centre__rail xo-carousel-slide { --o: 1; }
.xo-centre__rail xo-carousel-slide:first-child { --o: 0; }               // before JS: the first slide is the big one
.xo-centre__rail[xo-initialized] xo-carousel-slide { --o: var(--xo-slide-offset); }
.xo-centre__card {
  --d: max(var(--o), -1 * var(--o));                                      // |o|
  --t: max(0, 1 - var(--d));                                              // 1 at the centre, 0 from the neighbours out
  position: relative; display: block; aspect-ratio: 5 / 6; overflow: hidden;
  width: calc(var(--k) * 100%);                                           // built at the big size
  margin-inline-start: calc((1 - var(--k)) * 50%);
  transform: translateX(calc(clamp(-1, var(--o), 1) * (var(--k) - 1) * var(--w) / 2))   // keeps the gaps equal
             scale(calc((1 + (var(--k) - 1) * var(--t)) / var(--k)));
}
.xo-centre__rail xo-carousel-slide:not([xo-active]) .xo-centre__card { cursor: pointer; }
.xo-centre__quote { opacity: var(--t); }                                  // copy only on the centre card
@include media('<lg') { .xo-centre__rail { --w: 22vw; } }
@include media('<sm') { .xo-centre__rail { --w: 38vw; } }               // centre card + one peeking each side
```

Transform only, no reflow. The per-slide `parent` host plays the quote when the slide turns `xo-visible`; `xo-visible` follows `xo-per-view` (slides inside the frame), not `xo-overflow`, so with `xo-per-view="1"` only the active slide plays even though the neighbours are drawn. Fade the copy of the drawn neighbours from `--t` as above so text reads only on the centre card. Do not set `translate` on `xo-carousel-slide` itself (the loop uses it).

**`xo-scroll-carousel`** — toss with momentum; per-item axis scrub (§2) poses each card by its position. No snap after a toss — cards must look fine between positions.

**`xo-scroll-x` / `xo-scroll-y`** — the current chapter item gets `xo-active` (V1.9.29), a `parent` source: `<xo-scroll-x-item><xo-motion xo-trigger="parent" xo-motion-from="{ opacity: 0, y: 40 }">…</xo-motion></xo-scroll-x-item>`. No attributes on the host; height = N × 110vh.

**`xo-marquee`** — never inside a `velocity` host (skew / lean reads as broken). It does answer the scroll without skew through built-ins: `xo-scroll-enabled` writes `--xo-marquee-scroll`, an offset of one viewport height × `xo-scroll-speed` (default 1) across the band's pass, reversing when the shopper scrolls back; `xo-auto-run="false"` makes the band scroll-only (no autoplay, so no pause control needed); two bands in `<xo-marquee-scroll-transform>` wrappers rotated ±4° with opposite `xo-direction` cross like tape. `xo-speed` default 6; `xo-direction` `ltr` / `rtl` / `ttb` / `btt`. Roles: knockout type mask over a photo, vertical image columns in 3D, a ticker inside a scene. Wrap it in `overflow: clip`; a vertical marquee needs a definite height. It pauses itself off-screen and on hidden tabs (`xo-paused`), has `xo-pause-on-hover`, but no reduced-motion stop and no pause API — the theme pause control and reduced-motion rule: `motion-recipes.md` §7.

**`xo-collapse`** — (V1.9.29) `parent` source while open: the open panel's content staggers in and reverses on close; keep it ≤ 400 ms (`motion-recipes.md` §9).

**`xo-tabs`** — each pane's `xo-motion xo-trigger="parent"` reveals its content; for a pane-to-pane wipe keep panes visible (override the component's hiding) and animate `clipPath: circle()` or `--xo-gl` 0 → 1 on the incoming pane, with a trailing hold step keeping the outgoing one underneath.

**`xo-countto`** — counts on scroll-in, keeps the decimals of `xo-to`; `--xo-value` drives a visual (`calc(var(--xo-value) / 100 * 1turn)` for a needle, `mod()` for drum digits).

**`xo-range`** — (V1.9.29) `xo-vars-target=".xo-scene"` writes `--xo-range-start` / `--xo-range-end` (0..1) on the scene (a sibling — the range clears its own children); `xo-single` for one thumb. A physical dial: a size picker scaling a product, an aperture window. Lives in `xo-collection.lazy.min.js`.

**`xo-circle-bar`** — `--xo-progress` 0..1; changing `xo-value` tweens.

**`xo-typing`** — (V1.9.29) `xo-once` (type once, stop on the last line), `xo-trigger="scroll" | "parent" | "manual"` (none = start on mount), `xo-cursor-blink`, `xo:typing:complete`, `xo-state`. Reduced motion + `xo-once` shows the last line at once.

**`xo-dark-mode`** — a registered `--night` number with a 1–1.4 s transition switched by `html[xo-dark-mode]` drives grade, sky, icons and copy; (V1.9.29) `xo-view-transition="400"` reveals the new scheme as a circle from the toggle. One instance per page.

**`xo-masonry`** — filter chips: (V1.9.29) `xo-hidden` on items or `--xo-masonry-item-display: none` from `:has()`; the other tiles glide. Reserve the wall height on a wrapper (it grows late and shifts pinned rooms below).

**`xo-image-comparison`** — `--xo-value` (0..100) drives more than the split: a day / night grade, a label crossfade.

**`xo-popover`** — `xo-group` morphs one popover between hotspots placed by `%` block settings.

**Cursor** — a customized built-in, so the markup is `<div is="xo-cursor">`, never an `<xo-cursor>` tag (on `li` / `a` it never upgrades; Safari needs `xo-ce-polyfill.lazy.min.js`). Contextual labels, drag state, split prev / next zones, velocity lean, GL bend preview, image trail (`image-effects.md` §4). Desktop only; lives in `xo-extras.lazy.min.js`.

```liquid
<div is="xo-cursor" class="xo-look__zone" xo-name="look-{{ section.id }}" xo-mobile-disabled>
  <xo-cursor-item class="xo-look__cursor" xo-name="look-{{ section.id }}" aria-hidden="true">
    <span class="xo-look__cursor-in">{{ 'products.product.view' | t }}</span>
  </xo-cursor-item>
  …cards, links…
</div>
```
```scss
.xo-look__cursor-in { display: grid; place-items: center; width: 8rem; height: 8rem; border-radius: 50%;
  transform: scale(0.18); transition: transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1); }          // the item owns translate; the child moves
.xo-look__cursor[xo-is-hovering-button] .xo-look__cursor-in { transform: scale(1); }           // label over a / button
.xo-look__zone:has(xo-carousel-list[xo-dragging]) .xo-look__cursor-in { transform: scale(0.8); }
@media (hover: none) { .xo-look__cursor { display: none; } }
```
- Split prev / next halves: `xo-name="['prev','next']"` (single quotes inside; the double-quoted JSON form throws a selector error), one item each, transparent `xo-carousel-prev` / `-next` stretched over each half.
- Velocity lean: `xo-velocity xo-lerp-ease="0.12"` on the zone, `rotate: calc(clamp(-12, var(--xo-cursor-vx, 0) * 0.5, 12) * 1deg)` on the child. `xo-trail` + `img[xo-cursor-trail]` = image trail.
- The item is `position: fixed`: a transformed ancestor (an entrance step on the section) makes it drift — add `xo-absolute`, or keep steps off the zone's ancestors. Nested zones: the outer item comes first in the DOM.

**`xo-magnetic`** — one-tag radius pull for CTAs and large chips; not on every button. Keyframed pull: `motion-recipes.md` §14.

**`xo-sticky`** — the header keeps the defaults (`xo-placement="top"`, `xo-direction="up"` = shows on scroll-up). Elsewhere: `xo-placement="bottom"` for a mobile buy bar with `<xo-sticky-space xo-placement="bottom">` reserving its height, `xo-direction="down"` to stay stuck, `<xo-sticky-hidden xo-name="…">` to hide the bar while the real buy buttons are in view, `window.xoSticky.getStickyHeight('top')` to offset a sticky PDP column.

**`xo-scroll-x` / `xo-scroll-y`** — no reduced-motion handling of their own (unlike `xo-animate`): ship the un-pin block in `story-patterns.md` §6.

**Overlays** — `xo-modal` drawers / sheets / quick view, `xo-popover` mega-menu, `xo-magic-move`, smart-zoom lightbox: `overlays.md`. There is no `<xo-drawer>` tag — a drawer is `xo-modal` + `xo-placement` + `xo-animate`.

**Collection carousel rows** (`get_component_example("Carousel")`, peek / centre / sync sections):
- Peek row: `xo-per-view="3.4" xo-overflow="visible"` inside a wrapper with `overflow-x: clip`; slides outside the frame dimmed by their own parent timeline — `<xo-carousel-slide><{{ motion_tag }} xo-trigger="parent" xo-defaults="{ duration: 0.4, ease: 'power2.out' }"><a class="xo-row__card" href="{{ product.url }}" xo-motion-from="{ opacity: 0.35 }">…</a></{{ motion_tag }}></xo-carousel-slide>`. The dimming follows the carousel, not the scroll.
- Centre lift: odd `xo-per-view` sets `[xo-center]` on the middle slide — `.xo-row__media { transform: scale(0.86); opacity: 0.45; transition: transform 0.7s cubic-bezier(0.2, 0.8, 0.2, 1), opacity 0.7s; }` and `xo-carousel-slide[xo-center] .xo-row__media { transform: none; opacity: 1; }`.
- Synced lookbook: carousels sharing one `xo-sync-id` (image rail with autoplay, a `xo-vertical xo-dragable="false"` number column, a `xo-type="fade"` copy column whose slides rise by `parent`). Autoplay → pause control.
- The row is a commerce zone: the card's price and quick add ride the card, never their own step (`choreography.md` §6).

**PDP media** — vertical thumbs that turn horizontal on phones: `<xo-carousel-thumbnail xo-vertical xo-per-view="5" xo-breakpoints="{ 767: { vertical: false } }">`; swatch → slide with an external `xo-carousel-trigger` (always set `xo-carousel-selector`); zoom lens `xo-image-zoom` (hide its layer while `xo-carousel-list[xo-dragging]`); lightbox `overlays.md` §6; variant photo swap as a circle from the swatch with `<xo-product-will-change … xo-view-transition>`. Slide change stays at the 200 ms feedback default; never a Ken Burns or a from-step on the first PDP image (it is the LCP). Scroll-synced gallery: `motion-recipes.md` §22.

## 4. Component defaults — duration and easing

Component `xo-easing` takes the legacy names (`easeOutQuad`, `decay`, `spring`, `linear`… — `motion-migration.md` §4), not xo-motion ease names. Checked against the V1.9.29 runtime defaults.

| Component | Default | Change with | Timing band |
|---|---|---|---|
| `xo-carousel` slide change | 200 ms `easeOutQuad` | `xo-speed`, `xo-easing` | feedback when the shopper drives it; autoplay transitions are ambient (`xo-type="fade"` ~600, mask types 1000–1400 with `xo-easing="linear"`) |
| `xo-modal` (drawer, sheet, dialog) | 300 ms `decay`, `xo-animate="smart-fade-zoom"` | `xo-duration`, `xo-easing`, `xo-animate`, `xo-breakpoints` | widget open ≤ 400 ms |
| `xo-popover` | 300 ms `decay`, `fade-up`, hover close delay 200 ms | same | ≤ 300 ms |
| `xo-collapse` | 300 ms `decay` | `xo-duration`, `xo-easing` | ≤ 400 ms |
| `xo-tabs-active` indicator | 200 ms | `xo-duration` | ≤ 250 ms; panes swap instantly |
| `xo-magic-move` | 400 ms `cubic-bezier(0.4, 0, 0.2, 1)`, close delay 100 | `xo-duration`, `xo-easing`, `xo-close-delay` | a geometry glide; 300–400 |
| `xo-cart-fly` | 1000 ms `ease` | `xo-speed`, `xo-easing`, `xo-landing` | one flight per add |

`decay` is front-loaded (about 70 % of the distance in the first 30 % of the time), so a 300 ms open reads as a ~100 ms answer: leave these defaults for every brand. A calm brand slows the ambient layer (drift, autoplay, Ken Burns), never a drawer. The library demos animate overlay content at the 0.8 s xo-motion default — too slow for a store; set `xo-defaults` on those hosts (`overlays.md` §2).

## 5. DOM inserted after load — `xo:dom:load`, `window.xoGlobal.init`, `[xo-measure]`

Custom elements (including `<xo-motion>`) initialise themselves whenever they are connected. What does not re-run by itself are the library's page-level jobs: hover levels (`xo-hover-level` / `xo-effect-level`), `[xo-measure]` registration, anchor rewrites, YouTube `enablejsapi`.

- **Theme Editor**: on `shopify:section:load` the library re-runs them inside that section — only when `Shopify.designMode` is true.
- **Live storefront** (AJAX section rendering, quick view, cart drawer markup, infinite scroll, the theme-settings panel swapping a header): after inserting, fire a bubbling event on the new subtree or call the init directly (V1.9.29); both are safe to repeat on the same DOM:
  ```js
  newEl.dispatchEvent(new CustomEvent('xo:dom:load', { bubbles: true }));
  // or
  window.xoGlobal.init(newEl);
  ```
- Theme scripts that only re-initialise inside `if (Shopify.designMode)` will not re-init swapped markup on the live store — have them also listen to `xo:dom:load` (re-init within `event.target`).
- Motion inside the fragment needs its own `<xo-motion>` host — steps are collected at mount, so products appended into an existing host are not animated.
- (V1.9.29) `[xo-measure]` writes `--xo-top` / `--xo-left` / `--xo-width` / `--xo-height` / `--xo-current-left` (relative to the nearest `[xo-measure-parent-selector]` match, else the page) and re-measures itself on element or parent resize, window resize, `load`, `document.fonts.ready`, pointer over and click; removed elements stop being watched — no hand-written resize listener.

## 6. Pitfalls

- A component in its default role is not a motion signature — one component per page should drive or host choreography.
- A carousel inside a grid cell needs `min-width: 0` on the cell.
- A modal's `parent` timeline starts when the open animation **starts** (`xo-active`) — content arrives while the panel slides. `xo-animate-ready` on the `xo-modal` makes it wait for `xo-animate-active` instead (~300 ms after open); use it only for a shared-element showpiece, never for cart, quick view, filters or menus (`overlays.md` §2).
- `xo-split="chars"` breaks a parent's `background-clip: text` gradient.
- `xo-carousel-trigger`, `xo-carousel-bullet`, `xo-scroll-x`, `xo-scroll-scene`, `xo-cursor`, `xo-magnetic` need `xo-extras.lazy.min.js`; `xo-range` needs `xo-collection.lazy.min.js`.

## 7. Gotchas — component edge cases

One line each: symptom → fix.

- **Swatch drives the wrong carousel** → `xo-carousel-trigger` without `xo-carousel-selector` resolves to the first carousel in the document; always set it (`[xo-name='pdp-{{ section.id }}']`).
- **Every visible slide plays its parent timeline** with `xo-per-view` > 1 (all are `xo-visible`) → animate the row as a block, or accept the group entrance.
- **Slide jumps or doubles while looping** → never set `translate` on `xo-carousel-slide`; pose an inner element.
- **Idle rAF never reaches 0** → `xo-progress` and circle-bar bullets run every frame while the carousel is visible, as does an open toast and a looping `xo-typing`; one autoplay timer per viewport, `xo-once` on typing.
- **Tab indicator will not slide vertically** → `xo-tabs-active` only moves horizontally; a vertical rail needs a magic-move pill (`overlays.md` §5).
- **Entrance on a marquee does nothing** → `xo-marquee` forces `transform: translate3d(var(--xo-marquee-scroll), 0, 0) !important` on itself; put steps on a wrapper.
- **Page scrolls sideways on mobile** → the marquee does not clip its own overflow; wrap it in `overflow: clip`.
- **Pause button undoes itself** → the marquee sets and clears `xo-paused` on its own; drive a wrapper state (`[data-paused] xo-marquee-item { animation-play-state: paused !important; }`).
- **`5.0` shows as `5`** → `xo-countto` drops trailing zeros and has no thousands separator; use a registered `<number>` + CSS counter, keep the real value in text.
- **Video downloads at load and ignores reduced motion** → `xo-intersection-video` only plays `<video autoplay>`; for scroll-driven video use `videoTime` on an xo-motion step.
- **`xo-scroll-scene xo-mobile-disabled` throws** → it reads `window.Shopify.designMode` unguarded. On a real storefront and in the Theme Editor `window.Shopify` exists, so it only bites outside Shopify (the `design/` HTML preview, a static test page) — stub `window.Shopify = window.Shopify || {};` there, never in the theme.
- **Scene item content ignores `top` / `inset`** → `xo-scroll-scene-item` is forced to `inset: 0`; position content with a child.
- **State selector matches inactive items** → `xo-active` can be `"false"`; write `[xo-active]:not([xo-active='false'])`.
- **Inner scroller hijacked** → never `xo-scroll-y` for a drawer or panel that scrolls; `overflow-y: auto; overscroll-behavior: contain`.
- **Ripple does nothing on phones** → GL `ripple` drops rings only from a real pointer; never the only feedback.
- **`label[for]` swatch styles break** → `xo-product-variants` prefixes input ids with the product id; style from `:has(input:checked)`.
- **Component vanished from a table** → custom elements between `<thead>` and `<tbody>` are hoisted out by the HTML parser; keep them inside cells.
- **Quick view never opens, trigger stuck in `xo-loading`, console `Invalid URL`** → the runtime calls `new URL(xo-product-url)` with no base before its try, so a relative URL throws; pass an absolute one (`overlays.md` §7). Library bug — report upstream.
- **Cursor or cart-fly drifts** → a transformed ancestor (an entrance step, an open modal) is their containing block; place them outside, or `xo-absolute` on the cursor.
