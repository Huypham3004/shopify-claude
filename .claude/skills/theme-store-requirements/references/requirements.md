# Shopify Theme Store requirements — checklist

- **Source:** https://shopify.dev/docs/storefronts/themes/store/requirements
- **Last synced:** 2026-11-30. Re-fetch the page and diff against this file when Shopify updates it (see SKILL.md § Sync).
- **IDs are stable** (`REQ-<AREA>-<NN>`). The scanner `scripts/scan-requirements.py` uses the same IDs. Never renumber; mark dropped items `Status: retired`.
- **Check:** `static` = scanner decides · `heuristic` = scanner finds candidates, confirm by hand · `runtime` = needs a storefront/editor · `manual` = outside the code (demo store, listing, docs).
- **Related SF-*** = matching item in the reviewer-feedback ledger (`theme-store-review/references/feedback-ledger.md`). When an item has one, that ledger's *Fix pattern* is the tested fix.

Any single miss is a rejection. Poorly tested themes are rejected without a full review.

---

## 1. Exclusivity and uniqueness

### REQ-UNIQ-01 — No designer credits or affiliate links in theme files
- Check: heuristic. Scanner greps for links to the author/partner domain in liquid and locale strings (`theme_author`, `theme_documentation_url` hosts).
- `powered_by_link` is allowed and must be left unchanged (REQ-DEMO-03).

### REQ-UNIQ-02 — Fundamentally different from other Theme Store themes
- Check: manual. Distinct art direction for header/navigation, product cards, media treatments, page structure. Spacing, color, font, gradient, animation tweaks or a few extra sections do **not** count.
- Codebase must be original or built on Shopify's **Skeleton theme**. Code derived from Dawn or Horizon is not eligible.

## 2. Design and UX (manual)

### REQ-UX-01 — Visual design, layout, consistency
- Check: manual. A distinct look for a specific merchant type. Sharp, consistently sized images and icons. A cohesive palette. A logical grid with consistent spacing. Layouts must survive varying text length and image counts. Few fonts. Consistent buttons, links and forms. Settings grouped logically, in plain language.

### REQ-UX-02 — Shopping flow
- Check: runtime. Home → discovery → product → cart → checkout works smoothly. Option selection, add to cart and cart editing respond without errors.

## 3. Features (all required)

| ID | Feature | Check | Static signal (in built `shopify/`) | Related |
|----|---------|-------|--------------------------------------|---------|
| REQ-FEAT-01 | Sections everywhere (OS 2.0) | static | see REQ-TPL-02 | |
| REQ-FEAT-02 | Discounts: line-level and order-level amounts in cart | static | `line_level_discount_allocations` / `discount_allocations` and `cart.cart_level_discount_applications` / `discount_applications` | |
| REQ-FEAT-03 | Accelerated checkout on product and cart, **on by default**; branded button colors not changed | static+heuristic | `payment_button` (product) · `content_for_additional_checkout_buttons` (cart) · their show/hide setting defaults to `true` · no CSS targeting `shopify-payment-button`/`.shopify-cleanslate` colors | |
| REQ-FEAT-04 | Faceted filtering on collection and search | static | `.filters` loop on collection and search sections, `filter.param_name` | SF-FILTER-01 |
| REQ-FEAT-05 | Gift card template | static | `templates/gift_card.liquid` | |
| REQ-FEAT-06 | Image focal points | heuristic | `image_tag` (applies focal point automatically) or `presentation.focal_point`; WARN on `<img src="{{ … image_url }}">` built by hand with `object-fit` and no focal point | |
| REQ-FEAT-07 | Social sharing image | static | `page_image` | |
| REQ-FEAT-08 | Country/currency selector | static | `form 'localization'` + `localization.available_countries` | |
| REQ-FEAT-09 | Language selector | static | `localization.available_languages` | |
| REQ-FEAT-10 | Multi-level menus | static | nested `.links` loops (`link.links` → `childlink.links`) | SF-MENU-01/02 |
| REQ-FEAT-11 | Newsletter form | static | `form 'customer'` + `contact[tags]` newsletter | SF-NEWSLETTER-01 |
| REQ-FEAT-12 | Pickup availability on product page | static | `store_availabilities` / `pickup_availability` | |
| REQ-FEAT-13 | Related product recommendations | static | `recommendations.products` / `routes.product_recommendations_url` | |
| REQ-FEAT-14 | Complementary recommendations | static | `intent=complementary` | |
| REQ-FEAT-15 | Rich media (3D, video, YouTube/Vimeo) on product, featured product, quick view | static | `model_viewer_tag`, `video_tag`, `external_video_tag`/`external_video_url` | |
| REQ-FEAT-16 | Search template + predictive search | static | `templates/search.json` + `predictive_search` | |
| REQ-FEAT-17 | Selling plans shown in cart | static | `selling_plan_allocation` | |
| REQ-FEAT-18 | Shop Pay Installments banner on product page | static | `form 'product'` … `payment_terms` | |
| REQ-FEAT-19 | Unit pricing on collection, product, cart | static | `unit_price` + `unit_price_measurement` (one hit per surface) | |
| REQ-FEAT-20 | Variant images | static | `featured_media` of selected variant | SF-VARIANT-01 |
| REQ-FEAT-21 | Follow on Shop (`login_button` filter), branded colors untouched | static | `login_button` | |
| REQ-FEAT-22 | `<shopify-account>` in header, visible desktop **and** mobile | static+runtime | `shopify-account` in header files | |

