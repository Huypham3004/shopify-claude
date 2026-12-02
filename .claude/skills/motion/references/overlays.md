# Overlays — cart drawer, menu drawer, filter drawer, bottom sheet, quick view, mega-menu, lightbox

Read when a section or snippet opens something over the page. Exact attributes: `mcp__xo-components__get_component("Modal" | "Popover" | "MagicMove" | "Gallery")`; demos: `get_component_example("<Name>")`. Component default timings: `component-motion.md` §4. Checked against the V1.9.29 runtime.

**Extend before you build.** A theme in this family usually ships its overlays already — the cart drawer (`cart-mini`), the hamburger menu (`menu-hamburger`), the quick-view group (`groups/overlay/quick-view`), the shared `modal-content` snippet, the search drawer, popups. Grep first (`grep -rln "<xo-modal" src/`); change placement, animation and content motion through their settings and SCSS; editing a shared snippet's markup ripples theme-wide — ask first.

## Contents

1. Which overlay, which component
2. `xo-modal` — placement × animate, timing, content motion
3. Drag to close — `xo-modal-pan`
4. Backdrop and the responsive sheet (`xo-breakpoints`)
5. Popover mega-menu — hover, `xo-popover-boundary`, `xo-group` morph
6. Magic-move — submenus, peek, segmented control
7. Quick view — the absolute-URL rule
8. Smart-zoom lightbox
9. Accessibility and reduced motion
10. Gotchas

---

## 1. Which overlay, which component

An overlay answers a click or a hover, so it must feel instant and get out of the way. Its motion says where the panel lives (an edge, the trigger, the centre) and how to send it back (drag it to that edge, Esc, the backdrop). There is no `<xo-drawer>` tag: every drawer and sheet is an `xo-modal` with a placement and an animation.

| Need | Component + attributes | Motion idea |
|---|---|---|
| Cart drawer | `xo-modal xo-placement="top-right" xo-animate="slide-left"` + `xo-modal-pan xo-vertical xo-intentional-axis` | slides in from its edge, drags back to it |
| Menu drawer (with sub-levels) | `xo-placement="top-left" xo-animate="slide-right"`; each sub-level a nested `xo-modal` with the same pair and `xo-backdrop-color="transparent"` | levels stack sideways; back = an `xo-modal-trigger` of the sub-level |
| Search bar | `xo-placement="top-center" xo-animate="slide-down"` | drops from the top edge |
| Bottom sheet (quick add, size picker, share on phones) | `xo-placement="bottom-center" xo-animate="slide-up"` + `xo-modal-pan` on the handle | rises from the bottom, pulls down to close |
| Filters: inline on desktop, drawer on tablet, sheet on phone | one `xo-modal` with `xo-disabled` + `xo-breakpoints` (§4) | same markup, three forms |
| Dialog (newsletter, size guide) | `xo-modal` centred, default `smart-fade-zoom` or `fade-up` | grows from the button that opened it |
| Quick view | `xo-product-quick-view-trigger` + one `xo-modal xo-name="quick-view"` with `fade-up`, a sheet on phones (§4, §7) | — |
| Lightbox | `xo-modal xo-animate="smart-zoom"` + `xo-modal-trigger xo-sync`; many images → `xo-gallery` (§8) | the thumbnail itself flies up |
| Desktop mega-menu | `xo-popover xo-type="hover"` in an `xo-popover-boundary`, `xo-group` morph (§5), or one `xo-magic-move` block (§6) | one panel that glides between menus instead of blinking |

## 2. `xo-modal` — placement × animate, timing, content motion

| Form | `xo-placement` | `xo-animate` |
|---|---|---|
| Right drawer | `top-right` | `slide-left` |
| Left drawer | `top-left` | `slide-right` |
| Bottom sheet | `bottom-center` | `slide-up` |
| Top bar | `top-center` | `slide-down` |
| Dialog | `center` (default) | `smart-fade-zoom` (default), `smart-zoom`, `zoom`, `fade`, `fade-up` / `-down` / `-left` / `-right`, `none` |

- `slide-*` travel from the screen edge at full opacity; `fade-*` travel while fading; `smart-*` grow from the trigger's rect (centre placement; opened from JS there is no rect and it falls back to `zoom`).
- Always write `xo-animate` on a non-centre placement: without it a drawer falls back to `smart-fade-zoom` (a zoom from the button), and older builds threw.
- Timing: 300 ms `decay` (`xo-duration`, `xo-easing`). Keep it for every brand — `decay` front-loads the travel, so it reads as an immediate answer. Closing mid-open continues from the on-screen position.
- `window.xoModal.open(name)` / `close(name)` / `toggle(name)`; the open modal carries `[xo-active]`; an `xo-modal-trigger` without `xo-name` inside the modal closes it.

