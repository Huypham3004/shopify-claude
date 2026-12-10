#!/usr/bin/env node
/**
 * Scaffold the showcase pages <xo-theme-settings> reads its section-swap variants from.
 * Writes demo-only files under src/pages/demo/ (never shipped to the Theme Store); skips files that exist
 * unless --force. Prints the store-side checklist at the end (pages to create + the template to assign).
 *
 * Template sections (hero, featured, …) → one page template with heading_<value> markers:
 *   node scaffold-showcase.mjs template --area hero \
 *        --sections hero,hero-banner,hero-parallax,hero-spotlight,hero-split \
 *        [--values intro,banner,parallax,spotlight,split] [--labels "Default,Banner,…"] [--preset preset-N]
 *   → src/pages/demo/page.<area>.all.json  (ships to EVERY preset build as templates/page.<area>.json; with
 *     --preset preset-N → page.<area>.preset-N.json, shipped only in that preset's build)
 *   Each variant copies settings + blocks from the first src/pages/**.json that already uses that section type
 *   (real demo content; home presets first), else the compiled schema preset (shopify/sections/<type>.liquid).
 *   Marker sections use the "demo-heading" section (created from assets/demo-heading/ if the theme has none).
 *
 * Section groups (header, footer, announcement) → demo groups + a demo layout + an "all" page template:
 *   node scaffold-showcase.mjs group --area header --looks default,editorial,overlay,pill [--labels …]
 *        [--group src/groups/headers/header-group.json] [--setting layout] [--drop footer-group]
 *   → src/pages/demo/<area>/demo-<area>-<look>-group.json   (copy of the live group, <area> section's
 *                                                            "<setting>" set to the look, sticky off)
 *     src/pages/demo/<area>/theme.<area>.liquid             (copy of src/layout/theme.liquid: the area's
 *                                                            {% sections %} call replaced by marker + group per
 *                                                            look; the --drop group call removed)
 *     src/pages/demo/page.<area>.all.json                   (layout theme.<area>, one empty main-page section;
 *                                                            built as templates/page.<area>.json — ".all" is stripped)
 *   Needs the demo-files copy plugin in vite.config.js (references/showcase-pages.md §4).
 *
 * Common: --root <theme root> (default cwd) · --force (overwrite) · --dry (print, write nothing)
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, statSync, cpSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const argv = process.argv.slice(2);
const mode = argv[0];
const opt = (k, d) => (argv.includes(`--${k}`) ? argv[argv.indexOf(`--${k}`) + 1] : d);
const flag = (k) => argv.includes(`--${k}`);
const list = (k) => (opt(k) ? opt(k).split(',').map((s) => s.trim()).filter(Boolean) : []);
const ROOT = opt('root', process.cwd());
const SKILL = dirname(dirname(fileURLToPath(import.meta.url)));
const p = (...s) => join(ROOT, ...s);
const DRY = flag('dry');
const FORCE = flag('force');
const area = opt('area');
if (!['template', 'group'].includes(mode) || !area) {
  console.error('usage: scaffold-showcase.mjs template|group --area <name> … (see the header of this file)');
  process.exit(2);
}

const written = [];
const skipped = [];
const notes = [];
const read = (f) => (existsSync(f) ? readFileSync(f, 'utf8') : '');
const json = (f) => {
  try {
    return JSON.parse(read(f).replace(/^\s*\/\*[\s\S]*?\*\//, ''));
  } catch {
    return null;
  }
};
const walk = (d, test, out = []) => {
  if (!existsSync(d)) return out;
  for (const n of readdirSync(d)) {
    const f = join(d, n);
    if (statSync(f).isDirectory()) walk(f, test, out);
    else if (test(f)) out.push(f);
  }
  return out;
};
const save = (f, text) => {
  const r = relative(ROOT, f);
  if (existsSync(f) && !FORCE) return skipped.push(r);
  if (!DRY) {
    mkdirSync(dirname(f), { recursive: true });
    writeFileSync(f, text);
  }
  written.push(r);
};
const title = (s) => s.replace(/[-_]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
const slug = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const compiledSchema = (type) => {
  const m = read(p('shopify', 'sections', `${type}.liquid`)).match(/{%-?\s*schema\s*-?%}([\s\S]*?){%-?\s*endschema\s*-?%}/);
  try {
    return m ? JSON.parse(m[1]) : null;
  } catch {
    return null;
  }
};

// ---------- template sections ----------
function templateMode() {
  const types = list('sections');
  if (!types.length) throw new Error('--sections is required');
  const values = list('values').length ? list('values') : types.map((t, i) => (t === area ? 'classic' : t.replace(`${area}-`, '')) || `v${i + 1}`);
  if (values.includes('default')) throw new Error('"default" is reserved for the panel\'s built-in "Store default" option — pick another value');
  const labels = list('labels').length ? list('labels') : values.map(title);
  const preset = opt('preset', 'all');

  // Real content: first template in src/pages that already uses the type (home presets first)
  const templates = walk(p('src', 'pages'), (f) => f.endsWith('.json') && !f.includes(`${'/'}demo${'/'}`)).sort((a, b) => (a.includes('/home/') ? -1 : 0) - (b.includes('/home/') ? -1 : 0));
  const source = (type) => {
    for (const f of templates) {
      const d = json(f);
      for (const [k, s] of Object.entries(d?.sections || {})) if (s.type === type) return { from: relative(ROOT, f), section: structuredClone(s) };
    }
    const preset0 = compiledSchema(type)?.presets?.[0];
    if (preset0) {
      const section = { type, settings: preset0.settings || {} };
      if (Array.isArray(preset0.blocks)) {
        section.blocks = {};
        section.block_order = [];
        preset0.blocks.forEach((b, i) => {
          const id = `${b.type.replace(/[^\w]/g, '_')}_${i + 1}`;
          section.blocks[id] = { type: b.type, settings: b.settings || {} };
          section.block_order.push(id);
        });
      }
      return { from: `compiled preset of ${type}`, section };
    }
    return { from: 'empty (no template or preset uses it — fill it in the editor)', section: { type, settings: {} } };
  };

  ensureDemoHeading();
  const sections = {};
  const order = [];
  types.forEach((type, i) => {
    const v = slug(values[i]).replace(/-/g, '_');
    const src = source(type);
    sections[`heading_${v}`] = {
      type: 'demo-heading',
      settings: { title: `<em>${labels[i]}</em> ${area}`, alignment: 'center', divider: i > 0 },
    };
    sections[`${area}_${v}`] = src.section;
    order.push(`heading_${v}`, `${area}_${v}`);
    notes.push(`${area}_${v} ← ${src.from}`);
  });
  const file = p('src', 'pages', 'demo', `page.${area}.${preset}.json`);
  save(file, JSON.stringify({ sections, order }, null, 2) + '\n');
  notes.push(`Store${preset === 'all' ? ' (every demo store)' : ` (the ${preset} store only)`}: create a page (handle e.g. "${area}"), publish it, assign template "page.${area}" (shows as "${area}" in the template picker). Marker values: ${order.filter((k) => k.startsWith('heading_')).map((k) => k.slice(8)).join(', ')}`);
}

function ensureDemoHeading() {
  const existing = walk(p('src'), (f) => /\/demo-heading\/demo-heading\.liquid$/.test(f))[0];
  if (existing) {
    const t = read(existing);
    if (/template\.suffix\s*==\s*'(?!'\))/.test(t) && !new RegExp(`'${area}'`).test(t))
      notes.push(`! ${relative(ROOT, existing)} only renders on one page.suffix — widen its guard so page.${area} shows the markers.`);
    return;
  }
  const dest = p('src', 'pages', 'demo', 'demo-heading');
  if (!DRY) cpSync(join(SKILL, 'assets', 'demo-heading'), dest, { recursive: true });
  written.push(relative(ROOT, dest) + '/ (demo-heading section)');
  notes.push('demo-heading imports section-heading / section helpers — check its schema.js import paths match this theme.');
}

// ---------- section groups ----------
function groupMode() {
  const looks = list('looks');
  if (!looks.length) throw new Error('--looks is required');
  const labels = list('labels').length ? list('labels') : looks.map(title);
  const setting = opt('setting', 'layout');
  const groupFile = opt('group') ? p(opt('group')) : walk(p('src', 'groups'), (f) => f.endsWith(`/${area}-group.json`))[0];
  const live = groupFile && json(groupFile);
  if (!live) throw new Error(`live group ${area}-group.json not found (pass --group)`);
  const drop = opt('drop', area === 'header' ? 'footer-group' : area === 'footer' ? 'header-group' : '');

  const groups = [];
  looks.forEach((look, i) => {
    const g = structuredClone(live);
    g.name = `${title(area)} ${labels[i]} (demo)`;
    const key = Object.keys(g.sections).find((k) => g.sections[k].type === area) || Object.keys(g.sections)[0];
    g.sections[key].settings = { ...(g.sections[key].settings || {}), [setting]: look };
    if ('sticky' in g.sections[key].settings) g.sections[key].settings.sticky = 'none';
    const name = `demo-${area}-${slug(look)}-group`;
    groups.push({ name, label: labels[i] });
    save(p('src', 'pages', 'demo', area, `${name}.json`), JSON.stringify(g, null, 2) + '\n');
  });

  const layout = read(p('src', 'layout', 'theme.liquid'));
  const call = new RegExp(`(^[ \\t]*){%-?\\s*sections\\s+'${area}-group'\\s*-?%}`, 'm');
  const m = layout.match(call);
  if (!m) throw new Error(`{% sections '${area}-group' %} not found in src/layout/theme.liquid`);
  const ind = m[1];
  const stack = groups
    .map((g, i) => `${i ? `${ind}<hr class="xo-demo-hf__divider">\n` : ''}${ind}{% render 'section-heading', title_override: '<em>${g.label}</em> ${area}', class: 'xo-section-heading--center xo-demo-hf__heading' %}\n${ind}{% sections '${g.name}' %}`)
    .join('\n');
  const z = groups.map((g, i) => `.shopify-section-group-${g.name} { position: relative; z-index: ${1000 + groups.length - i}; }`).join('\n');
  const css = `<style>
  /* Demo showcase: centred heading + dashed divider between the stacked ${area}s */
  .xo-demo-hf__heading { padding: 6rem 1.6rem 3rem; }
  .xo-demo-hf__heading .xo-section-heading__title { font-size: var(--font-heading-4-size); }
  .xo-demo-hf__divider { margin: 6rem 0 0; border: 0; border-top: 0.1rem dashed color-mix(in srgb, rgba(var(--color-foreground)) 25%, transparent); }
  /* Earlier ${area}s' dropdowns open over the later ones */
