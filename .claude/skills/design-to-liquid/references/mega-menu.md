# Mega Menu — Dispatch Architecture + Panel Port

Every mega-menu panel is its **own group section** under `src/groups/headers/megamenu-<x>/` (base-3 ships
`megamenu-shop`, `megamenu-collections`, `megamenu-featured`, `megamenu-journal`). Shopify renders them through
`{% sections 'header-group' %}` alongside the header, BUT a panel shows nothing until the `<xo-mega-menu>`
element in `menu-horizontal` / `menu-hamburger` finds its `<template>` by name + index.

## Contents

1. Dispatch model (runtime)
2. Recognising panels in the design
3. Porting one panel — A/B ladder
4. The panel section files
5. `header-group.json` wiring
6. Frame styles — desktop and mobile
7. Wiring checklist
8. When the design has no mega menu

## 1. Dispatch model

```
src/snippets/menu/menu-horizontal/menu-horizontal.liquid
  └─ <li> for each link in menu.links
       └─ <xo-mega-menu class="xo-menu-horizontal__mega-menu" xo-name="header-mega-menu" xo-index="{{ forloop.index0 }}">
            ↑ EMPTY element. The xo-mega-menu web component looks up:
              document.querySelector('template[xo-mega-menu-name="header-mega-menu"][xo-mega-menu-index="0"]')
              and clones its content INTO the menu item's hover/click panel.

src/groups/headers/megamenu-<x>/megamenu-<x>.liquid
  <template xo-mega-menu-name="header-mega-menu" xo-mega-menu-index="{{ index_nav }}">
    <div data-id="{{ section.id }}">
      {% render 'section', content: content %}    ← content = the panel markup (settings-driven)
    </div>
  </template>
```

Each panel **section instance** in `header-group.json` belongs to ONE top-level link of the header's menu
(`main-menu`). Its `index_nav` setting (`"0"`..`"9"`) is that link's 0-based position: with
`main-menu` = `[Shop, Collections, Journal, Ritual]`, `index_nav: "0"` opens on `Shop`, `"2"` on `Journal`.

`menu-horizontal` emits `<xo-mega-menu>` for **every** link unconditionally; the web component checks at runtime
for a matching `<template>`. No template for an index → the element stays empty and no panel opens. Adding or
removing a panel is a `header-group.json` operation — no markup change in `menu-horizontal`.

`menu-hamburger` (mobile drawer) renders a nested `xo-modal` per top-level item holding a **second**
`<xo-mega-menu class="xo-menu-hamburger__mega-menu" … xo-index="{{ forloop.index0 }}">`, which clones the same
template. One panel section therefore serves desktop and mobile; mobile differences are CSS (§6).

**Don't confuse with the `link.links` sub-menu.** `menu-horizontal` also renders
`<ul class="xo-menu-horizontal__sub-menu">` when `link.links != blank` — a flat text link tree, no images. A
link may have both; when its mega menu is not empty, `menu-horizontal.global.scss` hides the sub-menu
(`.xo-menu-horizontal__mega-menu:not(:empty) ~ .xo-menu-horizontal__sub-menu`).

## 2. Recognising panels in the design

- **Megamenu page** — `design/src/pages/megamenu.html` (a preset may have `megamenu.<p>.html`). Each panel include
  is wrapped:
  ```html
  <div xo-mega-menu-index="1"><xo-include src="sections/megamenu-products/megamenu-products.html"></xo-include></div>
  ```
  `N` = the 0-based position of the top-level item in `main-menu` = the panel's `index_nav`. Label bars
  (`<div data-section-pages-label …>`) may precede a wrapper — ignore them. Includes on this page are header-group
  panels, **not** template sections, and the page is not a template (`build-page/scripts/scan-page.py` reports
  them as panels).
- **Older designs** — `megamenus.html` with bare includes (no wrapper): the index is unknown. Propose one from
  the design header's nav order, then ask.
- **Header nav** — the design header is base-3 `menu-horizontal` markup verbatim
  (`li.xo-menu-horizontal__item` > `a.xo-menu-horizontal__link` +
  `<xo-mega-menu class="xo-menu-horizontal__mega-menu" xo-name="header-mega-menu" xo-index="N">`), and its mobile
  drawer is base-3 `menu-hamburger`. The port keeps `header.liquid` + `render 'menu-horizontal'` /
  `render 'menu-hamburger'` and only restyles (`./header-port.md` § base-3). Nav links come from `main-menu`, so
  the design's nav order must equal the store's `main-menu` order — say so in the hand-off.

Panel design shape:

```html
<section class="xo-section xo-megamenu-x" style="--section-pt:…; --section-pb:…; --mobile-section-pt:…; --mobile-section-pb:…">
  <xo-container>
    <div class="xo-megamenu-x__panel">…</div>      ← ONE top element; all panel SCSS keys on it
  </xo-container>
</section>
```

## 3. Porting one panel — A/B ladder

| Step | Action | When |
|---|---|---|
| A | **Reuse** an existing `src/groups/headers/megamenu-*/` — set its settings in `header-group.json`, restyle its `.global.scss` | Its markup already has the design panel's structure (same columns / rail / card grid); only content and paint differ |
| B | **Create** `src/groups/headers/megamenu-<x>/` per §4 | No existing panel matches structurally |

Creating a panel folder is allowed (it adds an addable header-group section, not a second header), but **ask
once per run**, listing every panel that needs a new folder — not once per panel. The audit for A is the same
two-sided read as any section (Step 1): the design panel HTML + SCSS against each existing panel's liquid + SCSS.

## 4. The panel section files

Mirror `src/groups/headers/megamenu-journal/` — read it before writing:

