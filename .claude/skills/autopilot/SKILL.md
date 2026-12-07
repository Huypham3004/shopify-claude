---
name: autopilot
description: "Zero-input autonomous port of a WHOLE design into this Shopify Liquid theme: scans every page of design/ (Default + every preset, e.g. a project made by xo-theme-design), plans the port as numbered issues in .agent-state/autopilot/, then drives design-to-liquid (tokens, groups, sections) -> build-page (JSON templates per preset) -> polish -> theme-store-review until every issue passes its script gate, committing each closed issue (one commit per issue, never pushed) and asking the user nothing (every choice a sub-skill would ask is answered by rule and logged as D-NNN in decisions.md). Resumable across sessions; runs in-session (Stop hook), headless (one claude -p per issue) or via /goal. Use whenever the user wants the whole design turned into a theme without babysitting: '/autopilot', '/autopilot continue|status|stop|report', 'port the whole design', 'convert the entire design to a theme', 'tu dong chuyen design sang theme', 'chuyen het design sang shopify', 'giao het cho AI port theme', 'chay autopilot', 'lam het theme tu design'. NOT for porting one section (design-to-liquid), one page template (build-page), or designing a new theme from scratch (that is xo-theme-design's own /autopilot)."
argument-hint: "[new] | continue | status | stop | report | unblock <NNN> [--accept \"why\"] [--one]"
---

# /autopilot — whole-design port, no questions asked

Usage: `/autopilot [new] | continue | status | stop | report | unblock <NNN> [--accept "<why>"]` · `--one` = run one issue (or one wave) and exit — the headless runner's mode.

## Purpose

The user delegates the entire port. This skill owns the plan and the loop; the existing skills own the work (`design-to-liquid` ports, `build-page` assembles templates, `polish` finishes, `theme-store-review` audits). State lives on disk in `.agent-state/autopilot/`, so any session — or a fresh `claude -p` per issue — resumes exactly where the last one stopped. The design is the brief: when the skills would ask the user, the answer comes from the design itself, the project's written policies, and `references/auto-decisions.md`, in that order.

## Lane

| Situation | Use |
|---|---|
| "Port the whole design", no checkpoints wanted | here |
| One section / one group | `design-to-liquid` |
| One page template | `build-page` |
| The design moved on after a port | `design-sync`, then `/autopilot new` only for net-new pages |
| Live checks (Theme Editor, Lighthouse, keyboard) | `editor-qa`, `lighthouse-audit`, `keyboard-qa` after the run — they need a logged-in browser / store URL, so the run lists them under "Next" instead of doing them |

## Contract

