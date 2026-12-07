# Iteration brief — one issue, run by a teammate / subagent

Loaded by `/autopilot` Step 6 (waves) and whenever the lead hands an issue to a fresh subagent instead of running
it itself (e.g. the headless runner can't log in, or the lead keeps its own context small). Copy the block below
into the Agent-tool prompt and fill the `<…>` fields. It replaces an ad-hoc brief: the folio test run's lead
wrote one by hand, with a machine-specific path baked in — every teammate then inherited it.

Fill in:
- `<theme-root>` — the absolute theme root (`pwd` from the lead's session); never a path copied from an old brief.
- `<NNN>` — the issue number; `<wave>` — `yes` when other teammates run beside it, else `no`.
- `<slots>` — the D-001 mapping, e.g. `default→preset-1, sound→preset-2`.
- `<scratch>` — this teammate's own scratch folder (`<scratchpad>/<NNN>/`), never shared with another teammate.
- `<lead notes>` — rules the lead learned mid-run that every later issue needs (keep them; they are cumulative).

```markdown
# Brief — autopilot issue <NNN>

You run ONE issue of an `/autopilot` run. The lead owns GOAL.md, HANDOFF.md, PLAN.md, every other issue and every
git commit. Work from the theme root `<theme-root>` (start each shell command with `cd <theme-root>`); use
`python3`. S = `python3 .claude/skills/autopilot/scripts/autopilot-state.py`. Scratch files go to `<scratch>`.

1. The lead has already claimed this issue — don't run `S claim`. Read `.agent-state/autopilot/issues/<NNN>-*.md`
   (including `### Lead notes`).
2. Read `.claude/skills/autopilot/references/auto-decisions.md`. Never ask the user: answer every question a skill
   would ask by those rules, and log each answer that changes output in `.agent-state/autopilot/decisions.md` as
   `## D-<NNN>.<n> · <skill step> · <topic>` (Options / pick + why / Reversible by).
3. Do the work by following the skill the issue's `skill:` names (`.claude/skills/<skill>/SKILL.md` and the
   references it points to), and the `liquid` / `schema` / `scss` / `snippet` / `xo-css` / `motion` skills before
   writing those file types — `.claude/AGENT.md` makes them mandatory. Design source: `design/src/`; never edit
   `design/`. The issue names the section, so skip the xo-design picker. Use the `xo-components` MCP for any
   `xo-*` attribute; if it is unavailable, read existing usages in `src/` and say so.
   Preset slots (D-001): <slots>. Template issues: grep `.agent-state/autopilot/LOG.md` for every section's port
   entry (`Template notes`) first; build from the design page + SECTION-MAP + those notes — never copy another
   theme's `src/pages/*.json`.
4. Port / group issues: `S map add <design-name> <src-path>` for EVERY name in the issue's `design:` list.
5. Close: `S done <NNN>` runs the gate. Fails → fix the local cause and re-run. Still failing after a real
   attempt → `S fail <NNN> "<first error line>"`.
6. Append ONE entry to `.agent-state/autopilot/LOG.md` with a single append (`cat >> … <<'EOF'`):
   `## <YYYY-MM-DD HH:MM> · <NNN> <slug> · done|failed (attempt n)` + bullets Changed / Mapped / Gate /
   Decisions / Template notes.
7. Wave: <wave>. When `yes`, write only your own `src/sections/<name>/` (or your own template JSON). A needed
   change in a shared path (`src/snippets/**`, `src/config/**`, `theme-config/**`, `src/groups/**`,
   `src/blocks/**`, `src/styles/**`, `src/layout/**`) is NOT yours: finish what you can without it, or
   `S fail <NNN> "needs shared change: …"`, and report it.
8. Don't edit other issue files, GOAL.md, HANDOFF.md, PLAN.md; don't commit or push (the lead commits each
   issue with `S commit`); don't run a dev server; don't update planner PLAN.md / PROGRESS.md.

Lead notes (cumulative): <lead notes | none>

Reply in ≤150 words: status (done / failed), src name + files, decisions, shared changes needed, notes for later
issues.
```

Lead side, after the reply: read the LOG entry, copy any note aimed at a later issue into that issue's
`### Lead notes`, then commit the issue (`S commit <NNN>`, SKILL.md Step 5.8). A rule the reply shows every later
issue needs goes into `<lead notes>` for the next briefs — and into REPORT `## Watch out` so `/system-upgrade` can
fold it into the skill.
