# `<xo-theme-settings>` schema reference

The schema is JSON in the `xo-schema` attribute (parsed with `objectParse`: safe, no code execution; relaxed JSON
like single quotes is tolerated but write strict JSON). Source of truth: `assets/theme-settings.ts` (`validate()`).
Schema text is data only: every label goes through `textContent` / `setAttribute`, so the schema can never inject
HTML. Custom HTML (the inline button) comes from a `<template>` the theme writes, see §5.

## Contents
1. Top level
2. Targets
3. Field types
4. section-swap and showcase pages
5. Inline fields
6. Behaviour (preview / apply / reset)
7. Events, API, styling hooks
8. Gotchas

## 1. Top level

```json
{
  "title": "Customize",                         // drawer title (default "Tuỳ biến giao diện")
  "button": { "label": "Customize", "position": "bottom-right" },
  "drawer": { "overlay": false, "lockScroll": false },
  "footer": { "reset": "Reset", "apply": "Apply" },
  "cache": 600,                                 // seconds the variants of a showcase page stay in sessionStorage; 0 = memory only
  "groups": [ { "title": "Header", "open": true, "fields": [ … ] } ]
}
```

- `button.position`: `bottom-right` (default) · `bottom-left` · `middle-right` · `middle-left` · `top-right` ·
  `top-left`. `*-left` also opens the drawer from the left.
- `drawer`: default non-blocking (no backdrop, page keeps scrolling, Tab can leave). `overlay: true` adds the
  backdrop + focus trap; `lockScroll: true` locks body scroll.
- `footer.reset` / `footer.apply`: string = label, `false` = hide. Hiding Apply means visitors can never save
  drawer fields. Hiding both removes the footer.
- `groups[].open: false` starts that group collapsed (groups are `xo-collapse`). A group whose fields are all inline
  is not rendered in the drawer.
- Every field may have `label` and `info` (hint under the field) and `inline` (§5).

## 2. Targets

Used by `section-swap` (required), `visibility` (required) and optionally `color` / `range` / `toggle` / `select`.

- A **selector string**: `":root"` (default for color/range), `"html"`, `"body"`, `".store"`…
- A **section object** `{ "match"?, "selector"?, "index"?, "inner"? }`, resolved in this order:
  - `match`: substring of the section wrapper id (`"__header"`) or a class on `.shopify-section`;
  - `selector`: any CSS selector (an inner hit resolves to its `.shopify-section` wrapper);
  - `index`: position in `document.querySelectorAll('.shopify-section')` (fallback only, fragile);
  - `inner` (non-swap fields): selector inside the found section, e.g. `"header"`.
- Never put the numeric part of an id in `match` (`template--24984583733334__hero` changes per theme / store);
  use the key suffix (`"__hero_intro"`, `"__header"`).
- Fields whose target is inside a section are re-applied to the new DOM right after that section is swapped
  (before `shopify:section:load`).

## 3. Field types

| type | keys |
|---|---|
| `section-swap` | `id`, `target`, `page`, `options?: [ { value, label?, image? } ]`, `pick?` |
| `visibility` | `id`, `target`, `label`, `default?` (true = shown) |
| `color` | `id`, `var` (`--…`), `target?`, `default?` (hex), `swatches?` (hex[]) |
| `range` | `id`, `var`, `min`, `max`, `step`, `unit?`, `target?`, `default?` |
| `toggle` | `id`, `target?`, `attr` + `on` / `off` (empty `off` removes the attribute) **or** `class`, `default?` |
| `select` | `id`, `target?`, `attr` **or** `class` (prefix) **or** `var`, `options: [ { label, value, image? } ]`, `default?` |
| `preset` | `options: [ { label, values: { <fieldId>: <value> }, image? } ]` (or `label` + `values` on the field for one button) |
| `link` | `options: [ { label, url, image? } ]`, `target?: "_blank"`, `keep?: true` |

All types accept `inline?` (§5).

Details:

- **select with `class`**: removes every class with that prefix on the target and adds exactly one
  (`class: "xo-border-radius--"` + value `md` → `xo-border-radius--md`); other classes untouched.
- **color**: native picker + swatches; value must be `#rrggbb`.
- **link**: only `http(s)` or relative URLs (`javascript:`/`data:` dropped). The card whose host equals the current
  host is marked current. `keep: true` appends the current path to the URL.
- **image** (any option): `http(s)` URL or `data:image/…` (SVG data URIs from `scripts/thumb.mjs`).
- Ids must be unique; `section-swap` / `visibility` / `color` / `range` / `toggle` / `select` require `id`.

## 4. section-swap and showcase pages

The variants are not separate section files requested with `?section_id=` (that mechanism is gone). They live on a
**showcase page** built with real Liquid, so each variant renders with its **saved settings** (real content,
images, blocks). The field names the page; the panel fetches the whole page once and turns every marker into an
option.

```json
{ "type": "section-swap", "id": "hero", "label": "Hero",
  "target": { "match": "__hero_intro" },
  "page": "/pages/hero-showcase" }
```

