# Keyboard defect catalog

Every code `scripts/tab-probe.js` can emit, what it means, how it went wrong before in
this theme (commit hashes, so `git show <hash>` gives the exact fix), and the fix
direction to propose. The proposals are for the user to decide on; this skill never
applies them.

Ledger cross-refs: `theme-store-review/references/feedback-ledger.md` — SF-A11Y-01
(keyboard reachable), SF-A11Y-02 (visible focus).

Contents: FOCUS-NO-INDICATOR · FOCUS-RING-CLIPPED · FOCUS-HIDDEN · FOCUS-IN-ARIA-HIDDEN ·
FOCUS-OFFSCREEN · FOCUS-OBSCURED · FOCUS-DISABLED-REACHABLE · ENTER-NO-ACTION · MODAL-* ·
FOCUS-LOST · TAB-CYCLE · UNREACHABLE / UNREACHABLE-TABINDEX / MOUSE-ONLY · project levers

---

## FOCUS-NO-INDICATOR — "tab vào nhưng không thấy focus"

Nothing that paints (outline, border, box-shadow, background, colour, underline,
opacity, transform) changed on the element, its `::before/::after`, its 3 nearest
parents, its first children, or its `<label>` between focused and unfocused.

**Confirm before reporting** — open the `_focus/NNN.png` crop. A probe miss is possible
when the ring is drawn by something farther away (a sibling, a portal); if the crop
plainly shows a ring, drop the item.

Seen before:
- `69386eb` global ring was `color(primary)` → invisible on primary bands/buttons. Now
  `src/styles/base/focus.scss`: foreground outline + background halo.
- `1c76090` / `b548560` field-input / field-select: a base `outline: none` reset beat the
  global ring → removed.
- `9ac6a35` pages: visible focus rings on PLP/PDP controls (atomic `o:none|fv` removed).
- `e526f8f` / `199d8e5` field-radio / field-checkbox: the real input is visually hidden,
  so the ring moved to the wrapper.
- Session 18 `subscribe`: section rule `outline:none` + `.focus-within` utility on the pill.

Known probe blind spots (seen on Folio, 2026-11): a ring drawn inside a shadow root
(`<shopify-account>`) — now skipped by the probe; a ring on a shared `.focus-within`
wrapper when the next stop sits in the same wrapper (subscribe Email → Subscribe) —
now compared without that wrapper. If a crop still shows a ring, drop the item.

Fix direction: delete the `outline: none` / `o:none|fv` that wins; for visually hidden
inputs put the project `focus-within` class on the visible wrapper (rule in
`focus.scss` line ~10).

## FOCUS-RING-CLIPPED — ring cut off

The element has an outward outline (`outline-width + outline-offset > 0`) and an
ancestor with `overflow: hidden|clip|auto|scroll` whose box does not contain the ring.
Shows up as a stray sliver or no ring at all. Check the crop: if the edge is still
legible, downgrade to "minor".

Seen before:
- Session 74 `bundle-builder` tabs in a horizontal scroller → `outline-offset: -0.4rem;
  box-shadow: none` on `.xo-bundle-builder__tab:focus-visible`.
- `8e42006` / `84d7ba8` language-select / currency-select: inset ring.
- `018cb0f` + session 74 cart-mini item image link: inset was NOT enough — a positioned
  child painted over the inset ring. Real fix: draw the ring on a `::before` overlay
  (`z-index: 1`), the `a.xo-image-block` pattern in `focus.scss`.
- Session 74 `_box-banner` card link: `overflow: hidden` clip **and** the `image`
  snippet's `pos:relative` wrapper painting over → same `::before` overlay pattern.

Fix direction: inset (`outline-offset: -0.2rem` or more, `box-shadow: none`) scoped to
that element; if a positioned child covers it, use the `::before` overlay ring.

## FOCUS-HIDDEN — focus lands on something invisible

The focused element is `display:none`/`visibility:hidden`/`opacity≈0` through an
ancestor, zero-size, or entirely outside its overflow container. The user tabs and the
focus "disappears".

Seen before:
- `bd368cc` product-card: hover-only actions (opacity 0) were tabbable → reveal on
  `:focus-within` too.
- `ca7b8d2` product-spotlight: CTAs fade in by scroll progress; focus landed while
  opacity 0 → focusin handler scrolls to the progress where they are visible.
- `0562796` menu-horizontal: closed mega menu used `pointer-events:none`/opacity only →
  `visibility: hidden` (with delayed transition) drops it from the Tab order.
