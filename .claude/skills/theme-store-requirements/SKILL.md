---
name: theme-store-requirements
description: "Checks a theme against Shopify's OFFICIAL Theme Store requirements page (shopify.dev/docs/storefronts/themes/store/requirements): required features (discounts, accelerated checkout on by default, faceted filters, pickup availability, recommendations, rich media, selling plans, Shop Pay Installments, unit price, Follow on Shop, <shopify-account>…), required templates and JSON-only templates, Custom Liquid section/blocks, @app blocks, per-page outputs (product, collection, cart, blog, article, search, 404, gift card, password), layout rules (html lang, content_for_header, routes), assets (no Sass, no minified own code), SEO/social meta, settings rules (favicon, theme_info, labels, link_list defaults, metaobject types, terminology + American English), fonts (font_picker + font_modify), colors, responsive images, naming, presets/listings, demo store and docs. A static scanner over the BUILT theme (shopify/) gives PASS/FAIL/WARN per REQ-* id; the rest is a runtime/manual checklist. Use for '/theme-store-requirements', 'check requirements shopify', 'kiểm tra requirements theme store', 'theme đã đủ requirements chưa', 'đối chiếu requirements shopify', 'check yêu cầu theme store', 'theme có thiếu feature nào shopify bắt buộc không', 'requirements checklist'. Different from theme-store-review (that one replays past REVIEWER feedback) — run both before submitting. Not for Lighthouse scores (lighthouse-audit) or Tab-key testing (keyboard-qa)."
argument-hint: "[audit [theme-root]] [--area FEAT,TPL,…] | [sync]"
---

# theme-store-requirements

**Does this theme meet every item on Shopify's official Theme Store requirements page?**

```
references/requirements.md     ← the official page as a checklist, stable IDs REQ-<AREA>-<NN>
scripts/scan-requirements.py   ← one static check per REQ id, scans the BUILT theme (shopify/)

AUDIT ─► build fresh? → scan → triage FAIL/WARN → runtime/manual list → report → ask → fix
SYNC  ─► re-fetch Shopify page → diff vs requirements.md → add/retire REQ ids + checks
```

Sibling skills:
- `theme-store-review` replays what Shopify's reviewers have **already told us** (SF-* ledger). This skill checks the **official rules**. Run both before a submission. When a REQ item lists `Related: SF-…`, use that ledger item's *Fix pattern*.
- Lighthouse scores → `lighthouse-audit`. Tab and focus → `keyboard-qa`. Markup a11y → `polish`. Editor behaviour → `editor-qa`.

## Mode A — AUDIT (default)

### A1. Make sure the build is fresh
The scanner reads `shopify/`, because that folder is what gets zipped and submitted.
If anything under `src/` is newer than `shopify/`, offer `npm run build` first. Never hand-edit `shopify/`.

### A2. Run the scanner
```bash
python3 .claude/skills/theme-store-requirements/scripts/scan-requirements.py . --no-manual --max 8
# narrow down:  --area FEAT,TPL,PRODUCT   --only REQ-CART-01,REQ-FEAT-03   --json
```
It is read-only and exits with code 1 when any item is FAIL.

Verdicts: `PASS` means every static signal was found · `FAIL` means a signal is missing or something forbidden is present · `WARN` means there are candidates to confirm · `MANUAL` means the item needs runtime or a person.

### A3. Triage. Never forward raw scanner output.
The scanner is a grep radar over the whole theme:
- **PASS ≠ done.** It only proves a token exists somewhere. It doesn't prove the token is on the right template or turned on by default. For each feature PASS on a core page, spot-check one evidence file: is it rendered by the section that the shipped `templates/*.json` actually uses? Is the toggle `default: true`?
  - This theme composes pages with `{% content_for 'blocks' %}`, so the output may live in a theme block's dynamic source (`{{ closest.page.content }}`) in the template JSON rather than in a section. Check the template JSON before calling an item missing.
