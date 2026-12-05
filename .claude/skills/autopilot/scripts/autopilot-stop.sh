#!/bin/bash
#
# autopilot-stop.sh — Stop hook that keeps an in-session /autopilot run going (wired in .claude/settings.json).
#
# Inert (exit 0, no output) unless .agent-state/autopilot/LOCK has owner: session, GOAL status is running,
# and the LOCK is bound to THIS session. Binding: /autopilot prints the LOCK token in a tool result; the first
# Stop whose transcript contains the token claims the LOCK (session: <id>). Runner iterations
# (AUTOPILOT_RUNNER=1, autopilot-run.sh) are never continued here — each runs one issue and exits.
#
# Halts (records why in GOAL.md, releases the LOCK, blocks once more so the agent writes the partial
# REPORT.md) on: STOP file · BLOCKED · BUDGET. Allows the stop at once on COMPLETE and when LOG.md is
# unchanged across 3 consecutive continuations (no progress). Otherwise blocks with the next issue.
set -uo pipefail
[ "${AUTOPILOT_RUNNER:-}" = 1 ] && exit 0

INPUT="$(cat)"
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../../../.." && pwd)}"
A="$ROOT/.agent-state/autopilot"
[ -f "$A/LOCK" ] || exit 0
command -v jq >/dev/null || exit 0
STATE=(python3 "$ROOT/.claude/skills/autopilot/scripts/autopilot-state.py")
SID="$(printf '%s' "$INPUT" | jq -r '.session_id // empty' 2>/dev/null)"
TRANSCRIPT="$(printf '%s' "$INPUT" | jq -r '.transcript_path // empty' 2>/dev/null)"
[ -n "$SID" ] || exit 0

kv() { awk -F': ' -v k="$2" '$1==k{print $2; exit}' "$1" 2>/dev/null; }
fmv() { awk -v k="$2" 'NR==1&&$0!="---"{exit} NR>1&&$0=="---"{exit} NR>1{i=index($0,":"); if(i&&substr($0,1,i-1)==k){v=substr($0,i+1); sub(/^ +/,"",v); print v; exit}}' "$1"; }

[ "$(kv "$A/LOCK" owner)" = session ] || exit 0
[ "$(fmv "$A/GOAL.md" status)" = running ] || exit 0
BOUND="$(kv "$A/LOCK" session)"
if [ "$BOUND" = pending ]; then
  TOK="$(kv "$A/LOCK" token)"
  { [ -n "$TOK" ] && [ -f "$TRANSCRIPT" ] && grep -q "$TOK" "$TRANSCRIPT"; } || exit 0
  sed -i.bak "s/^session: pending$/session: $SID/" "$A/LOCK" && rm -f "$A/LOCK.bak"
elif [ "$BOUND" != "$SID" ]; then
  exit 0
fi

cd "$ROOT" || exit 0
halt() {
  "${STATE[@]}" set-status "$1" "$2" >/dev/null; "${STATE[@]}" unlock >/dev/null; rm -f "$A/.stop-state"
  jq -cn --arg r "Autopilot run halted ($1: $2). Run /autopilot report (skills/autopilot/SKILL.md Step 7.2: write .agent-state/autopilot/REPORT.md per references/closing.md, reply with its Summary + Status), then end the turn. Do not start another issue." '{decision: "block", reason: $r}'
  exit 0
}
[ -f "$A/STOP" ] && halt paused "STOP file"
NEXT="$("${STATE[@]}" next 2>/dev/null)"; RC=$?
case $RC in
  0) ;;
  3) exit 0 ;;
  4) halt blocked "$NEXT" ;;
  5) halt paused "$NEXT" ;;
  *) exit 0 ;;
esac

# No-progress guard: LOG.md must change between continuations.
SIG="$(wc -c < "$A/LOG.md" 2>/dev/null | tr -d ' ')"; SF="$A/.stop-state"
LAST="$(kv "$SF" sig)"; CNT="$(kv "$SF" count)"; CNT="${CNT:-0}"
if [ "$SIG" = "$LAST" ]; then CNT=$((CNT + 1)); else CNT=0; fi
printf 'sig: %s\ncount: %s\n' "$SIG" "$CNT" > "$SF"
if [ "$CNT" -ge 3 ]; then
  "${STATE[@]}" set-status paused "no LOG progress across 3 continuations" >/dev/null; exit 0
fi

ISSUE="$(basename "$NEXT" .md)"; TITLE="$(fmv "$ROOT/$NEXT" title)"; SKILL="$(fmv "$ROOT/$NEXT" skill)"
TITLE="${TITLE#\"}"; TITLE="${TITLE%\"}"
REASON="Autopilot run active. Continue with issue $ISSUE — $TITLE (skill: $SKILL). Re-read .agent-state/autopilot/HANDOFF.md if context was compacted, then follow skills/autopilot/SKILL.md Step 5 (run one issue). The user can stop the run with: touch .agent-state/autopilot/STOP"
jq -cn --arg r "$REASON" '{decision: "block", reason: $r}'
exit 0
