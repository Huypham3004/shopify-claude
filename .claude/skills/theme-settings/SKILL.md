---
name: theme-settings
description: "Install and configure the <xo-theme-settings> floating 'try the theme' panel on a Shopify DEMO store: a fixed button opens a drawer where visitors swap header / footer / any section for other designs (read from Liquid showcase pages), change colors, corner radius, fonts, toggle classes, hide sections, apply presets, or jump to other preset demo stores; chosen fields can instead sit as a small inline button on the section itself (xo-popover). Use this skill WHENEVER the user wants a demo customizer / style switcher / 'theme settings panel' / 'bảng tuỳ biến' / 'cho khách thử đổi header footer trên demo' / 'nút cài đặt nổi trên store demo' / 'đổi giao diện section ở demo' / 'link sang các preset demo' / 'nút setting inline trên section' / 'trang showcase hero header footer' — even if they don't name xo-theme-settings. It audits the whole theme first, interviews the user for missing choices, then writes the component, the schema and the layout hook. NOT for Shopify's own theme editor settings (settings_schema.json for merchants) — that is the schema skill."
argument-hint: "<what visitors should be able to change> (e.g. 'đổi 3 kiểu header, 2 footer, màu chính, bo góc, link sang 2 preset')"
---

# /theme-settings — demo-store customizer (`<xo-theme-settings>`)

## Identity

One job: put a working `<xo-theme-settings>` panel on the theme's **demo storefront** with a schema that matches
**this** theme — its real sections, its real CSS variables / classes, its real corner-radius mechanism — so a
prospective buyer can preview variations live, then Apply or Reset.

The component already exists (bundled in `assets/theme-settings.ts`); this skill does not redesign it. The value
this skill adds is **correct configuration**: targets that actually match the theme's DOM, showcase pages that
actually hold the variants (markers + sections the panel can cut out), CSS variables / classes the theme actually
reads. A schema written from guesses renders a panel whose buttons do nothing — that is the failure mode to avoid,
and why the audit comes before any writing.

How swaps work (so the audit looks for the right things): each `section-swap` field names a **showcase page**
(`"page": "{{ pages['hero-showcase'].url }}"`). When the visitor clicks (opens the drawer / an inline button), the
panel fetches that page once; every marker — a section keyed `heading_<value>`, or `.xo-demo-hf__heading` on the
header/footer demo layout — becomes an option, and the section after it replaces the live target. Variants therefore
render with their **saved settings**. Fields with `inline` leave the drawer and sit as a small button on a section.

Chat in the user's language; write code, schema labels the user didn't dictate, comments and file contents in
English (project convention). Visible panel labels follow whatever language the user wants their visitors to see —
ask if unclear (default: the store's main language).

## When to use / not

- Use: a floating settings / style-switcher panel for the demo store; letting visitors swap header/footer/section
  designs, colors, radius, fonts; preset cards linking to other demo stores; editing an existing
  `<xo-theme-settings>` schema.
- Not: merchant-facing theme settings in the Shopify editor (`settings_schema` → `schema` skill); building the
  showcase pages / variant sections themselves (`design-to-liquid` / `build-page`); authoring a brand-new web component
  (`web-components`).

## Workflow

### 1. Audit the theme first (always, before asking or writing)

Read `references/theme-audit.md` and run its checklist. Minimum to know before step 2:

- How scripts are loaded: the Vite entry `src/main.ts` (the component is imported there explicitly). Are `xo-critical` and
  `xo-webcomponents` (JS **and** CSS) loaded in `layout/theme.liquid`? The panel needs both (xo-modal, xo-collapse,
  xo-popover for inline fields).
- Swappable areas and their **showcase pages**: live wrapper ids (`shopify-section-sections--…__header`,
  `…template--…__hero_intro` → `match` on the key suffix), page templates laid out as `heading_<value>` + variant,
  the header/footer demo layout with `.xo-demo-hf__heading` + `demo-*-group`s, and the page handles. Missing pages
  are a blocker for that field — report them (building pages is `build-page` / `design-to-liquid`).
- Global look controls the theme already has: corner radius (e.g. `settings.corner_radius` →
  `xo-border-radius--{none|xs|sm|md|lg}` on **body** or **html** — check `layout/theme.liquid`), color scheme CSS
  variables (where `--color-*` are emitted, e.g. a `xotiny-theme` snippet), typography variables, button style
  classes, dark mode attribute.
- Whether a `<xo-theme-settings>`, `src/theme-settings*.ts` or an `import "./theme-settings-loader"` (or an old eager `import "./theme-settings"` — replace it with the loader) in `src/main.ts` already exists (then you are editing, not
  installing).

Summarize what you found to the user in 5–10 lines before asking anything.

### 2. Interview for what's missing

Only ask what the request + audit don't already answer. Use `AskUserQuestion` (2–4 questions per round, offer a
recommended option first). Typical gaps — see `references/interview.md` for the full question bank:

