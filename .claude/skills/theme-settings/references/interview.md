# Interview — grilling the demo panel into a spec

The audit (`scripts/audit-theme.mjs`) gathers **facts**; this interview settles **decisions**. Finding facts is the
agent's job, never the user's: if a question can be answered by reading the theme, the store or a page, read it and
state the answer instead of asking. What only the user can decide — which areas visitors may change, inline or in the
drawer, which demo stores to link, what the panel says — is what you ask.

Technique (adapted from mattpocock's `grilling` skill):

- **Map the decisions as a tree.** Some answers only make sense once another is settled (where the hero button sits
  depends on whether the hero is swappable at all). Ask a question only when everything it depends on is settled.
- **Rounds = the current frontier.** Each round asks every open question whose prerequisites are settled — no more.
  A question that depends on another question still open in this round waits for a later round.
- **Every question carries a recommended answer**, built from the audit, and is the first option (`(Recommended)`).
  Phrase it so accepting the recommendation is one click. Use `AskUserQuestion` (≤ 4 questions per call — split a
  bigger frontier over consecutive calls in the same round), in the user's language.
- **Show what the recommendation is based on** in the option description ("5 hero sections found: hero, hero-banner…";
  "home presets start with different keys, so match `__hero_`").
- **Stop when the frontier is empty**, write the spec, and **wait for the user to confirm it** before writing any file.

When re-running on a theme that already has `.agent-state/THEME-SETTINGS.md`, start from that spec: ask only about
what the user wants to change plus anything the audit shows is new (a section family or demo store added since).

## The decision tree

```
R1  Scope ─────────────── which areas are swappable · globals · presets & links      (needs: audit only)
 ├─ R2  per swappable area: variants · inline or drawer · showcase page handle     (needs: area chosen)
 │   └─ R3  per inline field: section / corner · per area: build the page now?    (needs: inline / page decided)
 ├─ R2  per global: values / swatches / fonts                                     (needs: global chosen)
 ├─ R2  presets & links: which stores, labels, new tab, keep path, one-click presets (needs: presets chosen)
 └─ R2  panel: guard · button label + position · language                          (always, from R1)
R4  Thumbnails: capture screenshots and draw SVGs (default) · screenshot images · none
```

Header and footer are **always** in scope (every theme in this family has several header / footer looks); confirm
their variants in R2, don't ask whether to include them. **Presets & links are always proposed** in R1 (recommended
on) — linking every preset demo store is the cheapest way for a buyer to see the whole theme.

## R1 — Scope

1. **Which section families may visitors swap?** (multiSelect) Header and footer are pre-selected (stated, not
   asked). Offer the audit's families that look like real alternatives — several hero sections, several featured /
   product layouts, popups, announcement bar — each option describing what was found. Recommend the families whose
   sections already ship on different preset home pages (the hero, usually).
2. **Which global look controls?** (multiSelect) Only what the audit found a mechanism for: corner radius (body class),
   color (a `--color-*` var the theme reads), fonts (stacks already loaded), button style, dark mode. Recommend radius.
3. **Presets & links** (multiSelect, recommended: links to every demo store found): link cards to the other preset
   demo stores · one-click `preset` buttons that set several fields at once (e.g. "Minimal" = pill header + compact
   footer + radius none). If the audit found no stores, ask for the URLs in R2.

## R2 — Per decision from R1

Per swappable area (one question each, combine small areas in one call):
- **Variants**: all markers on the showcase page (recommended when no duplicate of "Store default" exists) or a
  fixed list. Recommend dropping the variant that equals the store's own section on most presets (the "Default" look
  duplicates the built-in "Store default" option).
- **Inline or drawer**: recommend inline for page-specific template sections (hero, featured block), drawer for
  groups and globals. Say that inline changes save immediately and survive Reset.
- **Showcase page handle**: the audit lists existing pages / templates. Recommend the existing handle; if none,
  recommend `<area>` and building the page now (R3).

Globals: radius values = the setting's values (recommended: all, default = current setting) · color swatches (ask
for hex codes, never invent brand colors) · fonts (only loaded stacks).

Presets & links: one card per store (recommended: all audit stores, labelled with the preset label, current store
marked automatically) · new tab (recommended: no) · keep the current path (`keep: true`, recommended: yes — the
buyer stays on the same page type) · preset buttons: names + the values each sets.

Panel: guard (theme setting checkbox — merchant sees it · store domain list — invisible to merchants · always —
remove before Theme Store submission); recommend the domain list when the audit found the demo stores. Button label
and position (`bottom-right` recommended). Panel language (default: the store's language).

## R3 — Placement and pages

- **Inline section / corner** per inline field: own target (recommended) or another section key. Corner: recommend
  **bottom-right** for anything at the top of the page — headers marked absolute / overlay / transparent sit over the
  first section and swallow clicks on its top corners. Never place on the corner holding the section's own controls.
- **Target that works on every preset**: when the home presets start with different keys (audit warning), recommend
  the shared prefix (`match: "__hero_"`); `index` is fragile (header groups differ per preset: mega menus, announcement
  bar) — offer it only with that warning.
- **Build missing showcase pages now?** (recommended: yes, via `scripts/scaffold-showcase.mjs`). State the store-side
  steps the user must do afterwards (create page, handle, assign template, publish).

## R4 — Thumbnails

Recommended: capture each variant on its showcase page and draw a 160×100 SVG wireframe from it
(`references/thumbnails.md`) — no image weight, consistent look. Alternatives: real screenshots uploaded as files
(heavier, need hosting), or none (text buttons).

## The spec — write, show, wait

When the frontier is empty, write `.agent-state/THEME-SETTINGS.md` (create `.agent-state/` if missing) and show it.
Do not write theme files until the user confirms. Template:

```markdown
# Theme settings panel — spec
Updated: YYYY-MM-DD · stores: <preset → store list>

## Panel
- Guard: <theme setting | domains: … | always> · button "<label>" <position> · language <lang>

## Swaps
| Area | Kind | Showcase page (handle → template) | Variants (value: label) | Placement | Target |
|------|------|-----------------------------------|-------------------------|-----------|--------|
| header | group | header → page.header (src page.header.all.json) | editorial: Editorial, … | drawer | match "__header" |
| hero | template | hero → page.hero (src page.hero.all.json) | banner: Banner, … | inline bottom-right | match "__hero_" |

## Globals
- Corner radius: none · xs · sm · md · lg (default = theme setting) on <body>

## Presets & links
- Links: <label → url> … (new tab: no, keep path: yes)
- Presets: <name → { field: value }> …

## Thumbnails
- <method>; Store default = check-badge sketch

## Store checklist (user)
- [ ] Page "<handle>" exists, published, template "<template>"
```

Keep the spec current: later runs edit it instead of re-interviewing.
