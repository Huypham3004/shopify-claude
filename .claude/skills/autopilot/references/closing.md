# Closing template — `.agent-state/autopilot/REPORT.md`

Loaded by `/autopilot` Step 7. Same template for done, blocked and paused runs; the chat reply is the
Summary + Status + Next sections.

```markdown
# Autopilot port — <design name> · <date>

## Summary
<2 lines: design source + head, presets → slots, sections/groups/templates delivered>

## Status
done | blocked | paused — <reason> · iterations <n>/200 · spent $<x> · issues done <n> · blocked <n> · wontfix <n>
Resume: `/autopilot continue` or `bash .claude/skills/autopilot/scripts/autopilot-run.sh` (omit when done)

## Review first: decisions made for you
1. Preset slots (D-001) · skipped pages (D-002)
2. Renames (Q1) — design name → src name, one line each (from SECTION-MAP.md)
3. New snippet variants / header-footer layouts created (ladder C / group D)
4. <other highest-impact D-NNN: image handling, sections left out of a template>
Full log: .agent-state/autopilot/decisions.md (<n> entries)

## Delivered
| Design preset | Slot | Templates | Groups wired |
| Design section | src | Reused / extended / new |

## Commits
<n> commits on `<branch>` since `<start_commit>` — `git log --oneline <start_commit>..HEAD` · unpushed | commits off (<why>)
Left uncommitted: <paths the committer printed as left out> | none

## Quality
Final gate: build ✅ · validate-schema ✅ · validate-liquid ✅ · validate-templates ✅ · Theme Store scan ✅
Pre-existing errors left untouched (BASELINE.json): <n> — listed, not fixed

## Gaps
- <section left out of a template / HITL port / app required for X> | none

## Blocked (needs you)
- <NNN — title — reason>
  - retry after your fix: `python3 .claude/skills/autopilot/scripts/autopilot-state.py unblock NNN` then `/autopilot continue`
  - accept as-is: `… unblock NNN --accept "<why>"` then `/autopilot continue`
- none

## Watch out
- <system findings for the next run: gate false-failures, scanner blind spots, skill rules that misfired — each one line, with the issue id> | none

## Next (needs a human or a live store)
- Images: <n> empty pickers listed in `.agent-state/autopilot/IMAGES.md` — upload the files to the store, assign, or ship a manifest and re-run /build-page | none needed
- Store objects per slot: <menus / collections / products / blogs / pages the templates reference by handle> | none
- `/editor-qa <section>` — <one-line recipe per new section: which blocks to add, which settings to flip>
- `/lighthouse-audit <storefront-url>` · `/keyboard-qa <preview-url>` once pushed to a store
- Push the run's commits when you're happy with them (`git push`, or open a PR) — autopilot never pushes · `/git` for anything listed as left uncommitted · `/design-sync` if the design moved past `design_head`
```
