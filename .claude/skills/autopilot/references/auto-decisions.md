# Auto-decision protocol — answering sub-skill questions during an autopilot run

Loaded by `/autopilot` Step 5.4 and handed to every wave teammate. Applies ONLY while
`python3 .claude/skills/autopilot/scripts/autopilot-state.py active` exits 0. Outside a run every skill
asks exactly as written. Basis: the user invoked `/autopilot` — an explicit, logged delegation of the
choices AGENT.md's "think before coding / ask first" rules would otherwise send back to them (AGENT.md
Working philosophy §1 names this as the exception).

## Protocol

1. Don't call `AskUserQuestion` (the guard hook denies it anyway). Answer in this order: what the design
   itself shows → the option the skill marks Recommended / default → the row below → the least
   destructive option.
2. Append a `D-NNN` to `.agent-state/autopilot/decisions.md` (format: `state-format.md` §7) for every
   answer that changes output: skill + step, options, pick, one-line why, how to reverse. Pure confirmations
   ("Convert X → src/sections/X?") need no entry.
3. Gates are never waived. A surface that is a quality gate (validators, build-page's post-write diff,
   Theme Store FAIL) is answered in the direction that keeps the gate's intent.
4. No safe default (would delete or rewrite another preset's shipped output, needs a credential, a store
   object, an app runtime, a live browser) → `autopilot-state.py fail <NNN> "<why>"` (HITL on the last
   attempt) and continue the frontier.