## 4. Templates, sections, blocks

### REQ-TPL-01 — Required templates exist
- Check: static. `layout/theme.liquid`; `templates/{404,article,blog,cart,collection,index,list-collections,page,page.contact,password,product,search}.json`; `templates/gift_card.liquid`; `config/settings_data.json`, `config/settings_schema.json`.

### REQ-TPL-02 — All templates are JSON
- Check: static. Only `gift_card.liquid` and `customers/*` may be `.liquid`.

### REQ-TPL-03 — Custom Liquid section
- Check: static. A section with a setting of `type: "liquid"`, not limited by `enabled_on`/`disabled_on` to a few templates.

### REQ-TPL-04 — Header and footer rendered in section groups
- Check: static. `sections/header-group.json` / `footer-group.json` with `"type": "header"` / `"footer"`, and `{% sections '…' %}` in `layout/theme.liquid`.

### REQ-TPL-05 — Main product built from blocks + accepts `@app`
- Check: static. `main-product` schema has many block types (title, price, vendor, description…) and `{"type": "@app"}`. The featured product section(s) must also accept `@app`.

### REQ-TPL-06 — Custom Liquid block wherever app blocks are allowed
- Check: heuristic. Every section/block that accepts `@app` also accepts a block that has a `liquid` setting.

### REQ-TPL-07 — No `config/markets.json` in the submission
- Check: static.

## 5. Lighthouse (hand off to `lighthouse-audit`)

### REQ-PERF-01 — Performance ≥ 60 average (home, product, collection; desktop + mobile)
### REQ-A11Y-SCORE-01 — Accessibility ≥ 90 average (same pages and devices)
- Check: runtime. Sections must be filled with real images and content when measured. Run `/lighthouse-audit <storefront-url>` on all three pages.

## 6. Pages

### REQ-LAYOUT-01 — `<html lang="{{ request.locale.iso_code }}">`
- Check: static.
### REQ-LAYOUT-02 — `content_for_header` output as-is, never parsed or modified
- Check: static. Only `{{ content_for_header }}`; no filters, `assign`, `capture` or `contains`.
### REQ-LAYOUT-03 — Dynamic URLs via `routes`, no hard-coded `/`, `/cart`, `/search`, `/collections`…
- Check: heuristic. Literal `href="/…"` / `action="/…"` in liquid.
### REQ-LAYOUT-04 — Payment icons from `shop.enabled_payment_types` + `payment_type_svg_tag`/`payment_type_img_url`, full color
- Check: static (only if payment icons are output).

### REQ-PRODUCT-01 — Product page outputs
- Check: static + runtime. `product.title` (not truncated), price, `unit_price`, `compare_at_price`, `product.description`, option names and values, every image (mixed ratios must not break the layout), variant image on selection, `cart.taxes_included` note, options as separate selectors, a quantity input, add-to-cart disabled when sold out, price/sold-out state updates on variant change, first available variant selected on load.
- Related: SF-PRODUCT-01, SF-VARIANT-01, SF-STOCK-01.
### REQ-PRODUCT-02 — Gift card recipient form
- Check: static. `recipient` form fields using `form.email`, `form.name`, `form.message`, `gift_card.send_on` (field `properties[__shopify_send_gift_card_to_recipient]`).
### REQ-PRODUCT-03 — Swatches use `swatch.color` / `swatch.image`
- Check: static.

