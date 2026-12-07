# Theme features — `<html>` flags that become theme settings

Read at Step 0b, after tokens: when the design's pages put a theme-level flag on `<html>` (`xo-skin-*`,
`xo-section-stack`), or when an `/autopilot` `feature-*` issue sends you here. `build-page/scripts/scan-page.py`
reports the flags per page (`html.features`, `html.unknown`); `autopilot-state.py scan` summarises them.

## Contents

1. The rule: only what the design turns on
2. Shared contract (both features)
3. Skin
4. Section stack
5. Unknown flags
6. Verify

## 1. The rule: only what the design turns on

The base theme ships **neither** setting. Add a feature only when at least one real storefront page of the design
carries the flag on its `<html>` tag. CSS for it sitting in `design/src/styles/` is not enough: folio's design
ships the full section-stack CSS and no page turns it on, so folio gets no setting. A setting nobody's demo uses is
dead weight in the Theme Editor and one more thing the Theme Store reviewer asks about.

Read the flag from the real `<html>` tag, never from comments — stray's pages say "NO `xo-section-stack`" in a
comment right above an `<html>` that doesn't have it.

## 2. Shared contract (both features)

1. **Setting.** Authored with the `schema` skill (`createGlobalSchema`), registered in
   `src/config/settings_schema.js`. Label and info follow the Theme Store copy rules (`validate-schema.py` warns).
2. **Output on `<html>`** in `src/layout/theme.liquid` — the design's compiled selectors start with `html.` and
   some skins resolve custom properties on `<html>`, so `<body>` (where `corner_radius` goes) won't match. Merge
   into the existing `class="no-js"` attribute; don't add a second `class`. Grep `src/layout` and
   `src/pages/**/theme.*.liquid` for other layouts that print `<html>` and give them the same output.
3. **Off by default.** The setting's default is `none` / unchecked, and off must render exactly today's theme.
   Each demo turns it on through its preset.
4. **Per-slot values in `src/config/presets/preset-N.js`** (flat `key: value`, like `corner_radius: "xs"`).
   `settings_data.js` `current` is regenerated from the presets; don't hand-edit it for this.
5. **Theme-level CSS** goes into one file under `src/styles/base/`, imported in `src/styles/main.scss` before
   `./global.scss`. That way the component `.global.scss` files, which `global.scss` pulls in, can use its mixins.
   Per-component rules for the feature travel with each component's port. They are not ported up front.
6. **Gate:** `python3 .claude/skills/autopilot/scripts/autopilot-state.py gate feature <skin|section-stack>
   preset-N=<value> …` checks the compiled setting, the `theme.liquid` read, and every slot's preset value.
   Outside a run it's still a cheap self-check.

## 3. Skin

**In the design** (xo-theme-design `design-system/references/skin-preset-system.md` §5 is the contract):
`<html class="xo-preset-<p> xo-skin-<s> xo-border-radius--<r>">`. A skin restyles the "chrome" (frames, buttons,
panels, badges, the `<em>` accent, hover behaviour) without changing any markup. Each skin is tied to one preset
in the demo, with a radius chosen for it, e.g. nacre: clasp → saddle + `none`, philtre → glass + `md`,
plume → litho + `sm`. Pages with no suffix (Default) carry no skin.

**Setting** — new file `src/config/global-schema/skin.js`, group "Skin":

```js
{ type: "select", id: "skin", label: "Skin", default: "none",
  info: "Restyles frames, buttons, badges and hover effects. Each skin is designed for one preset's colors.",
  options: [{ value: "none", label: "None" }, { value: "saddle", label: "Stitched leather" }, …] }
```

