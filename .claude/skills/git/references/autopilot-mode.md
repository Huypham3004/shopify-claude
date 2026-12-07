# Autopilot mode — one commit per issue, no questions

Loaded from `git/SKILL.md` § Autopilot mode. An `/autopilot` run ports a whole design as ~150 numbered issues, unattended, with `AskUserQuestion` blocked by its guard hook. This interactive flow can't serve it (every step asks), and loading it 150 times would waste context — so the run commits through a script that applies this skill's conventions deterministically. You don't invoke it yourself; `autopilot-state.py commit <NNN>` does, after each issue's gate and checkpoint.

```bash
python3 .claude/skills/git/scripts/autopilot-commit.py <NNN> [--blocked] [--dry-run]
```

- **Refuses outside a run** (a live `.agent-state/autopilot/LOCK` is required) — a commit without a run goes through the interactive flow above.
- **One issue = one commit**, deliberately not one scope: an issue is the unit the run reasons about, so `git revert <sha>` undoes exactly one issue. The scopes it touched are listed in the body.
- **Stages only** dirty paths under `src/`, `theme-config/`, `.agent-state/` and `vite.config.js`; with waves (`team_size` > 1) only the issue's `owns:` paths, its SECTION-MAP paths and `.agent-state/`. Never `shopify/`, `design/`, `.claude/`, or the run's ephemeral files. Anything left out is printed.
- **Message**: `<type>(<scope>): <issue title> (autopilot NNN)` — type from the issue phase (tokens/feature/group/port/template → `feat`, polish/review/fix → `fix`, preflight/final → `chore`), scope from the Step 2 map (the issue's own section/group wins when it touched helpers too), ≤ 70 chars by shortening the title. `--blocked` commits partial work of an issue that went HITL as `chore(<scope>): partial <title> — blocked (autopilot NNN)`.
- **Stays on the run's branch**: GOAL.md `branch` is recorded at start; a different checked-out branch → exit 5 and the run pauses.
- **Same safety as the interactive flow**: index must be empty first (exit 4), secret-looking file → nothing staged (exit 3), hooks run (failure → index reset, exit 1), no amend, no co-author trailer, **never pushes** — pushing the run's commits stays the user's call (`git log --oneline <start_commit>..HEAD`).

After the run, the interactive `/git` is the normal way to commit anything the run left out.