- **Inputs**: a theme root (`package.json` + `src/`) whose `design/` holds the design (`design/src/pages/*.html` with `<xo-include>` / `<xo-component>`; a symlink to an xo-theme-design `projects/<ID>/` works). Nothing else is asked.
- **Outputs**: ported sections/groups/snippets/tokens under `src/`, one `src/pages/<folder>/<template>.preset-N.json` per storefront design page, `.agent-state/SECTION-MAP.md` (design name -> src path, also read by `build-page`'s scanner), `.agent-state/autopilot/` (layout: `references/state-format.md`) with `REPORT.md` and `IMAGES.md` (every image picker left empty, with the design file that belongs there), ONE `PROGRESS.md` entry for the whole run, and one git commit per issue on the branch the run started on (`… (autopilot NNN)`, unpushed).
- **Gates** (all scripts — `S=python3 .claude/skills/autopilot/scripts/autopilot-state.py`): `$S next` (frontier / COMPLETE / BLOCKED / BUDGET) · each issue's `gate:` run by `$S done <NNN>` · `$S gate final` (validators + templates + build + Theme Store scan, failing only on errors the run introduced — `$S baseline` records the pre-existing ones) · budgets in `GOAL.md`.
- **Run modes**: in-session — the Stop hook `scripts/autopilot-stop.sh` continues the turn while a workable issue remains; headless — `bash .claude/skills/autopilot/scripts/autopilot-run.sh [--new] [--max-iter N] [--budget-usd X]`; fallback — the `/goal` line in `GOAL.md`. Stop any mode: `/autopilot stop` or `touch .agent-state/autopilot/STOP`.
- **While a run is active** (`$S active` exits 0) the PreToolUse hook `scripts/autopilot-guard.sh` denies `AskUserQuestion`; answer the surface per `references/auto-decisions.md` and log a `D-NNN`. Outside a run every skill asks exactly as written.
- **Git**: every closed issue is committed by `$S commit <NNN>` (`.claude/skills/git/scripts/autopilot-commit.py` — one commit per issue, so `git revert` undoes one issue). The interactive `/git` is never invoked during a run (its questions are blocked). `GOAL.md` records `branch` + `start_commit`; `commit: off` (no git repo, or the user's choice at start) skips commits.
- **Never**: push, amend or rewrite history — pushing the run's commits is the user's call; push to a store, open the Theme Editor, or upload files; write outside `src/`, `theme-config/`, `.agent-state/` and the scratch dirs the skills already use; edit `design/`; add a second header or footer section type; turn on theme blocks; implement a sub-skill's work inline instead of `Skill()` — the sub-skills carry the project's hard-won rules, and skipping them is how ports drift.

## Steps

### 1. Route the invocation

- `status` → `$S status --full`; relay; stop.
- `report` → Step 7.2 only; stop. (The Stop hook and the runner call this when a run halts.)
- `stop` → `touch .agent-state/autopilot/STOP`; say the run halts at the next issue boundary; stop.
- `unblock <NNN> [--accept "<why>"]` (only when the user typed it — it is their answer to a HITL) → `$S unblock <NNN> [--accept "<why>"]`, relay, then Step 4.
- `continue`, `--one` with an existing run, or bare `/autopilot` when `.agent-state/autopilot/GOAL.md` exists → Step 4.
- `new`, or bare `/autopilot` with no run → Step 3. A run that already exists is never re-created: say so and offer `continue`.

### 2. Preflight (every invocation, including each `--one`)

1. `design/src/pages/` exists (directly or one level down) — else stop: nothing to port.
2. `$S lock-alive` — a LOCK held by a live runner or another session → report it and stop (two drivers on one theme corrupt the state).
3. Probe the dependencies once: `mcp__xo-components__list_components()` (component API docs — the port needs them for every `xo-*` tag). Unreachable → `$S set-status paused "xo-components MCP unreachable"`, Step 7.2, stop. Never guess component attributes. The `xo-design` picker MCP is NOT needed — issues name their sections.
4. Context hygiene: the `scripts/` files are black boxes — their usage header (`sed -n '2,45p' <script>`) is the interface. Load only the references the current step names, once per invocation.

### 3. New run

1. `$S init` → `$S git-check --record` → `$S scan` (runs `build-page/scripts/scan-page.py --all`, writes `SCAN.json`, prints pages / presets / sections / groups / image mode).
   `git-check` exit 6 = the tree already holds changes that are not the run's (listed) — the first issue commit would sweep them in. The run is not locked yet, so ask the user once (`AskUserQuestion`): commit them first with `/git` and re-check · continue with commits off (`$S git-check --off`) · stop. Under the runner (`AUTOPILOT_RUNNER=1`) nobody can answer: `$S set-status paused "uncommitted changes before the run"`, Step 7.2.
2. `$S baseline` — records the validators' and Theme Store scanner's current error lines so the final gate judges only what this run changes.
3. Decide the preset slots (`references/issue-graph.md` §Presets) and log `D-001` (slots) and `D-002` (skipped pages). Then `$S seed [--slots preset-1,preset-2,…]` writes the bootstrap graph.
4. Read the seeded list once (`$S status --full`) and correct what the scanner cannot know, by hand with `$S new` / editing frontmatter: design sections that are the same unit under two names, a page the seed skipped that is a real template, a design header that is really a mega-menu, an `<html>` flag the scan reported as unknown (`design-to-liquid/references/theme-features.md` §5). Log each change as a `D-NNN`.
5. Fill `PLAN.md` `## Design` (design path, `design_head`, image mode) and `## Out of scope` (app-required features — flag "app required for X").
6. Lock: in-session `$S lock session` — its printed token must appear in this transcript (the Stop hook binds the run to this session through it). Under the runner (`AUTOPILOT_RUNNER=1`) use `$S lock runner`.
7. `$S commit 001` — the preflight state (GOAL, PLAN, SCAN, BASELINE, issues, D-001/D-002) as the run's first commit.
8. Print once: the run modes, the stop command and the `/goal` fallback from `GOAL.md`. Continue at Step 5.

### 4. Resume

1. `$S check`. Stale claims (no LOCK, or a dead runner's LOCK) → `$S release`, then inspect the files the claimed issue touched (a crash can leave them half-written) before re-running it.
   Then `$S git-check`. Exit 6 right after a release is expected — those are the released issue's files, its commit will carry them. Exit 6 with nothing released = someone edited the theme between sessions: ask as in Step 3.1 before locking (runner: pause). Wrong branch (status line shows it) → ask whether to switch back; never commit onto another branch.
2. `rm -f .agent-state/autopilot/STOP`; status `paused` → `$S set-status running "resume"`; lock as Step 3.6. Status `blocked` → if the user's message answers the HITL, `$S unblock <NNN> [--accept "<why>"]` then `running`; otherwise print the HITL commands (`references/closing.md` §Blocked) and stop.
3. Read `GOAL.md`, `HANDOFF.md`, the last 30 lines of `LOG.md`. Context lives in these files, never in memory of a previous session. Continue at Step 5.

### 5. Run one issue (the loop body)

1. `$S next`: exit 3 (COMPLETE) → Step 7 · exit 4 (BLOCKED) → `$S set-status blocked "<ids>"`, Step 7 · exit 5 (BUDGET) → `$S set-status paused budget`, Step 7.
2. `.agent-state/autopilot/STOP` exists → `$S set-status paused "STOP file"`, `$S unlock`, Step 7.
3. `$S claim <NNN>` (exit 5 = budget → Step 7). Other ready issues that can run beside it → Step 6 wave.
4. Read the issue file. Invoke `Skill('<skill>', args: '<args>')` exactly as its frontmatter says. The sub-skill runs its full workflow — survey, clarify, audit, validators — with every question answered per `references/auto-decisions.md` (the guard hook enforces it). Two adjustments that keep the run coherent:
   - **Map every port.** When a port or group issue lands, record where it went: `$S map add <design-name> <src-path>` — one line per design name in the issue's `design:` list. The gate refuses an unmapped name, and `build-page` resolves renamed sections from this file.
   - **Hand knowledge forward.** A port has just read every design sibling of its section; the template issue that uses it runs hours later in a fresh context. So the port's LOG entry carries `Template notes` per slot (copy, image files, handles, padding, block counts — `references/state-format.md` §5), and template issues read those entries before writing JSON. A note aimed at one later issue (polish, review, final REPORT) is also appended to that issue file under `### Lead notes`.
   - **State docs.** Skip the sub-skills' per-port `PLAN.md` / `PROGRESS.md` updates and their "suggest /polish /editor-qa" hand-offs — the issue graph schedules polish, the run writes one PROGRESS entry at the end, and live QA goes in the report.
5. Close through the gate: `$S done <NNN>` runs the issue's `gate:` and only then marks it done (exit 1 = unchanged, failure printed). Fails → fix within the same issue when the cause is local and obvious, re-run `done`; still failing → `$S fail <NNN> "<first error line>"` (the 3rd failure marks it `blocked`/HITL and the frontier moves on — degrade, don't block).
6. Expansion (`references/issue-graph.md` §Expansion): work the issue revealed that the seed could not know (a shared snippet variant needed by several sections, a mega-menu inside a header, a fix the review found) becomes a new issue via `$S new`, numbered after the max and wired into the `blocked_by` of whatever needs it. `new` adds it to 999 automatically.
7. Checkpoint — always, before anything else: append a `LOG.md` entry and rewrite `HANDOFF.md` (formats: `references/state-format.md`).
8. Commit — `$S commit <NNN>` (after the checkpoint, so the issue's LOG entry is in its own commit). An issue that just went HITL (3rd `fail`) is committed too, with `--blocked`, so its partial work never rides along in an unrelated commit. Exit 1 (a hook rejected it) → read the output; fix it in this issue when local (lint, formatting), re-run; still failing → `$S set-status paused "commit failed: <first line>"`, Step 7.2. Exit 3 (secret-looking file), 4 (foreign staged changes) or 5 (branch changed) → pause the same way — each needs the user.
9. `--one` → if `$S next` now exits 3 run Step 7 first; exit. In-session → end the turn with one progress line (`[autopilot] NNN done · next MMM · i/200`); the Stop hook starts the next turn. No continuation arrives (hooks not wired) → tell the user to resume with `/autopilot continue`, the runner, or `/goal`.

### 6. Waves (optional parallelism)

`team_size` in `GOAL.md` (default 1 = solo). With N > 1 and ≥2 ready issues whose writes are disjoint, claim up to N and run them as ONE wave: one Agent-tool teammate per issue, launched in one message, each briefed with `references/iteration-brief.md` (filled in: theme root, issue, wave, slot map, cumulative lead notes) — never an ad-hoc brief with a path copied from another machine. Only `template` issues (each owns one JSON file) and `port` issues are wave-safe. A port teammate writes only its own `src/sections/<name>/`; if it needs a shared file (`src/snippets/**`, `src/config/**`, `theme-config/**`, `src/groups/**`, `src/blocks/**`) it stops and reports what it needs, and you create a solo follow-up issue for it. Teammates touch `.agent-state/` only through `$S map add` / `$S done` / `$S fail` on their own issue and single appends to `LOG.md` / `decisions.md`; you claim their issues and own everything else there (GOAL, HANDOFF, PLAN, other issues), and you are the only committer: after each teammate's issue passes `done` and you write its checkpoint, `$S commit <NNN>` — in waves the script stages only that issue's `owns:` / SECTION-MAP paths plus `.agent-state/`, so a still-running teammate's files stay out. Each issue still gets its own `claim`, `done` gate and LOG entry; a teammate failure fails only its issue. Give every teammate its own scratch folder (`<scratchpad>/<issue-id>/`) — teammates that share one overwrite each other's helper scripts mid-run. Gates serialise their builds on `.agent-state/autopilot/.build.lock`, so a wave of N spends most of its gate time queued; 4–6 teammates is the useful ceiling. Tokens, groups, polish, review and final always run solo.

### 7. Finish

1. Issue `999-final`: `$S gate final` must pass. Then refresh `INVENTORY.md` (`python3 .claude/skills/planner/scripts/scan-inventory.py`), write `REPORT.md` per `references/closing.md` (its `Watch out` section is where gate false-failures, scanner blind spots and misfiring rules go — they are the input for the next `/system-upgrade`), append ONE `PROGRESS.md` entry (planner's `progress-protocol.md` template — Goal / Done / Decisions / Files / Open, pointing at REPORT.md instead of repeating it), `$S done 999`, `$S set-status done`, rewrite `HANDOFF.md` to its final form (`Status: done` + a pointer to REPORT.md — a stale "running" handoff misleads the next session), `$S commit 999` (REPORT, PROGRESS, INVENTORY and the final state — it still works because the LOCK is held), `$S unlock`.
2. Blocked / paused / budget: write `REPORT.md` with the same template (Status names the blocker and the resume command), the PROGRESS entry marked partial, and `HANDOFF.md` with the same status and resume command; commit them with the last issue touched (`$S commit <NNN>`; skip when the pause reason is itself a commit failure; exit 2 = the Stop hook already released the LOCK — leave them for the user's `/git` and say so); `$S unlock`.
3. Reply with the report's Summary + Status + Next. Print `<promise>COMPLETE</promise>` only when status is `done`. Name the commit range (`git log --oneline <start_commit>..HEAD`) and leave pushing to the user (`git push`, or a PR); suggest the live-QA skills.

## Done when

- [ ] `GOAL.md` status is `done`, `blocked` or `paused` with a stated reason — never silently abandoned; `blocked` only after every issue not depending on the HITL is done.
- [ ] Every `done` issue passed its own `gate:`; status `done` → `$S gate final` exits 0.
- [ ] Every storefront design page has its template, every design section/group used by them is in `SECTION-MAP.md`.
- [ ] Every user-surface answered by the run has a `D-NNN`; the highest-impact ones are listed first in `REPORT.md`.
- [ ] Every closed issue has its `(autopilot NNN)` commit (unless `commit: off`); nothing pushed or uploaded; LOCK released.

## References

| File | Read when |
|---|---|
| `references/state-format.md` | Step 3 (writing state), Step 5.7 (LOG/HANDOFF), any resume |
| `references/issue-graph.md` | Step 3.3–3.4 (slots, seed review), Step 5.6 expansion, gates |
| `references/auto-decisions.md` | Step 5.4 — every question a sub-skill would ask |
| `references/closing.md` | Step 7 — REPORT.md |
| `references/iteration-brief.md` | Step 6, or whenever an issue goes to a subagent — the brief to fill in |
