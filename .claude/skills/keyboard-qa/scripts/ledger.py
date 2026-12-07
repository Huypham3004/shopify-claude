#!/usr/bin/env python3
"""Defect ledger for keyboard-qa — remembers what was found, what got fixed, and lets the
next run skip a fixed defect as long as the source that renders it has not changed.

Ledger file: .keyboard-qa/ledger.json (gitignored, kept across runs — delete only the
run folders under .keyboard-qa/runs/ when clearing screenshots).

A defect is identified by viewport + fingerprint `TYPE|xo-bem blocks|accessible name`
(the `fp` the probe returns on every issue). Each entry stores the source files/dirs that
render the element (mapped in SKILL.md Step 5). When the defect disappears, the entry
becomes `fixed` and the git blob hash of every one of those files is recorded. A fixed
entry is skipped only while every hash still matches the working tree — so a change,
committed or not, in the section/snippet (or the global focus styles) puts it back under
test.

Usage (run from the theme root):
  python3 .claude/skills/keyboard-qa/scripts/ledger.py skip [--viewport desktop]
      → prints a JSON array of fingerprints to pass as `skip` to the probe.
        Fixed entries whose files changed are flipped to `recheck` (reported on stderr).
  python3 .claude/skills/keyboard-qa/scripts/ledger.py update <run.json>
      → merges a finished run (format below) into the ledger.
  python3 .claude/skills/keyboard-qa/scripts/ledger.py status
      → one line per entry.

run.json:
  {"date": "2026-12-01", "viewport": "desktop",
   "pages": ["home", "product", ...],            # pages fully walked this run
   "skipped": ["<fp>", ...],                      # union of every page's skippedFixed
   "items": [                                     # VERIFIED defects only (after Step 5)
     {"fp": "<fp>", "type": "FOCUS-NO-INDICATOR", "section": "header (header-group)",
      "element": "a \\"Shop\\"", "files": ["src/snippets/menu-horizontal/"], "pages": ["home"]}
   ]}
"""
import json
import pathlib
import subprocess
import sys
from datetime import date

LEDGER = pathlib.Path(".keyboard-qa/ledger.json")
# Changes here can break any focus ring, so every fixed entry depends on them too.
GLOBAL_DEPS = ["src/styles/base/focus.scss"]


def load():
    if LEDGER.exists():
        return json.loads(LEDGER.read_text())
    return {"entries": []}


def save(data):
    LEDGER.parent.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def files_of(path):
    p = pathlib.Path(path)
    if p.is_dir():
        return sorted(str(f) for f in p.rglob("*") if f.is_file() and f.name != ".DS_Store")
    return [str(p)]


def hashes(paths):
    """git blob hash of every file under `paths` (+ global deps) in the WORKING TREE."""
    files = []
    for path in list(paths) + GLOBAL_DEPS:
        files += files_of(path)
    out = {}
    for f in sorted(set(files)):
        if pathlib.Path(f).is_file():
            out[f] = subprocess.run(["git", "hash-object", f], capture_output=True, text=True).stdout.strip()
        else:
            out[f] = None  # missing (deleted/renamed) — counts as a change
    return out


def head():
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def changed(entry):
    """Files whose content differs from what was recorded when the entry was fixed."""
    rec = entry.get("fixed", {}).get("hashes") or {}
    if not entry.get("files") or not rec:
        return ["(no source files recorded)"]
    now = hashes(entry["files"])
    return sorted(f for f in set(rec) | set(now) if rec.get(f) != now.get(f))


def key(e):
    return (e.get("viewport", "desktop"), e["fp"])


def cmd_skip(viewport):
    data = load()
    skip = []
    for e in data["entries"]:
        if e.get("viewport", "desktop") != viewport or e["status"] != "fixed":
            continue
        diff = changed(e)
        if diff:
            e["status"] = "recheck"
            e["recheckBecause"] = diff[:5]
            print(f"recheck  {e['fp']}  ← {', '.join(diff[:3])}", file=sys.stderr)
        else:
            skip.append(e["fp"])
    save(data)
    print(f"skip {len(skip)} fixed defect(s) with unchanged source", file=sys.stderr)
    print(json.dumps(skip, ensure_ascii=False))


def cmd_update(run_path):
    run = json.loads(pathlib.Path(run_path).read_text())
    vp = run.get("viewport", "desktop")
    day = run.get("date") or date.today().isoformat()
    walked = set(run.get("pages", []))
    skipped = set(run.get("skipped", []))
    data = load()
    by_key = {key(e): e for e in data["entries"]}
    seen = set()
    counts = {"new": 0, "still open": 0, "regressed": 0, "fixed": 0}

    for it in run.get("items", []):
        k = (vp, it["fp"])
        seen.add(k)
        e = by_key.get(k)
        if e is None:
            e = {"fp": it["fp"], "viewport": vp, "type": it.get("type"), "status": "open",
                 "firstSeen": day, "files": [], "pages": []}
            data["entries"].append(e)
            by_key[k] = e
            counts["new"] += 1
        elif e["status"] in ("fixed", "recheck"):
            counts["regressed"] += 1
            e["status"] = "open"
            e["regressedOn"] = day
            e.pop("fixed", None)
        else:
            counts["still open"] += 1
        e.update({k2: it[k2] for k2 in ("type", "section", "element") if it.get(k2)})
        e["files"] = sorted(set(e.get("files", [])) | set(it.get("files", [])))
        e["pages"] = sorted(set(e.get("pages", [])) | set(it.get("pages", [])))
        e["lastSeen"] = day
        e.pop("recheckBecause", None)

    for e in data["entries"]:
        k = key(e)
        if k[0] != vp or k in seen or e["fp"] in skipped:
            continue
        # Gone — but only trust that if a page where it lived was walked this run.
        if e["status"] in ("open", "recheck") and walked & set(e.get("pages", [])):
            e["status"] = "fixed"
            e["fixed"] = {"on": day, "commit": head(), "hashes": hashes(e.get("files", []))}
            e.pop("recheckBecause", None)
            counts["fixed"] += 1

    save(data)
    print(", ".join(f"{v} {k}" for k, v in counts.items()))


def cmd_status():
    for e in load()["entries"]:
        extra = e.get("fixed", {}).get("on", "") if e["status"] == "fixed" else e.get("lastSeen", "")
        print(f"{e['status']:8} {e.get('viewport', 'desktop'):7} {extra:10} {e['fp']}  [{', '.join(e.get('files', [])) or 'no files'}]")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in ("skip", "update", "status"):
        print(__doc__)
        sys.exit(2)
    if args[0] == "skip":
        vp = args[args.index("--viewport") + 1] if "--viewport" in args else "desktop"
        cmd_skip(vp)
    elif args[0] == "update":
        cmd_update(args[1])
    else:
        cmd_status()
