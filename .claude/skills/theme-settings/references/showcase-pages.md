# Building showcase pages

A `section-swap` field lists whatever markers its showcase page renders, so the page is the real deliverable: each
variant renders there with its saved settings, and the panel cuts it out. This file covers generating those pages
with `scripts/scaffold-showcase.mjs`, the two page shapes, the copy plugin, and what the user must do in the store.

## Contents
1. Two page shapes
2. Generate with the script
3. After generating: content, look, verification
4. The demo-files copy plugin
5. Store checklist
6. Areas beyond hero / header / footer

## 1. Two page shapes

| Area kind | Examples | Page shape | Marker |
|---|---|---|---|
| Template section | hero, featured products, image-with-text, testimonials | `src/pages/demo/page.<area>.all.json`: `heading_<value>` + variant, repeated | section key `heading_<value>` (a `demo-heading` section) |
| Section group | header, footer, announcement bar | demo layout `theme.<area>.liquid` that stacks `demo-<area>-<look>-group`s + `page.<area>.all.json` using that layout | `.xo-demo-hf__heading` element printed by the layout |

Groups cannot live inside `<main>`, so a group area needs its own layout; one page per area keeps the "first
section after the marker" rule unambiguous (header and footer on one page need `pick`, see `schema-reference.md` §4).

## 2. Generate with the script

Run from the theme root after the user confirmed the spec. It never overwrites (use `--force` deliberately) and
prints the store checklist.

```bash
S=.claude/skills/theme-settings/scripts/scaffold-showcase.mjs
# template sections: one marker + section per type; values / labels default from the type names
node $S template --area hero --sections hero,hero-banner,hero-parallax,hero-spotlight,hero-split \
     --values intro,banner,parallax,spotlight,split --labels "Default,Banner,Parallax,Spotlight,Split"
# groups: looks = the values of the section's `layout` select (audit lists them)
node $S group --area header --looks default,editorial,overlay,pill
node $S group --area footer --looks default,campaign,compact
node $S … --dry      # preview what would be written
```

What it writes:
- File naming: `.all.json` ships to every preset build (recommended — one showcase page serves every demo store);
  `--preset preset-N` writes `.preset-N.json` for a store-specific page. Check how the theme's submission build
  treats `src/pages/demo/` — demo templates must not end up in the Theme Store package.
- **template**: copies each variant's settings + blocks from the first template in `src/pages` that already uses the
  type (home presets first — real demo content and images), else the compiled preset in `shopify/sections/`. Adds
  `src/pages/demo/demo-heading/` from `assets/demo-heading/` when the theme has no `demo-heading` section; if one
  exists but its guard only allows one `template.suffix`, it says so — widen the guard (the asset version shows on
  any suffixed page template).
- **group**: one `demo-<area>-<look>-group.json` per look (copy of the live `<area>-group.json` with the area
  section's `layout` set and sticky off), the demo layout (copy of `src/layout/theme.liquid`: the `{% sections
  '<area>-group' %}` call replaced by heading + group per look, the opposite group dropped — a header page shows no
  footer — plus stacking CSS), and `page.<area>.all.json`.

The layout is generated from the current `theme.liquid`: re-run `group … --force` after the main layout changes so
the demo pages keep the same head, scripts and settings.

## 3. After generating

- **Content**: groups copy the live group, so menus / logos match the store. Template variants copy real content when
  some template uses the type; otherwise the preset — tell the user which variants need images or text in the editor
  (the script's notes list the source of each).
- **Look per variant**: settings that only make sense on one look (overlay header over a hero, campaign footer
  newsletter) may need the editor once the page exists — variants render with what is saved on the showcase page.
- **Stacking**: the layout keeps absolute / overlay headers in flow (`[class*='--absolute'] { position: relative }`)
  so they don't cover each other; check the theme's absolute class names match (`grep -rn "\-\-absolute" src/snippets/header-layout`).
- **Verify**: open the page on the dev store, check every marker is followed by its section, then
  `node scripts/validate-schema.mjs --url <store>/` — it fetches each field's page and lists the markers it found.

## 4. The demo-files copy plugin

`vite-xotiny` copies layouts only from `src/layout/` and groups only from `src/groups/`, so demo files under
`src/pages/demo/` need a small plugin in `vite.config.js` (the audit reports whether it exists). Shape used by Folio:

```js
function demoFiles() {
  const patterns = ["src/pages/demo/**/theme.*.liquid", "src/pages/demo/**/*-group.json"];
  // copy layouts → shopify/layout/, groups → shopify/sections/; on build apply the same vite-tag → asset_url rewrite
  // vite-xotiny applies to src/layout/*.liquid; watch the same globs in configureServer.
}
```

Copy Folio's implementation (`vite.config.js`, `demoFiles()`) rather than re-deriving it; page templates
(`page.*.json`) under `src/pages/` are already picked up by the normal pages pipeline.

## 5. Store checklist

Pages are store content — the theme cannot create them. For every showcase page tell the user, per demo store:

1. Online Store → Pages → Add page, title e.g. "Header", handle `header` (the handle the schema uses:
   `pages['header'].url`).
2. Theme template: `page.header` / `page.hero` (shown as "header" / "hero" in the picker). The build strips `.all`
   (`page.header.all.json` → `templates/page.header.json`, shipped to every preset); a `page.<area>.preset-N.json`
   ships only in preset N's build, so the other stores have no such template. A page left on the default `page`
   template renders no markers — the panel shows "no variants" (this is the common failure).
3. Visible / published; not password-gated on a different domain.
4. Re-check with `validate-schema.mjs --url`.

## 6. Areas beyond hero / header / footer

Same two shapes cover the rest — choose by where the section lives:
- **Any template-section family** the audit lists (featured, product layouts, testimonials, collection lists):
  `template` mode, inline field on that section (`inline: "__<key>"` when the field's target differs).
- **Announcement bar**: a group section in the header group → `visibility` field (show / hide) is usually enough;
  a swap needs a `group` page whose looks differ by settings.
- **Popups**: they open on their own triggers, so a swap is rarely useful; prefer a `link` to a popup showcase page
  or a `toggle` that forces one open, if the theme supports it.
- **Product / collection templates**: these are whole templates, not sections — use `link` cards to product pages
  that use each template (`/products/<handle>?view=<suffix>` works for alternate templates) instead of a swap.
