# Autopilot issue graph — presets, seed, expansion, gates

Loaded by `/autopilot` Steps 3.3–3.4 and 5.6. `S` = `python3 .claude/skills/autopilot/scripts/autopilot-state.py`.
Slices are sized for one fresh context window and verifiable on their own; the riskiest path — tokens →
one real section → one real template that builds — is proven first, because a broken token or build
pipeline found at issue 60 wastes 59 issues.

## Presets (Step 3.3)

The design names its presets by page suffix: `home.html` is the Default, `home.arbor.html` is preset
`arbor` (xo-theme-design convention; the `<html>` tag carries `xo-preset-arbor`). Each design preset maps
to one theme slot `preset-N` (`src/config/presets/preset-N.js` + `src/pages/**/*.preset-N.json`).

- `seed` assigns the lowest slots that no `src/pages/**/*.preset-N.json` uses yet, Default first — a
  base theme gets `preset-1…`, a theme that already ships demos (like folio) gets the next free slots, so
  the run never overwrites another demo's templates.
- Pass `--slots` to override when the theme says otherwise (e.g. the slot exists in `presets/` but its
  templates were deleted on purpose). Log the mapping as `D-001` either way.
- A slot whose `preset-N.js` does not exist yet is created by the tokens issue as a numbered slot (clone
  of `preset-1.js` structure, then the design values) and added to `settings_data.js` presets — numbered
  slots only, never a named file. More than 5 slots → the Theme Store cap; keep the first 5, list the rest
  under `## Out of scope`, log it.

## Seed (what `seed` writes, Step 3.3)

| # | Issue | skill · args | blocked_by | gate |
|---|---|---|---|---|
| 001 | Preflight (init, scan, baseline, seed) — created `done` | — | — | `test -s SCAN.json` |
| 002 | Tokens: Default → slot | `design-to-liquid` · Step 0 only | 001 | `S gate tokens` |
| 003… | Tokens: each design preset → its slot | `design-to-liquid` · Step 0 only | 002 | `S gate tokens` |
| next | `feature-skin` / `feature-section-stack` — ONLY when a storefront page's `<html>` turns it on (`scan` lists them); the args carry the slot values | `design-to-liquid` · Step 0b, `references/theme-features.md` | every tokens issue | `S gate feature <name> preset-N=<value>…` |
| next | One `group-<name>` per distinct include outside `<main>` (headers first, then footers, then the rest) | `design-to-liquid` · group port ladder | 002 | `S gate port <name>` |
| next | One `group-megamenu-<x>` per distinct wrapped include on the megamenu page(s) — args carry `index_nav=N` (per design preset when they differ; `?` for an unwrapped `megamenus.html`) | `design-to-liquid` · `references/mega-menu.md` | the header group issue(s) | `S gate port <panel>` |
| next | One `port-<section>` per distinct design section inside `<main>` of a storefront page, in first-use order (Default home first) | `design-to-liquid` · `<section> (design siblings …) — used on …` | 002 | `S gate port <section>` |
| next | One `wire-groups-<preset>` per preset — the `*-group.preset-N.json` files (port ladder step A) | `design-to-liquid` · group wiring only | that preset's tokens + every group issue | `S gate templates` |
| next | One `template-<page>` per storefront page | `build-page` · `<page> → src/pages/<folder>/<template>.preset-N.json` | that preset's tokens + the port issue of every section on the page | `S gate templates src/pages/<folder>` |
| next | One `complete-<preset>` per non-default preset — every template name the default slot ships that this slot has no design page for (404, cart, search, page, password, list-collections, alternate product/collection templates, the default `product` when the design product page landed on an alternate name) | `build-page` · clone with this slot's copy, brand, handles | every template issue | `S gate templates src/pages` |
| next | One `polish-<preset>` per preset — each section polished once, in the first preset that uses it | `polish` · the src dirs mapped from those design names | that preset's templates + wiring | `S gate port <names…>` |
| next | `theme-store-review` | `theme-store-review` · audit mode | every polish issue | `S gate review` |
| 999 | Final | `autopilot` (Step 7) | every other issue | `S gate final` |

Why `complete-<preset>` exists: vite-xotiny copies only `src/pages/**/*.<PRESET>.json` into
`shopify/templates` — there is no fallback to `preset-1`. A slot built only from its design pages ships
without a cart, search or 404 template. A clone that keeps the default slot's copy, brand name or
collection handles is a visible bug on that demo, so the clone is rewritten from the slot's own design
pages, not copied verbatim.

