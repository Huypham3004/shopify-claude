---
name: theme-settings
description: "Install and configure the <xo-theme-settings> floating 'try the theme' panel on a Shopify DEMO store: a fixed button opens a drawer where visitors swap header / footer / any section for other designs (read from Liquid showcase pages), change colors, corner radius, fonts, toggle classes, hide sections, apply presets, or jump to the other preset demo stores; chosen fields can instead sit as a small inline button on the section itself (xo-popover). It audits the whole theme with a script, grills the user round by round (recommended answers, decision tree) into a confirmed spec, GENERATES the showcase pages the swaps read from (heading_<value> page templates, header / footer demo layouts + demo groups), captures each variant and draws its thumbnail, then writes the component, schema and layout hook and verifies them on the store. Use this skill WHENEVER the user wants a demo customizer / style switcher / 'theme settings panel' / 'bảng tuỳ biến' / 'cho khách thử đổi header footer trên demo' / 'nút cài đặt nổi trên store demo' / 'đổi giao diện section ở demo' / 'link sang các preset demo' / 'nút setting inline trên section' / 'tạo trang demo / trang showcase hero header footer' / 'thêm ảnh cho lựa chọn' — even if they don't name xo-theme-settings. NOT for Shopify's own theme editor settings (settings_schema.json for merchants) — that is the schema skill."
argument-hint: "[what visitors should be able to change] (optional — the interview asks; e.g. 'header, footer, hero inline, bo góc, link sang các preset')"
---

# /theme-settings — demo-store customizer (`<xo-theme-settings>`)

## Identity

One job: put a working `<xo-theme-settings>` panel on the theme's **demo storefront** with a schema that matches
**this** theme — its real sections, its real CSS variables / classes, its real corner-radius mechanism — so a
prospective buyer can preview variations live, then Apply or Reset.

The component already exists (bundled in `assets/theme-settings.ts`); this skill does not redesign it. The value
this skill adds is **correct configuration and the pages behind it**: targets that match the theme's DOM on every
preset store, showcase pages that actually hold the variants, CSS variables / classes the theme actually reads, and a
spec the user agreed to. A schema written from guesses renders a panel whose buttons do nothing; a page the store
never assigned to its showcase template renders no variants — those are the failure modes to avoid, and why the audit
and the interview come before any writing.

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
  designs, colors, radius, fonts; preset cards linking to other demo stores; building the showcase pages those swaps
  read from; thumbnails for the options; editing an existing `<xo-theme-settings>` schema.
- Not: merchant-facing theme settings in the Shopify editor (`settings_schema` → `schema` skill); porting a NEW variant
  section from a design (`design-to-liquid` — this skill stacks sections that already exist); authoring a brand-new
  web component (`web-components`).

## Workflow

```
1 Audit (script)  →  2 Interview (rounds → spec, user confirms)  →  3 Showcase pages (generate)
→  4 Component + schema + hook  →  5 Thumbnails (capture → draw)  →  6 Verify (file, --url, browser)  →  7 Hand off
```

### 1. Audit the theme (always first)

```bash
node .claude/skills/theme-settings/scripts/audit-theme.mjs
```

It inventories what the panel could expose — swappable families, header / footer looks, the first section of every
home preset, live groups, global controls, existing showcase pages and demo layouts, preset demo stores — and warns
about traps (keys that differ per preset, no copy plugin, no xo-webcomponents). Dig deeper with
`references/theme-audit.md` where it flags something. If `.agent-state/THEME-SETTINGS.md` exists, read it: you are
updating an agreed spec, not starting over.

Summarize the findings to the user in 5–10 lines before asking anything.

### 2. Interview → spec

Follow `references/interview.md`: decisions as a tree, one round per frontier, every question with a recommended
answer built from the audit, facts looked up instead of asked. Header and footer are always in scope; presets & links
(cards to the other demo stores) are always proposed. When the frontier is empty, write
`.agent-state/THEME-SETTINGS.md` from the template there, show it, and **wait for confirmation** — the spec is what
every later step (and every later run) builds from. If the user says "you decide", decide from the audit, write the
spec anyway and state the choices.

### 3. Build the showcase pages

For every area whose page is missing (or that the user wants rebuilt), generate it with
`scripts/scaffold-showcase.mjs` — `references/showcase-pages.md` has both shapes (template sections →
`page.<area>.all.json` with `heading_<value>` markers; groups → demo layout + demo groups + `page.<area>.all.json`), the
copy plugin they need, and the **store checklist** (create page, handle, assign template, publish) the user must do —
pages are store content, the theme cannot create them. Then validate templates
(`validate-templates.py` if the project has it).

### 4. Write the component, schema and hook