${z.replace(/^/gm, '  ')}
  /* Stacked, in flow: absolute / overlay looks would cover each other here (they stay absolute when swapped in) */
  [class*='shopify-section-group-demo-${area}-'] [class*='--absolute'] { position: relative; }
</style>`;
  let out = layout.replace(call, `${ind}{% comment %} Demo: every ${area} look, stacked {% endcomment %}\n${stack}`);
  if (drop) out = out.replace(new RegExp(`^[ \\t]*{%-?\\s*sections\\s+'${drop}'\\s*-?%}\\s*\\n`, 'm'), '');
  out = out.replace(/<\/head>/, `${css}\n</head>`);
  out = `{% comment %}\nDemo-only layout (not shipped to the Theme Store): every ${area} look on one page.\nGenerated from src/layout/theme.liquid by theme-settings/scripts/scaffold-showcase.mjs — re-run with --force after\nchanging theme.liquid. Used by templates/page.${area}.json (src: page.${area}.all.json).\n{% endcomment %}\n` + out;
  save(p('src', 'pages', 'demo', area, `theme.${area}.liquid`), out);

  const page = { layout: `theme.${area}`, sections: { main: { type: 'main-page', settings: {} } }, order: ['main'] };
  save(p('src', 'pages', 'demo', `page.${area}.all.json`), JSON.stringify(page, null, 2) + '\n');
  if (!/src\/pages\/demo/.test(read(p('vite.config.js')))) notes.push('! vite.config.js has no demo-files copy plugin — add it (references/showcase-pages.md §4) or the layout / groups never reach shopify/.');
  notes.push(`Store (every demo store): create a page (handle e.g. "${area}"), publish it, assign template "page.${area}" (built from page.${area}.all.json; shows as "${area}" in the template picker). Marker values: ${groups.map((g) => slug(`${g.label} ${area}`)).join(', ')}`);
}

try {
  mode === 'template' ? templateMode() : groupMode();
} catch (e) {
  console.error(`error: ${e.message}`);
  process.exit(1);
}
console.log(`${DRY ? '[dry] ' : ''}written:\n${written.map((w) => `  + ${w}`).join('\n') || '  (none)'}`);
if (skipped.length) console.log(`skipped (exists, use --force):\n${skipped.map((s) => `  = ${s}`).join('\n')}`);
if (notes.length) console.log(`notes:\n${notes.map((n) => `  - ${n}`).join('\n')}`);