**Content motion.** A `xo-trigger="parent"` host inside turns on when the open animation **starts** (`xo-active` is set at open start), so content arrives while the panel slides and is usable inside ~400 ms:

```liquid
<xo-modal xo-name="cart-drawer" xo-portal xo-placement="top-right" xo-animate="slide-left" xo-backdrop-color="rgb(0 0 0 / 0.4)">
  <div class="xo-drawer" role="dialog" aria-modal="true" aria-labelledby="cart-drawer-title">
    <xo-modal-pan class="xo-drawer__pan" xo-vertical xo-intentional-axis>
      <header class="xo-drawer__head">
        <h2 id="cart-drawer-title">{{ 'sections.cart.title' | t }}</h2>
        <xo-modal-trigger class="xo-drawer__close-wrap"><button class="xo-drawer__close" type="button" aria-label="{{ 'accessibility.close' | t }}">…</button></xo-modal-trigger>
      </header>
      <{{ motion_tag }} class="xo-drawer__body" xo-trigger="parent" xo-defaults="{ duration: 0.4, ease: 'quart.out' }">
        <ul class="xo-drawer__items" xo-motion-targets=".xo-drawer__item" xo-motion-from="{ y: 14, opacity: 0, stagger: { amount: 0.15 } }">
          {%- for item in cart.items -%}<li class="xo-drawer__item">…</li>{%- endfor -%}
        </ul>
        <div class="xo-drawer__foot" xo-motion-preset="fade-up" xo-motion-preset-strength="0.3" xo-motion-at="0">…subtotal, checkout…</div>
      </{{ motion_tag }}>
    </xo-modal-pan>
  </div>
</xo-modal>
```
- Budget: checkout, price and items start at 0; steps 0.3–0.45 s; stagger by `amount` ≤ 0.2 s; travel 8–16 px; no blur. The library demos animate overlay content at the 0.8 s default — too slow for a store; always set `xo-defaults`.
- Cart lines re-rendered by AJAX (Section Rendering API) arrive after mount: replace the whole host with the fragment (it carries its own `<{{ motion_tag }}>`) and fire `xo:dom:load` (`component-motion.md` §5); appending lines into the old host animates nothing.
- `xo-animate-ready` on the `xo-modal` makes the parent wait for `xo-animate-active` (~300 ms after the open). Use it only for a shared-element showpiece (a `smart-zoom` editorial modal whose title splits after the image lands), never for cart, quick view, filters or menus.
- Never make an element that contains the modal an xo-motion step — a kept transform traps `position: fixed`. `xo-portal` moves the modal to the body; keep it on drawers rendered inside animated sections.
- Translation keys above are examples — use the theme's own (`grep -r '"close"' src/locales`).

## 3. Drag to close — `xo-modal-pan`

Wrap the draggable part. The dismiss direction comes from where the content sits: a bottom sheet drags down, a side drawer toward its edge, a top bar up; the opposite direction only rubber-bands. The backdrop fades with the drag.

```liquid
<xo-modal xo-name="quick-add-{{ product.id }}" xo-placement="bottom-center" xo-animate="slide-up">
  <div class="xo-sheet" role="dialog" aria-modal="true" aria-labelledby="qa-title-{{ product.id }}">
    <xo-modal-pan class="xo-sheet__grab" aria-hidden="true"><span></span></xo-modal-pan>  {%- comment -%} handle only: the body scrolls vertically {%- endcomment -%}
    <div class="xo-sheet__body">…</div>
  </div>
</xo-modal>
```
- Closes past min(1/3 of the modal box, 1/2 of the content) or on a flick toward the dismiss edge; a flick back springs it home.
- `xo-vertical` is a legacy name: it makes the drag **horizontal** (for side drawers, which stand vertically).
- `xo-intentional-axis` + `xo-threshold="1.5"` (a dominance ratio, default 1.5): the panel only follows when the drag axis clearly wins, so chip rows, sliders and diagonal scrolls inside keep working. Use it on filter sheets and drawers with horizontal rows.
- **Wrap only the handle when the body scrolls on the same axis** as the dismiss drag (a long sheet: vertical body, vertical dismiss) — otherwise the inner scroll and the drag fight. Wrap the whole content when it does not (a side drawer with a vertical list and horizontal dismiss).
- The click right after a drag is swallowed (links inside stay safe). Keep the close button and Esc; the drag is never the only way out.