1. **Component (lazy-loaded)**: copy `assets/theme-settings-loader.ts` → `src/theme-settings-loader.ts` and
   `assets/theme-settings.ts` → `src/theme-settings.ts` (directly in `src/`, not `src/scripts/` — that folder is
   auto-imported eagerly). Import only the loader in `src/main.ts`: `import "./theme-settings-loader";`. Skip copies
   that are already identical. Don't edit the component to fit a schema — the schema adapts to the theme.
   Why: the panel costs nothing at page load; the chunk loads on hover / click, when idle ~3.5 s after load, or at once
   for a visitor with saved values; never for bots (PSI) or in the theme editor.
2. **Schema** (`references/schema-reference.md`), straight from the spec:
   - `section-swap.target`: `match` on a part of the section key that is the same on **every** preset store
     (`"__header"`, `"__hero_"`), then `selector`; `index` only when the user insists (it shifts with header-group
     sections). Never the numeric part of an id.
   - `page` = `"{{ pages['<handle>'].url }}"`; `options` to order, drop the variant that duplicates "Store default",
     and attach thumbnails (`{ value, label?, image? }`, `"default"` relabels / illustrates the built-in option).
   - `inline`: `true` · `"__key"` · `{ section?, position, label, button }` — bottom corners for the first section
     (overlaying headers swallow its top corners).
   - Globals per the audit (radius `select` with `class: "xo-border-radius--"` on the element the layout uses).
   - **Presets & links group**: a `link` field with one card per demo store (`label`, `url`, `keep: true` to stay on
     the same path) and, if agreed, `preset` buttons whose `values` reference existing field ids.
   - ONE schema for the whole theme — fields whose target is absent are hidden per page.
3. **Liquid hook** (`references/liquid-hook.md`): snippet capturing the JSON →
   `<xo-theme-settings xo-schema="{{ … | strip_newlines | escape }}" xo-preload="idle">` with the static button from
   `assets/static-button.liquid`, rendered before `</body>` inside the agreed guard and `{% unless request.design_mode %}`.
   Keep Liquid control flow out of the JSON when possible (the file validator can't parse it).

### 5. Thumbnails

Per `references/thumbnails.md`: capture every variant on its showcase page with the Playwright MCP, look at the
screenshots, and draw a 160×100 SVG wireframe per variant (start from `scripts/thumb.mjs` kinds; `--list`). "Store
default" gets the `current:<area>` sketch. Bars, never `<text>`. Re-capture when a variant changes.

### 6. Validate and verify

- `node scripts/validate-schema.mjs <snippet.liquid> --theme src` — structure + theme cross-check.
- `node scripts/validate-schema.mjs --url <store or dev URL>/` — the schema the store actually renders: empty
  `page` values (missing page), and for each field fetches its showcase page and lists the markers found — a page on
  the default template shows up here as "no markers".
- Browser (Playwright MCP): open the drawer and every inline button once, pick a variant per field, reload (saved
  swaps re-apply), Reset; no console errors from the panel. To test a guarded panel on a dev theme, flip the guard
  temporarily and revert it — never leave a test default behind.

### 7. Hand off

Tell the user: files changed; the store checklist still open (pages / templates / publish, per demo store); how the
panel is shown / hidden; that adding a variant = adding a marker + section on the showcase page **plus** an `options`
entry when the field lists options; how to swap thumbnails for screenshots; the behaviour rule (drawer previews live;
**Apply** saves & closes; **Reset** restores & stays open; **X / Esc / button** resets & closes; **inline** fields
save on change and survive Reset). Mention that theme scripts re-initialising only on `shopify:section:load` inside
`Shopify.designMode` should also listen to `xo:dom:load` (xo-webcomponents V1.9.29+ does). Update the spec file's
checklist with what is still open.

## References

| File | Read when |
|---|---|
| `references/theme-audit.md` | Step 1 — what the audit script covers, manual greps, mapping facts to fields |
| `references/interview.md` | Step 2 — decision tree, rounds, recommended answers, spec template |
| `references/showcase-pages.md` | Step 3 — page shapes, scaffold script, copy plugin, store checklist, other areas |
| `references/schema-reference.md` | Step 4 — every schema key, field type, behaviour, events, API, gotchas |
| `references/liquid-hook.md` | Step 4 — snippet + layout templates and guard options |
| `references/example-schema.json` | A complete working schema to adapt (do not paste blindly) |
| `references/thumbnails.md` | Step 5 — capture each variant, draw the SVG, "Store default" sketch |
| `scripts/audit-theme.mjs` | Step 1 — theme inventory (`--json` for details) |
| `scripts/scaffold-showcase.mjs` | Step 3 — generate showcase templates / demo layouts / demo groups |
| `scripts/thumb.mjs` | Step 5 — SVG wireframe kinds to start from |
| `scripts/validate-schema.mjs` | Step 6 — file mode + `--url` mode (rendered schema + showcase markers) |
| `assets/theme-settings-loader.ts` · `assets/theme-settings.ts` | Step 4 — loader (main bundle) + component (lazy chunk) |
| `assets/static-button.liquid` | Step 4 — static button + critical CSS inside the element |
| `assets/demo-heading/` | Step 3 — marker section copied into themes that have none |
