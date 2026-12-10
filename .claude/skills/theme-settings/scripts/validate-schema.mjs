#!/usr/bin/env node
/**
 * Validate an <xo-theme-settings> schema and cross-check it against the theme.
 *
 *   node validate-schema.mjs schema.json [--theme src] [--placeholders]
 *       --placeholders: missing showcase pages / markers are warnings (user will build them later), not errors
 *   node validate-schema.mjs src/snippets/xo-theme-settings/xo-theme-settings.liquid --theme src
 *       (a .liquid file: the JSON between {%- capture … -%} and {%- endcapture -%} is extracted)
 *   node validate-schema.mjs --url http://127.0.0.1:9292/ [--theme src]
 *       (the schema the store actually RENDERS: fetches the page, reads the xo-schema attribute, unescapes it.
 *        Use this when the snippet has Liquid control flow ({% if %}) the raw-file mode cannot parse, and to
 *        catch empty "page" values from missing pages.)
 *
 * Structure rules mirror validate() in assets/theme-settings.ts ( section-swap: "page" + optional options / pick;
 * inline shapes ). With --theme, also checks:
 *   - the theme has showcase markers for section-swap: page templates with "heading_*" section keys
 *     ( page.*.json under src/pages or templates ) and / or a layout with .xo-demo-hf__heading;
 *   - a select with class "xo-border-radius--" targets the element the layout puts that class on;
 *   - CSS variables used by color / range appear somewhere in the theme (warning only).
 * Exit 1 on errors.
 */
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join, extname } from 'node:path';

const args = process.argv.slice(2);
const url = args.includes('--url') ? args[args.indexOf('--url') + 1] : null;
const file = url || args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--theme');
const theme = args.includes('--theme') ? args[args.indexOf('--theme') + 1] : null;
if (!file) {
  console.error('usage: node validate-schema.mjs <schema.json|snippet.liquid> [--theme src]  |  --url <storefront page>');
  process.exit(2);
}

let text;
if (url) {
  const html = await (await fetch(url)).text();
  const m = html.match(/<xo-theme-settings[^>]*\sxo-schema="([^"]*)"/);
  if (!m) {
    console.error(`No <xo-theme-settings xo-schema="…"> on ${url} (panel not rendered: guard off, editor, or wrong page).`);
    process.exit(2);
  }
  const ent = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
  text = m[1].replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (s, e) =>
    e[0] === '#' ? String.fromCodePoint(e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : +e.slice(1)) : ent[e] ?? s);
} else text = readFileSync(file, 'utf8');
if (!url && extname(file) === '.liquid') {
  const m = text.match(/{%-?\s*capture\s+\w+\s*-?%}([\s\S]*?){%-?\s*endcapture\s*-?%}/);
  if (!m) {
    console.error('No {% capture %}…{% endcapture %} block with the schema found.');
    process.exit(2);
  }
  text = m[1];
}

const errors = [];
const warnings = [];
let data;
try {
  data = JSON.parse(text);
} catch (e) {
  console.error(`JSON syntax error: ${e.message}`);
  process.exit(1);
}

