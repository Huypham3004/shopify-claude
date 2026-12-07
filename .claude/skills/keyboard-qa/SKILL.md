---
name: keyboard-qa
description: Live keyboard (Tab key) accessibility audit of the storefront. Opens the theme's preview link or local `shopify theme dev` URL in the Playwright MCP browser, presses Tab from the top to the bottom of every page (home, collection, product, search, cart, blog, article, page, 404 …), and records what goes wrong for a keyboard user — focus with no visible ring, ring clipped, focus landing on invisible or off-screen elements, elements covered by the sticky header, controls where Enter does nothing, modals that don't take/trap/return focus, keyboard traps, and clickable things Tab never reaches. Reports each defect with its name, page and section plus a proposed fix drawn from this theme's own past keyboard fixes, then STOPS — it never edits code. Keeps a defect ledger so a later run skips (no screenshot, no re-test) every defect already fixed whose section/snippet source has not changed since. Use whenever the user says "/keyboard-qa", "check tab", "test bàn phím", "kiểm tra phím tab", "tab qua từng page", "focus không hiện", "bấm enter không chạy", "keyboard navigation audit", "kiểm tra accessibility bàn phím", "tab order", or wants to know where keyboard users get stuck before a Theme Store submission — even if they only paste a preview URL and say "check a11y keyboard". Not for static markup a11y review (that's `polish`), Lighthouse scores (`lighthouse-audit`), or the reviewer-feedback ledger (`theme-store-review`).
---

# keyboard-qa

Walk the real storefront with the Tab key the way a keyboard-only shopper would, and
write down every place it breaks. The output is a defect list for the user to judge —
**the skill ends at the report**. The user decides what to fix and how; do not edit
`src/`, do not open `/polish`, do not start fixing "just the obvious one".

Why a live walk rather than reading markup: most keyboard bugs in this theme only
exist at runtime — a ring clipped by an `overflow` box, a card that fades in by scroll
progress, a marquee clone that is still tabbable, a custom element whose click handler
never sees Enter. `git log` shows ~20 such fixes; none were visible in the liquid.

## Inputs

- **URL** (required): a theme preview link (`https://<store>.myshopify.com/?preview_theme_id=<id>`)
  or the local dev server (`http://127.0.0.1:9292`). If the user gave none, ask for it.
  An admin `/editor` URL is not usable — the storefront inside the editor is an iframe
  with the editor's own UI around it. Ask for the preview link instead (editor → "…" →
  Preview, or `shopify theme dev` output).
- **Pages** (optional): an explicit list. Default = one representative URL per template
  (step 2).
- **Viewport** (optional): desktop by default. Run mobile only if asked — resize with
  `mcp__playwright__browser_resize` (390×844) and walk again; the header/menu differ.

## Step 1 — Connect the browser