## 4. Backdrop and the responsive sheet (`xo-breakpoints`)

- `xo-backdrop-color="rgb(20 16 12 / 0.45)"` tints, `xo-backdrop-blur="6"` blurs (px). Blur repaints the whole screen while the backdrop fades — one dialog or sheet at a time, 6–12 px, dropped if the motion review shows long frames; a lightbox reads better on a near-opaque colour (`/ 0.92`) with no blur.
- `xo-backdrop-disabled`, `xo-backdrop-close-disabled`, `xo-esc-close-disabled` (age gate only — everything else must close on Esc), `xo-scroll-disabled="false"` keeps the page scrollable.
- Close cursor on the backdrop (desktop): one `<template xo-modal-backdrop-cursor><span class="xo-backdrop-cursor">{{ 'accessibility.close' | t }}</span></template>` per page.
- **Responsive sheet** — one modal that is inline on desktop, a drawer on tablet and a sheet on phones (`get_component_example("Modal")`, responsive section):
  ```liquid
  <xo-modal-trigger xo-name="filters-{{ section.id }}" class="xo-plp__filters-trigger"><button type="button">{{ 'products.facets.filter_button' | t }}</button></xo-modal-trigger>
  <xo-modal xo-name="filters-{{ section.id }}" xo-disabled xo-portal="false" xo-backdrop-disabled
            xo-placement="top-left" xo-animate="slide-right"
            xo-breakpoints="{ 575: { disabled: false, backdropDisabled: false, placement: 'bottom-center', animate: 'slide-up' }, 991: { disabled: false, backdropDisabled: false } }">
    <div class="xo-plp__filters">…</div>
  </xo-modal>
  ```
  Keys are max-widths and each range stands alone (≤ 575, then 576–991), so repeat `disabled: false` per range. A disabled modal pairs with `xo-portal="false"` + `xo-backdrop-disabled` so the inline form stays in the layout; hide the trigger on desktop with `@include media('>lg')` (or `d:none@lg` in xo-css). Quick view: `xo-animate="fade-up" xo-breakpoints="{ 767: { placement: 'bottom-center', animate: 'slide-up' } }"`.

## 5. Popover mega-menu — hover, `xo-popover-boundary`, `xo-group` morph

```liquid
<div class="xo-header__shell" xo-popover-boundary>   {%- comment -%} tall enough for the open panel: it clamps both axes {%- endcomment -%}
  <nav class="xo-header__nav" aria-label="{{ section.settings.menu.title | escape }}">
    {%- for link in section.settings.menu.links -%}
      {%- if link.links != blank -%}
        <xo-popover-trigger xo-name="mega-{{ section.id }}-{{ forloop.index }}" xo-type="hover">
          <button class="xo-header__link" type="button">{{ link.title | escape }}</button>
        </xo-popover-trigger>
        <xo-popover xo-name="mega-{{ section.id }}-{{ forloop.index }}" xo-group="nav-{{ section.id }}" xo-placement="bottom-left" xo-offset="16" xo-portal>
          <div class="xo-mega">   {%- comment -%} paint the panel here, not on xo-popover {%- endcomment -%}
            <{{ motion_tag }} xo-trigger="parent" xo-defaults="{ duration: 0.4, ease: 'quart.out' }">
              <div class="xo-mega__cols" xo-motion-targets=".xo-mega__col" xo-motion-from="{ y: 14, opacity: 0, stagger: 0.06 }">…</div>
              <div class="xo-mega__cards" xo-motion-targets=".xo-mega__card" xo-motion-from="{ y: 18, opacity: 0, stagger: 0.08 }" xo-motion-at="<0.1">…</div>
            </{{ motion_tag }}>
          </div>
        </xo-popover>
      {%- else -%}
        <a class="xo-header__link" href="{{ link.url }}">{{ link.title | escape }}</a>
      {%- endif -%}
    {%- endfor -%}
  </nav>
</div>
```
- Built-in hover behaviour: trigger + panel form one hover area across the `xo-offset` gap; 200 ms close grace (`xo-close-delay`); a safe triangle so a diagonal move toward the panel does not switch menus; touch → tap toggles; Enter / Space toggle, Esc closes; opening by hover neither moves focus nor traps Tab.
- Without `xo-group`, sibling hover popovers switch instantly. With one shared `xo-group` value, a single panel glides and resizes from menu to menu while A's content fades out (120 ms) and B's fades in (200 ms after 60 ms), on the incoming popover's duration (300 ms `decay`). Reduced motion: instant swap.
- Paint background, radius and shadow on a child of `xo-popover`: if `xo-popover` itself is painted, the incoming content appears without its fade and the shadow is clipped mid-morph. `backdrop-filter` is not carried across the morph.
- `xo-popover-boundary` clamps the panel inside the ancestor on both axes — put it on a wrapper tall enough for the open panel, or the panel is squashed against the header.
- Budget: popover open ≤ 300 ms; columns stagger 0.06, cards start `<0.1` after them with 0.08 — the panel settles in ≈ 0.6 s.
- The header is a section group shared by every page: changing its markup ripples everywhere — ask first.