- `9b609bb` video: native controls / iframe under the poster were tabbable → `inert`
  until Play, then focus the player.
- `8f1b888` product media carousel: off-screen slides tabbable after a load-order race
  (gallery item re-set `tabindex="0"`) → re-assert `tabindex="-1"` on non-current slides.

**Confirm before reporting** when the reason is `opacity` on an `xo-animate` wrapper:
Tab to it from the previous element yourself and read the opacity after ~1 s. On Folio
(2026-12-01) all 12 such items were reveals still fading in — at opacity 1 by 0.8 s, ring
visible throughout — not defects.

Fix direction: decide which way it should go — if the content should not be reachable
while hidden, `visibility:hidden` / `inert` / `tabindex="-1"`; if it should be reachable,
reveal it on `:focus-within` / `focusin`.

## FOCUS-IN-ARIA-HIDDEN

A Tab stop inside `aria-hidden="true"`: keyboard reaches it, screen readers announce
nothing. Usually marquee clones or inactive carousel slides.

Seen before: `ade040c` manifesto-marquee (`<xo-marquee>` clones → `inert` +
`aria-hidden` on clones, originals stay reachable); `8f1b888` carousel slides.

Fix direction: `inert` on the hidden copy (removes it from Tab and AT together).

## FOCUS-OFFSCREEN — "tab vào được nhưng không scroll vào màn hình"

Focused, visible by styles, but its box is outside the viewport after the browser's
own focus scroll. Typical cause: the browser cannot scroll it into view because the
container uses `overflow: clip` / a sticky stage / a transform-driven animation.

Seen before:
- `780f053` kit-scene: `<xo-scroll-scene>` scrolled to the wrong step → own
  focusin/Tab handler activates the right scene and scrolls to it.
- `8d70b1d` spec-sweep: cards sweep by scroll progress inside a clipped sticky stage →
  focusin scrolls the window to where the card is centred.
- `ade040c` manifesto-marquee: ticker wider than the viewport, `overflow: clip` →
  pause the ticker while focused and seek the animation so the link is centred.
- `ca7b8d2` product-spotlight: sticky layer "looks in view" to the browser.

Fix direction: a delegated `document` `focusin` handler in the section's
`*.script-global.ts` that scrolls the window (or seeks the animation) so the target is
on screen; pause auto-motion while focus is inside.

## FOCUS-OBSCURED — covered by sticky header / fixed bar

The element is in the viewport but every sample point hits another element, usually the
sticky header, a fixed bottom bar, or a drawer edge.

Seen before: `01de0d6` spec-compare — `scroll-padding` so cells clear the sticky label
column.

Fix direction: `scroll-padding-top: <header height>` on `html` (sticky header) or
`scroll-padding-inline-start` on the horizontal scroller; for fixed bottom bars,
`scroll-padding-bottom`. If a decorative layer covers it, `pointer-events: none` will
NOT help — fix the stacking (`z-index`) instead.

## FOCUS-DISABLED-REACHABLE

The stop sits under `[xo-disabled]` / `[aria-disabled="true"]` / `.disabled` or has
`pointer-events: none` — dimmed for the mouse, still operable by keyboard.

