# Interview question bank

Ask only what the request + audit leave open. 2–4 questions per `AskUserQuestion` round, recommended option first,
in the user's language. Skip a question when the audit already answers it (state the answer instead).

## Scope
- **Which areas can visitors change?** (multi-select) Header · Footer · Announcement bar · Hero / other home
  sections · Colors · Corner radius · Fonts · Button style · Dark mode · Show/hide sections · Presets · Links to other
  demo stores.

## Section swaps (per area)
- **Showcase page per area**: which page holds the variants (handle) — found in the audit, or to be built? If it
  doesn't exist: "Build the showcase page first (recommended), or write the schema now against the agreed handle so
  it works once the page is published?" Never guess a handle silently.
- **Which variants?** All markers on the page (recommended — new variants appear without schema edits) vs. a fixed
  list / order (`options` with values).
- **Labels and thumbnails**: labels from the page headings (recommended) or custom; auto SVG thumbnails (replace with
  screenshots later) vs. screenshot URLs now vs. none.

## Inline vs drawer
- **Which fields sit on the section itself (inline) instead of the drawer?** Typical: page-specific swaps (hero,
  featured block) inline; global ones (header, footer, colors, radius, presets) in the drawer. Inline changes save
  immediately and survive Reset — say so.
- **Where** (only when not the field's own section): the section id key (`"__featured"`, recommended), a selector, or
  an index (fragile). **Corner**: top-right (default) / top-left / bottom-right / bottom-left — pick one that doesn't
  cover the section's own controls (header cart icons sit top-right).
- **Button look**: built-in pill (recommended) · theme CSS variables `--xo-ts-inline-*` · own HTML via
  `<template xo-inline-button>` (all buttons, or named per field).

## Global controls
- **Corner radius**: expose all theme values (recommended) or a subset; default = current theme setting.
- **Accent color**: which CSS variable (from audit) and which swatches (brand palette? ask for hex codes; don't invent).
- **Fonts**: only font stacks the theme already loads (recommended) vs. adding web fonts (extra requests).

## Presets & links
- **Presets** (one click applies several values): names + values per preset.
- **Other demo stores** (`link` cards): URLs, labels, open in new tab?, keep the current path (`keep: true`)?

## Placement & behaviour
- **When to show the panel**: only when a theme setting is on (recommended — add a checkbox in the theme's global
  settings) · only on a specific store domain (`shop.permanent_domain == '…'`) · always.
  Always wrap in `{% unless request.design_mode %}` (recommended) so it never runs inside the theme editor.
- **Button**: label, position (`bottom-right` default · `bottom-left` · `middle-right` · `middle-left` · `top-right` ·
  `top-left`).
- **Drawer**: non-blocking (no overlay, page scrolls — recommended for live preview) vs. overlay + scroll lock.
- **Footer buttons**: labels for Reset / Apply (defaults "Đặt lại" / "Áp dụng" — localise to the store language).
- **Panel language**: visible labels in which language?
