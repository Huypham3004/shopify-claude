# Thumbnails — capture, then draw

Option cards with pictures are what make a section-swap readable: visitors pick "Spotlight" faster from a sketch
than from a word. The default method costs nothing at page load: capture each variant once, look at it, and draw a
160×100 SVG wireframe (≈1 KB data URI) that keeps its layout.

## 1. Capture every variant (Playwright MCP)

With the dev server or a store URL and the Playwright MCP connected, screenshot each section that follows a marker on
its showcase page. Template-section pages and group pages differ only in the marker selector:

```js
// mcp__playwright__browser_run_code_unsafe
async (page) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('<origin>/pages/hero', { waitUntil: 'load' });           // the field's showcase page
  const markers = await page.$$('[id*="__heading_"], .xo-demo-hf__heading'); // template pages | group pages
  const out = [];
  for (const [i, m] of markers.entries()) {
    const value = await m.evaluate((el) => el.id?.split('__heading_')[1] || el.textContent.trim());
    // first .shopify-section after the marker that fits the field's target (here: id contains "__hero_")
    const target = await m.evaluateHandle((el, sel) => {
      let n = (el.closest('.shopify-section') || el).nextElementSibling;
      while (n && !(n.matches?.('.shopify-section') && n.matches(sel))) n = n.nextElementSibling;
      return n;
    }, '[id*="__hero_"]');
    await target.asElement()?.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);                                       // let entrance motion finish
    await target.asElement()?.screenshot({ path: `.playwright-mcp/thumb-ref-${i}.png` });
    out.push(value);
  }
  return out;
};
```

Downscale for reading (`sips -Z 480 in.png --out out.png` on macOS) and Read each image.

Motion gotchas: scroll the section into view and wait — reveal / split-text sections are blank or mid-animation in
an instant screenshot. Scroll with `page.mouse.wheel` when the theme uses a smooth-scroll library (`window.scrollTo`
may be intercepted).

## 2. Draw the wireframe

Start from the closest `node scripts/thumb.mjs <kind>` (`--list`; hero-slider · hero-banner · hero-parallax ·
hero-spotlight · hero-gallery · header-* · footer-* …). When none matches, write the SVG yourself in the same style so
the cards read as one set:

- viewBox `0 0 160 100`, page background `#f4f1ea`, ink `#1f1f1f`, soft blocks `#ddd6c8` / `#e8e2d6`, muted lines
  `#9b9384`, photo tones `#c9b79c` / `#b59b7c`, one accent (the theme's button / brand color if it has one).
- Keep what distinguishes the variant: where the copy sits, image size and position, dark vs light, the one signature
  element (giant wordmark, floating images, product cutout, notes strip). Drop everything else.
- Text = bars (`<rect rx="2">`), never `<text>`: fonts differ per machine and words get clipped.
- Encode with `encodeURIComponent` → `data:image/svg+xml,…` (survives Liquid `| escape`).
- Two variants must never share a thumbnail.

## 3. "Store default"

The built-in first option restores the store's own section, which differs per demo store — draw an area sketch, not
a specific look: `current:hero` · `current:header` · `current:footer` · `current:section` (faded area + check badge).
Put it on `options: [{ "value": "default", "label": "Store default", "image": "…" }, …]`.

## 4. Real screenshots instead

When the user wants photographic cards: compress (~320 px wide JPEG/WebP), upload to Shopify Files (store content —
ask first, per store) and use the CDN URLs as `image`. Data-URI screenshots bloat every page's HTML (the schema is in
an attribute on every page) — avoid.