const TYPES = ['section-swap', 'visibility', 'color', 'range', 'toggle', 'select', 'preset', 'link'];
const VALUED = ['section-swap', 'visibility', 'color', 'range', 'toggle', 'select'];
const HEX = /^#[0-9a-f]{6}$/i;
const isObj = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
const safeUrl = (u) => typeof u === 'string' && (/^https?:\/\//i.test(u) || (/^\/(?!\/)/.test(u)));
const POS = ['bottom-right', 'bottom-left', 'middle-right', 'middle-left', 'top-right', 'top-left'];
const CORNERS = ['top-right', 'top-left', 'bottom-right', 'bottom-left'];
// "page": same-origin path, or a Liquid output that prints one ( {{ pages['handle'].url }} )
const pageOk = (p) => typeof p === 'string' && (/^\/(?!\/)/.test(p) || /^\{\{[\s\S]*\}\}$/.test(p.trim()));
const isTarget = (t) => isObj(t) && (typeof t.match === 'string' || typeof t.selector === 'string' || Number.isInteger(t.index));

if (!isObj(data)) errors.push('Schema must be an object');
else {
  if (data.button?.position && !POS.includes(data.button.position)) warnings.push(`button.position "${data.button.position}" not one of ${POS.join(', ')}`);
  if (data.footer && data.footer.apply === false) warnings.push('footer.apply is false: visitors cannot save their choices');
  if (!Array.isArray(data.groups)) errors.push('Missing "groups" array');
}

const ids = new Map();
const swaps = [];
const handles = new Set();
const radius = [];
const vars = [];
const presets = [];

(data.groups || []).forEach((g, gi) => {
  if (!isObj(g) || !Array.isArray(g.fields)) return errors.push(`groups[${gi}]: missing "fields" array`);
  g.fields.forEach((f, fi) => {
    const at = `groups[${gi}].fields[${fi}]${f?.id ? ` (${f.id})` : ''}`;
    if (!isObj(f)) return errors.push(`${at}: must be an object`);
    if (!TYPES.includes(f.type)) return errors.push(`${at}: unsupported type ${JSON.stringify(f.type)}`);
    if (VALUED.includes(f.type) && f.id == null) errors.push(`${at}: missing "id"`);
    if (f.id != null) {
      if (ids.has(String(f.id))) errors.push(`${at}: duplicate id "${f.id}"`);
      ids.set(String(f.id), f);
    }
    if ((f.type === 'section-swap' || f.type === 'visibility') && !(typeof f.target === 'string' || isObj(f.target))) errors.push(`${at}: missing "target"`);
    if (isObj(f.target) && f.target.index != null && f.target.match == null && f.target.selector == null) warnings.push(`${at}: target uses only "index" — fragile, prefer "match"`);
    if ((f.type === 'color' || f.type === 'range') && !/^--\S+$/.test(f.var || '')) errors.push(`${at}: "var" must be a CSS variable like "--color-primary"`);
    if (f.type === 'color') {
      if (f.default != null && !HEX.test(f.default)) errors.push(`${at}: default must be #rrggbb`);
      (f.swatches || []).forEach((c) => !HEX.test(c) && errors.push(`${at}: swatch ${c} must be #rrggbb`));
    }
    if (f.type === 'range' && !(Number(f.max) > Number(f.min))) errors.push(`${at}: max must be > min`);
    if (f.type === 'toggle' && !f.attr && !f.class) errors.push(`${at}: needs "attr" or "class"`);
    if (f.type === 'select' && !f.attr && !('class' in f) && !f.var) errors.push(`${at}: needs "attr", "class" or "var"`);
    if (typeof f.attr === 'string' && /^on/i.test(f.attr)) errors.push(`${at}: on* attributes are not allowed`);
    if (f.var) vars.push([at, f.var]);
    if (f.type === 'section-swap') {
      if (!pageOk(f.page)) errors.push(`${at}: "page" must be a path starting with "/" or {{ pages['<handle>'].url }} ( got ${JSON.stringify(f.page)} )`);
      else {
        swaps.push([at, f.page]);
        const h = /pages\[['"]([^'"]+)['"]\]/.exec(f.page)?.[1] || /^\/pages\/([^/?#]+)/.exec(f.page)?.[1];
        if (h) handles.add(h);
      }
      if (f.pick != null && typeof f.pick !== 'string') errors.push(`${at}: "pick" must be a CSS selector string`);
      if (isObj(f.target) && f.target.match && /--\d{6,}/.test(f.target.match)) warnings.push(`${at}: target.match contains the numeric id part ( changes per theme ) — use the key suffix like "__hero_intro"`);
    }
    if (f.inline != null && f.inline !== false) {
      const inl = f.inline;
      const sec = isObj(inl) ? inl.section : inl === true ? undefined : inl;
      const secOk = sec === undefined || (typeof sec === 'string' && sec.trim()) || (Number.isInteger(sec) && sec >= 0) || isTarget(sec);
      if (!(inl === true || typeof inl === 'string' || Number.isInteger(inl) || isObj(inl))) errors.push(`${at}: "inline" must be true, a section id string, an index or an object`);
      else if (!secOk) errors.push(`${at}: inline.section must be a string, an index or { match | selector | index }`);
      if (isObj(inl) && inl.position != null && !CORNERS.includes(inl.position)) warnings.push(`${at}: inline.position "${inl.position}" not one of ${CORNERS.join(', ')} — top-right is used`);
      if (isObj(inl) && inl.button != null && typeof inl.button !== 'string') errors.push(`${at}: inline.button must be the name of a <template xo-inline-button="…">`);
      const onSection = f.type === 'section-swap' || f.type === 'visibility' || isObj(f.target);
      if (sec === undefined && !onSection) warnings.push(`${at}: inline without "section" and the target is not a section — the field stays in the drawer`);
      if ((Number.isInteger(sec) || (isObj(sec) && Number.isInteger(sec.index) && !sec.match && !sec.selector)) ) warnings.push(`${at}: inline.section uses only an index — fragile, prefer the id key ( "__featured" )`);
    }
    if (f.type === 'select' && f.class === 'xo-border-radius--') radius.push([at, f]);
    if (['section-swap', 'select', 'preset', 'link'].includes(f.type)) {
      const list = Array.isArray(f.options) ? f.options : f.type === 'preset' && isObj(f.values) ? [{ values: f.values }] : f.type === 'section-swap' ? [] : null;
      if (!list || (!list.length && f.type !== 'section-swap')) return errors.push(`${at}: missing "options"`);
      list.forEach((o, i) => {
        const oat = `${at}.options[${i}]`;
        if (!isObj(o)) return errors.push(`${oat}: must be an object`);
        if (f.type === 'link' && !safeUrl(o.url)) errors.push(`${oat}: url must be http(s) or relative`);
        if (f.type === 'preset') isObj(o.values) ? presets.push([oat, o.values]) : errors.push(`${oat}: missing "values"`);
        const old = f.type === 'section-swap' ? ['section', 'section_id', 'path', 'selector'].filter((k) => k in o) : [];
        if (old.length) errors.push(`${oat}: ${old.map((k) => `"${k}"`).join(', ')} obsolete ( no more ?section_id= / per-option path ) — set "page" on the field; options keep only { value, label?, image? }`);
        if (f.type === 'section-swap' && o.value == null) errors.push(`${oat}: missing "value" ( the marker value on the showcase page, e.g. "banner" for heading_banner )`);
        if (o.image && !(safeUrl(o.image) || /^data:image\//.test(o.image))) warnings.push(`${oat}: image must be http(s) or data:image/ — will be dropped`);
      });
    }
  });
});

presets.forEach(([at, values]) => Object.keys(values).forEach((k) => !ids.has(k) && errors.push(`${at}: values.${k} does not match any field id`)));

if (theme) {
  const missing = args.includes('--placeholders') ? warnings : errors;
  if (swaps.length) {
    // Showcase markers in the theme: page templates with "heading_*" section keys, layouts with .xo-demo-hf__heading
    const found = [];
    const scan = (d) => existsSync(d) && readdirSync(d).forEach((n) => {
      const p = join(d, n);
      if (statSync(p).isDirectory()) { if (n !== 'node_modules') scan(p); return; }
      if (/^page\..*\.json$/.test(n)) {
        try {
          const keys = Object.keys(JSON.parse(readFileSync(p, 'utf8').replace(/^\s*\/\*[\s\S]*?\*\//, '')).sections || {}).filter((k) => k.startsWith('heading_'));
          if (keys.length) found.push(`${p} ( ${keys.length} × heading_* )`);
        } catch { /* not JSON */ }
      } else if (/\.liquid$/.test(n) && readFileSync(p, 'utf8').includes('xo-demo-hf__heading')) found.push(`${p} ( .xo-demo-hf__heading )`);
    });
    ['pages', 'templates', 'layout'].forEach((d) => scan(join(theme, d)));
    if (!found.length) missing.push(`no showcase markers in ${theme}: no page template with "heading_*" section keys and no layout with .xo-demo-hf__heading — build the showcase pages ( theme-audit.md §2 )`);
    else found.forEach((f) => console.log(`info  showcase: ${f}`));
    if (handles.size) console.log(`info  pages to create / publish in the store: ${[...handles].join(', ')}`);
  }

  const layout = join(theme, 'layout', 'theme.liquid');
  if (existsSync(layout) && radius.length) {
    const src = readFileSync(layout, 'utf8');
    const on = /<body[^>]*xo-border-radius--/s.test(src) ? 'body' : /<html[^>]*xo-border-radius--/s.test(src) ? 'html' : null;
    radius.forEach(([at, f]) => {
      if (on && f.target !== on) errors.push(`${at}: the layout puts xo-border-radius--* on <${on}>, but target is ${JSON.stringify(f.target)}`);
      if (!on) warnings.push(`${at}: could not find where the layout sets xo-border-radius--*`);
    });
  }

  if (vars.length) {
    const hay = [];
    const walk = (d) => readdirSync(d).forEach((n) => {
      const p = join(d, n);
      if (statSync(p).isDirectory()) { if (n !== 'node_modules') walk(p); }
      else if (/\.(liquid|scss|css|ts|js)$/.test(n)) hay.push(readFileSync(p, 'utf8'));
    });
    walk(theme);
    const all = hay.join('\n');
    vars.forEach(([at, v]) => !all.includes(v) && warnings.push(`${at}: ${v} is not used anywhere in ${theme} — the field will change nothing visible`));
  }
}

// --url: the showcase pages must really hold markers ( a page on the default page template renders none )
if (url && isObj(data) && Array.isArray(data.groups)) {
  const origin = new URL(url).origin;
  const swaps = data.groups.flatMap((g) => (isObj(g) && Array.isArray(g.fields) ? g.fields : [])).filter((f) => f?.type === 'section-swap');
  for (const f of swaps) {
    if (!f.page) {
      errors.push(`section-swap "${f.id}": "page" rendered empty — the page handle does not exist on this store`);
      continue;
    }
    const html = await (await fetch(origin + f.page)).text().catch(() => '');
    const values = [
      ...[...html.matchAll(/id="shopify-section-[^"]*__heading_([\w-]+)"/g)].map((m) => m[1]),
      ...[...html.matchAll(/class="[^"]*xo-demo-hf__heading[^"]*"[\s\S]*?<h[1-6][^>]*>([\s\S]*?)<\/h[1-6]>/g)].map((m) =>
        m[1].replace(/<[^>]+>/g, '').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')),
    ];
    if (!values.length) errors.push(`section-swap "${f.id}": ${f.page} has no markers — create / publish the page and assign its showcase template ( page.<area>, e.g. "header" in the template picker )`);
    else {
      console.log(`info  ${f.id}: ${f.page} → ${values.join(', ')}`);
      const missing = (f.options || []).map((o) => o.value).filter((v) => v !== 'default' && !values.includes(v));
      if (missing.length) warnings.push(`section-swap "${f.id}": options not on ${f.page}: ${missing.join(', ')} ( dropped at runtime )`);
    }
  }
}

warnings.forEach((w) => console.log(`warn  ${w}`));
errors.forEach((e) => console.log(`ERROR ${e}`));
console.log(errors.length ? `✗ ${errors.length} error(s), ${warnings.length} warning(s)` : `✓ valid (${warnings.length} warning(s))`);
process.exit(errors.length ? 1 : 0);
