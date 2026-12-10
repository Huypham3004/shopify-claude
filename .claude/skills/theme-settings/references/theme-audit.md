# Theme audit for `<xo-theme-settings>`

Goal: collect facts so every schema entry points at something real. Read files with bounded limits; prefer `grep`
/ `ls` over reading whole files. Paths below follow the XO theme layout (`src/…`); adapt if the theme differs.

**Start with the script** — it covers §1–§4 in one pass and prints the candidates the interview is built from:

```bash
node .claude/skills/theme-settings/scripts/audit-theme.mjs          # human report
node .claude/skills/theme-settings/scripts/audit-theme.mjs --json   # for reasoning over details
```

It reports: runtime + existing install (and its guard) · swappable families (section-name families, header / footer
`layout` looks, popups, announcement bar) · the first section of every home preset (the inline hero target, with a
warning when keys differ per preset) · live groups per preset (what an `index` target would have to count) · global
controls (radius class target, color / font variables, setting ids) · existing showcase pages, demo layouts, demo
groups and the copy plugin · preset demo stores (`demo-live/stores.json`, `package.json` `theme:serve*`) for link
cards. Use the greps below to dig into anything it flags, or when the theme doesn't follow the XO layout.

## 1. Runtime prerequisites

```bash
grep -n "xo-critical\|xo-webcomponents\|main.ts\|vite-tag\|</body>" src/layout/theme.liquid
grep -rn "xo-webcomponents" src/snippets --include=*.liquid -l | head   # scripts may be loaded from a snippet (e.g. 'scripts')
sed -n 1,40p src/main.ts                      # Vite entry: the LOADER is imported here (import "./theme-settings-loader";)
ls src/theme-settings*.ts 2>/dev/null          # already installed?
grep -rn "import.meta.glob" src/utils src/main.ts | head   # folders auto-imported eagerly — the component must NOT live there
```

Need: `xo-critical` (provides `@xo/utils` / `window.XotinyUtils`) and `xo-webcomponents` JS **and** CSS (xo-modal,
xo-collapse, and xo-popover for inline fields). If the JS bundle isn't loaded on the storefront, stop and tell the
user — the panel cannot open.

Check decorators are enabled for TS (`experimentalDecorators` in `tsconfig.json`) — the component uses
`@customElements`. Other theme `.ts` files using `@customElements` (e.g. in `src/scripts/`) are enough evidence.

## 2. Sections that can be swapped → showcase pages

section-swap reads its variants from **showcase pages** (one fetch per page, see `schema-reference.md` §4), not
from `?section_id=`. For each swappable area find (or plan) its page:

```bash
ls src/groups/*/ ; cat src/groups/headers/header-group.json | head -60    # live header group: section keys + types
find src/pages -name "page.*.json" | xargs grep -l '"heading_' 2>/dev/null  # page templates already laid out as showcases
grep -rln "xo-demo-hf__heading" src 2>/dev/null                           # demo layout for header / footer groups
grep -rn "showcase" src/pages src/layout src/groups 2>/dev/null | head
```

**Template sections (hero, featured collection, image-with-text…)** — a page template (`src/pages/page/page.<name>.json`
in this theme family → `templates/page.<name>.json`) whose `order` alternates a heading section and the variant:

```json
{
  "sections": {
    "heading_intro":  { "type": "<a heading / rich-text section>", "settings": { "title": "<em>Default</em> hero" } },
    "hero_intro":     { "type": "hero", "settings": { … } },
    "heading_banner": { "type": "<same heading section>", "settings": { "title": "<em>Banner</em> hero" } },
    "hero_banner":    { "type": "hero-banner", "settings": { … } }
  },
  "order": ["heading_intro", "hero_intro", "heading_banner", "hero_banner"]
}
```

- Section key `heading_<value>` → wrapper id `…__heading_<value>` → option value `<value>`; its first `h1`–`h6` is the
  option label. Any section type that prints a heading works (reuse the theme's section-heading / rich-text section;
  don't invent one if one exists).
- The variant's key should share a suffix with the live target so `target.match` fits both (live home `hero_intro`,
  showcase `hero_banner` → `match: "__hero_"`), or rely on "first section after the marker".
- A Shopify page using that template must exist and be published; note its handle (`hero-showcase`) for
  `pages['hero-showcase'].url`.

**Section groups (header, footer, announcement)** — groups can't be placed in `<main>`, so the theme needs a demo
layout (e.g. `layout/theme.header-footer.liquid`, a copy of `theme.liquid` whose header/footer group calls are
replaced) rendering one marker + one group per variant:

```liquid
<header class="xo-section-heading xo-demo-hf__heading"><h2 class="xo-section-heading__title"><em>Default</em> header</h2></header>
{% sections 'demo-header-default-group' %}
<hr class="xo-demo-hf__divider">
<header class="xo-section-heading xo-demo-hf__heading"><h2 class="xo-section-heading__title"><em>Editorial</em> header</h2></header>
{% sections 'demo-header-editorial-group' %}
```

- Each `demo-header-<x>-group.json` holds the variant with its saved settings; `match: "__header"` picks the header
  section and skips helpers in the group (`main-predictive-search`). Value = slug of the heading text.
- Header and footer on ONE page (e.g. `header-footer` with `layout: "theme.header-footer"`): a marker with no fitting
  section falls back to its first section, so the header field would also list the footers. Either use one page per
  area (simplest), or give each field a `pick` — with `pick` there is no fallback, markers without a match are
  skipped: header `"pick": "[id*='__header']"`, footer `"pick": "[id*='__footer']"`.
- Older demo layouts printed `<p class="xo-demo-hf__label">` — not a marker; change it to the heading above.

**Live wrapper ids** (for `target.match`): group sections render `shopify-section-sections--<n>__<key>`, template
sections `shopify-section-template--<n>__<key>`. Match on `__<key>` (never the number). Prefer `match` > `selector` >
`index`.

If a showcase page / layout doesn't exist yet, this skill builds it (`showcase-pages.md`, `scripts/scaffold-showcase.mjs`)
once the spec is confirmed. A page that exists in the store but renders no markers is almost always on the default
`page` template — `validate-schema.mjs --url` detects it.

Report a table: area → live target `match` → showcase page handle (exists? published?) → markers / values found →
inline or drawer.

## 3. Global look controls

```bash
grep -n "border-radius\|corner_radius\|class=" src/layout/theme.liquid | head -20
grep -rn "corner_radius" src/config src/snippets | head
ls src/snippets/settings-adapter/ 2>/dev/null        # XO themes: colors-adapter, typography-adapter, buttons-adapter… print :root vars
grep -hoE -- "--color-[a-z0-9-]+" src/snippets/settings-adapter/colors-adapter.liquid | sort -u
grep -hoE -- "--font-[a-z0-9-]+" src/snippets/settings-adapter/typography-adapter.liquid | sort -u
grep -rlE -- "--color-primary" src | head             # fallback when the adapter lives elsewhere
ls src/config/global-schema/                          # colors, typography, buttons, corner-radius, dark-mode…
```

Map to fields:

| Theme fact | Field |
|---|---|
| `xo-border-radius--{{ settings.corner_radius }}` on `<body>` (or `<html>`) | `select`, `target: "body"` (or `"html"`), `class: "xo-border-radius--"`, options = the setting's values (`none, xs, sm, md, lg`), `default` = current setting value |
| `--color-primary` etc. printed by `settings-adapter/colors-adapter.liquid` (or per color scheme) | `color`, `var: "--color-primary"`, `target: ":root"` (or the scheme selector) |
| Font variables `--font-heading-family` / `--font-body-family` | `select` with `var` and option values that are font stacks the theme already loads (don't add web-font requests unless asked) |
| Button style class on body (`btn-style--pill`) | `select` with `class` prefix |
| Dark mode attribute (`data-theme="dark"`, `xo-dark`) | `toggle` with `attr`/`on`/`off` or `class` |
| Optional section (announcement bar, newsletter) | `visibility` with the same `target` shape as section-swap |

Read the setting's actual option values and current default from `src/config/global-schema/*.js` /
`settings_data` — the radius values in this theme family are `none | xs | sm | md | lg`.

## 4. Existing install

```bash
grep -rn "xo-theme-settings" src --include=*.liquid --include=*.ts | head
```

If present: read the current schema and edit it instead of creating a second instance (two instances would share
the same localStorage keys and fight over the page).

## 5. Theme JS that must survive a swap

```bash
grep -rln "shopify:section:load" src | head
grep -rn "designMode" $(grep -rln "shopify:section:load" src) | head
```

The panel fires `shopify:section:unload` / `shopify:section:load`, then `xo:dom:load`, after swapping. Scripts that
only listen inside `if (Shopify.designMode)` won't re-init the new header on the live demo — list them in the hand-off
and suggest adding an `xo:dom:load` listener (re-init within `event.target`). Also check the theme's
`xo-webcomponents.min.js` version (`console.info('WC V…')`): V1.9.29+ re-runs `[xo-measure]` / `xo-hover` setup on
`xo:dom:load` and re-measures `[xo-measure]` on resize; older bundles leave a swapped header's measured menus wrong.

```bash
grep -rln "xo-measure" src | head            # elements that need the library re-run after a swap
```
