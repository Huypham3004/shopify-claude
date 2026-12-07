// keyboard-qa — Tab-walk probe for ONE storefront page.
//
// Run through the Playwright MCP:
//   mcp__playwright__browser_run_code_unsafe  { filename: ".claude/skills/keyboard-qa/scripts/tab-probe.js" }
// (if the server cannot resolve the path, pass this file's text as `code`).
//
// Precondition: the page is freshly loaded (browser_navigate) and nothing is focused.
// Options: set `window.__kqaOptions = {...}` with browser_evaluate BEFORE running, e.g.
//   { maxSteps: 300, testEnter: true, settleMs: 150, shotDir: ".keyboard-qa/runs/<run>/home", ignore: "...",
//     skip: ["FOCUS-NO-INDICATOR|xo-header xo-menu-horizontal|Shop", ...] }
// `skip` = fingerprints (type|bem|name) of defects already fixed and whose source has not
// changed since (from scripts/ledger.py skip). A skipped defect gets no screenshot and no
// issue; its control is not Enter-tested. Every issue carries its `fp`.
//
// It presses Tab from the top of the document to the end, and for every stop records
// defects (see references/defect-catalog.md for the codes). On non-navigating controls it
// also presses Enter, checks something happened, and checks modal focus handling, then
// restores the state. It changes NOTHING in the theme; screenshots of every flagged stop
// go to `shotDir`. Returns a compact JSON report.
async (page) => {
  const userOpts = (await page.evaluate(() => window.__kqaOptions).catch(() => null)) || {};
  const opts = Object.assign(
    {
      maxSteps: 300,
      testEnter: true,
      settleMs: 150,
      enterWaitMs: 450,
      shotDir: '.keyboard-qa/shots',
      shots: true,
      skip: [],
      // compact: shorter issue objects (MCP echoes the result into the transcript).
      compact: true,
      // Shopify platform chrome — not the theme's responsibility.
      ignore:
        '#preview-bar-iframe, #PBarNextFrameWrapper, [id^="shopify-pc"], #shopify-privacy-banner, .shopify-payment-button__more-options, a[href*="hcaptcha.com"]',
      // Controls whose Enter would change store data (cart lines) or submit forms.
      enterSkip:
        'form [type="submit"], [name="add"], [name="checkout"], [class*="remove"], [href*="/cart/clear"], [href*="/cart/change"], [href*="/checkout"], .shopify-payment-button, shopify-buy-it-now-button, shopify-accelerated-checkout, [data-kqa-skip]',
    },
    userOpts,
  );
  const sleep = (ms) => page.waitForTimeout(ms);
  // Poll an in-page predicate. Modal libraries animate before they move focus / after they
  // start closing (xo-modal autofocus lands ~1s after open), so a fixed wait misjudges them.
  const until = async (fnSrc, timeout) => {
    const end = Date.now() + timeout;
    for (;;) {
      if (await page.evaluate(fnSrc)) return true;
      if (Date.now() > end) return false;
      await sleep(100);
    }
  };
  const t0 = Date.now();

  // The extension-mode tab usually sits in a background window while the user is in the
  // terminal; Chrome then stops matching :focus / :focus-visible and every stop would look
  // ring-less. Emulate a focused page for the duration of the walk.
  let focusEmulation = 'off';
  try {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setFocusEmulationEnabled', { enabled: true });
    focusEmulation = 'on';
  } catch (e) {
    focusEmulation = 'unavailable: ' + String(e.message || e).slice(0, 80);
  }

  // ---------- in-page helpers ----------
  const installFn = (o) => {
    if (!document.getElementById('kqa-freeze')) {
      const s = document.createElement('style');
      s.id = 'kqa-freeze';
      // Kill transitions so every measurement sees the settled state (fade-ins, reveals,
      // focus rings) instead of a half-way frame. JS-driven motion is unaffected.
      s.textContent =
        '*,*::before,*::after{transition-duration:0s!important;transition-delay:0s!important;scroll-behavior:auto!important}';
      document.head.appendChild(s);
    }
    let uid = 0;
    // Only properties that paint. Outline/border parts are folded into one value and
    // dropped when they cannot be seen (style none / width 0), so a rule that changes
    // just `outline-offset` on an outline-less element does not count as a focus ring.
    const PROPS = [
      'box-shadow', 'background-color', 'background-image', 'color',
      'text-decoration-line', 'text-decoration-color', 'opacity', 'transform', 'filter', 'scale',
    ];
    const paint = (cs) => {
      const ow = parseFloat(cs.outlineWidth) || 0;
      const outline = cs.outlineStyle === 'none' || ow === 0 ? 'none' : [cs.outlineStyle, ow, cs.outlineColor, cs.outlineOffset].join(' ');
      const border = ['top', 'right', 'bottom', 'left']
        .map((d) => {
          const w = parseFloat(cs.getPropertyValue('border-' + d + '-width')) || 0;
          const st = cs.getPropertyValue('border-' + d + '-style');
          return w === 0 || st === 'none' ? '-' : w + ' ' + st + ' ' + cs.getPropertyValue('border-' + d + '-color');
        })
        .join(',');
      return outline + '|' + border + '|' + PROPS.map((p) => cs.getPropertyValue(p)).join('|');
    };
    const isAtomic = (c) => /[:|@!]/.test(c);
    const cssPath = (el) => {
      const parts = [];
      while (el && el.nodeType === 1 && el !== document.body && parts.length < 6) {
        let s = el.localName;
        if (el.id && !/^shopify-section/.test(el.id)) {
          parts.unshift(s + '#' + CSS.escape(el.id));
          break;
        }
        const cls = Array.from(el.classList).filter((c) => !isAtomic(c)).slice(0, 2);
        if (cls.length) s += '.' + cls.map((c) => CSS.escape(c)).join('.');
        const p = el.parentElement;
        if (p) {
          const sib = Array.from(p.children).filter((x) => x.localName === el.localName);
          if (sib.length > 1) s += ':nth-of-type(' + (sib.indexOf(el) + 1) + ')';
        }
        parts.unshift(s);
        el = el.parentElement;
      }
      return parts.join(' > ');
    };
    const sectionOf = (el) => {
      const w = el.closest('[id^="shopify-section-"]');
      if (!w) return { wrapper: null, key: null, group: null, blocks: [] };
      const blocks = [];
      for (let n = el; n && n !== w; n = n.parentElement) {
        for (const c of n.classList || []) if (/^xo-[a-z0-9-]+$/.test(c) && !blocks.includes(c)) blocks.unshift(c);
      }
      const id = w.id.replace(/^shopify-section-/, '');
      return {
        wrapper: id,
        key: id.includes('__') ? id.split('__').pop() : id,
        group: (w.className.match(/shopify-section-group-([\w-]+)/) || [])[1] || null,
        // outermost first; the first non-generic one is usually the section/snippet BEM block
        blocks: blocks.filter((b) => !/^xo-(container|grid|row|col|animate)/.test(b)).slice(0, 4),
      };
    };
    const text = (el) =>
      (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.getAttribute('alt') || el.value || '')
        .toString().trim().replace(/\s+/g, ' ').slice(0, 60);
    const describe = (el) => {
      const r = el.getBoundingClientRect();
      return {
        tag: el.localName,
        role: el.getAttribute('role'),
        tabindex: el.getAttribute('tabindex'),
        name: text(el),
        href: el.getAttribute('href'),
        path: cssPath(el),
        section: sectionOf(el),
        rect: [Math.round(r.x), Math.round(r.y + scrollY), Math.round(r.width), Math.round(r.height)],
      };
    };
    const srOnly = (el) => {
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return (cs.clip && /rect\(0(px)?,? 0(px)?,? 0(px)?,? 0(px)?\)/.test(cs.clip)) || (r.width <= 1 && r.height <= 1 && cs.position === 'absolute');
    };
    const isFixedish = (el) => {
      for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
        const p = getComputedStyle(n).position;
        if (p === 'fixed' || p === 'sticky') return cssPath(n);
      }
      return null;
    };
    const sig = (el) => {
      const out = [];
      const add = (node, pseudo, tag) => {
        if (!node) return;
        const cs = getComputedStyle(node, pseudo);
        let v = paint(cs);
        if (pseudo) v += '|' + cs.content + '|' + cs.display;
        out.push(tag + '=' + v);
      };
      add(el, null, 'self');
      add(el, '::before', 'before');
      add(el, '::after', 'after');
      let p = el.parentElement;
      for (let i = 0; i < 3 && p; i++, p = p.parentElement) add(p, null, 'p' + i);
      Array.from(el.children).slice(0, 3).forEach((c, i) => {
        add(c, null, 'c' + i);
        add(c, '::before', 'cb' + i);
        add(c, '::after', 'ca' + i);
      });
      if (el.labels) Array.from(el.labels).slice(0, 1).forEach((l) => add(l, null, 'label'));
      return out;
    };
    const hiddenReason = (el) => {
      if (srOnly(el)) return null; // visually-hidden inputs: judged by their label/wrapper ring instead
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) {
        const kid = Array.from(el.children).some((c) => {
          const cr = c.getBoundingClientRect();
          return cr.width >= 1 && cr.height >= 1;
        });
        if (!kid) return 'zero-size box';
      }
      for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
        const cs = getComputedStyle(n);
        if (cs.display === 'none') return 'display:none on ' + cssPath(n);
        if (cs.visibility === 'hidden' || cs.visibility === 'collapse') return 'visibility:hidden on ' + cssPath(n);
        if (parseFloat(cs.opacity) < 0.05) return 'opacity:' + cs.opacity + ' on ' + cssPath(n);
      }
      for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) {
        const cs = getComputedStyle(n);
        if (/(hidden|clip|auto|scroll)/.test(cs.overflowX + ' ' + cs.overflowY)) {
          const pr = n.getBoundingClientRect();
          const ix = Math.min(r.right, pr.right) - Math.max(r.left, pr.left);
          const iy = Math.min(r.bottom, pr.bottom) - Math.max(r.top, pr.top);
          if (ix < 2 || iy < 2) return 'outside its overflow container ' + cssPath(n);
        }
      }
      return null;
    };
    const ariaHiddenAncestor = (el) => {
      const h = el.closest('[aria-hidden="true"]');
      return h ? cssPath(h) : null;
    };
    const viewportIssue = (el) => {
      if (srOnly(el)) return null;
      const r = el.getBoundingClientRect();
      if (r.width < 1 && r.height < 1) return null;
      const vw = innerWidth, vh = innerHeight;
      const vy = Math.min(r.bottom, vh) - Math.max(r.top, 0);
      const vx = Math.min(r.right, vw) - Math.max(r.left, 0);
      if (vy < Math.min(8, r.height / 2) || vx < Math.min(8, r.width / 2))
        return { kind: 'offscreen', viewportRect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)] };
      const pts = [[0.5, 0.5], [0.2, 0.25], [0.8, 0.25], [0.2, 0.75], [0.8, 0.75]]
        .map(([fx, fy]) => [r.left + r.width * fx, r.top + r.height * fy])
        .filter(([x, y]) => x >= 0 && y >= 0 && x < vw && y < vh);
      let covered = 0, by = null;
      for (const [x, y] of pts) {
        const t = document.elementFromPoint(x, y);
        if (t && t !== el && !el.contains(t) && !t.contains(el) && !(el.labels && Array.from(el.labels).includes(t))) {
          covered++;
          by = by || t;
        }
      }
      if (pts.length && covered === pts.length) return { kind: 'obscured', by: cssPath(by), byFixed: isFixedish(by) };
      return null;
    };
    const ringClip = (el) => {
      const cs = getComputedStyle(el);
      if (cs.outlineStyle === 'none' || parseFloat(cs.outlineWidth) === 0) return null;
      const grow = parseFloat(cs.outlineWidth) + parseFloat(cs.outlineOffset || 0);
      if (grow <= 0) return null; // inset ring
      const r = el.getBoundingClientRect();
      const ring = { l: r.left - grow, t: r.top - grow, r: r.right + grow, b: r.bottom + grow };
      for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) {
        const ncs = getComputedStyle(n);
        if (/(hidden|clip|auto|scroll)/.test(ncs.overflowX + ' ' + ncs.overflowY)) {
          const pr = n.getBoundingClientRect();
          if (ring.l < pr.left - 0.5 || ring.t < pr.top - 0.5 || ring.r > pr.right + 0.5 || ring.b > pr.bottom + 0.5)
            return 'ring (' + grow + 'px outside the box) cut by overflow on ' + cssPath(n);
        }
      }
      return null;
    };
    const ignored = (el) => !!(o.ignore && el.closest(o.ignore));
    const FOCUSABLES = 'a[href], area[href], button, input, select, textarea, summary, iframe, [tabindex], [contenteditable]';

    window.__kqa = {
      prev: null,
      prevSig: null,
      first: null,
      // Called after each Tab. Returns the new stop + the verdict on the PREVIOUS stop's
      // indicator (its unfocused styles are only readable now that focus has moved on).
      inspect() {
        const out = { prevNoIndicator: null };
        if (this.marker && document.activeElement !== this.marker) { this.marker.remove(); this.marker = null; }
        if (this.prev && this.prevSig) {
          // Ancestors that also contain the NEW focus keep their :focus-within look, so
          // they can't tell us anything about the previous stop — compare without them.
          const shared = [];
          let p = this.prev.parentElement;
          for (let i = 0; i < 3 && p; i++, p = p.parentElement) if (p.contains(document.activeElement)) shared.push('p' + i + '=');
          const keep = (x) => !shared.some((pre) => x.startsWith(pre));
          const now = sig(this.prev).filter(keep);
          if (now.join('\n') === this.prevSig.filter(keep).join('\n')) out.prevNoIndicator = this.prev.__kqaId;
        }
        const el = document.activeElement;
        if (!el || el === document.body || el === document.documentElement) {
          out.end = true;
          // Focus on <body> is the real end only if nothing tabbable follows the previous
          // stop. Otherwise focus was LOST mid-page (the focused node got hidden/removed).
          if (this.prev && this.prev.isConnected) {
            const after = Array.from(document.querySelectorAll(FOCUSABLES)).filter(
              (x) => this.prev.compareDocumentPosition(x) & Node.DOCUMENT_POSITION_FOLLOWING && x.tabIndex >= 0 && !x.disabled && !hiddenReason(x) && !x.closest('[inert]') && !ignored(x),
            );
            if (after.length) { out.lostAfter = describe(this.prev); out.hasMore = after.length; }
          }
          this.prev = null;
          return out;
        }
        if (el.hasAttribute('data-kqa-marker')) return { prevNoIndicator: null, skip: true };
        if (!el.__kqaId) el.__kqaId = ++uid;
        out.id = el.__kqaId;
        out.isFrame = el.localName === 'iframe';
        out.ignored = ignored(el);
        out.el = describe(el);
        if (!out.ignored && !out.isFrame) {
          out.hidden = hiddenReason(el);
          out.ariaHidden = ariaHiddenAncestor(el);
          // Looks disabled (dimmed / pointer blocked) yet still a Tab stop — e.g. zero-count filter values.
          const dis = el.closest('[xo-disabled], [aria-disabled="true"], .disabled, .is-disabled');
          out.disabledReachable = dis || getComputedStyle(el).pointerEvents === 'none' ? cssPath(dis || el) : null;
          out.viewport = out.hidden ? null : viewportIssue(el);
          out.ringClip = out.hidden ? null : ringClip(el);
          const r = el.getBoundingClientRect();
          out.clip = [r.x, r.y, r.width, r.height];
        }
        this.prev = el;
        // A ring drawn inside a shadow root (shopify-account, …) is invisible to computed
        // styles from out here — don't judge those.
        this.prevSig = out.ignored || out.isFrame || el.shadowRoot ? null : sig(el);
        return out;
      },
      recheck() {
        const el = document.activeElement;
        const hidden = hiddenReason(el);
        return { hidden, viewport: hidden ? null : viewportIssue(el) };
      },
      enterCandidate(skipSel, step) {
        const el = document.activeElement;
        // Remember the candidate by its index among all focusables in DOM order (+ its
        // tag and name to verify): unlike a data attribute it survives a page reload.
        const tag = (v) => {
          if (v === 'test') {
            el.setAttribute('data-kqa-enter', String(step));
            this.cand = { idx: Array.from(document.querySelectorAll(FOCUSABLES)).indexOf(el), tag: el.localName, name: text(el) };
          }
          return v;
        };
        if (!el || el.matches(skipSel) || el.closest('[data-kqa-skip]')) return 'skip';
        if (el.matches('input, select, textarea, [contenteditable], iframe, video, audio')) return 'skip';
        // Dynamic checkout buttons navigate to /checkouts after a delay and create a checkout.
        if (el.closest('.shopify-payment-button, shopify-buy-it-now-button, shopify-accelerated-checkout') || /buy it now|check ?out/i.test(text(el))) return 'skip';
        // Sliders are driven by arrow keys, not Enter; add-to-cart would change the store's cart.
        if (el.closest('[role="slider"], xo-image-comparison')) return 'skip';
        if (/add (the [\w ]+ )?to (cart|bag)|^add to cart$/i.test(text(el))) return 'skip';
        if (el.matches('a[href]')) {
          const h = el.getAttribute('href').trim();
          // `#` / `javascript:` = a button in disguise → test it. `#some-id` is an in-page
          // anchor (skip link, "back to top"): the browser owns it, and following it would
          // move the Tab starting point and skip everything in between.
          if (h === '#' || h === '' || h.startsWith('javascript:')) return tag('test');
          return 'link'; // real navigation — the browser guarantees Enter works on a[href]
        }
        if (el.localName === 'button' && el.type === 'submit' && el.form) return 'skip';
        return tag('test');
      },
      // Mutation watch: first an idle window (records attributes that change on their own,
      // e.g. marquee transforms), then the window after Enter, minus the idle noise.
      watchStart() {
        this.noise = new Set();
        this.changes = [];
        this.phase = 'idle';
        const key = (m) => (m.target.__kqaId || (m.target.__kqaId = ++uid)) + ':' + m.type + ':' + (m.attributeName || '');
        this.mo = new MutationObserver((list) => {
          for (const m of list) {
            const k = key(m);
            if (this.phase === 'idle') this.noise.add(k);
            else if (!this.noise.has(k)) this.changes.push(k);
          }
        });
        this.mo.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
        this.trigger = document.activeElement;
        this.dialogsBefore = this.openDialogs();
        this.playingBefore = this.playing();
        this.storeBefore = this.store();
      },
      // Compare / wishlist / recently-viewed write storage first and may never touch the DOM.
      store() {
        try { return JSON.stringify(localStorage) + JSON.stringify(sessionStorage); } catch (e) { return ''; }
      },
      playing() {
        return Array.from(document.querySelectorAll('video, audio')).filter((m) => !m.paused).length;
      },
      // Anything yet? (polled after Enter — carts/compare fetch before they render)
      reacted() {
        return this.changes.length > 0 || document.activeElement !== this.trigger || this.openDialogs().some((d) => !this.dialogsBefore.includes(d)) || this.playing() !== this.playingBefore || this.store() !== this.storeBefore;
      },
      watchArm() {
        this.phase = 'armed';
      },
      watchStop() {
        this.mo.disconnect();
        const ae = document.activeElement;
        const dialogs = this.openDialogs();
        const newDialog = dialogs.find((d) => !this.dialogsBefore.includes(d)) || null;
        const focusInDialog = newDialog ? newDialog.contains(ae) : false;
        if (newDialog) this.dialog = newDialog;
        return {
          media: this.playing() !== this.playingBefore,
          stored: this.store() !== this.storeBefore,
          changes: this.changes.length,
          focusMoved: ae !== this.trigger,
          focusNow: ae && ae !== document.body ? cssPath(ae) : 'body',
          dialog: newDialog ? cssPath(newDialog) : null,
          focusInDialog,
        };
      },
      openDialogs() {
        const sel = 'xo-modal, xo-drawer, dialog, [role="dialog"], [aria-modal="true"]';
        return Array.from(document.querySelectorAll(sel)).filter((d) => {
          // xo-modal / xo-drawer carry their own open flag; anything inside or around one is
          // judged by that flag only (their inner role=dialog wrappers stay "visible" after close).
          if (d.matches('xo-modal, xo-drawer')) return d.hasAttribute('xo-active');
          if (d.closest('xo-modal, xo-drawer') || d.querySelector('xo-modal, xo-drawer')) return false;
          if (d.matches('dialog') && !d.open) return false;
          const cs = getComputedStyle(d);
          if (cs.display === 'none' || cs.visibility === 'hidden') return false;
          const inner = d.querySelector('[class*="content"], [class*="panel"], [class*="inner"]') || d;
          const ics = getComputedStyle(inner);
          const r = inner.getBoundingClientRect();
          return ics.visibility !== 'hidden' && parseFloat(ics.opacity) > 0.05 && r.width > 10 && r.height > 10 && r.bottom > 0 && r.top < innerHeight;
        });
      },
      focusInsideDialog() {
        return !!(this.dialog && this.dialog.contains(document.activeElement));
      },
      dialogStillOpen() {
        const d = this.dialog;
        if (!d) return false;
        if (d.matches('xo-modal, xo-drawer')) return d.hasAttribute('xo-active');
        return this.openDialogs().includes(d);
      },
      focusIsTrigger() {
        return document.activeElement === this.trigger;
      },
      // Put the sequential-focus starting point back on the trigger so the next Tab
      // continues from there. If the trigger itself can't take focus any more (e.g. a
      // hover/focus-revealed card action that hid again), park focus on a temporary
      // tabindex=-1 marker right after it — or after the nearest ancestor that can hold
      // focus — which Chrome uses as the starting point. Removed on the next inspect().
      refocusTrigger() {
        const t = this.trigger;
        if (!t || !t.isConnected) return 'lost';
        t.focus({ preventScroll: false });
        if (document.activeElement === t) return 'trigger';
        for (let n = t; n && n !== document.body; n = n.parentElement) {
          const m = document.createElement('span');
          m.tabIndex = -1;
          m.setAttribute('data-kqa-marker', '');
          m.style.cssText = 'position:absolute;width:1px;height:1px;overflow:hidden;opacity:0;pointer-events:none';
          n.after(m);
          m.focus({ preventScroll: true });
          if (document.activeElement === m) { this.marker = m; return 'marker'; }
          m.remove();
        }
        return 'lost';
      },
      // Pass B: focus a collected candidate directly (after a reload the data attribute
      // is gone, so fall back to its css path).
      locate(step, ref) {
        let el = document.querySelector('[data-kqa-enter="' + step + '"]');
        if (!el && ref) {
          const all = Array.from(document.querySelectorAll(FOCUSABLES));
          const ok = (x) => x && x.localName === ref.tag && text(x) === ref.name;
          el = ok(all[ref.idx]) ? all[ref.idx] : all.find(ok) || null;
        }
        if (!el) return { state: 'missing' };
        el.focus({ preventScroll: false });
        if (document.activeElement !== el) return { state: 'unfocusable' };
        const r = el.getBoundingClientRect();
        return { state: 'ok', clip: [r.x, r.y, r.width, r.height] };
      },
      triggerExpanded() {
        return this.trigger ? this.trigger.getAttribute('aria-expanded') : null;
      },
      // After the walk: interactive things a keyboard user never reached.
      unreachable(visited) {
        const seen = new Set(visited);
        const res = [];
        const INTERACTIVE =
          'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="link"], [role="tab"], [role="checkbox"], [role="switch"], [onclick], [tabindex]';
        const focusableSel = 'a[href], button, input, select, textarea, summary, iframe, [tabindex], [contenteditable]';
        const shown = (el) => !hiddenReason(el) && !el.closest('[inert]') && !ignored(el);
        for (const el of document.querySelectorAll(INTERACTIVE)) {
          if (el.__kqaId && seen.has(el.__kqaId)) continue;
          if (el.disabled || el.closest('[disabled], fieldset[disabled]')) continue;
          if (el.matches('input[type="radio"]') && el.name && document.querySelector('input[type="radio"][name="' + CSS.escape(el.name) + '"]:checked') !== el)
            continue; // only the checked radio of a group is a Tab stop
          if (!shown(el) || srOnly(el)) continue;
          if (el.closest('[aria-hidden="true"]')) continue;
          const ti = el.getAttribute('tabindex');
          // tabindex=-1 on a landmark / skip-link target is correct: it only receives focus programmatically.
          if (ti !== null && parseInt(ti, 10) < 0 && (el.matches('main, [role="main"]') || (el.id && document.querySelector('a[href="#' + CSS.escape(el.id) + '"]')))) continue;
          res.push({ kind: ti !== null && parseInt(ti, 10) < 0 ? 'tabindex-negative' : 'skipped', el: describe(el), node: el });
        }
        // Mouse-only: pointer cursor on something with no focusable self/ancestor/descendant.
        const listed = new Set(res.map((r) => r.node));
        for (const el of document.body.querySelectorAll('*')) {
          if (listed.has(el)) continue;
          if (el.matches(focusableSel) || el.closest(focusableSel) || el.querySelector(focusableSel)) continue;
          if (el.localName === 'label' || el.closest('label')) continue;
          const cs = getComputedStyle(el);
          if (cs.cursor !== 'pointer') continue;
          if (el.parentElement && getComputedStyle(el.parentElement).cursor === 'pointer') continue; // report the topmost only
          if (!shown(el)) continue;
          const r = el.getBoundingClientRect();
          if (r.width < 4 || r.height < 4) continue;
          res.push({ kind: 'mouse-only', el: describe(el) });
        }
        return res.slice(0, 80).map(({ kind, el }) => ({ kind, el }));
      },
    };
  };
  const install = () => page.evaluate(installFn, { ignore: opts.ignore });
  await install();

  // ---------- the walk ----------
  const issues = [];
  const visited = [];
  // Fingerprint of a defect, stable across runs: type | xo-* BEM blocks | accessible name.
  const fp = (type, el) => type + '|' + ((el && el.section && el.section.blocks) || []).join(' ') + '|' + ((el && el.name) || '').slice(0, 40);
  const skipSet = new Set(opts.skip || []);
  const skippedFixed = new Set(); // fingerprints met this run but skipped (fixed, unchanged)
  const isSkipped = (type, el) => {
    const f = fp(type, el);
    if (!skipSet.has(f)) return false;
    skippedFixed.add(f);
    return true;
  };
  // Enter/modal defects share the control: skip the whole Enter test when any of them is fixed.
  const skipEnterFor = (el) => {
    const tail = fp('', el);
    for (const f of skipSet) if (/^(ENTER|MODAL)-/.test(f) && f.slice(f.indexOf('|')) === tail) { skippedFixed.add(f); return true; }
    return false;
  };
  const push = (i) => { if (!isSkipped(i.type, i.el)) issues.push(i); };
  const enter = { tested: 0, skipped: 0, links: 0 };
  let endReason = 'max-steps';
  let frameStreak = 0;
  let firstId = null;
  let lostCount = 0;
  const candidates = [];
  const lost = [];
  const restore = async (step) => {
    const r = await page.evaluate(() => window.__kqa.refocusTrigger());
    if (r === 'lost') lost.push(step);
    return r;
  };
  const byId = new Map(); // id -> element description (for the deferred indicator verdict)
  const stepOf = new Map();

  const shot = async (name, clip) => {
    if (!opts.shots) return null;
    const vp = page.viewportSize() || (await page.evaluate(() => ({ width: innerWidth, height: innerHeight })));
    const file = `${opts.shotDir}/${name}.png`;
    try {
      if (clip) {
        const pad = 12;
        const x = Math.max(0, clip[0] - pad), y = Math.max(0, clip[1] - pad);
        const w = Math.min(vp.width - x, clip[2] + pad * 2), h = Math.min(vp.height - y, clip[3] + pad * 2);
        if (w > 4 && h > 4) {
          await page.screenshot({ path: file, clip: { x, y, width: w, height: h } });
          return file;
        }
      }
      await page.screenshot({ path: file });
      return file;
    } catch (e) {
      return null;
    }
  };
  const add = async (type, step, el, detail, clip, viewportShot) => {
    if (isSkipped(type, el)) return;
    const i = { type, step, el, detail };
    i.shot = await shot(`${String(step).padStart(3, '0')}-${type}`, viewportShot ? null : clip);
    issues.push(i);
  };

  // Key events only move focus while the tab's window is the focused one.
  await page.bringToFront().catch(() => {});
  await page.mouse.move(1, 1).catch(() => {});
  // Park the sequential-focus starting point at the very top of <body>, so the first Tab
  // lands on the first focusable of the document no matter where the browser left focus
  // (address bar, a previous run, a click).
  await page.evaluate(() => {
    window.scrollTo(0, 0);
    const m = document.createElement('span');
    m.tabIndex = -1;
    m.setAttribute('data-kqa-marker', '');
    m.style.cssText = 'position:absolute;top:0;left:0;width:1px;height:1px;opacity:0;pointer-events:none';
    document.body.prepend(m);
    m.focus({ preventScroll: true });
    window.__kqa.marker = m;
  });
  await sleep(opts.settleMs);

  for (let step = 1; step <= opts.maxSteps; step++) {
    await page.keyboard.press('Tab');
    await sleep(opts.settleMs);
    const s = await page.evaluate(() => window.__kqa.inspect());

    // Deferred verdict on the previous stop's indicator.
    if (s.prevNoIndicator && byId.has(s.prevNoIndicator)) {
      const p = byId.get(s.prevNoIndicator);
      push({ type: 'FOCUS-NO-INDICATOR', step: stepOf.get(s.prevNoIndicator), el: p.el, detail: 'no style change on the element, its ::before/::after, parents (3) or children when focused', shot: p.shot });
    }
    if (s.end && s.hasMore && lostCount < 15) {
      lostCount++;
      push({ type: 'FOCUS-LOST', step, el: s.lostAfter, detail: 'Tab from this stop dropped focus to <body> although ' + s.hasMore + ' tabbable elements follow — the next stop was hidden/removed as focus arrived' });
      continue;
    }
    if (s.end) {
      endReason = 'reached-end';
      break;
    }
    if (s.skip) {
      // Still parked on the start marker: Tab is not moving focus at all (window in the
      // background). Bail out instead of returning an empty, misleading walk.
      if (visited.length === 0 && step >= 5) { endReason = 'tab-not-moving'; break; }
      continue;
    }
    if (s.isFrame) {
      if (++frameStreak > 40) { endReason = 'stuck-in-iframe'; break; }
      continue;
    }
    frameStreak = 0;
    if (firstId === null) firstId = s.id;
    else if (s.id === firstId) { endReason = 'wrapped-to-start'; break; }
    if (visited.includes(s.id)) {
      const from = visited.indexOf(s.id);
      push({ type: 'TAB-CYCLE', step, el: s.el, detail: `focus returned to stop #${from + 1} after ${visited.length - from} stops without reaching the end of the page` });
      endReason = 'cycle';
      break;
    }
    visited.push(s.id);
    stepOf.set(s.id, step);
    if (s.ignored) continue;

    // Reveal animations (xo-animate, scroll scenes) can still be fading in when we measure.
    // Re-measure for up to 2.5 s; only a state that persists is a defect. A real Tab walk on
    // Folio (2026-12-01) showed every xo-animate reveal at opacity 1 within ~0.8 s, while a
    // single 0.7 s recheck reported 12 FOCUS-HIDDEN false positives.
    if ((s.hidden && /opacity|visibility/.test(s.hidden)) || (s.viewport && s.viewport.kind === 'offscreen')) {
      for (let k = 0; k < 5 && (s.hidden || (s.viewport && s.viewport.kind === 'offscreen')); k++) {
        await sleep(500);
        const again = await page.evaluate(() => window.__kqa.recheck());
        s.hidden = again.hidden;
        s.viewport = again.viewport;
      }
    }

    // Pre-take the focused-state crop; it becomes evidence if the indicator verdict fails.
    // No crop for a stop whose missing ring is a known fixed defect (it would never be used).
    const pre = skipSet.has(fp('FOCUS-NO-INDICATOR', s.el)) ? null : await shot(`_focus/${String(step).padStart(3, '0')}`, s.clip);
    byId.set(s.id, { el: s.el, shot: pre });

    if (s.hidden) await add('FOCUS-HIDDEN', step, s.el, s.hidden, s.clip, true);
    if (s.ariaHidden) await add('FOCUS-IN-ARIA-HIDDEN', step, s.el, 'focusable inside aria-hidden="true" ' + s.ariaHidden, s.clip, true);
    if (s.viewport && s.viewport.kind === 'offscreen') await add('FOCUS-OFFSCREEN', step, s.el, 'focused but not scrolled into view, viewport rect ' + JSON.stringify(s.viewport.viewportRect), null, true);
    if (s.viewport && s.viewport.kind === 'obscured') await add('FOCUS-OBSCURED', step, s.el, 'covered by ' + s.viewport.by + (s.viewport.byFixed ? ' (fixed/sticky: ' + s.viewport.byFixed + ')' : ''), null, true);
    if (s.disabledReachable) await add('FOCUS-DISABLED-REACHABLE', step, s.el, 'control marked disabled / pointer-events:none is still a Tab stop (' + s.disabledReachable + ')', s.clip);
    if (s.ringClip) await add('FOCUS-RING-CLIPPED', step, s.el, s.ringClip, s.clip);

    // Enter candidates are only COLLECTED here. Testing Enter inside the walk opens
    // modals / menus that move focus and derail the rest of the Tab order, so pass B
    // below tests them one by one after the walk.
    if (!opts.testEnter || s.hidden) continue;
    const kind = await page.evaluate((args) => window.__kqa.enterCandidate(args[0], args[1]), [opts.enterSkip, step]);
    if (kind === 'link') { enter.links++; continue; }
    if (kind === 'skip') { enter.skipped++; continue; }
    const ref = await page.evaluate(() => window.__kqa.cand);
    candidates.push({ step, el: s.el, ref });
  }

  // Final deferred indicator verdict for the last stop is not possible (focus left the doc)
  // — acceptable: it is usually the footer's last link, already covered by the global ring.

  const unreachable = await page.evaluate((v) => window.__kqa.unreachable(v), visited);
  for (const u of unreachable) {
    push({
      type: u.kind === 'mouse-only' ? 'MOUSE-ONLY' : u.kind === 'tabindex-negative' ? 'UNREACHABLE-TABINDEX' : 'UNREACHABLE',
      step: null,
      el: u.el,
      detail:
        u.kind === 'mouse-only'
          ? 'pointer cursor but nothing focusable here or around it'
          : u.kind === 'tabindex-negative'
            ? 'visible control with tabindex="-1" — removed from the Tab order'
            : 'visible interactive element that Tab never reached',
    });
  }

  // ---------- pass B: Enter on every collected control ----------
  const baseUrl = page.url().split('#')[0];
  // After a reload, a fixed 2.5 s was too short on a `shopify theme dev` store whose theme JS
  // comes from the local Vite server: handlers were not bound yet and every Enter looked dead
  // (2026-12-01: Filter / Country popovers, Compare). Wait for the network to settle first.
  const ready = async () => {
    await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    await sleep(1500);
  };
  let dirty = false;
  enter.notReached = 0;
  enter.log = [];
  for (const c of candidates) {
   try {
    if (dirty) {
      await page.goto(baseUrl, { waitUntil: 'load' }).catch(() => {});
      await ready(); // components must finish initialising — Enter before that is a no-op
      await install();
      dirty = false;
    }
    let loc = await page.evaluate((args) => window.__kqa.locate(args[0], args[1]), [c.step, c.ref]);
    if (loc.state === 'unfocusable') {
      // A previous control may have left a popover / inert / focus trap behind (e.g. the
      // Shopify account popup). Retry once on a clean page before giving up.
      await page.goto(baseUrl, { waitUntil: 'load' }).catch(() => {});
      await ready();
      await install();
      loc = await page.evaluate((args) => window.__kqa.locate(args[0], args[1]), [c.step, c.ref]);
    }
    const log = (r) => enter.log.push(c.step + ' ' + c.el.tag + ' "' + c.el.name.slice(0, 24) + '" → ' + r);
    if (skipEnterFor(c.el)) { enter.skippedFixed = (enter.skippedFixed || 0) + 1; log('skipped (fixed, unchanged)'); continue; }
    if (loc.state !== 'ok') { enter.notReached++; log(loc.state); continue; } // e.g. inside a menu that only opens on hover
    await sleep(opts.settleMs);
    enter.tested++;
    const urlBefore = page.url();
    await page.evaluate(() => window.__kqa.watchStart());
    await sleep(300); // idle window → noise baseline
    await page.evaluate(() => window.__kqa.watchArm());
    const pagesBefore = page.context().pages().length;
    await page.keyboard.press('Enter');
    await sleep(opts.enterWaitMs);
    if (page.url() === urlBefore) await until(() => window.__kqa.reacted(), 1500);

    if (page.url().split('#')[0] !== urlBefore.split('#')[0]) { dirty = true; log('navigated'); continue; } // navigated = it works
    const popup = page.context().pages().length > pagesBefore;
    if (popup) {
      const pages = page.context().pages();
      await pages[pages.length - 1].close().catch(() => {});
      log('new tab');
      continue;
    }
    const w = await page.evaluate(() => window.__kqa.watchStop());
    log(w.dialog ? 'dialog' : w.media ? 'media' : w.stored ? 'storage' : w.changes || w.focusMoved ? 'changed ' + w.changes : 'nothing');
    if (page.url() === urlBefore && w.changes === 0 && !w.focusMoved && !w.dialog && !w.media && !w.stored) {
      await add('ENTER-NO-ACTION', c.step, c.el, 'Enter produced no DOM change, no focus move, no navigation', loc.clip);
      continue;
    }

    if (w.dialog) {
      if (!w.focusInDialog) w.focusInDialog = await until(() => window.__kqa.focusInsideDialog(), 2500);
      if (!w.focusInDialog) await add('MODAL-FOCUS-NOT-MOVED', c.step, c.el, 'dialog ' + w.dialog + ' opened but focus stayed at ' + w.focusNow, null, true);
      // Trap: Tab 25× and see whether focus ever leaves the dialog.
      let escaped = false;
      if (w.focusInDialog) {
        for (let k = 0; k < 25; k++) {
          await page.keyboard.press('Tab');
          await sleep(40);
          if (!(await page.evaluate(() => window.__kqa.focusInsideDialog()))) { escaped = true; break; }
        }
      }
      if (escaped) await add('MODAL-FOCUS-ESCAPES', c.step, c.el, 'Tab leaves dialog ' + w.dialog + ' while it is open (no focus trap)', null, true);
      // Escape must work from inside the dialog; put focus back in first if the trap test left it.
      await page.evaluate(() => {
        const d = window.__kqa.dialog;
        if (d && !d.contains(document.activeElement)) {
          const f = d.querySelector('a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])');
          if (f) f.focus();
        }
      });
      await page.keyboard.press('Escape');
      const closed = await until(() => !window.__kqa.dialogStillOpen(), 2000);
      if (!closed) {
        await add('MODAL-ESC-NO-CLOSE', c.step, c.el, 'Escape does not close ' + w.dialog, null, true);
        dirty = true;
      } else if (!(await until(() => window.__kqa.focusIsTrigger(), 1000))) {
        const now = await page.evaluate(() => (document.activeElement && document.activeElement !== document.body ? document.activeElement.localName + '.' + String(document.activeElement.className).split(' ')[0] : 'body'));
        await add('MODAL-FOCUS-NOT-RETURNED', c.step, c.el, 'after closing, focus is on ' + now + ' instead of the trigger', null, true);
      }
      // Modal libraries can leave scroll-lock / inert / trap listeners behind for a moment;
      // start the next control from a clean page.
      dirty = true;
      continue;
    }

    // Toggle-like control (accordion, dropdown, tab, swatch): close it again if it reports
    // itself expanded; anything else stays as is — the next candidate is focused directly.
    const expanded = await page.evaluate(() => window.__kqa.triggerExpanded());
    if (expanded === 'true') {
      await page.evaluate(() => window.__kqa.refocusTrigger());
      await page.keyboard.press('Enter');
      await sleep(opts.enterWaitMs);
    }
   } catch (e) {
    // A late navigation (redirect, checkout) destroyed the page under us: Enter did
    // something. Note it and continue from a reloaded page.
    enter.log.push(c.step + ' ' + c.el.tag + ' "' + c.el.name.slice(0, 24) + '" → navigated (late)');
    await page.waitForLoadState('load').catch(() => {});
    dirty = true;
   }
  }
  // Leave the tab on the audited page, settled, so the next caller's goto isn't interrupted.
  if (page.url().split('#')[0] !== baseUrl) await page.goto(baseUrl, { waitUntil: 'load' }).catch(() => {});
  await page.waitForLoadState('load').catch(() => {});

  const noRing = issues.filter((i) => i.type === 'FOCUS-NO-INDICATOR').length;
  const pageFocused = await page.evaluate(() => document.hasFocus()).catch(() => null);
  const out = opts.compact
    ? issues.map((i) => ({
        t: i.type,
        step: i.step,
        el: (i.el.tag + (i.el.role ? '[' + i.el.role + ']' : '') + ' "' + i.el.name.slice(0, 40) + '"' + (i.el.href ? ' ' + i.el.href : '')),
        sec: i.el.section.key ? i.el.section.key + (i.el.section.group ? ' (' + i.el.section.group + ')' : '') : 'outside sections',
        bem: i.el.section.blocks.join(' '),
        path: i.el.path.split(' > ').slice(-3).join(' > '),
        d: String(i.detail).slice(0, 160),
        shot: i.shot || undefined,
        fp: fp(i.type, i.el),
      }))
    : issues.map((i) => Object.assign(i, { fp: fp(i.type, i.el) }));
  return {
    // If almost every stop is ring-less, suspect the harness (window not focused), not the theme.
    suspect: visited.length >= 10 && noRing / visited.length > 0.8 ? 'most stops have no indicator — check focusEmulation/pageFocused before reporting' : null,
    focusEmulation,
    pageFocused,
    url: page.url(),
    viewport: page.viewportSize(),
    stops: visited.length,
    endReason,
    enter,
    // Steps after which the walk position could not be restored — stops after them may be skipped.
    lostPositionAfterSteps: lost,
    seconds: Math.round((Date.now() - t0) / 1000),
    // Fixed defects met on this page and skipped — feed to ledger.py update as `skipped`.
    skippedFixed: [...skippedFixed],
    issues: out,
  };
}
