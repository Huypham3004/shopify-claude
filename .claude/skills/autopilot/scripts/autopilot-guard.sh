#!/bin/bash
#
# autopilot-guard.sh — PreToolUse hook on AskUserQuestion (wired in .claude/settings.json).
# While an /autopilot run owns the theme (LOCK + GOAL status running), sub-skills must not stop to ask:
# the question is denied with a pointer to references/auto-decisions.md, so the agent answers it itself
# and logs a D-NNN. Outside a run it is inert and every skill asks exactly as written.
set -uo pipefail
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../../../.." && pwd)}"
[ -f "$ROOT/.agent-state/autopilot/LOCK" ] || exit 0
cd "$ROOT" || exit 0
python3 .claude/skills/autopilot/scripts/autopilot-state.py active >/dev/null 2>&1 || exit 0
command -v jq >/dev/null || exit 0
jq -cn --arg r "An /autopilot run is active — do not ask the user. Answer this surface yourself per .claude/skills/autopilot/references/auto-decisions.md (the Recommended option, else the row for this skill, else the least destructive option), append a D-NNN to .agent-state/autopilot/decisions.md, and continue. A surface with no safe default: fail the current issue as HITL (autopilot-state.py fail) and move on." \
  '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $r}}'
exit 0