```
src/groups/headers/megamenu-<x>/
├── megamenu-<x>.liquid
├── schema.js
├── megamenu-<x>.global.scss
└── preset-1.js            ← only when the panel ships a preset (base-3 megamenu-shop does)
```

**`megamenu-<x>.liquid`**

```liquid
{% liquid
  assign index_nav = section.settings.index_nav
  # … read the panel's own settings
%}

{% capture content %}
  <div class="xo-megamenu-<x>__panel">
    {%- comment -%} the inner of the design's <xo-container>, settings-driven {%- endcomment -%}
  </div>
{% endcapture %}

<template xo-mega-menu-name="header-mega-menu" xo-mega-menu-index="{{ index_nav }}">
  <div data-id="{{ section.id }}">
    {% render 'section', content: content %}
  </div>
</template>
```

- `content` = the inner of the design's `<xo-container>`: the `__panel` element, with copy, images, links and
  lists lifted into settings (`./data-to-settings.md`). Drop the design's own `<section>` / `<xo-container>` —
  `render 'section'` supplies both (`src/snippets/_base/section/section.liquid`).
- `render 'section'` takes no class param, so the design's `.xo-megamenu-<x>` root class is gone. That is why
  every panel rule keys on `.xo-megamenu-<x>__panel` and its BEM elements — port the SCSS unchanged.

**`schema.js`**

```js
export const schema = createSectionSchema({
  name: "Mega menu — <X>",
  disabled_on: {},
  enabled_on: { groups: ["header"] },
  settings: [
    {
      type: "select",
      id: "index_nav",
      label: "Menu assignment location",
      options: [{ value: "0", label: "Item 1" }, /* … */ { value: "9", label: "Item 10" }],
      default: "N",                      // the design wrapper's xo-mega-menu-index
    },
    // … the panel's own settings
    { type: "header", content: "General settings" },
    ...sectionSchemaSettings({ padding_top: <pt>, padding_bottom: <pb> }),
  ],
});
```

- Design `--section-pt` / `--section-pb` (rem × 10 = px) → `sectionSchemaSettings({ padding_top, padding_bottom })`.
  `--mobile-section-pt/pb` → `inherit_desktop_padding: false` + `top_padding_mobile` / `bottom_padding_mobile`
  in the `header-group.json` entry (and the preset, when there is one).
- Run `validate-schema.py src/groups/headers/megamenu-<x>/` after every edit.

## 5. `header-group.json` wiring

One entry per panel, plus its id in `order` (after `header`):

```json
"megamenu_products_AbC123": {
  "type": "megamenu-products",
  "name": "Mega menu — Products",
  "settings": { "index_nav": "1", "inherit_desktop_padding": false, "top_padding_mobile": 24 }
}
```

`index_nav` is a **string** (select value). A reused panel (step A) serving two menu items = two entries of the
same type with different `index_nav`. Check the file with
`validate-templates.py src/groups/headers/header-group.json` (`--all` only covers `src/pages/`).

## 6. Frame styles — desktop and mobile

The frame is the `<xo-mega-menu>` box the panel is cloned into; the panel is what's inside it.

| Design source | Port target |
|---|---|
| Shared frame defaults (position, fade, border, `visibility` gating) | base-3 `menu-horizontal.global.scss` / `menu-hamburger.global.scss` — the studio previews with verbatim copies. **Never edit them in the port** |
| Project-wide frame look — design header SCSS `.xo-header .xo-menu-horizontal__mega-menu { … }` | `src/groups/headers/header/header.global.scss` |
| Per-panel frame — panel SCSS `.xo-menu-horizontal__mega-menu:has(.xo-megamenu-<x>__panel) { … }` (e.g. a narrower width aligned with `calc(var(--xo-left) * 1px)`) | `megamenu-<x>.global.scss`, unchanged |
| Per-panel mobile — panel SCSS `.xo-menu-hamburger__mega-menu .xo-megamenu-<x>__panel …` | `megamenu-<x>.global.scss` — not `menu-hamburger.global.scss` (base-3 piled its own panels' fixes there; new ports keep them with the panel) |

`menu-hamburger.global.scss` already zeroes `.xo-section` padding inside `.xo-menu-hamburger__mega-menu`, so the
mobile panel sits flush in the drawer; the design's mobile overrides apply on top of that.

## 7. Wiring checklist

1. List the panels: wrapped includes on the megamenu page(s) with their `index_nav`
   (`scan-page.py megamenu`).
2. Per panel: ladder A (reuse) or B (new folder — one question for all new ones), then §4.
3. `header-group.json`: one entry per panel + `order`, `index_nav` as a string.
4. Frame SCSS per §6.
5. `validate-schema.py` on each panel folder, `validate-templates.py` on the group JSON, build; hover each
   top-level item on desktop and open each drawer item on mobile (`editor-qa`).
6. Hand-off: the store's `main-menu` order must match the design nav, otherwise panels open under the wrong item.

## 8. When the design has no mega menu

Leave the existing `megamenu_*` entries in `header-group.json` alone — harmless until a template index matches a
link — or, for a cleaner editor, delete them from `sections` AND `order`. Don't delete the panel folders.

## Related

- `src/groups/headers/megamenu-journal/` — reference panel (liquid + schema + global SCSS)
- `src/groups/headers/header-group.json` — panel instances + `index_nav`
- `src/snippets/_base/section/section.liquid` — the wrapper `render 'section'` emits
- `src/snippets/menu/menu-horizontal/menu-horizontal.liquid` — desktop `<xo-mega-menu>` per link
- `src/snippets/menu/menu-hamburger/menu-hamburger.liquid` — mobile `<xo-mega-menu>` per drawer item