### REQ-COLLECTION-01 — Collection page outputs
- Check: static + runtime. `collection.title`, `collection.description`, `collection.image`; card shows title (linked, not truncated), price, image, `unit_price`; sale badge / `compare_at_price_max`; `price_varies` range; sorting (`sort_options`/`sort_by`); empty-collection message; `paginate`. Grid holds with mixed image ratios.
- Related: SF-COLLECTION-01/02.
### REQ-LISTCOLL-01 — Collection list page
- Check: static. `collection.title`, `collection.featured_image` (falls back to first product image automatically), `paginate`.
### REQ-CART-01 — Cart page outputs
- Check: static + runtime. `line_item` title, `unit_price`, image, `final_price`, quantity input, `options_with_values`; `cart.total_price`; `cart.taxes_included`; checkout submit button; all lines refresh on quantity change; empty-cart message; cart note (`name="note"`); selling plans; discounts; accelerated checkout on by default.
### REQ-PAGE-01 — Page outputs `page.title` + `page.content`; contact template (`form 'contact'`) exists
- Check: static.
### REQ-BLOG-01 — Blog outputs `blog.title`, per-article title (linked), image, `excerpt_or_content` (not `article.content`), `paginate`
- Check: static. Related: SF-BLOG-01.
### REQ-ARTICLE-01 — Article outputs title, `published_at` (not `created_at`), comments (paginated), `form 'new_comment'` with success and error messages; works without moderation
- Check: static + runtime.
### REQ-SEARCH-01 — Search: no-results message, multiple types via `object_type`, `paginate`
- Check: static.
### REQ-404-01 — 404: clear not-found message + a way forward (search or home link)
- Check: heuristic.
### REQ-GIFTCARD-01 — Gift card page: Apple Wallet (`gift_card.pass_url`), code, QR code ≥ 120×120px (`qr_identifier`), logo or `shop.name`
- Check: static.
### REQ-PASSWORD-01 — Password page: logo or `shop.name`, `shop.password_message`, `form 'storefront_password'`
- Check: static.

## 7. Consistency and functionality

### REQ-FUNC-01 — RTE content styled consistently everywhere (h1–h6, blockquote, ul, ol)
- Check: runtime. Related: SF-RTE-01/02/03.
### REQ-FUNC-02 — Scripts hosted on Shopify (except approved third-party libraries)
- Check: heuristic. External `<script src="https://…">`.
### REQ-FUNC-03 — No JS that interferes with the theme editor or admin
- Check: manual.
### REQ-FUNC-04 — Links to Shopify domains carry `rel="nofollow"`
- Check: static.
### REQ-FUNC-05 — Assets use protocol-relative URLs, no hard-coded `http(s)://` asset src
- Check: heuristic.
### REQ-FUNC-06 — No app-dependent or app-like features (wishlist, appointments, cart discount-code field, Instagram feed…)
- Check: heuristic. Grep for those names.
### REQ-FUNC-07 — No fake urgency/scarcity (fake timers, fake stock counts, fake viewer counts)
- Check: heuristic. Grep for `Math.random` near counts, "viewing", "people are", "sold in last". Countdown sections must count to a merchant-set date, not reset per visit.

## 8. Browser compatibility (runtime/manual)

### REQ-BROWSER-01 — Latest Safari (2), Chrome (3), Firefox (3), Edge (2); iOS Safari (2), Chrome Mobile (3), Samsung Internet (2); Instagram/Facebook/Pinterest webviews (browse + buy). Fully responsive.

## 9. Assets

### REQ-ASSET-01 — No `.scss` / `.scss.liquid` in the theme
- Check: static (built `assets/`).
### REQ-ASSET-02 — No minified CSS/JS of our own (ES6 and third-party libs excepted)
- Check: heuristic. `*.min.*` or very long average line length. Related: SF-ASSET-01.

## 10. SEO and social

### REQ-SEO-01 — Title, meta description, canonical URL
- Check: static. `page_title`, `page_description`, `canonical_url` in layout or a snippet it renders.
### REQ-SEO-02 — Structured data (Google rich product snippets)
- Check: static. `structured_data` filter or `application/ld+json`.
### REQ-SEO-03 — No `templates/robots.txt.liquid`
- Check: static.
### REQ-SOCIAL-01 — Social media icons settings + Open Graph + Twitter card tags
- Check: static. `og:` and `twitter:` meta.
### REQ-SOCIAL-02 — Social media URL settings default to empty (no placeholder URLs)
- Check: static. `settings_schema.json` social settings have no `default`; `settings_data.json` current values are empty.

## 11. Accessibility (static subset; the rest → `polish`, `keyboard-qa`, `theme-store-review`)

### REQ-A11Y-01 — Keyboard access to everything, including dropdown navigation; focus order = DOM order — runtime (`keyboard-qa`). Related: SF-A11Y-*.
### REQ-A11Y-02 — Visible focus state on every focusable element — runtime (`keyboard-qa`).
### REQ-A11Y-03 — All images have alt — heuristic: `<img` without `alt`.
### REQ-A11Y-04 — Inputs have unique IDs and `<label for>` — heuristic: `<input`/`<select`/`<textarea` without `id`, or literal `id` in a reusable snippet.
### REQ-A11Y-05 — Valid HTML — runtime (validator on rendered pages).
### REQ-A11Y-06 — Contrast 4.5:1 text, 3:1 large text and UI parts — runtime. Related: SF-CONTRAST-01.
### REQ-A11Y-07 — Touch targets ≥ 24×24 CSS px — runtime.
### REQ-A11Y-08 — h1–h6 visually distinct — runtime/manual.

