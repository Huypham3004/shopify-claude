#!/usr/bin/env node
/**
 * Inventory what an XO Shopify theme could expose in an <xo-theme-settings> demo panel.
 * Facts only — the interview (references/interview.md) turns them into decisions.
 *
 *   node audit-theme.mjs                 # human report (run from the theme root)
 *   node audit-theme.mjs --json          # machine-readable
 *   node audit-theme.mjs --root <dir>    # another theme root
 *
 * Reads (all optional, missing folders are reported, never fatal):
 *   src/layout/theme.liquid, src/main.ts                         runtime + existing install
 *   src/sections/*                                               section families (hero, hero-banner, … → "hero")
 *   src/snippets/{header,footer}-layout/*  + compiled select      header / footer looks (one section, `layout` select)
 *   src/groups/<group>/*-group*.json                             live group sections per preset
 *   src/pages/home/index*.json                                   first section of every home preset (inline target)
 *   src/config/global-schema/*.js, src/snippets/settings-adapter  global look controls + CSS variables
 *   src/pages/** page.*.json, theme.*.liquid, *-group.json       existing showcase pages / demo layouts / demo groups
 *   demo-live/stores.json, package.json theme:serve*             preset demo stores (for link cards)
 */
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join, basename, relative } from 'node:path';

const args = process.argv.slice(2);
const ROOT = args.includes('--root') ? args[args.indexOf('--root') + 1] : process.cwd();
const asJson = args.includes('--json');
const p = (...s) => join(ROOT, ...s);
const read = (f) => (existsSync(f) ? readFileSync(f, 'utf8') : '');
const dirs = (d) => (existsSync(d) ? readdirSync(d).filter((n) => statSync(join(d, n)).isDirectory()) : []);
const walk = (d, test, out = []) => {
  if (!existsSync(d)) return out;
  for (const n of readdirSync(d)) {
    const f = join(d, n);
    if (statSync(f).isDirectory()) walk(f, test, out);
    else if (test(f)) out.push(f);
  }
  return out;
};
// Shopify JSON templates may start with a /* … */ banner
const json = (f) => {
  try {
    return JSON.parse(read(f).replace(/\/\*[\s\S]*?\*\//g, ''));
  } catch {
    return null;
  }
};
const compiledSchema = (type) => {
  const t = read(p('shopify', 'sections', `${type}.liquid`));
  const m = t.match(/{%-?\s*schema\s*-?%}([\s\S]*?){%-?\s*endschema\s*-?%}/);
  try {
    return m ? JSON.parse(m[1]) : null;
  } catch {
    return null;
  }
};
const rel = (f) => relative(ROOT, f);

const report = { root: ROOT, runtime: {}, install: {}, families: [], groups: {}, home: [], globals: [], showcase: {}, stores: [], warnings: [] };

// 1. Runtime + existing install
const layout = read(p('src', 'layout', 'theme.liquid'));
const main = read(p('src', 'main.ts'));
report.runtime = {
  layout: !!layout,
  webcomponents: /xo-webcomponents/.test(layout) || walk(p('src', 'snippets'), (f) => f.endsWith('.liquid')).some((f) => /xo-webcomponents/.test(read(f))),
  critical: /xo-critical/.test(layout),
  loaderImported: /theme-settings-loader/.test(main),
};
report.install = {
  component: existsSync(p('src', 'theme-settings.ts')),
  loader: existsSync(p('src', 'theme-settings-loader.ts')),
  snippet: walk(p('src', 'snippets'), (f) => /xo-theme-settings\.liquid$/.test(f)).map(rel)[0] || null,
  renderedFromLayout: /render 'xo-theme-settings'/.test(layout),
  guard: /theme_settings_enable/.test(layout) ? 'theme setting' : /permanent_domain/.test(layout) ? 'store domain' : /render 'xo-theme-settings'/.test(layout) ? 'always (outside editor)' : null,
};
if (!report.runtime.webcomponents) report.warnings.push('xo-webcomponents not referenced from layout/snippets — the panel cannot open.');

// 2. Section families: names sharing a first token, plus the looks of one-section-many-layouts (header/footer)
const sections = dirs(p('src', 'sections'));
const byHead = {};
for (const s of sections) (byHead[s.split('-')[0]] ||= []).push(s);
for (const [head, list] of Object.entries(byHead)) {
  if (list.length < 2 || head === 'main') continue;
  report.families.push({ family: head, sections: list.sort(), kind: 'template sections' });
}
for (const area of ['header', 'footer']) {
  const looks = dirs(p('src', 'snippets', `${area}-layout`)).map((d) => d.replace(`${area}-`, ''));
  const select = compiledSchema(area)?.settings?.find((s) => s.id === 'layout' && s.type === 'select');
  const options = select ? select.options.map((o) => o.value) : looks;
  if (options.length) report.families.push({ family: area, sections: options, kind: `group looks (${area} section "layout" select)` });
}

// 3. Live groups per preset (what a swap target sits next to; header helpers before the target)
for (const g of dirs(p('src', 'groups'))) {
  for (const f of walk(p('src', 'groups', g), (x) => /-group(\.[\w-]+)?\.json$/.test(x) && !x.includes('/demo'))) {
    const d = json(f);
    if (!d) continue;
    const on = (d.order || []).filter((k) => !d.sections?.[k]?.disabled);
    (report.groups[basename(f).replace(/\.json$/, '')] = on.map((k) => `${k}:${d.sections[k].type}`));
  }
}
const popups = dirs(p('src', 'groups', 'popups'));
if (popups.length) report.families.push({ family: 'popup', sections: popups, kind: 'popup group sections' });
if (existsSync(p('src', 'groups', 'headers', 'announcement-bar'))) report.families.push({ family: 'announcement', sections: ['announcement-bar'], kind: 'header group section (visibility / swap)' });

// 4. Home presets: first section = the natural inline hero target
for (const f of walk(p('src', 'pages', 'home'), (x) => /index(\.[\w-]+)?\.json$/.test(x)).sort()) {
  const d = json(f);
  if (!d?.order?.length) continue;
  const k = d.order[0];
  report.home.push({ template: basename(f), key: k, type: d.sections[k].type });
}
const keys = [...new Set(report.home.map((h) => h.key))];
if (keys.length > 1) {
  const common = keys.reduce((a, b) => { let i = 0; while (i < a.length && a[i] === b[i]) i++; return a.slice(0, i); });
  report.warnings.push(
    `Home presets start with different section keys (${keys.join(', ')}): "match: \\"__${keys[0]}\\"" only works on one store. ` +
      (common.length > 1 ? `Shared prefix "__${common}" or ` : '') + `selector ".shopify-section[id*='__${keys[0].split('_')[0]}_']" covers all.`,
  );
}

// 5. Global look controls (theme settings that map to a body class or a CSS variable)
const gs = p('src', 'config', 'global-schema');
for (const f of existsSync(gs) ? readdirSync(gs).filter((n) => n.endsWith('.js')) : []) {
  const t = read(join(gs, f));
  const ids = [...t.matchAll(/id:\s*["']([\w-]+)["']/g)].map((m) => m[1]);
  const pick = ids.filter((i) => /radius|color_scheme|button|font|dark|theme_mode|style/.test(i));
  if (pick.length) report.globals.push({ file: rel(join(gs, f)), settings: [...new Set(pick)].slice(0, 12) });
}
const radiusOn = layout.match(/<(body|html)[^>]*xo-border-radius--/);
if (radiusOn) report.globals.unshift({ control: 'corner radius', target: radiusOn[1], classPrefix: 'xo-border-radius--' });
const adapters = p('src', 'snippets', 'settings-adapter');
const vars = new Set();
for (const f of walk(adapters, (x) => x.endsWith('.liquid'))) for (const m of read(f).matchAll(/(--(?:color|font)-[a-z0-9-]+)\s*:/g)) vars.add(m[1]);
if (vars.size) report.globals.push({ control: 'CSS variables printed by settings-adapter', vars: [...vars].slice(0, 30) });

// 6. Existing showcase pages, demo layouts, demo groups
const pagesDir = p('src', 'pages');
report.showcase.templates = walk(pagesDir, (x) => /page\.[\w.-]+\.json$/.test(x))
  .map((f) => ({ f, d: json(f) }))
  .filter(({ d }) => d?.order?.some((k) => k.startsWith('heading_')) || d?.layout)
  .map(({ f, d }) => ({ file: rel(f), layout: d.layout || null, markers: d.order.filter((k) => k.startsWith('heading_')).map((k) => k.slice(8)) }));
report.showcase.layouts = walk(pagesDir, (x) => /theme\.[\w-]+\.liquid$/.test(x)).map((f) => ({
  file: rel(f),
  markers: (read(f).match(/xo-demo-hf__heading'/g) || []).length,
  groups: [...read(f).matchAll(/sections '(demo-[\w-]+-group)'/g)].map((m) => m[1]),
}));
report.showcase.demoGroups = walk(pagesDir, (x) => /demo-[\w-]+-group\.json$/.test(x)).map(rel);
report.showcase.copyPlugin = /src\/pages\/demo/.test(read(p('vite.config.js')));
if (report.showcase.demoGroups.length && !report.showcase.copyPlugin)
  report.warnings.push('Demo groups / layouts exist but vite.config.js has no demo-files copy plugin — they never reach shopify/.');

// 7. Preset demo stores (link cards)
const stores = json(p('demo-live', 'stores.json'))?.presets || [];
for (const s of stores) report.stores.push({ preset: s.preset, label: s.label, store: s.store });
const pkg = json(p('package.json'));
for (const [k, v] of Object.entries(pkg?.scripts || {})) {
  const m = /^theme:serve(\d*)$/.test(k) && v.match(/--store=([\w.-]+)/);
  if (m && !report.stores.some((s) => s.store === m[1])) report.stores.push({ preset: `preset-${k.match(/\d+/)?.[0] || 1}`, label: null, store: m[1] });
}

if (asJson) {
  console.log(JSON.stringify(report, null, 2));
  process.exit(0);
}
const out = [];
const yes = (b) => (b ? 'yes' : 'no');
out.push(`Theme: ${ROOT}`);
out.push(`Runtime: webcomponents ${yes(report.runtime.webcomponents)} · critical ${yes(report.runtime.critical)} · loader imported ${yes(report.runtime.loaderImported)}`);
out.push(`Install: component ${yes(report.install.component)} · snippet ${report.install.snippet || 'no'} · layout render ${yes(report.install.renderedFromLayout)}${report.install.guard ? ` (guard: ${report.install.guard})` : ''}`);
out.push('\nSwappable families (candidates):');
for (const f of report.families) out.push(`  - ${f.family.padEnd(13)} ${f.sections.join(', ')}   [${f.kind}]`);
out.push('\nHome presets (first section → inline hero target):');
for (const h of report.home) out.push(`  - ${h.template.padEnd(22)} ${h.key} (${h.type})`);
out.push('\nLive groups (enabled sections, in order):');
for (const [g, l] of Object.entries(report.groups)) out.push(`  - ${g.padEnd(28)} ${l.join(' · ')}`);
out.push('\nGlobal look controls:');
for (const g of report.globals) out.push(`  - ${g.control || g.file}: ${g.target ? `class ${g.classPrefix}* on <${g.target}>` : (g.settings || g.vars).join(', ')}`);
out.push('\nShowcase pages / demo layouts already in the theme:');
for (const t of report.showcase.templates) out.push(`  - ${t.file}${t.layout ? ` (layout ${t.layout})` : ''}${t.markers.length ? ` markers: ${t.markers.join(', ')}` : ''}`);
for (const l of report.showcase.layouts) out.push(`  - ${l.file}: ${l.markers} markers, groups ${l.groups.join(', ') || '—'}`);
if (!report.showcase.templates.length && !report.showcase.layouts.length) out.push('  (none)');
out.push(`  demo-files copy plugin in vite.config.js: ${yes(report.showcase.copyPlugin)}`);
out.push('\nPreset demo stores (link cards):');
for (const s of report.stores) out.push(`  - ${s.preset}${s.label ? ` ${s.label}` : ''}: https://${s.store}`);
if (!report.stores.length) out.push('  (none found — ask for the URLs)');
if (report.warnings.length) {
  out.push('\nWarnings:');
  for (const w of report.warnings) out.push(`  ! ${w}`);
}
console.log(out.join('\n'));