- **FAIL:** open the location and confirm. Known false-positive shapes:
  - a token passed as a render argument (`name: 'checkout'`) or through a wrapper snippet (`render 'unit-price'`). Grep `src/` by hand.
  - a dev-only snippet (e.g. `vite-tag` pointing at `localhost`). It's a real problem only if it ends up in the uploaded zip, so check the packaging step.
- **WARN:** decide each candidate and give a one-line reason for every one you drop.
  - `REQ-SET-07` terminology is fixed in `src/**/schema.js` / locale schema JSON, never in `shopify/`. `design-to-liquid/scripts/validate-schema.py --all --strict` gives source locations.
  - `REQ-ASSET-02`: our own `xo-*.min.js/css` count. Third-party libraries don't.
- Then trace the FAIL back to **`src/`** (`grep -rn <token> src/`) so the fix lands in the source.

### A4. Runtime and manual items
`--no-manual` hides them from the scan. Include them in the report as a ❓ checklist with the hint from `references/requirements.md`:
- **Need a storefront** (Playwright MCP on a preview URL the user gives you; ask for the password and never audit `/password`): REQ-UX-02, PRODUCT/CART/COLLECTION runtime parts, REQ-FUNC-01, REQ-A11Y-05..08, REQ-SET-09, REQ-FEAT-22 on mobile.
- **Hand-offs:** REQ-PERF-01 + REQ-A11Y-SCORE-01 → `/lighthouse-audit`. REQ-A11Y-01/02 → `/keyboard-qa`. REQ-SET-10 → `/editor-qa`.
- **Outside the code** (ask the user, don't guess): uniqueness, demo stores, test payments, docs, support form, release notes, name uniqueness.

### A5. Report (in the user's language)
```
## Theme Store requirements — <theme> (<date>, requirements synced <date>)
❌ n · ⚠️ n · ❓ n · ✅ n

| ID | Requirement | Status | Evidence | Fix direction (src/) |
|----|-------------|--------|----------|----------------------|
| REQ-PAGE-01 | page.content rendered | ❌ | no `page.content` in theme; templates/page.json has only page-title | add a page-content block/section, default in page.json |
```
- Order the rows ❌ → ⚠️ (confirmed) → ❓ → ✅. Collapse the ✅ rows into one line per area.
- Every ❌ row cites `file:line` (or the missing file) and a fix direction in `src/`.

### A6. Fix only on approval
Ask which items to fix, then follow the project's rules:
- Use the group override ladder for `src/groups/**`.
- Ask before creating snippet variants or editing shared snippet markup.
- After a `schema.js` edit, run `validate-schema.py`. After a liquid edit, run `validate-liquid.py`. After removing a setting, run `validate-templates.py`.
- Rebuild, then re-run the scanner with `--only <ids>` to confirm each fix.

## Mode B — SYNC with Shopify's page

Shopify edits the requirements page without notice. Sync it when it's been more than about 2 months since `Last synced` in `references/requirements.md`, or when the user asks.
1. Fetch https://shopify.dev/docs/storefronts/themes/store/requirements. The page is long, so read all of it.
2. Diff it against `references/requirements.md`.
   - New rule → new `REQ-<AREA>-<NN>` with the next free number.
   - Changed rule → edit it in place under the same ID.
   - Dropped rule → mark it `Status: retired`. Never delete or renumber an ID.
3. For each new or changed rule that can be detected statically, add or adjust a check with the same ID in `scan-requirements.py`. Run it on this theme to confirm it fires.
4. Update `Last synced` and show the user what changed: new, changed and retired IDs.

## Gotchas
- The scanner never reads `src/`. A stale `shopify/` gives stale verdicts, so build first.
- The terminology check reads labels after resolving `t:` keys through `locales/en.default.schema.json`. Labels in other locales aren't checked.
- `REQ-PRESET-01` checks only `shopify/`. Whether the uploaded zip has `listings/<preset>/templates` depends on the packaging step, so check the actual zip.
- Branded checkout and Follow on Shop button colors must not be restyled. A CSS hit on `shopify-payment-button` is fine when it only styles the **unbranded** button.