The megamenu page (`megamenu.html`, `megamenu.<p>.html`, older `megamenus.html`) is not a template and not
skipped: `scan-page.py` reports its includes as `mega_panels` (each `<div xo-mega-menu-index="N">` wrapper gives
`index_nav`), and the seed turns each distinct panel into a `group-megamenu-<x>` issue. Every
`wire-groups-<preset>` waits on them (the panels' `header-group.json` entries).

Pages the seed skips: state pages (`<page>-empty[.<p>].html` — the empty state lives inside the live
template's section, e.g. `main-cart` renders its own empty branch), and pages with no storefront template
(`components.html`, direction boards like `dir-a.html`, style guides). The skip list goes in `PLAN.md`
and `D-002`. A skipped page that IS a real template (e.g. a design `lookbook.html` meant as
`page.lookbook`) → add its template issue by hand in Step 3.4.

The seed's template names come from a fixed map (`home`→`index`, `collection`→`search-filters/collection`,
`about`→`page/page.about`, …). When the theme already keeps that template type elsewhere or under a
variant name (folio: `search-filters/collection.drawer.preset-N.json`), the theme's layout wins —
`build-page` decides, and the issue Log records the final path.

Header/footer: several design headers (`header`, `header-minimal`, `header-transparent`) are NOT several
sections — each becomes a `layout` of the theme's single `header` (AGENT.md 2026-11 policy). Map every
one of those design names to `src/groups/headers/header`.

## Seed review (Step 3.4)

The scanner reads names, not meaning. Before the first claim, skim the list and fix:
- the same unit under two names (`image-banner` and `image-banner-split` that differ only by a modifier)
  → keep one port issue, list both names in its `design:` and args, delete the other file, re-point its
  dependants;
- a design section that is clearly drawer / popup content (only ever opened from site chrome) → it
  belongs to a group issue. Mega panels need no fix-up when the design has a megamenu page — they sit
  inside that page's `<main>` and the seed already made their `group-megamenu-<x>` issues; check the
  `index_nav` args against the design header nav;
- a theme that already ships ports of this design (a base cloned from an earlier port) → the port issues
  become audit-and-adjust: the issue still runs, maps the name and closes on its gate, but the expected
  change is small. Don't delete them — the map entry is what `build-page` needs;
- product / collection / cart / search / blog / article main sections (`main-product-2`,
  `main-collection-product-grid-2`, …) → their issue args say "restyle/extend the theme's main section
  for this template" — design-to-liquid's reuse-first audit then extends the existing `main-*` rather
  than creating a parallel one.

## Expansion (Step 5.6)

Create with `S new --slug … --title … --phase … --skill … --args … --blocked-by … --gate …`:

- **Shared snippet work found during a port** (a new snippet variant several sections need, a token the
  design uses that no theme setting exposes) → one `fix` issue that owns the shared path, blocking the
  ports that need it. In a wave this is mandatory (teammates never write shared paths); solo it is
  preferred whenever a second section will need the same change.
- **Mega-menu** found inside a header port with no megamenu page to seed it from (panel markup inline in the
  design header) → `group-megamenu-<name>`, blocked by the header issue, `index_nav` in its args.
- **Review FAIL with a recipe** (`theme-store-review/fixes/<ID>.md`) → one `fix` issue per FAIL id,
  `skill: theme-store-review`, args `apply fix <ID>`, gate `S gate review`; the review issue waits on
  them (add them to its `blocked_by`, set it back to `ready`).
- **A port that cannot be done without a human** (needs an app runtime, needs a credential, needs a store
  object) → `S fail` it to HITL with the reason; the template that uses it is built without that section
  (`build-page` GATE 1 rule in auto-decisions.md) and the report lists the gap.

## Gates

| Gate | Checks |
|---|---|
| `S gate tokens` | build, then `validate-schema --all --theme` — only errors absent from `BASELINE.json` fail |
| `S gate port <names…>` | each name is in `SECTION-MAP.md` and its path exists; `validate-schema` (`--strict` for `src/sections/*`) + `validate-liquid` on that path; the unit's design skin rules carried over (`design-to-liquid/scripts/skin-coverage.py`, no-op without a `skin` setting); build. For a path outside `src/sections/` (a `src/pages/*/main-*` or a group) errors recorded in `BASELINE.json` `schema_paths` don't count — mapping a design section onto an existing main section must not fail on findings that predate the run |
| `S gate templates [paths…]` | `validate-templates` on the paths (default `--all`, baseline-aware); build |
| `S gate feature <name> slot=value…` | build; the setting is in the compiled `shopify/config/settings_schema.json` (skin: every listed value is an option); `src/layout/theme.liquid` reads `settings.<id>`; each `preset-N.js` sets the listed value (unset is fine for `none` / `off`); skin: every root var and mixin of `styles/skins/*.scss` exists in the theme (`skin-coverage.py --base`); `validate-schema --all --theme` new errors only |
| `S gate review` | `scan-feedback.py --json`: no FAIL verdict absent from the baseline |
| `S gate final` | build + every validator `--all` + review, new errors only + skin coverage of every ported unit + every non-999 issue done/wontfix |

Build = `pnpm run build` (or `npm run build` without a pnpm lock), as `.env PRESET` selects, then the
snippet/block processors, the locale generators and the settings-schema generator the vite-xotiny dev
server would run (a plain `vite build` leaves `shopify/snippets`, `shopify/blocks`, `shopify/locales` and
`shopify/config/settings_schema.json` stale — the review would report SF-I18N-01 on keys that exist, and
a new theme setting would never reach `shopify/`). A gate that
fails on something the issue did not touch is still a real failure — the build is shared — but fix it in
a separate `fix` issue unless the cause is obvious and one line.