## 6. Magic-move — submenus, peek, segmented control

`<xo-magic-move>` drives every panel of a group to the same frame while cross-fading, keeping inner content at its natural size, so the eye reads one object travelling. Hover and focus open a panel; Esc and focus leaving close it. Defaults 400 ms `cubic-bezier(0.4, 0, 0.2, 1)`, close delay 100 ms; use 300–400 (the library's nav demo uses 380).

```liquid
<xo-magic-move class="xo-nav" xo-item=".xo-nav__list > li" xo-content=".xo-nav__panel" xo-inner=".xo-nav__panel-inner" xo-duration="380" xo-close-delay="150">
  <ul class="xo-nav__list">…<li><a class="xo-nav__link" href="{{ link.url }}">{{ link.title | escape }}</a><div class="xo-nav__panel"><div class="xo-nav__panel-inner">…</div></div></li>…</ul>
</xo-magic-move>
```
```scss
.xo-nav__list > li { position: relative; }
.xo-nav__panel { position: absolute; top: 100%; left: 0; opacity: 0; visibility: hidden; pointer-events: none;   // never display: none
  background: color(background); transition: opacity 0.25s ease, visibility 0.25s ease; }                         // list properties, never transition: all
.xo-nav__panel[xo-active]:not([xo-active='false']) { opacity: 1; visibility: visible; pointer-events: auto; }
.xo-nav__panel[xo-morph] { overflow: hidden; }
.xo-nav__panel[xo-morph='out'] { box-shadow: none; }                                                             // two stacked shadows add up
@media (prefers-reduced-motion: reduce) { .xo-nav, .xo-nav * { transition-duration: 0s !important; transition-delay: 0s !important; } } // no built-in reduced motion
```
- Item selectors are strict (`.xo-nav__list > li`) so nested lists are not items.
- Other uses: a quick-view peek panel spilling past a product card (desktop hover only; the card link and the real quick-view trigger stay the way to buy), a swatch preview card, a segmented control / pill nav (needs a few lines of theme JS to keep the pill on the chosen item — ask first).
- Popover vs magic-move: popover = one panel per menu with portal, click / hover / touch and full keyboard handling — the default for a store header; magic-move = a lighter single block inside the nav list, hover and focus only.

## 7. Quick view — the absolute-URL rule

The trigger fetches the product's quick-view section and opens the shared modal:

```liquid
<xo-product-quick-view-trigger xo-modal-name="quick-view"
  xo-product-url="{{ request.origin }}{{ product.url }}?section_id=quick-view-content">
  <button type="button" class="xo-card__quick">{{ 'products.product.quick_view' | t }}</button>
</xo-product-quick-view-trigger>
```

**Library bug (V1.9.29, report upstream):** the runtime runs `new URL(xo-product-url)` with no base, before its `try`. A relative URL — `{{ product.url }}` alone, `/products/{{ handle }}` — throws `TypeError: Invalid URL`, the trigger stays in `xo-loading`, and the modal never opens. Until it is fixed, always pass an absolute URL:
- `{{ request.origin }}{{ product.url }}` — `request.origin` is the protocol + host of the current request (a valid Liquid `request` property), so the fetch stays same-origin on custom domains, `*.myshopify.com` and theme preview links, and `product.url` keeps the Markets locale prefix (`/fr/products/…`).
- Some snippets in this theme family write `{{ shop.url }}/products/{{ handle }}`. That is absolute too (it works), but `shop.url` is the primary domain and drops the locale prefix: from a preview domain or a secondary market domain the request goes cross-origin or to the default language. Prefer `request.origin` + `product.url` in new code; flag existing ones rather than changing shared snippets unasked.

Motion: the modal `xo-animate="fade-up"`, a bottom sheet under 767 px (§4); its content arrives after mount, so the quick-view section's markup carries its own `<{{ motion_tag }} xo-trigger="parent">` host and the theme fires `xo:dom:load` on it (`component-motion.md` §5). Keep the price and add-to-cart at step 0.

## 8. Smart-zoom lightbox

The picture the shopper touched flies up to fill the screen and drops back into its slot — the same object, not a new window.

```liquid
<xo-modal-trigger xo-name="zoom-{{ media.id }}" xo-sync>
  <button class="xo-look__thumb" type="button" aria-label="{{ media.alt | escape }}">
    {{ media | image_url: width: 600 | image_tag: loading: 'lazy', alt: '' }}
  </button>
</xo-modal-trigger>
<xo-modal xo-name="zoom-{{ media.id }}" xo-animate="smart-zoom" xo-backdrop-color="rgb(11 11 10 / 0.92)">
  <xo-modal-pan xo-intentional-axis>
    <figure class="xo-lightbox">{{ media | image_url: width: 1800 | image_tag: loading: 'lazy' }}</figure>
  </xo-modal-pan>
</xo-modal>
```
- `smart-zoom` grows from the trigger's rect; `xo-sync` hides the thumbnail while open, so it reads as one picture moving. Keep the large image at the thumbnail's aspect ratio or the flight distorts. Drag up or down to close; Esc and the backdrop also close.
- Many images to swipe through (PDP gallery): `<xo-gallery>` around the carousel, `xo-gallery-item` with `xo-intrinsic-width` so deep zoom loads a larger CDN width (lives in `xo-gallery.lazy.min.js`).
- Reduced motion: opens and closes instantly.

## 9. Accessibility and reduced motion

- Built in: Esc closes the top-most modal / popover, focus is trapped inside an open modal and returns to the trigger on close, outside click closes, body scroll locks. `xo-autofocus` focuses the first control on open — search and single-field dialogs.
- Yours to add: `role="dialog"` + `aria-modal="true"` + `aria-labelledby` on the content wrapper, a visible close button with an `aria-label`, a real `<button>` inside every trigger. Run `/keyboard-qa` on new overlays.
- Hover-only content (magic-move peeks, hover popovers) also opens on focus and tap, or is a bonus over a real link.
- Reduced motion: modal and popover open instantly; xo-motion content shows its end state; magic-move needs the `!important` block in §6; your own CSS transitions need their own guard. With "Animate disabled", `motion_tag` makes the content host a plain `div` — content renders in place.

## 10. Gotchas

One line each: symptom → fix.

- **Drawer opens with a zoom from the button** → a non-centre placement needs its own `xo-animate` (`slide-*`).
- **`smart-zoom` opened from JS zooms from the centre** → there is no trigger rect; open it through an `xo-modal-trigger`, or accept `zoom`.
- **Content waits ~600 ms** → `xo-animate-ready` is on the modal; remove it (§2).
- **Content never animates on reopen** → the host is a scroll toggle; every host inside an overlay needs `xo-trigger="parent"`.
- **Full-width button inside a trigger collapses** → `xo-modal-trigger` may render `inline-block`; set its `display` explicitly.
- **Side drawer will not drag sideways** → add `xo-vertical` (it means horizontal drag).
- **Sheet steals the list's scroll** → wrap only the handle in `xo-modal-pan`, or add `xo-intentional-axis`.
- **Morph jumps or stretches text** → a panel is `display: none`, has `transition: all`, or lacks `xo-inner`; follow the §6 CSS.
- **Popover morph shows no fade and a clipped shadow** → the theme paints `xo-popover`; paint a child.
- **Mega-menu panel squashed against the header** → `xo-popover-boundary` clamps vertically too; put it on a taller wrapper.
- **Quick view never opens, console `Invalid URL`** → relative `xo-product-url`; use `{{ request.origin }}{{ product.url }}` (§7).
- **Drawer jumps or loses `position: fixed`** → an ancestor is an xo-motion step (kept transform); add `xo-portal` or move the step.
- **Cursor or cart-fly drifts inside an overlay** → a transformed ancestor is their containing block; place them outside, or `xo-absolute` on the cursor.