- `page`: same-origin path starting with `/`. In the Liquid snippet write `"{{ pages['hero-showcase'].url }}"`;
  a page that doesn't exist prints an empty string → the field is dropped with a console warning.
- **Markers** (one option each), in document order:
  - a section whose id contains `__heading_` — on a page template the section key `heading_<value>` gives
    `…__heading_banner` → option value `banner`. Normally inside `#xo-main-content`;
  - an element with class `xo-demo-hf__heading` — for header / footer pages, where the variants are section
    **groups** rendered by a demo layout outside `<main>`. Value = slug of the heading text
    (`"Editorial header"` → `editorial-header`).
- **Label** = text of the first `h1`–`h6` in the marker (or the marker's text).
- **Section taken for each option**: walk the siblings after the marker until the next marker, `<hr>` or `<main>`;
  take the first `.shopify-section` that fits the field's `target.match` (id contains / class) or contains
  `target.selector`; none fits → the first section after the marker. `pick` (CSS selector) overrides this — use it
  when the target has neither `match` nor `selector`, or the first section after the marker is a helper section
  (a header group renders `main-predictive-search` before `header`; `match: "__header"` already skips it).
- `options` (optional): only the listed values are kept, in that order; `label` / `image` override the page's.
  Values not found on the page are dropped with a console warning. `{ "value": "default", "label": "…" }` relabels
  the built-in "keep original" option, which is always first.
- Requests: **only when the visitor clicks** — opening the drawer loads the pages of the drawer's section-swap fields,
  clicking an inline button loads that field's page. No prefetch on hover. Exception: a visitor with a saved swap
  value loads that page on page load to rebuild the choice. Fields sharing a page share one request. The extracted
  variants (HTML of the chosen sections only, a few KB each) are cached in memory + sessionStorage (`cache` seconds).
- Loading UI: a spinner next to "Default" in the option list while the page loads; a section being swapped on page
  load is dimmed with a centered spinner; an inline button's icon spins. Errors show under the field.
- Swap: replaces the target's outerHTML; inline `<script>`s in the new section run once; `src` scripts already on
  the page aren't reloaded. Fires `shopify:section:unload` (old) / `shopify:section:load` (new, `detail.sectionId`),
  then `xo:dom:load` on the new section so xo-webcomponents (V1.9.29+) re-runs its per-DOM setup there
  (`[xo-measure]` vars, `xo-hover` levels, anchors). "Default" re-inserts the original node.

Page structures that work (building them: `theme-audit.md` §2):

```text
Page template (template sections):                Header / footer demo layout (section groups):
#xo-main-content                                  <header class="xo-section-heading xo-demo-hf__heading"><h2>Default header</h2></header>
  section …__heading_intro    "Default hero"      {% sections 'demo-header-default-group' %}  → …__main-predictive-search, …__header
  section …__hero_intro                           <hr>
  section …__heading_banner   "Banner hero"       <header class="… xo-demo-hf__heading"><h2>Editorial header</h2></header>
  section …__hero_banner                          {% sections 'demo-header-editorial-group' %}
```

## 5. Inline fields

`inline` moves a field out of the drawer onto a small button in a corner of a section. Clicking it opens an
`xo-popover` (`xo-portal`: top layer, flips when out of room, follows scroll, closes on outside click / Escape,
returns focus) holding the field. Any field type works.

```jsonc
"inline": true                                   // button on the field's own target section
"inline": "__featured"                           // section whose id contains this (or has this class)
"inline": 3                                      // index in .shopify-section (fragile)
"inline": {
  "section": "__featured",                       // string | index | { "match"?, "selector"?, "index"? } (like target)
  "position": "top-right",                       // top-right (default) · top-left · bottom-right · bottom-left
  "label": "Change grid",                        // button text (default: the field's label)
  "button": "chip"                               // use <template xo-inline-button="chip">
}
```

- Fields whose target is not a section (e.g. `color` on `:root`) need `inline.section`; without it they stay in
  the drawer (warning).
- Placement follows swaps: if `inline.section` matches the original of a section that some field has swapped, the
  button sits on the element currently shown; the button of `inline: true` moves with its own section.
- A section with `position: static` gets `position: relative` so the button can sit in its corner.
- Behaviour: changing an inline field applies **and saves immediately** (no Apply). Reset / X / closing the drawer
  never touch inline fields; the "Default" option in the popover is how a visitor reverts one.
- The button only shows on pages where the field is available, after the lazy chunk has loaded.

**Custom button HTML** — a `<template>` inside `<xo-theme-settings>` (theme HTML, written in Liquid):

```html
<template xo-inline-button>                 <!-- no name: every inline button -->
  <button type="button" class="my-chip"><span data-xo-ts-icon></span><span data-xo-ts-label></span></button>
</template>
<template xo-inline-button="chip">…</template>   <!-- named: fields with "inline": { "button": "chip" } -->
```

- Lookup per button: named template matching `inline.button` → unnamed template → built-in pill. A `button` name
  without a template warns and falls back.
- `[data-xo-ts-label]` receives the label (via `textContent`); `[data-xo-ts-icon]` spins while the page loads (the
  button also gets `aria-busy="true"` — style `[aria-busy=true]` for anything else).
- Template = exactly one `<button>` → that button is used as is (style it fully yourself). Anything else is wrapped
  in an unstyled `<button class="xo-ts-inline__custom">`.

## 6. Behaviour

**One schema for the whole theme.** A field is shown only when its target exists on the current page:
`section-swap` / `visibility` / section-target fields need the section (and `inner`, if given); selector targets need
a matching element (`:root` / `html` / `body` always match); a `preset` shows if any of its `values` refers to an
available field; `link` always shows. Groups with no available field are hidden; a page with none shows a short
note. Availability is re-checked when the drawer opens and after a swap. Applied values persist across pages and are
applied only where their target exists. Apply merges — values for fields absent on this page are kept. So write ONE
schema covering every page's sections; don't make per-template schemas.

Drawer fields:

| Action | Page | Stored | Drawer | Event |
|---|---|---|---|---|
| Change an option | updates live (preview) | not saved | open | `change` |
| Apply | kept | saved to localStorage (per host, survives navigation) | closes | `apply` |
| Reset | original theme restored (sections, vars, classes, attrs); inline fields kept | drawer values cleared | stays open | `reset` |
| X / Esc / re-click button / `close()` | same as Reset | same as Reset | closes | `reset` |

Inline fields: change = applied + saved at once (`change` event); untouched by Reset / X.

Re-opening after Apply shows the applied values; Reset/X from there go back to the original theme.
Saved values re-apply on every page load (a saved swap fetches its showcase page early; the original section shows
dimmed with a spinner on the first uncached load).

## 7. Events, API, styling

- Events (bubble, on the element): `xo:theme-settings:change` `{ id, value }`, `xo:theme-settings:apply`
  `{ values }`, `xo:theme-settings:reset`.
- API: `open()`, `close()` (= X), `apply()`, `reset()`, `getValues()`, `setValue(id, value)` (on an inline field it
  also saves).
- Author editor: append `?xo-theme-settings-edit` (or attribute `xo-editor`) → a "Schema" tab to edit, validate
  and preview JSON; "copy JSON" to paste back into the snippet.
- Panel styling: CSS variables on `xo-theme-settings`: `--xo-ts-accent`, `--xo-ts-accent-fg`, `--xo-ts-bg`,
  `--xo-ts-fg`, `--xo-ts-muted`, `--xo-ts-line`, `--xo-ts-radius`, `--xo-ts-width`, `--xo-ts-font`, `--xo-ts-z`,
  `--xo-ts-backdrop` (inline popovers live inside the element, so they use these too). Class hooks `xo-ts-fab`,
  `xo-ts__drawer`, `xo-ts__group-btn`, `xo-ts__opt`, `xo-ts-pop`…; write `.xo-ts.xo-ts .xo-ts__…` to beat the
  panel's reset.
- Inline button styling: the button lives **inside the section**, not inside `xo-theme-settings`, so set its
  variables on `:root` / `body` / the section: `--xo-ts-inline-bg`, `-fg`, `-radius`, `-padding`, `-font-size`,
  `-shadow`, `-offset` (distance from the section edge, default 10px), `-z` (default 100). Unset bg / fg fall back to
  `--xo-ts-accent` / `--xo-ts-accent-fg`. One field only: `.xo-ts-inline[data-xo-ts-inline="<id>"]`.

## 8. Gotchas

- Not defined for bots / PageSpeed (by design) and defined after a short delay — inline buttons appear when the
  chunk loads (idle ~3.5 s, or at once for visitors with saved values).
- Two instances on one page share storage keys — keep one.
- A cached header may show a stale cart count until `cache` expires; use `"cache": 0` if that matters.
- Variants render with the settings saved on the showcase page — make them look good there.
- Showcase pages must be published and on the same domain; a hidden / password-protected page returns another
  document → no markers → the field shows a load error.
- Theme scripts gated by `Shopify.designMode` won't re-init swapped sections on the live store — have them also listen
  to `xo:dom:load` (a library event, safe on the live store) or call `window.xoGlobal.init(root)`. With an
  xo-webcomponents bundle older than V1.9.29, `[xo-measure]` elements in a swapped header (menu dropdown, predictive
  search panel) keep stale or missing `--xo-*` values.
- Inline fields need `xo-popover` / `xo-popover-trigger` / `window.xoPopover` from xo-webcomponents (console error if
  missing).
- Inline buttons on the first section: absolute / overlay / transparent headers sit over it and swallow clicks on its
  top corners — use `"inline": { "position": "bottom-right" }` (an object without `section` stays on the field's own
  target).
- A target key that differs per preset (`hero_intro` on one store, `hero_banner` on another) makes the field vanish
  on the other stores. Match the shared part (`"match": "__hero_"`) rather than one key or an `index` (the number of
  header-group sections — mega menus, announcement bar — differs per preset and shifts every index).
- `"value": "default"` is reserved for the built-in "Store default" option. A showcase variant identical to the
  store's own section ("Default hero") reads as a duplicate — leave it out of `options`.
- Liquid control flow inside the captured JSON (`{% if %}`) breaks the file mode of `validate-schema.mjs`; validate the
  rendered output with `--url` instead.