- Which areas are swappable, which **showcase page** (handle) holds each area's variants, all variants or a fixed
  list. If a page doesn't exist yet, say so; the schema can target the agreed handle and light up once published.
- Which fields go **inline** (on the section, saved instantly) vs. in the drawer; inline corner and button look.
- Which global controls to expose (radius, accent color, font pairing, button style, dark mode, section visibility).
- Preset demo stores for `link` cards (URLs, open in new tab?, keep current path?).
- Where/when to show the panel: every page, only on the demo store (guard by a theme setting, by
  `shop.permanent_domain`, or always), and `{% unless request.design_mode %}`.
- Button label/position, drawer title, footer button labels, visible-label language.

Don't invent showcase pages / handles, URLs or brand colors — ask. If the user says "you decide", choose sensibly from the
audit and state the choices.

### 3. Write the files

1. **Component (lazy-loaded)**: copy both files directly into the theme's `src/` (not `src/scripts/`, which is
   auto-imported by `import.meta.glob` and would make the component eager again):
   - `assets/theme-settings-loader.ts` → `src/theme-settings-loader.ts` (~0.8 KB gzip, the only part in the main bundle);
   - `assets/theme-settings.ts` → `src/theme-settings.ts` (~17 KB gzip, loaded by the loader via `import()` → Vite
     makes it a separate chunk).
   Then import only the loader in **`src/main.ts`**: `import "./theme-settings-loader";` (never also import
   `./theme-settings` statically, never add the import twice). Skip copies that are already identical/newer. Don't
   edit the component to fit a schema — the schema adapts to the theme.
   Why: the panel then costs nothing at page load (Lighthouse/LCP/TBT unaffected); the chunk loads when the visitor
   hovers/clicks the button, when the browser is idle ~3.5 s after load, or right away if the visitor has applied
   values saved. It does not load for bots (PSI/GTmetrix) or in the theme editor.
2. **Schema**: build it per `references/schema-reference.md`. Rules that matter most:
   - `section-swap.target`: prefer `match` (id suffix like `"__header"`, or a class on `.shopify-section`), then
     `selector`, `index` last (fragile). Never the numeric part of an id.
   - `section-swap.page` = `"{{ pages['<handle>'].url }}"`. Omit `options` to offer every marker on the page; list
     `options` (`{ value, label?, image? }`) only to restrict / reorder / add thumbnails. Values come from the page:
     `heading_banner` → `banner`, "Editorial header" → `editorial-header`. Header + footer on one page → `pick`.
     There is no `section` key on options any more (old `?section_id=` schemas must be migrated).
   - `inline`: `true` (own section) · `"__key"` · `{ section, position, label, button }` — see schema-reference §5.
     Inline fields don't appear in the drawer and save on change.
   - Global radius: `{ "type": "select", "id": "radius", "target": "<body|html per audit>", "class": "xo-border-radius--", … }`.
   - Colors/ranges target the CSS variables the theme actually reads.
   - Thumbnails (optional for section-swap): inline SVG data URIs (see step 4) via `options` entries keyed by value;
     keep `image` keys so the user can swap in screenshots later.
   - Every id unique; preset `values` reference existing ids.
   - Write ONE schema for the whole theme (home, product, collection…): fields whose target isn't on the current page
     are hidden automatically and applied values carry across pages. So include page-specific sections (hero, product
     gallery…) with a `target` that only matches on those pages, not a schema per template.
