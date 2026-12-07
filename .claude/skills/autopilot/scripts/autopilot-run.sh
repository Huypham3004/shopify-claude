#!/bin/bash
#
# autopilot-run.sh — headless Ralph-style runner for /autopilot: one fresh `claude -p` per issue, state on
# disk (.agent-state/autopilot/), so long runs never accumulate compaction drift. Run from the theme root.
#
# Usage: bash .claude/skills/autopilot/scripts/autopilot-run.sh [--new] [--max-iter N] [--budget-usd X] [--model M] [--no-report]
#   --new        first iteration runs `/autopilot --one` (preflight + scan + seed); otherwise the run must exist
#   --max-iter   runner iterations (default 200 — GOAL.md budget_iterations still applies)
#   --budget-usd total spend cap across iterations (each call gets the remainder via --max-budget-usd)
# Stops when: GOAL status done|blocked|paused · STOP file · <promise>COMPLETE</promise> · budget spent · CLI login missing
# · claude exits non-zero twice in a row. Ctrl+C stops after cleanup (LOCK released).
# On a halt (paused|blocked) one extra `/autopilot report` call writes the partial REPORT.md (skipped with
# --no-report or when < $1 of --budget-usd remains). Each iteration's cost is added to GOAL.md spent_usd.
# Each call: AUTOPILOT_RUNNER=1 (the Stop hook stays inert), --permission-mode auto, stream-json transcript
# saved to .agent-state/autopilot/runs/<timestamp>-<n>.jsonl; runner lines go to .agent-state/autopilot/runner.log.
set -uo pipefail
ROOT="$(pwd)"
[ -f "$ROOT/package.json" ] && [ -d "$ROOT/src" ] || { echo "run from the theme root (package.json + src/)" >&2; exit 2; }
A="$ROOT/.agent-state/autopilot"
STATE=(python3 "$ROOT/.claude/skills/autopilot/scripts/autopilot-state.py")

NEW=0; MAX=200; BUDGET=""; MODEL=""; NOREPORT=0
while [ $# -gt 0 ]; do
  case "$1" in
    --new) NEW=1; shift ;;
    --max-iter) MAX="$2"; shift 2 ;;
    --budget-usd) BUDGET="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --no-report) NOREPORT=1; shift ;;
    -h|--help) sed -n '3,17p' "$0"; exit 0 ;;
    *) echo "unknown arg $1" >&2; exit 2 ;;
  esac
done
command -v claude >/dev/null || { echo "claude CLI not found" >&2; exit 1; }
command -v jq >/dev/null || { echo "jq not found" >&2; exit 1; }
[ $NEW = 1 ] || [ -f "$A/GOAL.md" ] || { echo "no run in .agent-state/autopilot — start with --new" >&2; exit 2; }
[ $NEW = 1 ] && [ -f "$A/GOAL.md" ] && { echo "a run already exists — drop --new to resume it" >&2; exit 2; }

fmv() { awk -v k="$2" 'NR==1&&$0!="---"{exit} NR>1&&$0=="---"{exit} NR>1{i=index($0,":"); if(i&&substr($0,1,i-1)==k){v=substr($0,i+1); sub(/^ +/,"",v); print v; exit}}' "$1"; }
rlog() { echo "[$(date '+%F %T')] $*"; [ -d "$A" ] && echo "[$(date '+%F %T')] $*" >> "$A/runner.log"; }
cleanup() { [ -f "$A/LOCK" ] && grep -q '^owner: runner' "$A/LOCK" && "${STATE[@]}" unlock >/dev/null; }
trap 'cleanup; rlog "runner interrupted"; exit 130' INT TERM
trap cleanup EXIT
export AUTOPILOT_RUNNER_PID=$$

take_lock() {
  if [ -f "$A/LOCK" ]; then
    if grep -q '^owner: runner' "$A/LOCK"; then
      "${STATE[@]}" lock-alive && { echo "a runner is already driving this theme ($(grep '^pid' "$A/LOCK"))" >&2; exit 1; }
      echo "stale runner LOCK (pid dead) — taking over" >&2
    else
      echo "an in-session /autopilot run holds the LOCK — stop it first (touch .agent-state/autopilot/STOP)" >&2; exit 1
    fi
  fi
  rm -f "$A/STOP"
  [ "$(fmv "$A/GOAL.md" status)" = paused ] && "${STATE[@]}" set-status running "runner resume" >/dev/null
  "${STATE[@]}" release >/dev/null; "${STATE[@]}" lock runner $$ >/dev/null
}
[ $NEW = 1 ] || take_lock