Seen before: `446b43d` facets: zero-count filter values (`xo-disabled`) kept their
`role="button" tabindex="0"` trigger → held at `tabindex="-1"` while disabled (not
`inert`: the library's focus trap would get stuck on it).

## ENTER-NO-ACTION — "tab vào được nhưng Enter không chạy"

The probe pressed Enter on a non-link control and saw no DOM change, no focus move, no
navigation, no hash change. Links with a real `href` are not tested (the browser owns
them); submit buttons in forms and cart-changing controls are skipped on purpose.

Possible false positive: a control that is already in its "on" state (the active hotspot
pin, the current tab) legitimately does nothing on Enter — check the crop. Also an
action that only changes something outside the DOM
(clipboard copy, `console`, analytics) — note it as "verify by hand" when the control
name suggests that (copy, share).

Known false positives (Folio dev store, 2026-12-01): `xo-popover-trigger` (Filter, sort,
Country/region) and Compare all opened/worked with a real Tab + Enter. The probe tested
them right after a reload, before the theme JS (served by the local Vite server) had
bound its handlers; Compare's only effect is a localStorage write. The probe now waits
for network idle and counts storage writes — still re-test each item by hand.

Seen before:
- `26e8b2c` share "copy link": `role="button"` custom element with a click-only handler
  → own `keydown` for Enter/Space.
- Project lever: the runtime has a GLOBAL keydown that turns Enter/Space on
  `role="button"` (or `xo-button` / `data-button`) into `.click()` (session 74 notes).
  If ENTER-NO-ACTION fires on a `role="button"`, the listener is probably on a child,
  or the element calls `preventDefault` first.

Fix direction: prefer a native `<button>`; otherwise `role="button" tabindex="0"` with
the click handler on that same element, so the global handler reaches it.

## MODAL-FOCUS-NOT-MOVED / MODAL-FOCUS-ESCAPES / MODAL-ESC-NO-CLOSE / MODAL-FOCUS-NOT-RETURNED

After Enter opened a dialog (`xo-modal`, `xo-drawer`, `dialog`, `[role=dialog]`,
`[aria-modal]`):
- NOT-MOVED — focus stayed on the trigger / page behind.
- ESCAPES — Tab walked out of the open dialog (no trap).
- ESC-NO-CLOSE — Escape left it open.
- NOT-RETURNED — after closing, focus did not go back to the trigger.

Seen before: `446b43d` facets drawer + filter dropdown traps; `modals.md` in
`design-to-liquid/references/` describes the trigger ↔ modal pairing.

Fix direction: these are usually library (`xo-modal`) behaviour — check the trigger
markup first (`xo-modal-trigger` + matching `xo-name`), then the modal-content snippet
(first focusable inside), before suspecting the component.

## FOCUS-LOST — focus drops to `<body>` mid-page

Tab from a stop lands on `<body>` although tabbable elements still follow. The element
focus was moving to got hidden, removed or re-rendered as focus arrived (a menu panel
closing on `focusout`, a carousel re-cloning slides, a section re-render). The next Tab
usually resumes further down, so a sighted user sees the ring vanish for one press and a
screen-reader user hears nothing.

Seen on Folio (2026-11): header mega menu "Shop" collection cards on /pages, /blogs, 404.

Fix direction: find what the next stop is (`git grep` the menu snippet), and keep it
stable while focused — don't hide/replace the panel on `focusout` when the new focus
is still inside it (`relatedTarget` check), keep carousel clones `inert`.

## TAB-CYCLE — keyboard trap on the page

Focus came back to an earlier stop without reaching the end of the page. Something
intercepts Tab (a scene/carousel handler, a focus trap left active after a modal
closed). The walk stops here, so later sections of that page were NOT audited — say so.

## UNREACHABLE / UNREACHABLE-TABINDEX / MOUSE-ONLY — "không tab vào được"

After the walk, visible interactive elements the walk never reached:
- UNREACHABLE — has a role/handler but no Tab stop (bare custom element, `div onclick`).
- UNREACHABLE-TABINDEX — explicit `tabindex="-1"` on a visible control.
- MOUSE-ONLY — `cursor: pointer` with nothing focusable on, above or inside it.

Visibility is judged at the END of the walk (scroll position at the footer), so slides
or panels hidden at that moment are excluded; things revealed only by scroll position
can appear here wrongly — check before reporting.

Seen before:
- `b451f68` featured-products-tabs, SF-A11Y-01 notes-pyramid / tab-title:
  `<xo-tabs-trigger>` without tabindex.
- Session 74: `<xo-bundle-remove>` and `<xo-dark-mode>` bare custom elements.
- `faq-accordion` port (PROGRESS "KNOWN A11Y GAP"): raw `<xo-collapse-trigger>` without role/tabindex
  (the `collapse-base` snippet already has them).

Fix direction: `role="button" tabindex="0"` (+ `aria-label` if icon-only) — the project
convention, activation comes from the global keydown handler. `tabindex="-1"` on a
visible control is only right while it is genuinely disabled.

---

## Project levers worth naming in proposals

| Lever | Where |
|---|---|
| Global focus ring + halo, `.focus-within` utility, `a.xo-image-block` `::before` ring | `src/styles/base/focus.scss` |
| Enter/Space → click for `role="button"` | runtime global keydown (see session 74 in `.agent-state/PROGRESS.md`) |
| Delegated `focusin` handler per section | `src/sections/<name>/<name>.script-global.ts` (pattern: kit-scene, spec-sweep, product-spotlight) |
| Group override ladder (header, footer, popups, overlay) | AGENT.md — markup edits there need the user's OK (step D) |