Uses the project Playwright MCP (`.mcp.json`, extension mode — it drives a tab in the
user's own Chrome). If no browser client is connected, stop and point the user to
`.claude/skills/editor-qa/references/setup.md`; do not try to launch another browser.

`mcp__playwright__browser_navigate` to the URL. Then check, with a snapshot or
`browser_evaluate`:
- **Password page** (`/password`): ask the user to enter the storefront password in that
  tab, then continue.
- **Preview link**: Shopify keeps the preview theme in a cookie after the first hit, but
  append `preview_theme_id=<id>` to every page URL anyway so a lost cookie can't silently
  audit the live theme. Confirm with `browser_evaluate(() => window.Shopify?.theme)`
  that the theme id/name is the one the user meant, and say which theme you audit.
- Close the cookie/privacy banner and any auto-opening popup first (they are separate
  from the theme's Tab order and would swallow the walk). Note that you did.

Tell the user to keep the Chrome window in front and not to click inside that tab while
the walk runs: key events only move focus while the window is focused, and a mouse click
moves the sequential-focus starting point and corrupts the results.

## Step 2 — Build the page list

Unless the user listed pages, collect one URL per template from the home page:

```js
// browser_evaluate on the home page
() => {
  const a = [...document.querySelectorAll('a[href]')].map(x => new URL(x.href, location.href))
    .filter(u => u.origin === location.origin);
  const first = re => (a.find(u => re.test(u.pathname)) || {}).pathname || null;
  return {
    collection: first(/^\/collections\/(?!all$)[^/]+$/),
    product: first(/^\/(collections\/[^/]+\/)?products\/[^/]+$/),
    blog: first(/^\/blogs\/[^/]+$/),
    article: first(/^\/blogs\/[^/]+\/[^/]+$/),
    page: first(/^\/pages\/[^/]+$/),
  };
}
```

Then the fixed ones: `/` (home), `/collections` (list-collections), `/search?q=a`,
`/cart`, `/pages/kqa-not-found-check` (404). Missing types (no blog linked, etc.) — say
so in the report rather than guessing URLs. Show the list to the user in one line and go
on; it is not a question.

Order: home first (header + footer issues surface there once), then the rest.

## Step 3 — Skip what is already fixed

`.keyboard-qa/ledger.json` remembers every verified defect across runs (status `open` /
`fixed` / `recheck`). A defect that a run no longer finds becomes `fixed`, together with
the git blob hash of every source file that renders it. The next run skips it — no
screenshot, no issue, its control is not Enter-tested — as long as **all those files are
unchanged in the working tree** (committed or not). Any edit to the section/snippet, or
to the global focus styles (`src/styles/base/focus.scss`), puts it back under test as
`recheck`.

```bash
python3 .claude/skills/keyboard-qa/scripts/ledger.py skip            # add --viewport mobile for a mobile run
```

It prints the fingerprints to skip (stdout, JSON) and one `recheck … ← <changed file>`
line per fixed defect whose source moved (stderr). Pass the array as `skip` in
`__kqaOptions` (below). No ledger yet = empty array = everything is tested. If the user
asks for a full re-check, pass `skip: []`.

The Tab walk itself still covers every stop — a page can't be walked partially — only
the evidence and verdict for known-fixed defects are skipped.

## Step 4 — Walk each page

**Load the probe once per session.** The Playwright MCP echoes the whole script into the
transcript on every `browser_run_code_unsafe` call (~25 KB), and it does not keep
`globalThis` between calls — but it does keep the BrowserContext. So:

1. `python3 .claude/skills/keyboard-qa/scripts/build-min.py` (writes `.keyboard-qa/tab-probe.load.js`).
2. `browser_run_code_unsafe` with `filename: ".keyboard-qa/tab-probe.load.js"` → returns `"loaded"`.
   Re-run 1+2 only if you edit `tab-probe.js`.

Then for each page:

1. `browser_navigate` to it (fresh load).
2. `browser_run_code_unsafe` with a short `code` that sets options and calls the stored probe:
   ```js
   async (page) => {
     await page.evaluate((skip) => { window.__kqaOptions = { shotDir: '.keyboard-qa/runs/<run>/<page>', skip }; }, SKIP);
     const r = await page.context().__kqaProbe(page);
     return { stops: r.stops, endReason: r.endReason, pageFocused: r.pageFocused, seconds: r.seconds,
              enter: r.enter, skippedFixed: r.skippedFixed,
              issues: r.issues.map(i => [i.t, i.step, i.el, i.sec, i.d, i.shot, i.fp]) };
   }
   ```
   `SKIP` = the array from Step 3 pasted as a literal. `<run>` = date stamp (add
   `-mobile` for mobile), `<page>` = template name. Other knobs in the script header
   (`maxSteps`, `testEnter`, `settleMs`, `ignore`, `enterSkip`). A long page with many
   controls can take 2–4 minutes; the MCP moves it to the background after 120 s and
   notifies you when it finishes — wait for that, don't start the next page meanwhile
   (one browser tab, one walk at a time).

**Several pages in one call.** Walking the remaining pages from one `code` is cheaper
than a call per page. Wait for any pending navigation before each `goto` (a control
tested on the previous page can trigger a late redirect) and retry:

```js
async (page) => {
  const pages = [['product', '<url>'], ['cart', '<url>'] /* … */];
  const all = (page.context().__kqaAll ||= {});
  const go = async (url) => { for (let i = 0; i < 3; i++) { try { await page.waitForLoadState('load').catch(() => {}); await page.goto(url, { waitUntil: 'load' }); return; } catch (e) { await page.waitForTimeout(2000); } } throw new Error('goto failed ' + url); };
  for (const [name, url] of pages) {
    try {
      await go(url); await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {}); await page.waitForTimeout(1500); // handlers must be bound first
      await page.evaluate(([n, skip]) => { window.__kqaOptions = { shotDir: '.keyboard-qa/runs/<run>/' + n, skip }; }, [name, SKIP]);
      all[name] = await page.context().__kqaProbe(page);
    } catch (e) { all[name] = { error: String(e).slice(0, 200) }; }
  }
  return Object.fromEntries(Object.entries(all).map(([n, r]) => [n, r.error ? r : { stops: r.stops, end: r.endReason, enter: r.enter.tested, skippedFixed: r.skippedFixed.length, issues: r.issues.map((i) => [i.t, i.step, i.el, i.sec, i.d.slice(0, 80), i.shot, i.fp]) }]));
}
```

Results stay on `page.context().__kqaAll` — read them again with a short call instead
of re-walking. Already-reported header/footer/floating items can be filtered out of
later pages' output to keep it short.

What the probe does (so you can interpret it):
- **Pass A — Tab walk.** Parks focus on a marker at the top of `<body>`, then presses Tab
  until focus leaves the document, wraps, cycles, or hits `maxSteps`. At every stop it
  measures visibility, viewport position, coverage, ring clipping, disabled-looking
  state, and — after focus moves on — whether anything visibly changed when it was
  focused. It never presses Enter here, so the Tab order is exactly what a visitor gets.
  Then it scans for visible interactive elements Tab never reached.
- **Pass B — Enter test.** Every non-link control met in pass A (buttons, `role=button`
  custom elements, `href="#"` links) is focused directly and gets Enter: any effect
  counts (minus background-animation noise); a dialog gets the modal checks (focus moves
  in — polled up to 2.5 s because `xo-modal` autofocus lands ~1 s after open —, Tab
  stays inside, Escape closes, focus returns to the trigger). After a navigation or a
  dialog that will not close, the page is reloaded and the next control is found again
  by its DOM index + name. Links with a real `href` are not Enter-tested; form submit
  buttons and cart-changing controls are skipped so the audit never changes store data.
- CSS transitions are disabled during the run so every measurement sees settled states.

Read the result's guard fields before trusting it:
- `endReason: 'tab-not-moving'` → key events are not reaching the page because the
  Chrome window is in the background. Ask the user to click once on the Chrome window
  title bar (not inside the page) and re-run. Same if `pageFocused` is `false`.
- `suspect` set → most stops look ring-less; probably harness noise, re-run before
  reporting FOCUS-NO-INDICATOR.
- `endReason`: `reached-end`/`wrapped-to-start` = complete; `cycle` = a keyboard trap
  (TAB-CYCLE — sections after it were not audited); `max-steps` = raise `maxSteps`.
- `enter.notReached` = controls pass B could not focus directly (typically inside a
  menu that only opens on hover/focus of its parent) — list them under "Not covered".
  `enter.log` has one line per control (`navigated`, `dialog`, `changed N`, `nothing`).

## Step 5 — Verify, then locate

Heuristics produce some false positives; a wrong item costs the user more time than a
missing one. Before an item goes in the report:
- **Look at its screenshot** (`shot`, or `_focus/NNN.png` for indicator items) with the
  Read tool. Drop it if the defect is plainly not there; mark "verify by hand" if unsure.
- Catalog notes per code on known false-positive shapes: `references/defect-catalog.md`.
- **Every item needs a second, real test before it is reported** — Tab to the element from
  the one before it, wait ~1 s, then read its state and take a crop. On Folio
  (2026-12-01) only 1 of 26 probe items survived this (FOCUS-HIDDEN on reveals,
  FOCUS-LOST / DISABLED-REACHABLE in the mega menu and NO-INDICATOR on sort / cards all
  looked fine with a real Tab). Report only what the re-test reproduces.
- **ENTER-NO-ACTION in particular.** Its crop rarely
  shows anything. Tab to the control from the element before it and press Enter yourself
  (one `browser_run_code_unsafe`), after the page has been idle for a few seconds. Report
  it only if that also does nothing. On 2026-12-01 every popover/Compare Enter item was
  wrong (handlers not bound yet after a reload, and Compare only writes storage).

Then map each item to source:
- `el.section.key` / `wrapper` = the Shopify section instance; `group` set means a
  section group (header, footer, popups, overlay).
- `el.section.blocks` = the `xo-*` BEM blocks around the element, outermost first. Grep
  them to the file: `grep -rl "xo-<block>" src/sections src/groups src/snippets src/blocks --include=*.liquid`.
  The first match under `src/sections/` or `src/groups/` is the section; a match under
  `src/snippets/` is the shared snippet that actually renders the element (name both).
- No section (`wrapper: null`) = rendered outside sections (layout, portal/popover at
  `<body>`) — say so.

Deduplicate: the same section + element path on several pages is ONE item listing all
pages (header/footer items will repeat on every page).

**Record the run in the ledger.** Write `.keyboard-qa/runs/<run>/run.json` with the
verified items only (dropped false positives stay out, so they are never marked fixed)
and every source path you mapped — the files are what decides when a fixed defect gets
re-tested, so name the section dir AND the snippet/block dir that renders the element
(a dir covers its `.liquid` + `.global.scss` + `schema.js`):

```json
{"date": "<YYYY-MM-DD>", "viewport": "desktop",
 "pages": ["home", "product"],
 "skipped": ["<every fp from all pages' skippedFixed>"],
 "items": [{"fp": "<fp>", "type": "FOCUS-NO-INDICATOR", "section": "header (header-group)",
            "element": "a \"Shop\"", "files": ["src/groups/headers/header/", "src/snippets/menu-horizontal/"],
            "pages": ["home", "product"]}]}
```

`pages` lists only pages walked to the end (`reached-end`/`wrapped-to-start`); a page cut
short must not mark its defects fixed. Then:

```bash
python3 .claude/skills/keyboard-qa/scripts/ledger.py update .keyboard-qa/runs/<run>/run.json
```

It prints `n new, n still open, n regressed, n fixed`. A `recheck` defect that came back
counts as regressed; one that stayed gone is fixed again with fresh hashes.

## Step 6 — Report, then stop

Read `references/defect-catalog.md` for each code you report: it gives the plain
meaning, the past commits that fixed the same shape in this theme, and the fix
direction. Propose fixes in those terms — name the lever (`focus.scss` ring, inset
ring, `::before` overlay ring, `role="button" tabindex="0"`, `inert`, focusin scroll
handler, `scroll-padding-top`), and cite the precedent commit so the user can
`git show` it.

Reply in the user's language. Structure:

```
## Keyboard QA — <theme name/id> · <desktop|mobile> · <date>
Pages walked: home (142 stops ✓) · product (98 ✓) · cart (31, trap at stop 20 ⚠) · …
Not walked: blog (no blog linked from home)

### Summary
| # | Defect | Section (file) | Pages | Severity |
|---|---|---|---|---|

### Details
**1. FOCUS-OFFSCREEN — <short plain name>**
- Where: <page(s)> · section `<key>` → `src/sections/<name>/` (rendered by `src/snippets/<x>/`)
- Element: `<path>` "<name>"
- Seen: <detail> · screenshot `.keyboard-qa/…png`
- Why it happens: <one or two sentences from the catalog + what you saw>
- Proposed fix: <lever + precedent commit>
…

### Ledger
- Fixed since last run: <fp list, or "none">
- Re-checked because the source changed: <fp ← file> — passed / regressed
- Skipped (fixed, source unchanged): <count> — `ledger.py status` lists them

### Not covered by this run
<pages skipped, pages cut short, Enter tests skipped as submit/cart controls, mobile not run>
```

Severity: **high** = the user cannot reach or operate it (UNREACHABLE, ENTER-NO-ACTION,
TAB-CYCLE, MODAL-FOCUS-NOT-MOVED/ESCAPES, FOCUS-HIDDEN on a real control); **medium** =
operable but they lose track (NO-INDICATOR, OFFSCREEN, OBSCURED, NOT-RETURNED,
IN-ARIA-HIDDEN, DISABLED-REACHABLE); **low** = cosmetic (RING-CLIPPED with a legible
remainder, MOUSE-ONLY on decorative pointers).

End with one line: the report is done and you are waiting for the user to choose what
to fix. Do not edit files, do not invoke another skill, do not commit. The screenshots
in `.keyboard-qa/runs/` are gitignored scratch output; leave them for the user. To clear
old screenshots delete `.keyboard-qa/runs/` only — `.keyboard-qa/ledger.json` is the
memory that lets the next run skip fixed defects.