SPENT=0; FAILS=0
for ((i = 1; i <= MAX; i++)); do
  if [ -f "$A/GOAL.md" ] && [ $i -gt 1 -o $NEW = 0 ]; then
    [ -f "$A/STOP" ] && { "${STATE[@]}" set-status paused "STOP file" >/dev/null; rlog "STOP file — paused"; break; }
    S="$(fmv "$A/GOAL.md" status)"; [ "$S" = running ] || { rlog "GOAL status $S — runner done"; break; }
  fi
  PROMPT="/autopilot --one"; [ $NEW = 1 ] && [ $i = 1 ] && PROMPT="/autopilot new --one"
  if [ -f "$A/GOAL.md" ]; then mkdir -p "$A/runs"; OUT="$A/runs/$(date +%Y%m%d-%H%M%S)-$i.jsonl"
  else OUT="$(mktemp "${TMPDIR:-/tmp}/autopilot.XXXXXX")"; fi
  ARGS=(-p "$PROMPT" --permission-mode auto --output-format stream-json --verbose)
  [ -n "$MODEL" ] && ARGS+=(--model "$MODEL")
  if [ -n "$BUDGET" ]; then
    REM="$(awk -v b="$BUDGET" -v s="$SPENT" 'BEGIN{r=b-s; printf "%.2f", (r>0?r:0)}')"
    awk -v r="$REM" 'BEGIN{exit !(r<=0)}' && { rlog "budget \$$BUDGET spent"; "${STATE[@]}" set-status paused "runner budget spent" >/dev/null; break; }
    ARGS+=(--max-budget-usd "$REM")
  fi
  rlog "iteration $i: claude $PROMPT"
  AUTOPILOT_RUNNER=1 claude "${ARGS[@]}" > "$OUT" 2>&1; RC=$?
  # An expired / missing CLI login fails every iteration the same way — say so once instead of burning retries.
  # Only checked when no result line came back: transcripts can quote these words in tool output.
  if [ $RC -ne 0 ] && ! grep -q '"type":"result"' "$OUT" 2>/dev/null \
     && grep -qiE 'invalid api key|please run /login|not logged in|authentication_error|oauth token (has )?expired|credit balance' "$OUT"; then
    rlog "claude CLI cannot authenticate — run \`claude\`, then /login (or check the API key / credits), and start the runner again. Output: $OUT"
    [ -f "$A/GOAL.md" ] && "${STATE[@]}" set-status paused "claude CLI not logged in" >/dev/null
    NOREPORT=1; break
  fi
  COST="$(grep '"type":"result"' "$OUT" | tail -1 | jq -r '.total_cost_usd // 0' 2>/dev/null)"
  SPENT="$(awk -v s="$SPENT" -v c="${COST:-0}" 'BEGIN{printf "%.4f", s+c}')"
  rlog "iteration $i exit $RC · cost \$${COST:-0} · total \$$SPENT"
  if [ $NEW = 1 ] && [ $i = 1 ]; then
    [ -f "$A/GOAL.md" ] || { rlog "the first iteration did not create a run — see $OUT"; exit 1; }
    mkdir -p "$A/runs"; case "$OUT" in "$A"/*) ;; *) mv "$OUT" "$A/runs/$(date +%Y%m%d-%H%M%S)-1.jsonl" ;; esac
    "${STATE[@]}" lock runner $$ >/dev/null
  fi
  "${STATE[@]}" add-cost "${COST:-0}" >/dev/null
  rlog "  last LOG entry: $(grep '^## ' "$A/LOG.md" | tail -1 | sed 's/^## //')"
  # Only the final answer counts — tool results quote the skill, which contains the token.
  grep '"type":"result"' "$OUT" 2>/dev/null | tail -1 | jq -r '.result // ""' 2>/dev/null | grep -q '<promise>COMPLETE</promise>' && { rlog "COMPLETE"; break; }
  [ $RC -eq 2 ] && { rlog "claude reported budget exhausted (exit 2)"; "${STATE[@]}" set-status paused "runner budget spent" >/dev/null; break; }
  if [ $RC -ne 0 ]; then FAILS=$((FAILS + 1)); [ $FAILS -ge 2 ] && { rlog "two failed iterations in a row — stopping"; break; }; else FAILS=0; fi
done

if [ -f "$A/GOAL.md" ] && [ $NOREPORT -eq 0 ]; then
  S="$(fmv "$A/GOAL.md" status)"
  REM="$( [ -n "$BUDGET" ] && awk -v b="$BUDGET" -v s="$SPENT" 'BEGIN{printf "%.2f", b-s}' || echo 99)"
  if { [ "$S" = paused ] || [ "$S" = blocked ]; } && awk -v r="$REM" 'BEGIN{exit !(r>=1)}'; then
    rlog "run halted ($S) — writing the partial REPORT.md"
    OUT="$A/runs/$(date +%Y%m%d-%H%M%S)-report.jsonl"
    AUTOPILOT_RUNNER=1 claude -p "/autopilot report" --permission-mode auto --output-format stream-json --verbose \
      --max-budget-usd "$( [ -n "$BUDGET" ] && echo "$REM" || echo 3 )" ${MODEL:+--model "$MODEL"} > "$OUT" 2>&1
    COST="$(grep '"type":"result"' "$OUT" | tail -1 | jq -r '.total_cost_usd // 0' 2>/dev/null)"
    "${STATE[@]}" add-cost "${COST:-0}" >/dev/null; rlog "report written · cost \$${COST:-0}"
  fi
fi
cleanup; [ -f "$A/GOAL.md" ] && "${STATE[@]}" status --full
exit 0