5. Protect other presets. The theme may already ship demos. Before editing anything shared (a snippet
   variant, a group's markup, a global setting, a `main-*` section), grep `src/pages/**/*.preset-*.json`
   and `src/groups/**/*-group*.json` for who uses it. A change that would visibly alter a slot this run
   does not own → take the additive route instead (new variant / new layout / new setting with the old
   value as default), never the in-place edit.

## Per-skill rules

| Skill · surface | Auto rule |
|---|---|
| planner kickoff / resume questions | Not asked — the issue graph is the plan. Don't add PLAN.md rows per port; the run refreshes INVENTORY and writes one PROGRESS entry at the end |
| design-to-liquid · "not in PLAN, confirm priority" | Skip — the issue is the authority |
| design-to-liquid · picker | Skip `get_selection`: the issue args name the section (entry rule 1) |
| design-to-liquid Step 0 · tokens | Map every design token (`styles/base/variables.scss`, `styles/presets/<p>.scss`, `font-config.json` font handles → `font_picker` defaults) into the slot's `preset-N.js`; edit existing slots, numbered new slots only (issue-graph.md §Presets); `settings_data.js` `current` stays a full object. Change only keys the design defines — never drop a key the slot already has (radius, border, motion keys keep their value). Every colour scheme in the slot, `inverse` included, is derived from this preset's palette; a scheme left at the base theme's colours is an unbranded demo |
| design-to-liquid Step 0 · web-component runtime | The design runs on its own `xo-webcomponents` build (`design/xo-design/project-scripts/*.js` + `project-styles/webcomponents.scss`, already compiled CSS). When the theme's `shopify/assets/xo-webcomponents.js` lacks a component the design markup uses (`grep -c xo-motion`), the ported motion silently does nothing. vite-xotiny re-copies the shared `../_assets` over `shopify/assets` on every build, so never patch `shopify/assets` or the shared folder: add a theme-local `closeBundle` plugin in `vite.config.js` that copies the design runtime (incl. `*.lazy.js` chunks, loaded from the same assets folder) after the build. Log D-NNN |
| design-to-liquid Step 0b · theme feature (`feature-*` issue) | Follow `design-to-liquid/references/theme-features.md` for the named feature with the slot values the issue lists. Never add a feature the scan did not find on a real page, and never leave one the scan found unexposed. Skin labels come from the design's description of each skin. Section stack: the allowed-template list is the issue's (design pages that turn it on). The `section.liquid` wrapper change and the per-section `stack_ignore` checkbox are approved by the user for this feature (additive, off = today's markup). Log one D-NNN per feature |
| Port with a theme feature active | Keep the component's `@include skin(…)` blocks and skin-mixin calls with its port (never drop them because the Default page has no skin) — `gate port` fails on a unit whose design styles a skin its theme files don't (`skin-coverage.py`); a component the port reused from an existing theme snippet gets those blocks added to that snippet's SCSS. A section that owns pinned / sticky motion passes `stack_ignore: true` to the section wrapper |
| Q1 · section name | Keep the design name when it already reads feature + layout and has no brand/page coupling (`collection-list`, `image-with-text`). Rename by feature + layout when it carries a brand, preset or page word (`image-banner-broadside` → `image-banner-poster`, `parfum-hero` → `hero-spotlight`) or collides with an existing different section. Log the rename; `map add` records it |
| Q1 · header/footer "which layout?" | Existing layout + restyle when its structure matches (logo/nav/actions placement); otherwise a NEW layout snippet named by archetype (`editorial`, `overlay`, `campaign`), never by brand, added as one more `layout` option — this is the header-port/footer-port "D = ask" step, approved here because the run owns the delegation. Never a second header/footer section type |
| Q2 · block strategy | Inline blocks for repeating units; hardcode only purely decorative repeats with no merchant value. Never theme blocks |
| Q3 · data source | Grid of products → `collection` picker (or `product_list` when the design hand-picks); grid of collections → `collection_list`; tabs → one inline block per tab with a `collection` picker; one hero product → `product` picker |
| Q4 · animation | Port what the design does, with the same component family (`motion` skill: `xo-motion` first; legacy `xo-animate`/`xo-parallax-*` only when the design uses them). A NEW section for a static design stays static. A section the theme already had keeps the motion it ships (reveals, `xo-animate xo-cascade`) even when the design file is static — that motion is the theme's own policy, other slots render it, and stripping it is a redesign nobody asked for. Record the difference in the issue Log instead |
| Q5 · snippet variant | The variant the two-sided audit shows closest in archetype; tie → the one already used by this slot's other sections, then the lowest number |
| Q6 · colour scheme | The scheme the design's background implies (light → `background-1`, dark → `background-2`, accent fill → the matching scheme). Neutral → `background-1` |
| Q7 · CSS strategy | SCSS-first (the project's prevailing choice, and design files from xo-theme-design are BEM SCSS) — XO-CSS-first only when the design markup itself is written in xo-css atomics. Log with the line counts the protocol asks for |
| Q8 · layout mechanism | `layout` system when the suitable-case gate passes (≥3 homogeneous items, switching modes keeps meaning); otherwise the design's own grid |
| Q ≥5 conditionals ("too ambiguous, ask freeform") | Answer each by the rows above; log one D-NNN listing all |
| Step 2 ladder A / B | A proceeds. B proceeds when protocol rule 5 shows no other slot visibly changes; otherwise go to C |
| Step 2 ladder C · new snippet variant | Approved under the run: add the numbered variant + dispatcher option + global-schema option, defaults unchanged for existing slots. Log it. In a wave: stop and report — the lead creates a `fix` issue |
| Group ladder C (one new setting) | Proceed (surgical, default = current behaviour) |
| Group ladder D (markup / new file) | New layout snippet per the Q1 header/footer row; editing an existing layout's markup only when rule 5 shows no other slot uses that layout. Popups / overlays: restyle via SCSS scoped to `xo-modal[xo-name="…"]`; markup change → new variant snippet, never a sibling group file |
| Mega panel ladder B (new `src/groups/headers/megamenu-<x>/`, design-to-liquid `references/mega-menu.md` §3) | Approved under the run when no existing `megamenu-*` matches structurally; one D-NNN lists every new panel (the "ask once per run" answer). `index_nav` from the issue args |
| modals E · new block types in shared rendering snippets | HITL (`fail`) — shared rendering contracts are out of scope for an unattended run |
| "pause, consider a system-upgrade checkpoint" | Skip; note it under REPORT §Watch out |
| build-page GATE 1 · unported / ambiguous section | Ambiguous → SECTION-MAP.md decides (it is the run's record). Unported because its port issue is HITL → build the template without it, log D-NNN, list under REPORT §Gaps. Never substitute a lookalike silently |
| build-page · template name for an unusual page | `page.<page-slug>` for content pages; non-storefront pages were skipped at seed |
| build-page GATE 2 · images, manifest mode | Mechanical mapping; an image NOT in the manifest → leave that picker empty, D-NNN |
| build-page GATE 2 · images, no manifest | "Leave picker empty" (the skill's own "usually right" option). One D-NNN for the run, REPORT lists the image handoff as a Next step |
| build-page Step 6 · remaining differences | Fix what is fixable inside the template file; accept the rest (they are section-level and belong to the port) and list them in the issue Log |
| build-page · sibling presets | Write only this issue's slot |
| build-page · product page of a preset | The slot's default `product.preset-N.json` keeps the theme's `main-product` (merchants' products all land on it — a niche layout there breaks every product without that media/options), followed by the design page's other sections in design order. When the design's buy box is a different main section (`product-gallery-wall`, `product-backdrop`, `product-carousel-vertical`), that layout ALSO goes into `product.<variant>.preset-N.json` with the same sections. Alternate product templates cloned into other slots keep their full section list |
| build-page · brand words in copy | The design's own project name (the template's placeholder brand, e.g. "Folio" in `Folio journal`) is replaced by the slot's store brand from `D-001` (the preset's name); a brand word the design page itself prints for this preset stays |
| build-page · cloned template (`complete-*`) | Clone the default slot's file, then replace its copy, brand words, collection/product/blog handles and links with the ones this slot's design pages use; a value with no equivalent in this slot's design is cleared (empty picker / blank link), never left pointing at the default store's objects. Log one D-NNN per slot |
| build-page · image handoff (no manifest) | Leave pickers empty AND append each one to `.agent-state/autopilot/IMAGES.md` as `template · section key · setting → design file` — the human then uploads and assigns in one pass instead of re-reading 60 design pages |
| polish · target | The src dirs mapped from the issue's design names |
| polish · multi-select | A11y: apply every item. xo-animate / motion: add only where the design animates that element; never remove motion a reused section already shipped (Q4 row). Reduced-motion guards for existing motion: apply. xo-hover: only where the design SCSS has a hover state for it. Items touching shared snippets / group markup → apply a11y only, under rule 5 |
| theme-store-review · fix approval | FAIL with a `fixes/<ID>.md` recipe → apply (via a `fix` issue). FAIL without a recipe → HITL issue. WARN → confirm each by reading the evidence; fix only confirmed ones. MANUAL → REPORT §Live checks |
| design-sync (design changed mid-run) | Not run. The run ports `design_head`; REPORT suggests `/design-sync` afterwards |
| editor-qa · lighthouse-audit · keyboard-qa · live-sync | Not run (need a logged-in browser / store URL). REPORT §Next lists them with a one-line recipe per ported section |
| git | Never call the interactive `/git` (its questions are blocked). Each closed issue is committed by `$S commit <NNN>` — one commit per issue, on the run's branch (SKILL.md Step 5.8). Never push, amend or rewrite history; never commit `shopify/`, `design/` or `.claude/` |
| any other question | Recommended option, else least destructive; log it |