3. **Liquid hook**: a small snippet (follow the theme's snippet convention — consult the `snippet` skill) that
   captures the JSON and outputs `<xo-theme-settings xo-schema="{{ schema_json | strip_newlines | escape }}"
   xo-preload="idle">` containing the **static button + critical CSS** from `assets/static-button.liquid` (shows
   instantly without JS, fixed size → no CLS; the component adopts that exact button when it loads),
   rendered from `layout/theme.liquid` just before `</body>` inside the agreed guard. `| escape` is mandatory —
   unescaped JSON quotes truncate the attribute. Optional `<template xo-inline-button>` inside the element for custom
   inline-button HTML. Template: `references/liquid-hook.md`.

### 4. Thumbnails

Generate SVG data URIs with `node scripts/thumb.mjs <kind> [...]` (kinds: header-left, header-center,
header-burger, header-topbar, footer-columns, footer-newsletter, footer-dark, hero-left, hero-split, hero-full,
grid, image-text, swatch:<hex>, preset:<hex>,<hex>). `--list` prints all kinds; `--json` prints a map. Pick the
kind closest to each variant's layout so visitors can tell options apart; the user can later replace any `image`
with a real screenshot URL.

### 5. Validate and verify

- `node scripts/validate-schema.mjs <schema.json|snippet.liquid> --theme src` (add `--placeholders` when the user
  agreed to build some showcase pages later) — checks structure (same rules as the component: `page` on every
  section-swap, no obsolete `section` options, `inline` shapes), that the theme has showcase markers (page templates
  with `heading_*` keys or `.xo-demo-hf__heading`), preset values point to real ids, link URLs are http(s), radius
  class prefix matches the theme. Fix every error; review warnings.
- If a dev server / preview is available (playwright MCP or the theme's preview URL), open a page, click the button,
  try each field once (each swap lists the page's variants with the right labels; each inline button opens its
  popover and swaps), and confirm no console errors. Also open each showcase page and check every marker is followed
  by the intended section. If not, say what you couldn't verify.

### 6. Hand off

Tell the user: files changed, how to show/hide the panel, which showcase pages must exist / be published (and any
still missing), that adding a variant = adding a `heading_<value>` + section to the page (no schema edit unless
`options` is listed), how to replace thumbnails with screenshots, and the behaviour rule (drawer changes preview
live; **Áp dụng/Apply** saves & closes; **Đặt lại/Reset** restores the original & keeps the drawer open; **X / Esc /
button** resets & closes; **inline** fields save on change and survive Reset). Requests happen only when the visitor
clicks (plus on load for a saved swap).
Mention that theme scripts that only re-init on `shopify:section:load` inside `Shopify.designMode` won't re-init a
swapped header on the live demo — the panel also fires `xo:dom:load` on the new section; theme scripts should listen to
it (xo-webcomponents V1.9.29+ already does, re-running `[xo-measure]` / `xo-hover` setup inside the new section).

## References

| File | Read when |
|---|---|
| `references/theme-audit.md` | Step 1 — what to inspect and how to map theme facts to schema fields |
| `references/interview.md` | Step 2 — question bank with recommended defaults |
| `references/schema-reference.md` | Step 3 — every schema key, field type, behaviour, events, API |
| `references/liquid-hook.md` | Step 3 — snippet + layout templates and guard options |
| `references/example-schema.json` | A complete working schema to adapt (do not paste blindly) |
| `scripts/thumb.mjs` | Step 4 — SVG thumbnail data URIs |
| `scripts/validate-schema.mjs` | Step 5 — schema + theme cross-check (showcase markers, inline) |
| `assets/theme-settings-loader.ts` | Tiny loader imported from `src/main.ts` |
| `assets/theme-settings.ts` | The component (lazy chunk) |
| `assets/static-button.liquid` | Static button + critical CSS to paste inside the element |
