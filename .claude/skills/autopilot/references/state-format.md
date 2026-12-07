# Autopilot state format — `.agent-state/autopilot/`

Loaded by `/autopilot` Steps 3, 4, 5.7. Parsed by `scripts/autopilot-state.py` (frontmatter = the first
`---` block, `key: value` lines). Conventions adapted from xo-theme-design's autopilot (itself after Matt
Pocock's local issue tracker and the Ralph loop's progress file).

## 1. Layout

```
.agent-state/
├── SECTION-MAP.md     design name -> src path (map add); read by build-page/scan-page.py for renames
└── autopilot/
    ├── GOAL.md        end state, budgets, run status (frontmatter)
    ├── PLAN.md        design source, preset slots, skipped pages, out of scope
    ├── SCAN.json      scan-page.py --all output (the seed's input)
    ├── BASELINE.json  validator / scanner error lines that existed before the run
    ├── decisions.md   every choice made in place of the user (D-NNN)
    ├── issues/NNN-slug.md
    ├── LOG.md         append-only, one entry per issue closed or failed
    ├── HANDOFF.md     rewritten every checkpoint — the resume pointer
    ├── REPORT.md      final (or partial) report
    ├── IMAGES.md      image pickers left empty → design file (build-page, no manifest)
    ├── LOCK · STOP    run ownership · user kill switch
    ├── runs/ · runner.log   headless transcripts (autopilot-run.sh)
    └── .gitignore     written by init: LOCK, STOP, .build.lock, .stop-state, runner.log, runs/ —
                       everything else here is committed with the issues (git skill autopilot-commit.py)
```

This directory is `src/`-port state, so it belongs in `.agent-state/` (AGENT.md scope rule). It is not a
replacement for `PLAN.md`/`PROGRESS.md`: the run writes one PROGRESS entry at the end and refreshes
INVENTORY; PLAN.md rows the sub-skills would add per port are skipped while a run owns the work.

## 2. GOAL.md

`init` writes it. Frontmatter keys: `status` (running | paused | blocked | done), `reason`, `created`,
`design_head` (design git HEAD at start — the run ports that snapshot; later design changes are
`design-sync`'s job), `iterations`, `budget_iterations` (200), `spent_usd`, `max_attempts` (3),
`team_size` (1), `commit` (on | off — off when there is no git repo or the user chose so at start),
`branch` + `start_commit` (written once by `git-check --record`; the committer refuses another branch, and
REPORT lists `start_commit..HEAD`). Body: end state + the `/goal` fallback line.

## 3. PLAN.md

`## Design` (path, `design_head`, image mode, page count) · `## Presets` (table written by `seed`:
design preset · slot · pages) · `## Skipped pages` (seed + D-002) · `## Out of scope` (app-required
features, each "app required for X").

## 4. Issue files

`issues/NNN-<slug>.md` — 3-digit number, one issue per file, `999-final` last.

```markdown
---
id: 014
title: "Port section collection-list"
phase: port              # preflight | tokens | feature | group | port | template | polish | review | fix | final
skill: design-to-liquid  # the Skill() to invoke
args: "collection-list — used on home.html, home.arbor.html"
status: ready            # ready | claimed | done | blocked | wontfix
group: default           # default | preset-<suffix>
type: AFK                # AFK | HITL (set by fail on the max attempt)
blocked_by: [002]
attempts: 0
gate: "python3 .claude/skills/autopilot/scripts/autopilot-state.py gate port collection-list"
design: [collection-list] # design names this issue must map (gate port reads SECTION-MAP)
owns: [...]              # optional — paths it writes (waves)
claimed_at: 1765000000   # written by claim
waived: "..."            # written by unblock --accept / done --waive
---
# 014 — Port section collection-list

## What to do
## Acceptance
- [ ] gate passes (gate)
## Log
```

The script appends to `## Log` (claims, failures, unblocks, done with the gate's last line), so it stays
the last section. `gate:` is one shell command run from the theme root.

## 5. LOG.md

```markdown
## 2026-12-05 15:02 · 014 port collection-list · done (attempt 1, iteration 14/200)
- Changed: src/sections/collection-list/*, src/snippets/collection-card/collection-card-3.*
- Mapped: collection-list -> src/sections/collection-list
- Gate: port ✅
- Decisions: D-019, D-020
- Template notes (preset-3 home, preset-4 product): copy, image files, handles, padding, block counts the
  template issue must set — anything the section's own preset does not carry
- Next: 015
```

`Template notes` is how a port hands its per-slot knowledge to the `template-*` issues that run hours later
in another context: the porter has just read every design sibling, the template writer has not. Template
issues grep LOG.md for the port entries of every section on their page before writing JSON. When a note
concerns one specific later issue (a polish item, a fix the review should pick up, a store object the
REPORT must list), the lead also appends it to that issue file under `### Lead notes`, so it is read even
by a teammate that never opens LOG.md.

## 6. HANDOFF.md

Rewritten (not appended) at every checkpoint, ≤40 lines, references by path:

```markdown
# Handoff — autopilot · <timestamp>
Status: running · iteration 14/200 · next: 015-port-<slug> (skill design-to-liquid)
## Where we are
<phase, preset group, what the last issue changed — 3 lines>
## Next frontier
- 015 … · 016 …
## Blocked (HITL)
- <NNN — reason — `$S unblock <NNN> [--accept "<why>"]`> | none
## Load before continuing
- skills/autopilot/SKILL.md Step 5 · Skill(<next skill>) · <design files of the next issue>
## Watch out
- <gotchas found this run, file:line>
```

## 7. decisions.md

```markdown
## D-007 · design-to-liquid Q7 · CSS strategy for collection-list
Options: SCSS-first · XO-CSS-first → picked SCSS-first (design SCSS is 140 lines, 38 of them hover chains)
Reversible by: re-port the section with /design-to-liquid (asks normally outside a run)
```

## 8. LOCK, STOP, runs/

- `LOCK`: `owner: session` (+ `session: pending|<id>`, `token:`) or `owner: runner` (+ `pid:`). Removed by
  `unlock`, or by the Stop hook on a halt.
- `STOP`: any content; honoured at the next issue boundary by the skill, the Stop hook and the runner.
- `runs/*.jsonl`, `runner.log`: headless transcripts and runner lines — gitignored by the run's own
  `.gitignore`, never committed.
