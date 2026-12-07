#!/usr/bin/env python3
"""
Static scanner for the official Shopify Theme Store requirements.

One check per REQ-* item in ../references/requirements.md (IDs must match).
It scans the BUILT theme (`<root>/shopify/`), because that is what gets submitted.
Run `npm run build` first when `src/` is newer.

Verdicts:
  PASS    static evidence satisfies the requirement
  FAIL    static evidence violates it
  WARN    candidates found; confirm each by hand
  MANUAL  cannot be decided statically (runtime/demo/listing); hint given

Usage:
  python3 scan-requirements.py [theme-root] [--only REQ-FEAT-03,REQ-TPL-01]
                               [--area FEAT,TPL] [--json] [--max N] [--no-manual]

Read-only. Never edits the theme. Exit code 1 when any FAIL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

COMMENT_RE = re.compile(r"{%-?\s*comment\s*-?%}.*?{%-?\s*endcomment\s*-?%}", re.S)
SCHEMA_RE = re.compile(r"{%-?\s*schema\s*-?%}(.*?){%-?\s*endschema\s*-?%}", re.S)
RAW_RE = re.compile(r"{%-?\s*raw\s*-?%}.*?{%-?\s*endraw\s*-?%}", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
JSON_COMMENT_RE = re.compile(r"^\s*/\*.*?\*/", re.S)


def _blank(m: re.Match) -> str:
    return re.sub(r"[^\n]", " ", m.group(0))


def strip_noise(text: str) -> str:
    for rx in (COMMENT_RE, SCHEMA_RE, RAW_RE, HTML_COMMENT_RE):
        text = rx.sub(_blank, text)
    return text


def load_json(p: Path):
    try:
        return json.loads(JSON_COMMENT_RE.sub("", p.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


class Theme:
    def __init__(self, root: Path):
        self.root = root
        self.b = root / "shopify"
        self._raw: dict[Path, str] = {}
        self.liquid = sorted(self.b.rglob("*.liquid"))
        self.assets = sorted((self.b / "assets").glob("*")) if (self.b / "assets").exists() else []
        self.js_css = [p for p in self.assets if p.suffix in (".js", ".css")]
        self.t = load_json(self.b / "locales" / "en.default.schema.json") or {}
        self.schemas: dict[Path, dict] = {}
        for p in self.liquid:
            if p.parent.name in ("sections", "blocks"):
                m = SCHEMA_RE.search(self.read(p))
                if m:
                    try:
                        self.schemas[p] = json.loads(m.group(1))
                    except ValueError:
                        pass
        self.settings_schema = load_json(self.b / "config" / "settings_schema.json") or []
        self.settings_data = load_json(self.b / "config" / "settings_data.json") or {}

    def read(self, p: Path) -> str:
        if p not in self._raw:
            try:
                self._raw[p] = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                self._raw[p] = ""
        return self._raw[p]

    def clean(self, p: Path) -> str:
        return strip_noise(self.read(p))

    def rel(self, p: Path) -> str:
        try:
            return str(p.relative_to(self.root))
        except ValueError:
            return str(p)

    def tr(self, s):
        """Resolve a `t:` key to its English text."""
        if not isinstance(s, str) or not s.startswith("t:"):
            return s
        node = self.t
        for k in s[2:].split("."):
            if not isinstance(node, dict) or k not in node:
                return s
            node = node[k]
        return node if isinstance(node, str) else s

    def grep(self, rx, files=None, clean=True, limit=50, keep=None):
        """`keep(full_match_text) -> bool` filters on the whole match, not the 90-char preview."""
        rx = re.compile(rx, re.I) if isinstance(rx, str) else rx
        hits = []
        for p in files if files is not None else self.liquid:
            text = self.clean(p) if clean and p.suffix == ".liquid" else self.read(p)
            for m in rx.finditer(text):
                if keep and not keep(m.group(0)):
                    continue
                hits.append(f"{self.rel(p)}:{text.count(chr(10), 0, m.start()) + 1}  {m.group(0)[:90].strip()}")
                if len(hits) >= limit:
                    return hits
        return hits

    def files(self, *names_rx: str):
        rx = re.compile("|".join(names_rx), re.I)
        return [p for p in self.liquid if rx.search(p.stem)]

    def all_settings(self):
        """Yield (where, setting) for every setting in every schema + settings_schema."""
        for p, s in self.schemas.items():
            for st in s.get("settings", []) or []:
                yield self.rel(p), st
            for b in s.get("blocks", []) or []:
                for st in b.get("settings", []) or []:
                    yield f"{self.rel(p)} › block {b.get('type')}", st
        for grp in self.settings_schema:
            for st in grp.get("settings", []) or []:
                yield f"settings_schema › {self.tr(grp.get('name'))}", st


RESULTS: list[dict] = []


def rep(rid, verdict, summary, ev=None):
    RESULTS.append({"id": rid, "verdict": verdict, "summary": summary, "evidence": ev or []})


def need(th, rid, label, patterns: dict[str, str], files=None):
    """PASS when every named pattern hits somewhere; FAIL listing the missing ones."""
    ev, missing = [], []
    for name, rx in patterns.items():
        h = th.grep(rx, files, limit=1)
        (ev.extend(h) if h else missing.append(name))
    if missing:
        rep(rid, "FAIL", f"{label}: missing {', '.join(missing)}", ev)
    else:
        rep(rid, "PASS", f"{label}: all signals present (verify they render by default)", ev)


def manual(rid, summary, hint):
    rep(rid, "MANUAL", summary, [hint])


# ----------------------------------------------------------------- checks

def c_uniq(th):
    hosts = set()
    for grp in th.settings_schema:
        if grp.get("name") == "theme_info":
            for k in ("theme_documentation_url", "theme_support_url"):
                m = re.match(r"https?://(?:[\w-]+\.)*?([\w-]+\.\w+)/?", grp.get(k, ""))
                if m:
                    hosts.add(m.group(1))
    ev = []
    for h in hosts:
        ev += th.grep(re.escape(h), th.liquid + list((th.b / "locales").glob("*.json")), clean=True)
    rep("REQ-UNIQ-01", "WARN" if ev else "PASS",
        f"designer/partner links in theme files ({', '.join(hosts) or 'no author host found'})", ev)
    manual("REQ-UNIQ-02", "Uniqueness + Skeleton/original codebase", "Compare header, product card, media, page structure vs other Theme Store themes; no Dawn/Horizon-derived code.")
    manual("REQ-UX-01", "Visual design, layout, consistency", "Review home/collection/product/cart with long text + 1/many images.")
    manual("REQ-UX-02", "Shopping flow", "Runtime: home → collection → product (change variant) → add to cart → edit cart → checkout.")


def c_feat(th):
    rep("REQ-FEAT-01", "PASS" if (th.b / "templates" / "index.json").exists() else "FAIL", "OS 2.0 JSON templates (see REQ-TPL-02)")
    need(th, "REQ-FEAT-02", "Discounts", {
        "line-level": r"line_level_discount_allocations|\.discount_allocations",
        "order-level": r"cart_level_discount_applications|cart\.discount_applications"})
    need(th, "REQ-FEAT-03", "Accelerated checkout", {
        "product payment_button": r"\|\s*payment_button|form\.payment_button|payment_button",
        "cart additional checkout": r"content_for_additional_checkout_buttons|additional_checkout_buttons"})
    # defaults of show_dynamic_checkout-like settings
    off = [f"{w}: {s.get('id')} default={s.get('default')}" for w, s in th.all_settings()
           if s.get("type") == "checkbox" and re.search(r"dynamic_checkout|accelerated|additional_checkout|payment_button|quick_pay|buy_it_now|buy_now", str(s.get("id")), re.I)
           and s.get("default") is not True]
    if off:
        rep("REQ-FEAT-03", "FAIL", "accelerated checkout setting not ON by default", off)
    css = th.grep(r"shopify-payment-button[^{]*{[^}]*(?:background|color)", th.js_css, clean=False, limit=10)
    if css:
        rep("REQ-FEAT-03", "WARN", "CSS may restyle branded checkout buttons (unbranded button styling is allowed)", css)
    need(th, "REQ-FEAT-04", "Faceted filtering", {
        "collection filters": r"collection\.filters",
        "search filters": r"search\.filters",
        "filter params": r"param_name"})
    rep("REQ-FEAT-05", "PASS" if (th.b / "templates" / "gift_card.liquid").exists() else "FAIL", "gift_card.liquid template")
    fp = th.grep(r"\|\s*image_tag|focal_point", limit=3)
    rep("REQ-FEAT-06", "PASS" if fp else "WARN", "focal points (image_tag or presentation.focal_point)", fp)
    need(th, "REQ-FEAT-07", "Social sharing image", {"page_image": r"\bpage_image\b"})
    need(th, "REQ-FEAT-08", "Country selector", {"localization form": r"form\s+'localization'|form\s+\"localization\"", "countries": r"available_countries"})
    need(th, "REQ-FEAT-09", "Language selector", {"languages": r"available_languages"})
    nested = th.grep(r"for\s+\w+\s+in\s+\w*link\w*\.links", limit=5)
    rep("REQ-FEAT-10", "PASS" if len(nested) >= 1 else "FAIL", "nested menu loops (link.links)", nested)
    need(th, "REQ-FEAT-11", "Newsletter", {"customer form": r"form\s+['\"]customer['\"]", "newsletter tag": r"contact\[tags\]"})
    need(th, "REQ-FEAT-12", "Pickup availability", {"store_availabilities": r"store_availabilities|pickup_availability"})
    need(th, "REQ-FEAT-13", "Related recommendations", {"recommendations": r"recommendations\.products|product_recommendations_url"})
    need(th, "REQ-FEAT-14", "Complementary recommendations", {"intent=complementary": r"complementary"})
    need(th, "REQ-FEAT-15", "Rich media", {
        "3D model": r"model_viewer_tag|model-viewer|when\s+['\"]model['\"]", "video": r"video_tag",
        "YouTube/Vimeo": r"external_video_tag|external_video_url"})
    need(th, "REQ-FEAT-16", "Predictive search", {"predictive search": r"predictive_search"})
    need(th, "REQ-FEAT-17", "Selling plans in cart", {"selling_plan_allocation": r"selling_plan_allocation"})
    need(th, "REQ-FEAT-18", "Shop Pay Installments", {"payment_terms": r"payment_terms"})
    for surf, rx in (("product", r"product|price"), ("collection card", r"card|price"), ("cart", r"cart")):
        files = th.files(rx)
        h = th.grep(r"unit_price|render\s+['\"][\w-]*unit-price", files, limit=1)
        if not h:
            rep("REQ-FEAT-19", "FAIL", f"unit price not found in {surf} files")
    if not [r for r in RESULTS if r["id"] == "REQ-FEAT-19"]:
        rep("REQ-FEAT-19", "PASS", "unit price in product, card and cart files (verify each surface renders it)",
            th.grep(r"unit_price_measurement", limit=5))
    need(th, "REQ-FEAT-20", "Variant images", {"variant featured_media": r"variant\w*\.featured_media|featured_media\.id"})
    need(th, "REQ-FEAT-21", "Follow on Shop", {"login_button": r"\|\s*login_button"})
    hdr = th.files(r"header")
    h = th.grep(r"<shopify-account", hdr, limit=3)
    rep("REQ-FEAT-22", "PASS" if h else "FAIL",
        "<shopify-account> in header files (runtime: visible on desktop AND mobile)" if h else "<shopify-account> not found in header files", h)


REQ_TEMPLATES = ["404", "article", "blog", "cart", "collection", "index", "list-collections",
                 "page", "page.contact", "password", "product", "search"]


def c_tpl(th):
    miss = [f"templates/{t}.json" for t in REQ_TEMPLATES if not (th.b / "templates" / f"{t}.json").exists()]
    for f in ("layout/theme.liquid", "templates/gift_card.liquid", "config/settings_data.json", "config/settings_schema.json"):
        if not (th.b / f).exists():
            miss.append(f)
    rep("REQ-TPL-01", "FAIL" if miss else "PASS", "required templates/config", miss)
    bad = [th.rel(p) for p in (th.b / "templates").glob("*.liquid") if p.name != "gift_card.liquid"]
    rep("REQ-TPL-02", "FAIL" if bad else "PASS", "only gift_card + customers/* may be .liquid", bad)

    cl = [(p, s) for p, s in th.schemas.items() if p.parent.name == "sections"
          and any(st.get("type") == "liquid" for st in s.get("settings", []) or [])]
    if not cl:
        rep("REQ-TPL-03", "FAIL", "no section with a `liquid` setting (Custom Liquid section)")
    else:
        ev = [f"{th.rel(p)} enabled_on={s.get('enabled_on')} disabled_on={s.get('disabled_on')}" for p, s in cl]
        limited = any(s.get("enabled_on") or s.get("disabled_on") for _, s in cl)
        rep("REQ-TPL-03", "WARN" if limited else "PASS", "Custom Liquid section (must be available on all templates)", ev)

    ev, bad = [], []
    for grp, typ in (("header-group", "header"), ("footer-group", "footer")):
        g = load_json(th.b / "sections" / f"{grp}.json")
        if not g or g.get("type") != typ:
            bad.append(f"sections/{grp}.json missing or type != {typ}")
        else:
            ev.append(f"sections/{grp}.json type={typ}")
    lay = th.read(th.b / "layout" / "theme.liquid")
    for grp in ("header-group", "footer-group"):
        if not re.search(r"sections\s+['\"]%s['\"]" % grp, lay):
            bad.append(f"layout/theme.liquid does not {{% sections '{grp}' %}}")
    rep("REQ-TPL-04", "FAIL" if bad else "PASS", "header/footer in section groups", bad + ev)

    def accepts_app(s):
        return any(b.get("type") == "@app" for b in s.get("blocks", []) or [])

    mp = [(p, s) for p, s in th.schemas.items() if p.stem == "main-product"]
    fp = [(p, s) for p, s in th.schemas.items() if p.parent.name == "sections" and re.match(r"featured-product(-\d+)?$", p.stem)]
    bad, ev = [], []
    if not mp:
        bad.append("sections/main-product.liquid not found")
    for p, s in mp + fp:
        n = len(s.get("blocks", []) or [])
        (ev if accepts_app(s) else bad).append(f"{th.rel(p)} blocks={n} @app={'yes' if accepts_app(s) else 'NO'}")
    for p, s in mp:
        if len(s.get("blocks", []) or []) < 6:
            bad.append(f"{th.rel(p)} has only {len(s.get('blocks', []))} block types; product elements should be blocks")
    rep("REQ-TPL-05", "FAIL" if bad else "PASS", "main/featured product accept @app + blocks", bad + ev)

    theme_blocks = {p.stem: s for p, s in th.schemas.items() if p.parent.name == "blocks"}

    def has_liquid_block(s):
        for b in s.get("blocks", []) or []:
            t = b.get("type")
            if any(st.get("type") == "liquid" for st in b.get("settings", []) or []):
                return True
            if t == "@theme":
                return any(any(st.get("type") == "liquid" for st in tb.get("settings", []) or []) for tb in theme_blocks.values())
            if t in theme_blocks and any(st.get("type") == "liquid" for st in theme_blocks[t].get("settings", []) or []):
                return True
        return False

    miss = [th.rel(p) for p, s in th.schemas.items() if accepts_app(s) and not has_liquid_block(s)]
    rep("REQ-TPL-06", "FAIL" if miss else "PASS", "every @app-accepting schema also offers a Custom Liquid block", miss)
    rep("REQ-TPL-07", "FAIL" if (th.b / "config" / "markets.json").exists() else "PASS", "no config/markets.json")


def c_perf(th):
    manual("REQ-PERF-01", "Lighthouse performance ≥ 60 avg (home, product, collection × desktop+mobile)", "/lighthouse-audit <storefront-url> on all 3 pages, sections filled with real content")
    manual("REQ-A11Y-SCORE-01", "Lighthouse accessibility ≥ 90 avg (same pages)", "/lighthouse-audit")


def c_layout(th):
    lay_files = [th.b / "layout" / "theme.liquid", th.b / "layout" / "password.liquid"]
    bad = [th.rel(p) for p in lay_files if p.exists() and not re.search(r"<html[^>]*lang=\"{{-?\s*request\.locale\.iso_code\s*-?}}\"", th.read(p))]
    rep("REQ-LAYOUT-01", "FAIL" if bad else "PASS", "<html lang=\"{{ request.locale.iso_code }}\">", bad)
    h = th.grep(r"content_for_header\s*(\||contains|==|!=)|(assign|capture)[^%]*content_for_header", limit=10)
    rep("REQ-LAYOUT-02", "FAIL" if h else "PASS", "content_for_header untouched", h)
    h = th.grep(r"(?:href|action)=\"/(?!/)(?:cart|search|collections|products|account|pages|blogs)?[\"/?]", limit=15)
    rep("REQ-LAYOUT-03", "WARN" if h else "PASS", "hard-coded URLs (use routes.*)", h)
    if th.grep(r"enabled_payment_types|payment_icon", limit=1):
        h = th.grep(r"payment_type_svg_tag|payment_type_img_url", limit=3)
        rep("REQ-LAYOUT-04", "PASS" if h else "FAIL", "payment icons via payment_type_svg_tag/img_url", h)
    else:
        rep("REQ-LAYOUT-04", "PASS", "no payment icons output")


def c_pages(th):
    need(th, "REQ-PRODUCT-01", "Product page", {
        "description": r"product\.description", "compare_at_price": r"compare_at_price",
        "unit_price": r"unit_price", "taxes_included": r"taxes_included",
        "quantity input": r"name=\"quantity\"", "options": r"options_with_values|product\.options",
        "selected_or_first_available_variant": r"selected_or_first_available_variant"})
    trunc = th.grep(r"(product|collection|article)\.title\s*\|\s*truncate", limit=10)
    if trunc:
        rep("REQ-PRODUCT-01", "FAIL", "titles must not be truncated (product/collection/article)", trunc)
    need(th, "REQ-PRODUCT-02", "Gift card recipient", {
        "recipient flag": r"__shopify_send_gift_card_to_recipient",
        "send_on": r"send_on", "message": r"Recipient message|recipient.*message|\[Message\]"})
    need(th, "REQ-PRODUCT-03", "Swatches", {"swatch.color": r"swatch\.color", "swatch.image": r"swatch\.image"})
    need(th, "REQ-COLLECTION-01", "Collection page", {
        "collection.description": r"collection\.description", "collection.image": r"collection\.image",
        "sort": r"sort_options|sort_by", "price_varies": r"price_varies", "paginate": r"paginate\s+collection",
        "compare_at_price_max / sale": r"compare_at_price_max|compare_at_price"})
    need(th, "REQ-LISTCOLL-01", "Collection list", {"featured_image": r"collection\.featured_image|\.featured_image", "paginate": r"paginate\s+collections"})
    need(th, "REQ-CART-01", "Cart page", {
        "final_price": r"final_price|final_line_price", "options_with_values": r"options_with_values",
        "total_price": r"cart\.total_price", "taxes_included": r"cart\.taxes_included",
        "cart note": r"name=\"note\"|cart\.note", "checkout submit": r"name=\"checkout\"|name:\s*['\"]checkout['\"]",
        "line unit_price": r"item\.unit_price|line_item\.unit_price"})
    need(th, "REQ-PAGE-01", "Page", {"page.title": r"page\.title", "page.content": r"page\.content", "contact form": r"form\s+['\"]contact['\"]"})
    need(th, "REQ-BLOG-01", "Blog", {"blog.title": r"blog\.title", "excerpt_or_content": r"excerpt_or_content", "paginate": r"paginate\s+blog\.articles"})
    need(th, "REQ-ARTICLE-01", "Article", {
        "published_at": r"article\.published_at", "comments": r"article\.comments",
        "comment form": r"form\s+['\"]new_comment['\"]", "paginate comments": r"paginate\s+article\.comments",
        "success message": r"posted_successfully", "errors": r"form\.errors"})
    h = th.grep(r"article\.created_at", limit=5)
    if h:
        rep("REQ-ARTICLE-01", "FAIL", "use article.published_at, not created_at", h)
    need(th, "REQ-SEARCH-01", "Search", {"object_type": r"object_type", "paginate": r"paginate\s+search\.results", "results_count": r"results_count|search\.performed"})
    f404 = th.files(r"404")
    h = th.grep(r"routes\.(root_url|search_url|all_products_collection_url)|search", f404, limit=3)
    rep("REQ-404-01", "PASS" if h else "WARN", "404: way forward (home/search link)", h or [th.rel(p) for p in f404])
    need(th, "REQ-GIFTCARD-01", "Gift card page", {
        "Apple Wallet": r"pass_url", "code": r"gift_card\.code", "QR": r"qr_identifier",
        "logo/shop.name": r"shop\.name|logo"}, files=[th.b / "templates" / "gift_card.liquid"] + th.files(r"gift"))
    need(th, "REQ-PASSWORD-01", "Password page", {
        "password_message": r"password_message", "form": r"storefront_password", "shop.name": r"shop\.name"})


def c_func(th):
    manual("REQ-FUNC-01", "RTE styling consistent across templates", "Runtime: same rich text (h1-h6, blockquote, ul, ol) on page, product, collection, blog.")
    h = th.grep(r"<script[^>]+src=\"https?://(?!cdn\.shopify\.com)[^\"]+", limit=10)
    rep("REQ-FUNC-02", "WARN" if h else "PASS", "external scripts (allowed only for approved libraries)", h)
    manual("REQ-FUNC-03", "No JS interfering with editor/admin", "Check scripts do not hijack editor events or admin UI.")
    bad = []
    for line in th.grep(r"<a[^>]+href=\"https?://[^\"]*shopify\.(com|dev)[^\"]*\"[^>]*>", limit=30):
        if "nofollow" not in line:
            bad.append(line)
    rep("REQ-FUNC-04", "FAIL" if bad else "PASS", "Shopify-domain links have rel=nofollow", bad)
    h = th.grep(r"(?:src|href)=\"http://", limit=10)
    rep("REQ-FUNC-05", "FAIL" if h else "PASS", "no hard-coded http:// asset URLs", h)
    h = th.grep(r"wishlist|instagram[_-]?feed|appointment|discount[_-]?code", limit=10)
    rep("REQ-FUNC-06", "WARN" if h else "PASS", "app-like features (wishlist, Instagram feed, discount code field…)", h)
    h = th.grep(r"Math\.random|people (are )?(viewing|looking)|sold in (the )?last|viewers?_count|fake", th.liquid + [p for p in th.js_css if p.suffix == ".js"], limit=10)
    rep("REQ-FUNC-07", "WARN" if h else "PASS", "possible fake urgency/scarcity", h)
    manual("REQ-BROWSER-01", "Browser + webview matrix", "Safari/Chrome/Firefox/Edge desktop, iOS Safari, Chrome Mobile, Samsung Internet, IG/FB/Pinterest webviews.")


def c_assets(th):
    scss = [th.rel(p) for p in th.assets if p.name.endswith((".scss", ".scss.liquid"))]
    rep("REQ-ASSET-01", "FAIL" if scss else "PASS", "no .scss in assets", scss)
    mins = []
    for p in th.js_css:
        txt = th.read(p)
        lines = txt.count("\n") + 1
        if ".min." in p.name or (len(txt) > 3000 and len(txt) / lines > 400):
            mins.append(f"{th.rel(p)}  avg line {len(txt) // lines} chars")
    rep("REQ-ASSET-02", "WARN" if mins else "PASS", "minified CSS/JS (only third-party/ES6 allowed)", mins[:20])


def c_seo(th):
    need(th, "REQ-SEO-01", "SEO metadata", {"title": r"page_title", "description": r"page_description", "canonical": r"canonical_url"})
    need(th, "REQ-SEO-02", "Structured data", {"structured_data": r"structured_data|application/ld\+json"})
    rep("REQ-SEO-03", "FAIL" if (th.b / "templates" / "robots.txt.liquid").exists() else "PASS", "no robots.txt.liquid")
    need(th, "REQ-SOCIAL-01", "Social meta", {"og:": r"og:(title|image)", "twitter:": r"twitter:(card|title)"})
    bad = []
    for w, s in th.all_settings():
        if re.search(r"social|facebook|instagram|twitter|tiktok|pinterest|youtube|snapchat|tumblr|vimeo|linkedin|threads", str(s.get("id")), re.I) \
                and s.get("type") in ("text", "url") and s.get("default"):
            bad.append(f"{w}: {s.get('id')} default={s.get('default')!r}")
    cur = th.settings_data.get("current")
    if isinstance(cur, dict):
        for k, v in cur.items():
            if re.match(r"social_.*_link$|.*_url$", k) and re.search(r"social|facebook|instagram|twitter|tiktok|pinterest|youtube", k) and v:
                bad.append(f"settings_data current.{k}={v!r}")
    rep("REQ-SOCIAL-02", "FAIL" if bad else "PASS", "social media URL settings empty by default", bad)


def c_a11y(th):
    manual("REQ-A11Y-01", "Keyboard access + focus order", "/keyboard-qa <preview-url>")
    manual("REQ-A11Y-02", "Visible focus", "/keyboard-qa")
    h = th.grep(r"<img\b[^>]*>", limit=30, keep=lambda t: not re.search(r"\balt\s*=", t))
    rep("REQ-A11Y-03", "WARN" if h else "PASS", "<img> without alt (image_tag adds alt automatically)", h[:20])
    h = th.grep(r"<(input|select|textarea)\b(?![^>]*type=\"(hidden|submit)\")[^>]*>", limit=30,
                keep=lambda t: not re.search(r"\bid\s*=", t))
    rep("REQ-A11Y-04", "WARN" if h else "PASS", "form fields without id (needed for <label for>)", h[:20])
    manual("REQ-A11Y-05", "Valid HTML", "Run validator.w3.org on rendered home/product/collection/cart.")
    manual("REQ-A11Y-06", "Contrast", "Lighthouse + manual per color scheme; see SF-CONTRAST-01.")
    manual("REQ-A11Y-07", "Touch targets ≥ 24px", "Mobile 390px viewport: icon buttons, swatches, pagination, close buttons.")
    manual("REQ-A11Y-08", "h1-h6 visually distinct", "Render a page with all heading levels in rich text.")


BRITISH = r"\b(colour|centre|catalogue|customis|organis|grey|cancelled|dialogue|favourite|behaviour)"
BANNED = [
    (r"\bhomepage\b", "home page"), (r"\bslider\b", "slideshow"), (r"\bsub-heading\b", "subheading"),
    (r"\bsign[- ]up\b", "signup"), (r"\bside bar\b", "sidebar"), (r"\bCTA\b", "button label"),
    (r"\bbutton name\b", "button label"), (r"shortcut icon|website icon", "favicon"), (r"\bajax\b", "cart type"),
    (r"\bcheck out\b", "checkout"), (r"\b[XY] position\b", "horizontal/vertical position"),
    (r"social sharing", "social media"), (r"social media buttons", "social media icons"),
    (r"\bmain text\b", "body text"), (r"(?<!\.)\b(PNG|png)\b|\.PNG", ".png"), (r"\blorem\b", "real copy"),
    (r"&", "no ampersand"), (r"\?\s*$", "no questions"),
    (r"^(style|layout|option|design|position|type|variant)\s*\d+$", "descriptive option names"),
]


def c_settings(th):
    fav = [w for w, s in th.all_settings() if "favicon" in str(s.get("id"))]
    rep("REQ-SET-01", "PASS" if fav else "FAIL", "favicon setting", fav[:1])
    info = next((g for g in th.settings_schema if g.get("name") == "theme_info"), None)
    keys = ("theme_name", "theme_version", "theme_author", "theme_documentation_url", "theme_support_url")
    miss = [k for k in keys if not (info or {}).get(k)]
    rep("REQ-SET-02", "FAIL" if miss else "PASS", "theme_info complete", [f"missing {k}" for k in miss] or [json.dumps({k: info.get(k) for k in keys})])
    nolabel = [f"{w}: {s.get('id')} ({s.get('type')})" for w, s in th.all_settings()
               if s.get("type") not in ("header", "paragraph", "color_scheme_group") and not s.get("label")]
    rep("REQ-SET-03", "FAIL" if nolabel else "PASS", "every setting has a label", nolabel[:20])
    bad = []
    for p, s in th.schemas.items():
        area = "header" if re.search(r"header|menu|nav", p.stem) else "footer" if "footer" in p.stem else None
        if not area:
            continue
        want = "main-menu" if area == "header" else "footer"
        for st in (s.get("settings") or []) + [x for b in s.get("blocks") or [] for x in b.get("settings") or []]:
            if st.get("type") == "link_list" and st.get("default") != want:
                bad.append(f"{th.rel(p)}: {st.get('id')} default={st.get('default')!r} (want {want!r})")
    rep("REQ-SET-04", "WARN" if bad else "PASS", "link_list defaults main-menu / footer", bad[:20])
    bad = [f"{w}: {s.get('id')} metaobject_type={s.get('metaobject_type')}" for w, s in th.all_settings()
           if s.get("type") in ("metaobject", "metaobject_list") and not str(s.get("metaobject_type", "")).startswith("shopify--")]
    rep("REQ-SET-05", "FAIL" if bad else "PASS", "metaobject settings use standard types", bad)
    tpls = list((th.b / "templates").rglob("*.json")) + list((th.b / "sections").glob("*.json"))
    h = th.grep(r"shopify://(?!shop_images|collections/all\b)[\w/\-]+|\bmetafields?\.custom\b", tpls, clean=False, limit=20)
    rep("REQ-SET-06", "WARN" if h else "PASS", "demo-specific resources in shipped JSON (must exist in every store)", h)

    texts = []
    for w, s in th.all_settings():
        for k in ("label", "info"):
            if s.get(k):
                texts.append((f"{w}: {s.get('id')}.{k}", th.tr(s[k])))
        for o in s.get("options", []) or []:
            if isinstance(o, dict) and o.get("label"):
                texts.append((f"{w}: {s.get('id')} option", th.tr(o["label"])))
    for p, s in th.schemas.items():
        texts.append((f"{th.rel(p)} name", th.tr(s.get("name"))))
        for pr in s.get("presets", []) or []:
            texts.append((f"{th.rel(p)} preset", th.tr(pr.get("name"))))
    found: dict[tuple[str, str], list[str]] = {}
    for where, txt in texts:
        if not isinstance(txt, str):
            continue
        plain = re.sub(r"\]\([^)]*\)|https?://\S+|<[^>]+>", "]", txt)  # drop URLs, markdown link targets, tags
        probs = []
        if re.search(BRITISH, plain, re.I):
            probs.append("American English")
        for rx, fix in BANNED:
            flags = 0 if rx in (r"\bCTA\b", r"(?<!\.)\b(PNG|png)\b|\.PNG") else re.I
            if re.search(rx, plain, flags):
                probs.append(fix)
        if where.endswith((" name", " preset")) and re.search(r"\s[A-Z][a-z]", plain) and not re.search(r"FAQ|[A-Z]{2}", plain):
            probs.append("sentence case (unless proper noun)")
        for fix in probs:
            found.setdefault((txt, fix), []).append(where)
    hits = [f"{t!r} → {fix}  [{len(w)}x, e.g. {w[0]}]" for (t, fix), w in sorted(found.items(), key=lambda kv: -len(kv[1]))]
    rep("REQ-SET-07", "WARN" if hits else "PASS", f"text style + terminology ({len(hits)} distinct strings)", hits)
    h = th.grep(r"lorem ipsum", list((th.b / "templates").rglob("*.json")) + list((th.b / "sections").glob("*.json")) + th.liquid, limit=10)
    rep("REQ-SET-08", "FAIL" if h else "PASS", "no Lorem Ipsum in defaults/templates", h)
    manual("REQ-SET-09", "Logo landscape + portrait", "Upload a tall and a wide logo in the editor; header must not break.")
    manual("REQ-SET-10", "Editor events update preview", "/editor-qa: add/reorder/select blocks; sliders, modals and tabs re-init.")


def c_fonts_colors(th):
    fonts = [s for _, s in th.all_settings() if s.get("type") == "font_picker"]
    ff = th.grep(r"@font-face[^}]*url\((?![^)]*(fonts\.shopifycdn|font_url|\{\{))[^)]*\.(woff2?|ttf|otf)", th.js_css + th.liquid, clean=False, limit=10)
    rep("REQ-FONT-01", "FAIL" if (ff or not fonts) else "PASS",
        f"{len(fonts)} font_picker settings; custom @font-face files: {len(ff)}", ff)
    need(th, "REQ-FONT-02", "font_modify variants", {
        "bold": r"font_modify:\s*['\"]weight['\"]", "italic": r"font_modify:\s*['\"]style['\"]"})
    manual("REQ-FONT-03", "Default fonts still available", "Check each font_picker default against Shopify's font library.")
    colors = [s for _, s in th.all_settings() if s.get("type") in ("color", "color_background")]
    schemes = [s for _, s in th.all_settings() if s.get("type") == "color_scheme_group"]
    rep("REQ-COLOR-01", "PASS" if (schemes or len(colors) >= 4) else "FAIL",
        f"{len(colors)} color settings, {len(schemes)} color_scheme_group (each background needs a foreground — verify)")


def c_images(th):
    h = th.grep(r"\|\s*img_url\b", limit=10)
    h2 = th.grep(r"<img\b[^>]*src=\"{{[^>]*image_url[^>]*>", limit=30, keep=lambda t: "srcset" not in t)
    rep("REQ-IMG-01", "WARN" if (h or h2) else "PASS", "responsive images (deprecated img_url / <img> without srcset)", (h + h2)[:20])
    h = th.grep(r"loading:\s*['\"]lazy['\"]|loading=\"lazy\"", limit=1)
    rep("REQ-IMG-02", "PASS" if h else "FAIL", "lazy loading used", h)


def c_naming(th):
    info = next((g for g in th.settings_schema if g.get("name") == "theme_info"), {}) or {}
    name = info.get("theme_name", "")
    bad = []
    if len(name.split()) > 2 or len(name) >= 30:
        bad.append(f"{name!r}: 1-2 words, < 30 chars")
    if re.search(r"shopify|unite|polaris|performance|mobile|sales|fashion|electronics|jewel", name, re.I):
        bad.append(f"{name!r}: brand/generic/industry word")
    rep("REQ-NAME-01", "FAIL" if bad else "PASS", f"theme name {name!r} (uniqueness on the Theme Store: manual)", bad)
    presets = th.settings_data.get("presets", {})
    manual("REQ-NAME-02", f"One preset named like the theme (presets: {', '.join(presets) or 'none'})", "Preset names must follow REQ-NAME-01 too.")
    listings = th.b / "listings"
    if len(presets) > 1 and not listings.exists():
        rep("REQ-PRESET-01", "WARN", f"{len(presets)} presets but no listings/ in shopify/ — the submission zip must have listings/<preset>/templates/*.json per preset",
            ["Check the packaging step (npm run package) or the zip you upload."])
    elif len(presets) <= 1 and listings.exists():
        rep("REQ-PRESET-01", "FAIL", "single preset must not ship listings/")
    else:
        rep("REQ-PRESET-01", "PASS", f"{len(presets)} presets; listings/ {'present' if listings.exists() else 'absent'}")
    manual("REQ-PRESET-02", "Install state matches demo per preset", "Compare settings_data presets vs each demo store (/live-sync).")
    rep("REQ-REL-01", "PASS" if info.get("theme_version") else "FAIL", f"theme_version={info.get('theme_version')!r} (release notes: manual)")
    for rid, s, hnt in (
        ("REQ-DEMO-01", "Demo store per preset (client transfer store)", "Dev Dashboard → client transfer store, matching industry + catalog size."),
        ("REQ-DEMO-02", "Test payments only", "Bogus Gateway or Shopify Payments test mode; other checkout options off."),
        ("REQ-DEMO-03", "Real copy, powered_by_link untouched, no affiliates", "Browse every demo page."),
        ("REQ-DEMO-04", "Only theme features in demo", "No text baked into images, no misleading GIFs, no apps except free reviews/translation."),
        ("REQ-DEMO-05", "Licensed assets", "Keep licenses for fonts/images/plugins."),
        ("REQ-DOCS-01", "Docs + support contact form", f"Docs {info.get('theme_documentation_url')!r}, support {info.get('theme_support_url')!r} — form fields per requirements."),
        ("REQ-SUPPORT-01", "Support SLA", "Reply within 2 business days."),
    ):
        manual(rid, s, hnt)


CHECKS = [c_uniq, c_feat, c_tpl, c_perf, c_layout, c_pages, c_func, c_assets, c_seo, c_a11y,
          c_settings, c_fonts_colors, c_images, c_naming]
ORDER = {"FAIL": 0, "WARN": 1, "MANUAL": 2, "PASS": 3}
ICON = {"FAIL": "❌", "WARN": "⚠️ ", "MANUAL": "❓", "PASS": "✅"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--only", help="comma-separated REQ ids")
    ap.add_argument("--area", help="comma-separated areas, e.g. FEAT,TPL,SET")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max", type=int, default=8, help="evidence lines per item")
    ap.add_argument("--no-manual", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if not (root / "shopify" / "layout" / "theme.liquid").exists():
        sys.exit(f"{root}/shopify/ not found or not built — run `npm run build` first.")
    th = Theme(root)
    for c in CHECKS:
        c(th)
    res = RESULTS
    if a.only:
        ids = {x.strip() for x in a.only.split(",")}
        res = [r for r in res if r["id"] in ids]
    if a.area:
        areas = {x.strip().upper() for x in a.area.split(",")}
        res = [r for r in res if r["id"].split("-")[1] in areas]
    if a.no_manual:
        res = [r for r in res if r["verdict"] != "MANUAL"]
    res.sort(key=lambda r: (ORDER[r["verdict"]], r["id"]))
    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        cnt = {k: sum(r["verdict"] == k for r in res) for k in ORDER}
        print(f"Theme Store requirements — {root.name}  " + " · ".join(f"{k} {v}" for k, v in cnt.items()))
        for r in res:
            print(f"\n{ICON[r['verdict']]} {r['id']}  {r['summary']}")
            for e in r["evidence"][: a.max]:
                print(f"     {e}")
            if len(r["evidence"]) > a.max:
                print(f"     … +{len(r['evidence']) - a.max} more")
    sys.exit(1 if any(r["verdict"] == "FAIL" for r in res) else 0)


if __name__ == "__main__":
    main()