Labels describe the look (take them from `design-system.md`'s description of each skin), not the internal name.

**Output** (`theme.liquid`): `class="no-js{% if settings.skin != blank and settings.skin != 'none' %} xo-skin-{{ settings.skin }}{% endif %}"`.

**Preset values:** `skin: "<s>"` in the slot whose design preset uses it, `"none"` elsewhere. Also set
`corner_radius` to the skin's radius in the same slot. The tokens issue carries the radius
(`html xo-border-radius--<r>`).

**SCSS:**
- Port the design's `skin()` / `skin-scope()` / `skin-variant()` mixins and `$skin-families`
  (`design/xo-design/project-styles/abstracts/functions.scss`, or the shared xo-design copy) into
  `src/styles/base/skin.scss`.
- Port the root variable blocks of every `design/src/styles/skins/<s>.scss` into the same file, along with the
  shared skin mixins those files define (`glass-pane`, `saddle-deboss-press`, …).
- Keep each component's `@include skin(<s>) { … }` blocks in its own `.global.scss` when you port it. Don't drop
  them because the Default page you're looking at has no skin; the preset's pages need them. About 50 files per
  skin in nacre, so this is most of the skin's weight.
- **Check it, don't trust it:** `python3 .claude/skills/design-to-liquid/scripts/skin-coverage.py <design-name>…`
  after a port compares the skins the design unit styles with the skins its theme files style, finding each unit
  through SECTION-MAP, `src/sections/<name>`, or the component's top-level class.
  `skin-coverage.py --base` checks that every `--var` and `@mixin` from `styles/skins/*.scss` exists in the theme.
  The autopilot `port`, `feature skin` and `final` gates run it; it is a no-op while the theme has no `skin`
  setting. A unit reported `missing` lost its skin blocks in the port: add them back from the design file.
- `color()` tokens inside skin rules follow the active scheme. That's why a skin only reads right on the palette
  it was contrast-checked against. Keep the info text honest about that.

**Pitfalls:**
- A skin rule that targets a preset-only variant (a flacon card, `main-product-3`) only matters once that variant
  is ported.
- Hover rules that a skin replaces (button "rise" → "deboss press") must be switched off for that skin, not
  only overridden. Look for the design's `@each $skin in (…)` reset blocks.

## 4. Section stack

**In the design:** `<html class="xo-section-stack">` plus `xo-desktop-smooth-scroll="win"`. Every `.xo-section` in
`#xo-main-content` becomes a full-viewport panel that sticks while the next one slides over it. The next one
enters with a scrubbed skew/scale/rotate. It's built from CSS sticky plus the existing `<xo-parallax-scroll>`; no
custom JS. Stray turns it on for home and about only. Product (sticky gallery, fixed mobile buy bar: `position:
fixed` re-roots inside a transformed ancestor), collection (AJAX grid height), and any page with a form are off.
The design writes a `.stack.html` copy of every section. **Don't port those copies** — the theme makes the stack
markup in one place.

**Setting:** add a checkbox to the existing Animation group (`src/config/global-schema/animation.js`); it is
motion:

```js
{ type: "checkbox", id: "section_stack", label: "Stack sections on scroll", default: false,
  info: "Each section stays in place while the next one slides over it. Applies to the home page and content pages." }
```

Smooth scroll already has a setting (`desktop_smooth_scroll`). Set it in the same presets; don't add a second one.

**One source of truth for "is it on here":** a small snippet `src/snippets/section-stack-on/section-stack-on.liquid`
that prints `true` when `settings.section_stack` is on AND `template.name` / `template.suffix` is in the allowed list
the feature issue gives (from the design: e.g. `index`, `page.about`). `theme.liquid` and the section wrapper
both capture it, so the list lives in one file.

**Output** (`theme.liquid`): `xo-section-stack` in the `<html>` class when the snippet says `true`.

**Markup (additive, approved by the user for this feature):** `src/snippets/_base/section/section.liquid`.
When stacking is on, add `xo-parallax` to the outer `.xo-section` and wrap what it renders (`bg` + container) in
`<xo-parallax-scroll class="xo-section__inner" …>`. When stacking is off, emit today's markup byte for byte.
- Keyframes come from the design's `.stack.html` sections: the entrance `{x:'6%', y:100, rotate:10, scaleX:1.2,
  scaleY:2}` → identity, and `in1: 'window.innerHeight - this.offsetHeight'` in both, which pins a panel taller
  than the viewport by its bottom edge so all of it can be read.
- The first section (`section.index == 1`) gets only `in1`, with no entrance.
- Check the exact attributes (`xo-keyframes`, `xo-end`, `xo-backface-visibility`) against the `xo-components`
  MCP (`get_component("ParallaxScroll")`).
- Per-section opt-out: `sectionSchemaSettings` (`src/snippets/_base/section/schema.js`) gains a checkbox
  `stack_ignore`, "Exclude from section stacking", info "Only applies when Stack sections on scroll is on in
  theme settings". The wrapper also takes a new optional param `stack_ignore` (document it with `liquid-doc`).
  A section that owns pinned or sticky motion (an `xo-motion` scrub room, `xo-scroll-x`, a sticky gallery) passes
  `stack_ignore: true` itself. Either way the outer div gets `xo-section-stack-ignore` and no inner wrapper.

**CSS** — `src/styles/base/section-stack.scss`. Start from the design's `styles/base.scss` stack block (the ON
rules and the `html:not(.xo-section-stack)` OFF rules) and adapt:
- Scope: `html.xo-section-stack #xo-main-content .xo-section:not([xo-section-stack-ignore])`. The theme's `<main>`
  is `#xo-main-content`.
- **The design's `:first-child` hero rule must become `.shopify-section:first-child > .xo-section`.** Shopify wraps
  every section in its own `<div class="shopify-section">`, so in the theme every `.xo-section` is a first child.
- Padding moves onto `.xo-section__inner`, using the theme's fluid values (`var(--xo-section-pt)` /
  `var(--xo-section-pb)` from `.xo-section-padding-attrs`), not the design's `--section-pt`.
- `@media (prefers-reduced-motion: reduce)` → `.xo-section__inner { transform: none !important; }`. The design
  has no reduced-motion handling; the theme must.
- Keep the OFF block. It neutralises a leftover transform when a non-allowed template still renders the wrapper.

**Interactions:**
- Popovers, drawers and `position: fixed` children inside a stacked section re-root inside the transformed
  panel. Render them outside `.xo-section__inner`, or exclude the section.
- No pinned room (`motion` skill `story-patterns.md`) inside a stacked section. It's already a pinned panel, so
  give it `stack_ignore` instead. The page's motion budget (`choreography.md`) counts the stack as the page's
  signature.
- Adjacent panels must differ in background (stray's design rule R3). A merchant who puts two same-scheme
  sections next to each other loses the effect. Mention it in the info text if the design insists.

## 5. Unknown flags

`scan` prints `WARN unknown <html> flags` for any `xo-*` class with no recipe here.
1. If it maps to an existing setting (e.g. `xo-animate-disabled` ↔ `animate_disabled`), set that setting in the
   presets and log a D-NNN.
2. Otherwise don't invent a setting. Open a HITL issue ("theme feature `<flag>`: no recipe"), and add a section to
   this file once a human has decided.

## 6. Verify

- Gate (§2.6) passes. With skins: `skin-coverage.py --base --all` exits 0.
- In the browser, with the slot's preset active:
  - the flag is on `<html>` on an allowed page and absent on a product page;
  - turning the setting off restores the plain theme;
  - mobile width works;
  - with reduced motion on, nothing moves and the stack still reads.
- `validate-schema.py src/snippets/_base/section/` and `validate-liquid.py` on every file you touched.