## 12. Settings

### REQ-SET-01 — Favicon setting exists — static.
### REQ-SET-02 — `theme_info` present (name, version, author, docs URL, support URL) — static.
### REQ-SET-03 — Every setting has a label (except `header`/`paragraph`) — static.
### REQ-SET-04 — `link_list` defaults: `main-menu` in header, `footer` in footer — static.
### REQ-SET-05 — `metaobject` / `metaobject_list` only use standard types (`shopify--…`) — static.
### REQ-SET-06 — Resource defaults (product, collection…) exist in every store; no demo-specific resources (`shopify://` URLs, custom metafields) in shipped JSON for the **install** preset — heuristic.
### REQ-SET-07 — Text style and terminology in labels/info/section and preset names — heuristic.
  - Sentence case for section, preset and category names.
  - American English (color, center, catalog, customize, organize, gray, canceled, dialog).
  - No `&`, no questions (`?`).
  - Banned → use: homepage → home page · slider → slideshow · sub-heading → subheading · sign-up / sign up → signup · side bar → sidebar · CTA → button label · button name → button label · shortcut icon / website icon → favicon · Ajax → cart type (drawer/page/modal) · check out (in setting names) → checkout · X/Y position → horizontal/vertical position · social sharing → social media · social media buttons → social media icons · main text → body text · PNG/png → .png · numbered options ("Style 1") → descriptive names (colors excepted).
  - Spec formats: `1200 x 800px (recommended)`, `16:9 aspect ratio (recommended)`, `50 words (max)`.
  - Related: `design-to-liquid/scripts/validate-schema.py` already warns on many of these at source level.
### REQ-SET-08 — Defaults show how to use the setting; no Lorem Ipsum — static (grep `lorem`).
### REQ-SET-09 — Logo works with landscape and portrait ratios — runtime.
### REQ-SET-10 — Editor changes show in the preview (`request.design_mode`, section/block events) — runtime (`editor-qa`).

## 13. Fonts and colors

### REQ-FONT-01 — Every font is a `font_picker`; no custom `@font-face` fonts — static.
### REQ-FONT-02 — Bold, italic, bold-italic loaded with `font_modify` — static.
### REQ-FONT-03 — Default/preset fonts are currently available in Shopify's font library — manual.
### REQ-COLOR-01 — ≥ 4 colors; every background color has a matching foreground; `type: color` (or color schemes) — static.

## 14. Images

### REQ-IMG-01 — Responsive images (`image_tag` with `widths`/`sizes` or `srcset`); no deprecated `img_url` — heuristic.
### REQ-IMG-02 — Lazy-load below-the-fold images — heuristic (`loading: 'lazy'` present; first-section images eager).

## 15. Naming, presets, install parity

### REQ-NAME-01 — Theme and preset names: 1–2 words, < 30 chars, no Shopify brand terms, no company/partner name, not generic (Performance, Mobile, Sales), not an industry (Fashion, Jewelry…), unique on the Theme Store — static (length/words) + manual (uniqueness).
### REQ-NAME-02 — One preset uses the theme's own name — manual.
### REQ-PRESET-01 — More than one preset → each preset has its own `listings/<preset>/templates/*.json` (optional `listings/<preset>/sections/*` groups) in the zip; one preset → no `listings/` — static on the packaged zip/folder.
### REQ-PRESET-02 — Install state matches the demo (layout, color, typography settings) per preset — manual (compare `settings_data` presets vs demo store; `live-sync` helps).

## 16. Release, demo store, docs, support (manual — outside the code)

### REQ-REL-01 — Version number + release notes for each submission (`theme_info.theme_version`).
### REQ-DEMO-01 — One demo store per preset, a client transfer store, matching the preset's industry and catalog size.
### REQ-DEMO-02 — Bogus Gateway or Shopify Payments test mode only; all other checkout options off.
### REQ-DEMO-03 — Real copy (no Lorem Ipsum, onboarding text, profanity); `powered_by_link` unaltered; no affiliate links; `rel="nofollow"` on Shopify links.
### REQ-DEMO-04 — Only theme features shown: no text/buttons baked into images (except product text, infographics, badges, Instagram), no GIFs that look like theme features, no apps (except free reviews and free translation apps).
### REQ-DEMO-05 — Licensed assets; brand permission for any brand names or imagery.
### REQ-DOCS-01 — Public documentation (FAQ, matches settings copy, up to date) and support contact form (name, email, store URL, description, file upload, auto-reply, theme name) linked from the listing.
### REQ-SUPPORT-01 — Reply to merchants within 2 business days; fix critical bugs immediately.
