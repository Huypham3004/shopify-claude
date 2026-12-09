#!/usr/bin/env python3
"""
autopilot-state.py — state machine + gates for /autopilot (skills/autopilot/).
All run state lives in <theme-root>/.agent-state/autopilot/ (format: references/state-format.md).
Run from the theme root (the directory holding package.json + src/ + design/).

Usage: python3 .claude/skills/autopilot/scripts/autopilot-state.py <cmd> [args]

  Run lifecycle
    init                         create GOAL/PLAN/LOG/HANDOFF/decisions + issues/ (idempotent)
    scan                         run build-page/scan-page.py --all --json -> SCAN.json; print a summary
    seed [--slots preset-1,..]   write the issue graph from SCAN.json (references/issue-graph.md §1);
                                 refuses when issues/ already holds more than 001
    baseline                     build, then record the validators' current error lines (BASELINE.json,
                                 incl. validate-schema --theme) so gates fail only on errors the run introduced
    set-status <s> [reason]      GOAL status: running | paused | blocked | done
    lock session|runner [pid]    write LOCK (session: prints a token the Stop hook binds to)
    lock-alive                   exit 0 when the LOCK's runner pid is alive (session LOCKs count as alive)
    unlock                       remove LOCK
    active                       exit 0 when a run owns the theme (LOCK + status running)
    add-cost <usd>               add to GOAL spent_usd (runner)

  Git (one commit per issue — the git skill's scripts/autopilot-commit.py)
    git-check [--record] [--off] exit 0 = clean (or commits off / not a git repo -> commit: off) · 6 = uncommitted
                                 changes under src/, theme-config/, .agent-state/, vite.config.js that are not
                                 the run's own state (listed) — they would ride along in the next issue commit.
                                 --record writes GOAL branch + start_commit (first time only); --off sets commit: off
    commit <NNN> [--blocked] [--dry-run]
                                 commit the issue's changes (exit codes: the git script's header)

  Issues
    next                         print the issue to work on: a claimed one first, else the frontier
                                 (ready, every blocked_by done|wontfix, lowest number)
                                 exit 0 path printed · 3 COMPLETE · 4 BLOCKED <ids> · 5 BUDGET
    claim <NNN>                  status claimed, attempts+1, claimed_at, GOAL iterations+1 (exit 5 = budget)
    done <NNN> [--waive "why"]   run the issue's gate: (bash -c, from the theme root); exit 0 -> done,
                                 "(gate)" Acceptance items ticked, gate tail logged. Non-zero -> exit 1.
                                 --waive only for phase review|final, and the reason is logged + reported.
    fail <NNN> <reason>          back to ready, or blocked (type HITL) once attempts >= max_attempts
    unblock <NNN> [--accept "why"]  the user's answer to a HITL: plain -> ready, attempts 0;
                                 --accept -> done + waived. A blocked GOAL becomes paused.
    release                      claimed -> ready, attempts-1 (a crash is not a failed attempt)
    new --slug S --title T --phase P --skill K [--args A] [--blocked-by 001,002] [--gate G]
        [--design a,b] [--owns p,q] [--group g] [--id NNN] [--status ready] [--body text]
                                 create an issue (number = max+1 unless --id); prints its path.
                                 Every issue numbered < 999 is added to 999's blocked_by.
    status [--full]              one-screen summary

  Section map (.agent-state/SECTION-MAP.md — read by build-page/scan-page.py for renames)
    map add <design-name> <src-path>   record design section/group -> src path (e.g. src/sections/hero-split)
    map get <design-name>              print the src path (exit 1 when unmapped)

  Gates (each exits 0 = pass)
    gate tokens                  build + validate-schema --all --theme (new errors only)
    gate port <design-name>...   every name mapped in SECTION-MAP, path exists, validate-schema
                                 (--strict for src/sections) + validate-liquid on it, its design skin rules carried
                                 over (skin-coverage.py — no-op when the theme has no skin setting), then build
    gate templates [path...]     validate-templates on the paths (default --all), then build
    gate review                  scan-feedback.py: no FAIL verdict that the baseline did not have
    gate feature <skin|section-stack> [preset-N=value ...]
                                 theme feature wired: setting in the compiled settings_schema (skin: every
                                 value listed is an option), theme.liquid reads it, each preset-N.js sets the
                                 value (skin name | none · on | off), validate-schema --theme new errors only, build
    gate final                   validators --all + templates --all + build + review, new errors only,
                                 + structural check
    check                        structural check of the state (stale claims, missing logs)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------- locating
def find_root() -> Path:
    env = os.environ.get("AUTOPILOT_ROOT")
    if env:
        return Path(env).resolve()
    p = Path.cwd().resolve()
    for d in (p, *p.parents):
        if (d / "package.json").is_file() and (d / "src").is_dir():
            return d
    sys.exit("autopilot-state: no theme root (package.json + src/) at or above the current directory")


ROOT = find_root()
STATE = ROOT / ".agent-state"
AP = STATE / "autopilot"
ISSUES = AP / "issues"
SKILLS = ROOT / ".claude" / "skills"
MAP_FILE = STATE / "SECTION-MAP.md"
V_SCHEMA = SKILLS / "design-to-liquid/scripts/validate-schema.py"
V_LIQUID = SKILLS / "design-to-liquid/scripts/validate-liquid.py"
V_TEMPLATES = SKILLS / "design-to-liquid/scripts/validate-templates.py"
SCAN_PAGE = SKILLS / "build-page/scripts/scan-page.py"
SKIN_COV = SKILLS / "design-to-liquid/scripts/skin-coverage.py"
SCAN_FEEDBACK = SKILLS / "theme-store-review/scripts/scan-feedback.py"
PY = sys.executable or "python3"

DONE_LIKE = {"done", "wontfix"}


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- frontmatter
def read_fm(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm, text


def set_fm(path: Path, **kv) -> None:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        raise SystemExit(f"{path}: no frontmatter")
    lines = m.group(1).splitlines()
    for k, v in kv.items():
        v = "" if v is None else str(v)
        for i, line in enumerate(lines):
            if re.match(rf"^{re.escape(k)}\s*:", line):
                lines[i] = f"{k}: {v}"
                break
        else:
            lines.append(f"{k}: {v}")
    path.write_text("---\n" + "\n".join(lines) + "\n---\n" + text[m.end():], encoding="utf-8")


def unq(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1].replace('\\"', '"')
    return v


def as_list(v: str) -> list[str]:
    v = (v or "").strip().strip("[]")
    return [x.strip().strip("'\"") for x in v.split(",") if x.strip()]


def q(v: str) -> str:
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------------------------------------------------------------- goal / issues
GOAL = AP / "GOAL.md"


def goal() -> dict:
    if not GOAL.is_file():
        sys.exit("no run: .agent-state/autopilot/GOAL.md missing — start one with /autopilot")
    return read_fm(GOAL)[0]


def issue_files() -> list[Path]:
    return sorted(ISSUES.glob("[0-9][0-9][0-9]-*.md")) if ISSUES.is_dir() else []


def issue_path(nnn: str) -> Path:
    nnn = f"{int(nnn):03d}"
    hits = list(ISSUES.glob(f"{nnn}-*.md"))
    if not hits:
        sys.exit(f"issue {nnn} not found")
    return hits[0]


def issues() -> dict[str, tuple[Path, dict]]:
    out = {}
    for p in issue_files():
        fm, _ = read_fm(p)
        out[p.name[:3]] = (p, fm)
    return out


def append_log(path: Path, line: str) -> None:
    text = path.read_text(encoding="utf-8").rstrip("\n")
    if "\n## Log" not in text:
        text += "\n\n## Log"
    path.write_text(text + f"\n- {now()} · {line}\n", encoding="utf-8")


# ---------------------------------------------------------------- init
GOAL_TMPL = """---
status: running
reason:
created: {created}
design_head:
iterations: 0
budget_iterations: 200
spent_usd: 0
max_attempts: 3
team_size: 1
commit: on
branch:
start_commit:
---
# Goal — autopilot port of design/ into this theme

**End state**: every storefront page of design/ (Default + every preset) has a JSON template
`src/pages/<folder>/<template>.preset-N.json`, every section/group it uses is ported and mapped in
`.agent-state/SECTION-MAP.md`, every issue is done, and
`python3 .claude/skills/autopilot/scripts/autopilot-state.py gate final` exits 0.

**/goal fallback** (paste if hooks are not wired):
`/goal python3 .claude/skills/autopilot/scripts/autopilot-state.py next prints COMPLETE and python3 .claude/skills/autopilot/scripts/autopilot-state.py gate final exits 0; work one issue per turn via /autopilot continue; or stop after 200 turns`
"""


def cmd_init(_):
    ISSUES.mkdir(parents=True, exist_ok=True)
    if not GOAL.exists():
        GOAL.write_text(GOAL_TMPL.format(created=now()), encoding="utf-8")
        head = ""
        if (ROOT / "design" / ".git").exists() or (ROOT / "design").is_symlink():
            r = subprocess.run(["git", "-C", str(ROOT / "design"), "rev-parse", "--short", "HEAD"],
                               capture_output=True, text=True)
            head = r.stdout.strip() if r.returncode == 0 else ""
        set_fm(GOAL, design_head=head or "unknown")
    for name, body in {
        "PLAN.md": "# Plan — autopilot\n\n## Design\n\n## Presets\n\n| Design preset | Slot | Pages |\n|---|---|---|\n\n## Skipped pages\n\n## Out of scope\n",
        "LOG.md": "# Log — autopilot (append-only, newest last)\n",
        "HANDOFF.md": "# Handoff — autopilot\nStatus: initialised\n",
        "decisions.md": "# Decisions made for the user (D-NNN)\n",
        ".gitignore": "# run-ephemeral files — never committed (git skill autopilot-commit.py skips them too)\nLOCK\nSTOP\n.build.lock\n.stop-state\nrunner.log\nruns/\n",
    }.items():
        f = AP / name
        if not f.exists():
            f.write_text(body, encoding="utf-8")
    if not MAP_FILE.exists():
        MAP_FILE.write_text(
            "# Section map — design name -> src path\n\n"
            "Written by `/autopilot` (`autopilot-state.py map add`). One line per design section or group;\n"
            "`build-page/scripts/scan-page.py` reads the `` `src` ← design `name` `` form to resolve renames.\n\n",
            encoding="utf-8")
    print(f"initialised {AP.relative_to(ROOT)}")


# ---------------------------------------------------------------- scan + seed
TEMPLATE_OF = {
    "home": ("home", "index"), "index": ("home", "index"),
    "product": ("product", "product"), "collection": ("search-filters", "collection"),
    "search": ("search-filters", "search"), "cart": ("cart", "cart"), "404": ("404", "404"),
    "blog": ("blog", "blog"), "article": ("article", "article"),
    "list-collections": ("list-collections", "list-collections"), "collections": ("list-collections", "list-collections"),
    "password": ("password", "password"), "gift-card": ("gift_card", "gift_card"), "gift_card": ("gift_card", "gift_card"),
    "about": ("page", "page.about"), "contact": ("page", "page.contact"), "faq": ("page", "page.faq"),
    "page": ("page", "page"),
}


def parse_page_name(fn: str) -> tuple[str, str | None, bool]:
    """home.arbor.html -> ('home', 'arbor', False); cart-empty.html -> ('cart', None, True)."""
    stem = fn[:-5] if fn.endswith(".html") else fn
    parts = stem.split(".")
    base, suffix = parts[0], (parts[1] if len(parts) > 1 else None)
    state = base.endswith("-empty")
    if state:
        base = base[: -len("-empty")]
    return base, suffix, state


FEATURE_SETTING = {"skin": "skin", "section-stack": "section_stack"}


def scan_features(pages) -> dict:
    """Theme-level <html> flags across storefront pages (scan-page.py `html` key): which features the theme must
    expose. A feature counts only when a real page turns it on — CSS for it in design/ is not enough."""
    out = {"skin": {}, "radius": {}, "stack": {}, "unknown": set()}
    for pg in pages:
        base, suffix, state = parse_page_name(pg["page"])
        if state or base not in TEMPLATE_OF:
            continue
        dp = suffix or "default"
        h = pg.get("html") or {}
        f = h.get("features") or {}
        if f.get("skin"):
            out["skin"].setdefault(dp, set()).add(f["skin"])
        if f.get("radius"):
            out["radius"].setdefault(dp, set()).add(f["radius"])
        if f.get("section_stack"):
            out["stack"].setdefault(dp, []).append(pg["page"])
        out["unknown"].update(h.get("unknown") or [])
    return out


def cmd_scan(_):
    if not SCAN_PAGE.is_file():
        sys.exit(f"missing {SCAN_PAGE.relative_to(ROOT)}")
    r = subprocess.run([PY, str(SCAN_PAGE), "--all", "--json", "--theme-root", str(ROOT)],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        sys.exit("scan-page.py failed:\n" + (r.stderr or r.stdout))
    data = json.loads(r.stdout)
    AP.mkdir(parents=True, exist_ok=True)
    (AP / "SCAN.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    pages = data if isinstance(data, list) else [data]
    secs, groups, presets, skipped, mega = {}, set(), [], [], []
    for pg in pages:
        base, suffix, state = parse_page_name(pg["page"])
        if pg.get("page_kind") == "megamenu":
            mega += [f"{p['design_section']}={p['index_nav'] if p['index_nav'] is not None else '?'}"
                     + (f" ({suffix})" if suffix else "") for p in pg.get("mega_panels", [])]
            continue
        if state or base not in TEMPLATE_OF:
            skipped.append(pg["page"])
            continue
        if suffix and suffix not in presets:
            presets.append(suffix)
        for s in pg["sections"]:
            secs.setdefault(s["design_section"], s.get("how"))
        groups.update(pg.get("groups_outside_main", []))
    print(f"pages {len(pages)} · storefront {len(pages) - len(skipped)} · skipped {len(skipped)}: {', '.join(skipped) or '-'}")
    print(f"presets (design suffixes): Default{', ' + ', '.join(presets) if presets else ''}")
    print(f"sections in <main>: {len(secs)} · already resolvable: {sum(1 for v in secs.values() if v and 'not' not in v and 'ambig' not in v)}")
    print(f"groups outside <main>: {', '.join(sorted(groups)) or '-'}")
    print(f"mega panels (megamenu page, index_nav): {', '.join(mega) or '-'}")
    print(f"image mode: {pages[0].get('image_mode') if pages else '-'}")
    ft = scan_features(pages)
    skins = sorted({x for v in ft["skin"].values() for x in v})
    print(f"theme features: skin {', '.join(f'{dp}={sorted(v)}' for dp, v in ft['skin'].items()) if skins else 'none'}"
          f" · section-stack {'on ' + ', '.join(p for v in ft['stack'].values() for p in v) if ft['stack'] else 'none'}")
    if ft["unknown"]:
        print(f"WARN unknown <html> flags (no recipe — review at seed, theme-features.md §Unknown): {', '.join(sorted(ft['unknown']))}")
    print(f"wrote {(AP / 'SCAN.json').relative_to(ROOT)}")


def used_slots() -> set[str]:
    out = set()
    for p in (ROOT / "src" / "pages").rglob("*.preset-*.json"):
        m = re.search(r"\.(preset-\d+)\.json$", p.name)
        if m:
            out.add(m.group(1))
    return out


GATE = "python3 .claude/skills/autopilot/scripts/autopilot-state.py gate"


def cmd_seed(argv):
    if not (AP / "SCAN.json").is_file():
        sys.exit("run `scan` first")
    existing = [p for p in issue_files() if not p.name.startswith("001-")]
    if existing:
        sys.exit(f"issues/ already seeded ({len(existing)} files) — expand by hand with `new`")
    slots_arg = None
    if "--slots" in argv:
        slots_arg = argv[argv.index("--slots") + 1].split(",")
    data = json.loads((AP / "SCAN.json").read_text(encoding="utf-8"))
    pages = data if isinstance(data, list) else [data]

    # presets: Default first, then suffixes in first-seen order (home pages first)
    # home pages first, Default before presets — the Default home is the tracer: its template unblocks first
    order = sorted(pages, key=lambda p: (parse_page_name(p["page"])[0] != "home",
                                         parse_page_name(p["page"])[1] is not None, p["page"]))
    suffixes = []
    for pg in order:
        base, suffix, state = parse_page_name(pg["page"])
        if not state and base in TEMPLATE_OF and suffix and suffix not in suffixes:
            suffixes.append(suffix)
    design_presets = ["default"] + suffixes
    if slots_arg:
        if len(slots_arg) != len(design_presets):
            sys.exit(f"--slots needs {len(design_presets)} values for {design_presets}")
        slots = slots_arg
    else:
        taken, slots, n = used_slots(), [], 1
        for _ in design_presets:
            while f"preset-{n}" in taken:
                n += 1
            slots.append(f"preset-{n}")
            n += 1
    slot_of = dict(zip(design_presets, slots))
    if len(design_presets) > 5 or any(int(s.split("-")[1]) > 5 for s in slots):
        print("WARN: more than 5 preset slots — the Theme Store allows at most 5; log a D-NNN or pass --slots")

    # section → pages, variants; group names; page list
    sec_pages, sec_variants, grp_variants, tpl_pages, skipped = {}, {}, {}, [], []
    mega = {}  # design panel -> {design preset: index_nav | None}, from megamenu pages (scan-page.py mega_panels)
    for pg in order:
        base, suffix, state = parse_page_name(pg["page"])
        if pg.get("page_kind") == "megamenu":
            for p in pg.get("mega_panels", []):
                mega.setdefault(p["design_section"], {})[suffix or "default"] = p.get("index_nav")
            continue
        if state or base not in TEMPLATE_OF:
            skipped.append(pg["page"])
            continue
        dp = suffix or "default"
        tpl_pages.append((pg["page"], dp, base))
        for s in pg["sections"]:
            sec_pages.setdefault(s["design_section"], []).append(pg["page"])
            if s.get("variant"):
                sec_variants.setdefault(s["design_section"], set()).add(s["variant"])
        for g in pg.get("groups_outside_main", []):
            grp_variants.setdefault(g, set())

    # numbering
    n = [1]

    def nxt():
        n[0] += 1
        return f"{n[0]:03d}"

    made = []
    if not list(ISSUES.glob("001-*.md")):
        p1 = new_issue(id="001", slug="preflight", title="Preflight: init, scan, baseline, seed", phase="preflight",
                       skill="autopilot", gate="test -s .agent-state/autopilot/SCAN.json", status="done")
        append_log(p1, "done at run creation (Step 3)")
        made.append(p1)

    def mk(**kw):
        p = new_issue(**kw)
        made.append(p)
        return p.name[:3]

    ft = scan_features(pages)

    def radius_note(dp):
        r = sorted(ft["radius"].get(dp, set()))
        return f"; corner_radius: {r[0]} (html xo-border-radius--{r[0]})" if len(r) == 1 else ""

    tok = {}
    tok["default"] = mk(id=nxt(), slug="tokens-default", title=f"Tokens: design Default -> {slot_of['default']}",
                        phase="tokens", skill="design-to-liquid",
                        args=f"Step 0 only — map the design's Default tokens into {slot_of['default']}" + radius_note("default"),
                        blocked_by=["001"], gate=f"{GATE} tokens", group="default")
    for sfx in suffixes:
        tok[sfx] = mk(id=nxt(), slug=f"tokens-{sfx}", title=f"Tokens: design preset {sfx} -> {slot_of[sfx]}",
                      phase="tokens", skill="design-to-liquid",
                      args=f"Step 0 only — map the design preset `{sfx}` (html.xo-preset-{sfx} / styles/presets/{sfx}.scss) into {slot_of[sfx]}" + radius_note(sfx),
                      blocked_by=[tok["default"]], gate=f"{GATE} tokens", group=f"preset-{sfx}")

    # Theme features: seeded ONLY when a design page turns them on — a base theme ships neither setting.
    feat = []
    all_tok = list(tok.values())
    skins = sorted({x for v in ft["skin"].values() for x in v})
    if skins:
        vals = {dp: (sorted(ft["skin"][dp])[0] if dp in ft["skin"] else "none") for dp in design_presets}
        multi = [dp for dp, v in ft["skin"].items() if len(v) > 1]
        if multi:
            print(f"WARN design presets with more than one skin: {', '.join(multi)} — the first is used; log a D-NNN")
        pairs = " ".join(f"{slot_of[dp]}={vals[dp]}" for dp in design_presets)
        feat.append(mk(id=nxt(), slug="feature-skin", title="Theme feature: skin (" + ", ".join(skins) + ")",
                       phase="feature", skill="design-to-liquid",
                       args=f"theme feature `skin` — design-to-liquid references/theme-features.md §Skin. Options: none, "
                            f"{', '.join(skins)}. Slot values: {pairs}. Port the skin() mixins + styles/skins/*.scss now; "
                            f"each section's skin blocks travel with its port",
                       blocked_by=all_tok, gate=f"{GATE} feature skin {pairs}", group="default"))
    if ft["stack"]:
        on_tpl = sorted({TEMPLATE_OF[parse_page_name(pg)[0]][1] for v in ft["stack"].values() for pg in v})
        pairs = " ".join(f"{slot_of[dp]}={'on' if dp in ft['stack'] else 'off'}" for dp in design_presets)
        feat.append(mk(id=nxt(), slug="feature-section-stack", title="Theme feature: section stack",
                       phase="feature", skill="design-to-liquid",
                       args=f"theme feature `section_stack` — design-to-liquid references/theme-features.md §Section stack. "
                            f"On in the design for: {', '.join(p for v in ft['stack'].values() for p in v)}. "
                            f"Allowed templates: {', '.join(on_tpl)}. Slot values: {pairs}",
                       blocked_by=all_tok, gate=f"{GATE} feature section-stack {pairs}", group="default"))
    if ft["unknown"]:
        print(f"WARN unknown <html> flags {', '.join(sorted(ft['unknown']))} — no feature issue seeded; review at Step 3.4")

    grp = {}
    gorder = sorted(grp_variants, key=lambda g: (0 if g.startswith("header") else 1 if g.startswith("footer") else 2, g))
    for g in gorder:
        grp[g] = mk(id=nxt(), slug=f"group-{g}", title=f"Group: port {g} (override in place)",
                    phase="group", skill="design-to-liquid",
                    args=f"{g} — section group outside <main>; follow the group port ladder (header-port / footer-port / modals)",
                    blocked_by=[tok["default"]] + feat, gate=f"{GATE} port {g}", design=[g], group="default")

    # Mega panels: one group issue per design panel, after the header (it owns the nav the panels hang off).
    hdr = [grp[g] for g in gorder if g.startswith("header")] or list(grp.values()) or [tok["default"]] + feat
    for name, idx in mega.items():
        vals = sorted(set(idx.values()), key=lambda v: (v is None, v or ""))
        if vals == [None]:
            nav = "index_nav=? (no xo-mega-menu-index wrapper — derive it from the design header nav order, log a D-NNN)"
        elif len(vals) == 1:
            nav = f"index_nav={vals[0]}"
        else:
            nav = "index_nav per design preset: " + ", ".join(
                f"{dp}={v if v is not None else '?'}" for dp, v in idx.items())
        slug = name if name.startswith("megamenu") else f"megamenu-{name}"
        grp[name] = mk(id=nxt(), slug=f"group-{slug}", title=f"Mega panel: port {name} ({nav.split(' (')[0]})",
                       phase="group", skill="design-to-liquid",
                       args=f"{name} — header-group mega panel from the design megamenu page, {nav}; "
                            f"references/mega-menu.md: reuse a structurally matching src/groups/headers/megamenu-* "
                            f"or create src/groups/headers/megamenu-<x>/, plus its header-group.json entry",
                       blocked_by=hdr, gate=f"{GATE} port {name}", design=[name], group="default")

    port = {}
    for s, pgs in sec_pages.items():
        uniq = list(dict.fromkeys(pgs))
        variants = sorted(sec_variants.get(s, set()))
        port[s] = mk(id=nxt(), slug=f"port-{s}", title=f"Port section {s}",
                     phase="port", skill="design-to-liquid",
                     args=f"{s}" + (f" (design siblings: {', '.join(variants)})" if variants else "")
                          + f" — used on {', '.join(uniq[:6])}{' …' if len(uniq) > 6 else ''}",
                     blocked_by=[tok["default"]] + feat, gate=f"{GATE} port {s}", design=[s], group="default")

    wire = {}
    for dp in design_presets:
        deps = [tok[dp]] + list(grp.values())
        wire[dp] = mk(id=nxt(), slug=f"wire-groups-{dp}", title=f"Wire section groups for {slot_of[dp]} ({dp})",
                      phase="group", skill="design-to-liquid",
                      args=f"group wiring only (port ladder step A): header/footer/announcement/overlay group JSON "
                           f"for {slot_of[dp]} from the design {'Default' if dp == 'default' else dp} pages",
                      blocked_by=deps, gate=f"{GATE} templates", group=dp if dp == "default" else f"preset-{dp}")

    tpls = {dp: [] for dp in design_presets}
    for page, dp, base in tpl_pages:
        folder, template = TEMPLATE_OF[base]
        pg = next(p for p in pages if p["page"] == page)
        deps = [tok[dp]] + [port[s["design_section"]] for s in pg["sections"]]
        deps = list(dict.fromkeys(deps))
        tpls[dp].append(mk(id=nxt(), slug=f"template-{page[:-5].replace('.', '-')}",
                           title=f"Template {page} -> src/pages/{folder}/{template}.{slot_of[dp]}.json",
                           phase="template", skill="build-page",
                           args=f"{page} → src/pages/{folder}/{template}.{slot_of[dp]}.json",
                           blocked_by=deps, gate=f"{GATE} templates src/pages/{folder}",
                           owns=[f"src/pages/{folder}/{template}.{slot_of[dp]}.json"],
                           group=dp if dp == "default" else f"preset-{dp}"))

    # completeness: the build copies only *.<PRESET>.json (no fallback to preset-1), so every non-default
    # slot needs every template name the default slot ships, not only the ones it has a design page for.
    all_tpls = [t for v in tpls.values() for t in v]
    for dp in design_presets:
        if dp == "default":
            continue
        tpls[dp].append(mk(id=nxt(), slug=f"complete-{dp}",
                           title=f"Slot completeness for {slot_of[dp]} ({dp}): every template the default slot ships",
                           phase="template", skill="build-page",
                           args=f"for each src/pages/**/<name>.{slot_of['default']}.json with no <name>.{slot_of[dp]}.json: "
                                f"default product → copy of this slot's own design product template; anything else → "
                                f"clone of the {slot_of['default']} file with THIS slot's copy, brand name, handles and "
                                f"links (from its design pages) — never leave the default slot's copy or handles",
                           blocked_by=all_tpls, gate=f"{GATE} templates src/pages",
                           group=f"preset-{dp}"))

    # polish: each section polished once, in the first page group that uses it
    seen, polish = set(), []
    for dp in design_presets:
        names = []
        for page, d, _ in tpl_pages:
            if d != dp:
                continue
            pg = next(p for p in pages if p["page"] == page)
            for s in pg["sections"]:
                if s["design_section"] not in seen:
                    seen.add(s["design_section"])
                    names.append(s["design_section"])
        if not names:
            continue
        polish.append(mk(id=nxt(), slug=f"polish-{dp}", title=f"Polish sections first used by {dp}",
                         phase="polish", skill="polish",
                         args="sections mapped from: " + ", ".join(names),
                         blocked_by=tpls[dp] + [wire[dp]], gate=f"{GATE} port {' '.join(names)}",
                         design=names, group=dp if dp == "default" else f"preset-{dp}"))

    review = mk(id=nxt(), slug="theme-store-review", title="Theme Store review — static audit + recipe fixes",
                phase="review", skill="theme-store-review", args="audit mode on this theme root",
                blocked_by=polish or [t for v in tpls.values() for t in v], gate=f"{GATE} review")
    mk(id="999", slug="final", title="Final gates + REPORT", phase="final", skill="autopilot",
       args="Step 7 — final gates, REPORT.md, one PROGRESS.md entry",
       blocked_by=[p.name[:3] for p in made], gate=f"{GATE} final")

    plan = AP / "PLAN.md"
    rows = "\n".join(
        f"| {dp} | {slot_of[dp]} | {', '.join(p for p, d, _ in tpl_pages if d == dp)} |" for dp in design_presets)
    txt = plan.read_text(encoding="utf-8")
    txt = re.sub(r"(\| Design preset \| Slot \| Pages \|\n\|---\|---\|---\|\n)", r"\1" + rows.replace("\\", "\\\\") + "\n", txt, count=1)
    txt = txt.replace("## Skipped pages\n", "## Skipped pages\n" + "".join(f"- {s}\n" for s in skipped), 1)
    plan.write_text(txt, encoding="utf-8")
    print(f"seeded {len(made)} issues · presets {', '.join(f'{k}->{v}' for k, v in slot_of.items())} · "
          f"skipped pages {len(skipped)}")


# ---------------------------------------------------------------- new issue
def new_issue(*, slug, title, phase, skill, args="", blocked_by=(), gate="", design=(), owns=(), group="",
              id=None, status="ready", body="") -> Path:
    ISSUES.mkdir(parents=True, exist_ok=True)
    if id is None:
        nums = [int(p.name[:3]) for p in issue_files() if p.name[:3] != "999"]
        id = f"{(max(nums) if nums else 0) + 1:03d}"
    id = f"{int(id):03d}"
    path = ISSUES / f"{id}-{slug}.md"
    fm = [
        f"id: {id}", f"title: {q(title)}", f"phase: {phase}", f"skill: {skill}", f"args: {q(args)}",
        f"status: {status}", f"group: {group}", "type: AFK",
        f"blocked_by: [{', '.join(blocked_by)}]", "attempts: 0", f"gate: {q(gate)}",
    ]
    if design:
        fm.append(f"design: [{', '.join(design)}]")
    if owns:
        fm.append(f"owns: [{', '.join(owns)}]")
    acc = "- [ ] gate passes (gate)\n" if gate else ""
    path.write_text("---\n" + "\n".join(fm) + "\n---\n" + f"# {id} — {title}\n\n## What to do\n"
                    + (body or f"`Skill('{skill}', args: {q(args)})` — see references/issue-graph.md for this phase.")
                    + f"\n\n## Acceptance\n{acc}\n## Log\n", encoding="utf-8")
    fin = list(ISSUES.glob("999-*.md"))
    if fin and id != "999":
        fm9, _ = read_fm(fin[0])
        bb = as_list(fm9.get("blocked_by", ""))
        if id not in bb:
            set_fm(fin[0], blocked_by="[" + ", ".join(bb + [id]) + "]")
    return path


def cmd_new(argv):
    kw, i = {}, 0
    keys = {"--slug": "slug", "--title": "title", "--phase": "phase", "--skill": "skill", "--args": "args",
            "--blocked-by": "blocked_by", "--gate": "gate", "--design": "design", "--owns": "owns",
            "--group": "group", "--id": "id", "--status": "status", "--body": "body"}
    while i < len(argv):
        k = keys.get(argv[i])
        if not k or i + 1 >= len(argv):
            sys.exit(f"bad argument {argv[i]}")
        v = argv[i + 1]
        kw[k] = [x.strip() for x in v.split(",") if x.strip()] if k in ("blocked_by", "design", "owns") else v
        i += 2
    for req in ("slug", "title", "phase", "skill"):
        if req not in kw:
            sys.exit(f"--{req} is required")
    if "blocked_by" in kw:
        kw["blocked_by"] = [f"{int(x):03d}" for x in kw["blocked_by"]]
    print(new_issue(**kw).relative_to(ROOT))


# ---------------------------------------------------------------- frontier
def cmd_next(_):
    g = goal()
    iss = issues()
    claimed = [k for k, (_, fm) in iss.items() if fm.get("status") == "claimed"]
    if claimed:
        print(iss[claimed[0]][0].relative_to(ROOT))
        return 0
    if int(g.get("iterations", 0) or 0) >= int(g.get("budget_iterations", 200) or 200):
        print("BUDGET iterations spent")
        return 5
    open_ = {k: v for k, v in iss.items() if v[1].get("status") not in DONE_LIKE}
    if not open_:
        print("COMPLETE")
        return 3
    for k in sorted(open_):
        p, fm = open_[k]
        if fm.get("status") != "ready":
            continue
        deps = as_list(fm.get("blocked_by", ""))
        if all(iss.get(d, (None, {"status": "done"}))[1].get("status") in DONE_LIKE for d in deps):
            print(p.relative_to(ROOT))
            return 0
    blocked = [k for k, (_, fm) in open_.items() if fm.get("status") == "blocked"]
    print("BLOCKED " + ",".join(blocked or sorted(open_)))
    return 4


def cmd_claim(argv):
    g = goal()
    if int(g.get("iterations", 0) or 0) >= int(g.get("budget_iterations", 200) or 200):
        print("BUDGET iterations spent")
        return 5
    p = issue_path(argv[0])
    fm, _ = read_fm(p)
    set_fm(p, status="claimed", attempts=int(fm.get("attempts", 0) or 0) + 1, claimed_at=int(time.time()))
    set_fm(GOAL, iterations=int(g.get("iterations", 0) or 0) + 1)
    append_log(p, f"claimed (attempt {int(fm.get('attempts', 0) or 0) + 1})")
    print(f"claimed {p.name}")


def run_gate(cmd: str) -> tuple[int, str]:
    r = subprocess.run(["bash", "-c", cmd], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def cmd_done(argv):
    p = issue_path(argv[0])
    fm, _ = read_fm(p)
    if "--waive" in argv:
        why = argv[argv.index("--waive") + 1]
        if fm.get("phase") not in ("review", "final"):
            sys.exit("--waive only for phase review|final")
        set_fm(p, status="done", waived=q(why))
        append_log(p, f"done — WAIVED: {why}")
        print(f"{p.name} done (waived)")
        return 0
    gate = unq(fm.get("gate", ""))
    if gate:
        rc, out = run_gate(gate)
        tail = out.splitlines()[-1] if out else ""
        if rc != 0:
            append_log(p, f"gate FAILED (exit {rc}): {tail[:200]}")
            print(out[-3000:])
            print(f"\n{p.name}: gate failed (exit {rc}) — status unchanged")
            return 1
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"- \[ \] (.*\(gate\))", r"- [x] \1", text)
        p.write_text(text, encoding="utf-8")
        append_log(p, f"done — gate ok: {tail[:200]}")
    else:
        append_log(p, "done — no gate")
    set_fm(p, status="done")
    print(f"{p.name} done")
    return 0


def cmd_fail(argv):
    p = issue_path(argv[0])
    reason = " ".join(argv[1:]) or "unspecified"
    fm, _ = read_fm(p)
    att = int(fm.get("attempts", 0) or 0)
    mx = int(goal().get("max_attempts", 3) or 3)
    if att >= mx:
        set_fm(p, status="blocked", type="HITL")
        append_log(p, f"failed (attempt {att}/{mx}) -> BLOCKED (HITL): {reason}")
        print(f"{p.name} blocked (HITL) after {att} attempts")
    else:
        set_fm(p, status="ready")
        append_log(p, f"failed (attempt {att}/{mx}): {reason}")
        print(f"{p.name} back to ready ({att}/{mx})")


def cmd_unblock(argv):
    p = issue_path(argv[0])
    if "--accept" in argv:
        why = argv[argv.index("--accept") + 1]
        set_fm(p, status="done", waived=q(why))
        append_log(p, f"accepted by the user: {why}")
    else:
        set_fm(p, status="ready", type="AFK", attempts=0)
        append_log(p, "unblocked by the user — retry")
    if goal().get("status") == "blocked":
        set_fm(GOAL, status="paused", reason="unblocked — resume with /autopilot continue")
    print(f"{p.name} unblocked")


def cmd_release(_):
    for k, (p, fm) in issues().items():
        if fm.get("status") == "claimed":
            set_fm(p, status="ready", attempts=max(0, int(fm.get("attempts", 1) or 1) - 1))
            append_log(p, "claim released (crash / stale session — not a failed attempt)")
            print(f"released {p.name}")


# ---------------------------------------------------------------- goal status / lock
def cmd_set_status(argv):
    goal()
    s = argv[0]
    if s not in ("running", "paused", "blocked", "done"):
        sys.exit("status must be running|paused|blocked|done")
    set_fm(GOAL, status=s, reason=" ".join(argv[1:]))
    print(f"GOAL status {s}")


LOCK = AP / "LOCK"


def kv(path: Path) -> dict:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if ": " in line:
                k, v = line.split(": ", 1)
                out[k] = v
    return out


def cmd_lock(argv):
    goal()
    owner = argv[0] if argv else "session"
    if owner == "session":
        tok = "AUTOPILOT-LOCK-" + secrets.token_hex(6)
        LOCK.write_text(f"owner: session\nsession: pending\ntoken: {tok}\ncreated: {now()}\n", encoding="utf-8")
        print(f"locked (session) token {tok}")
    else:
        pid = argv[1] if len(argv) > 1 else os.environ.get("AUTOPILOT_RUNNER_PID", "")
        LOCK.write_text(f"owner: runner\npid: {pid}\ncreated: {now()}\n", encoding="utf-8")
        print(f"locked (runner pid {pid})")


def lock_alive() -> bool:
    k = kv(LOCK)
    if not k:
        return False
    if k.get("owner") != "runner":
        return True
    try:
        os.kill(int(k.get("pid", "0")), 0)
        return True
    except (ValueError, OSError):
        return False


def cmd_lock_alive(_):
    return 0 if lock_alive() else 1


def cmd_unlock(_):
    if LOCK.exists():
        LOCK.unlink()
    print("unlocked")


def cmd_active(_):
    if not GOAL.is_file() or not LOCK.is_file():
        return 1
    return 0 if goal().get("status") == "running" and lock_alive() else 1


def cmd_add_cost(argv):
    g = goal()
    set_fm(GOAL, spent_usd=f"{float(g.get('spent_usd', 0) or 0) + float(argv[0]):.4f}")


# ---------------------------------------------------------------- git
GIT_PATHS = ["src", "theme-config", ".agent-state", "vite.config.js"]
COMMITTER = SKILLS / "git/scripts/autopilot-commit.py"


def git_out(*args) -> tuple[int, str]:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def cmd_git_check(argv):
    g = goal()
    if "--off" in argv:
        set_fm(GOAL, commit="off")
        print("commits off for this run (GOAL.md commit: off)")
        return 0
    if git_out("rev-parse", "--is-inside-work-tree")[0] != 0:
        set_fm(GOAL, commit="off")
        print("not a git repository — commits off for this run")
        return 0
    if g.get("commit", "on") == "off":
        print("commits off for this run")
        return 0
    if "--record" in argv:
        if not g.get("branch"):
            set_fm(GOAL, branch=git_out("rev-parse", "--abbrev-ref", "HEAD")[1])
        if not g.get("start_commit"):
            set_fm(GOAL, start_commit=git_out("rev-parse", "--short", "HEAD")[1] or "none")
    _, out = git_out("status", "--porcelain", "-uall", "--", *GIT_PATHS)
    # The run's own state (autopilot/ + SECTION-MAP) is committed with its issues — only foreign changes count.
    dirty = [l for l in out.splitlines()
             if l and not l[3:].startswith(".agent-state/autopilot/") and l[3:] != ".agent-state/SECTION-MAP.md"]
    g = goal()
    print(f"branch {git_out('rev-parse', '--abbrev-ref', 'HEAD')[1]} (run: {g.get('branch') or '-'}) · "
          f"start {g.get('start_commit') or '-'}")
    if dirty:
        print(f"{len(dirty)} uncommitted change(s) the next issue commit would sweep in:")
        print("\n".join("  " + l for l in dirty[:40]) + ("\n  …" if len(dirty) > 40 else ""))
        return 6
    print("clean")
    return 0


def cmd_commit(argv):
    if not argv:
        sys.exit("usage: commit <NNN> [--blocked] [--dry-run]")
    if not COMMITTER.is_file():
        print(f"{COMMITTER.relative_to(ROOT)} missing — update .claude (pnpm update-claude); nothing committed")
        return 2
    r = subprocess.run([PY, str(COMMITTER), *argv], cwd=ROOT)
    return r.returncode


# ---------------------------------------------------------------- section map
def map_entries() -> dict[str, str]:
    out = {}
    if MAP_FILE.is_file():
        for m in re.finditer(r"^- `([^`]+)` ← design `([^`]+)` · `([^`]+)`", MAP_FILE.read_text(encoding="utf-8"), re.M):
            out[m.group(2)] = m.group(3)
    return out


def cmd_map(argv):
    if not argv:
        sys.exit("map add <design> <src-path> | map get <design>")
    if argv[0] == "get":
        p = map_entries().get(argv[1])
        if not p:
            print(f"{argv[1]}: unmapped")
            return 1
        print(p)
        return 0
    if argv[0] == "add":
        design, path = argv[1], argv[2].rstrip("/")
        if not (ROOT / path).exists():
            sys.exit(f"{path} does not exist — write the port first")
        text = MAP_FILE.read_text(encoding="utf-8") if MAP_FILE.is_file() else "# Section map\n\n"
        text = re.sub(rf"^- `[^`]+` ← design `{re.escape(design)}` · .*\n", "", text, flags=re.M)
        text += f"- `{Path(path).name}` ← design `{design}` · `{path}` · {now()}\n"
        MAP_FILE.write_text(text, encoding="utf-8")
        print(f"mapped {design} -> {path}")
        return 0
    sys.exit("map add|get")


# ---------------------------------------------------------------- gates
ERR_RE = re.compile(r"(✗|✘|❌|\bERROR\b|\berror\b|\bFAIL\b)")


SUMMARY_RE = re.compile(r"\b\d+ (validation )?error\(s\)|\bAll checks passed\b")


def err_lines(out: str) -> set[str]:
    """Error lines, normalised so the baseline diff is about WHAT is wrong, not counts or display names:
    summary/count lines are dropped and quoted values ('Verso') become '…'."""
    lines = set()
    for l in out.splitlines():
        if not ERR_RE.search(l) or SUMMARY_RE.search(l):
            continue
        l = re.sub(r"'[^']*'", "'…'", l)
        lines.add(re.sub(r"\s+", " ", l).strip())
    return lines


def run(cmd: list[str]) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


def build() -> tuple[int, str]:
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    if "build" not in pkg.get("scripts", {}):
        return 0, "no build script — skipped"
    pm = "pnpm" if (ROOT / "pnpm-lock.yaml").exists() and shutil.which("pnpm") else "npm"
    # Wave teammates run gates side by side and every build rewrites shopify/ — serialise them.
    import fcntl
    AP.mkdir(parents=True, exist_ok=True)
    with open(AP / ".build.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        rc, out = run([pm, "run", "build"])
        if rc != 0:
            return rc, out
        # vite-xotiny compiles src/snippets + src/blocks only in dev (configureServer) — force them so
        # shopify/ is complete (design-to-liquid SKILL.md "Compile gotcha").
        base = ROOT / "node_modules/@xotiny-private/vite-xotiny/dist/plugins"
        for kind, fn in (("snippets", "processSnippets"), ("blocks", "processBlocks")):
            proc = base / kind / "processor.js"
            if proc.is_file():
                prc, pout = run(["node", "--input-type=module", "-e",
                                 f"import {{ {fn} }} from '{proc.resolve()}'; await {fn}();"])
                out += pout
                if prc != 0:
                    return prc, out + f"\n{fn} failed"
        # Same story for shopify/locales: only the dev server writes them. Without this every review gate
        # reports SF-I18N-01 on keys that exist in src/locales.
        gen = ROOT / "node_modules/@xotiny-private/vite-xotiny/dist/plugins/locales/generators.js"
        if gen.is_file():
            prc, pout = run(["node", "--input-type=module", "-e",
                             f"import {{ generateLocalesFile, generateDefaultLocalesFile }} from '{gen.resolve()}'; "
                             "await generateLocalesFile(false); await generateDefaultLocalesFile();"])
            out += pout
            if prc != 0:
                return prc, out + "\nlocale generation failed"
        # And shopify/config/settings_schema.json: `vite build` leaves the last dev-server copy in place, so a
        # theme-settings change made during the run (a new global-schema file, a relabel) never reaches shopify/.
        cfg = ROOT / "node_modules/@xotiny-private/vite-xotiny/dist/plugins/shopify-config/config-js.js"
        if cfg.is_file() and (ROOT / "src/config/settings_schema.js").is_file():
            prc, pout = run(["node", "--input-type=module", "-e",
                             f"import {{ generateSettingsSchemaFromJS }} from '{cfg.resolve()}'; "
                             "await generateSettingsSchemaFromJS();"])
            out += pout
            if prc != 0:
                return prc, out + "\nsettings_schema generation failed"
        return rc, out


def baseline() -> dict:
    f = AP / "BASELINE.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def checks_all() -> dict[str, tuple[int, str]]:
    res = {
        "schema": run([PY, str(V_SCHEMA), "--all"]),
        "liquid": run([PY, str(V_LIQUID), "--all"]),
        "templates": run([PY, str(V_TEMPLATES), "--all"]),
    }
    if SCAN_FEEDBACK.is_file():
        rc, out = run([PY, str(SCAN_FEEDBACK), str(ROOT), "--json"])
        try:
            fails = [f"FAIL {x['id']}" for x in json.loads(out)["results"] if x.get("verdict") == "FAIL"]
        except (ValueError, KeyError):
            fails = ["FAIL scan-feedback output unreadable"]
        res["review"] = (1 if fails else 0, "\n".join(fails))
    return res


def cmd_baseline(_):
    AP.mkdir(parents=True, exist_ok=True)
    # Build first: the theme-settings check (--theme) reads the compiled shopify/config/, and the tokens
    # gate runs it, so its pre-existing errors must be in the baseline too.
    brc, bout = build()
    if brc != 0:
        print("baseline: the build fails before the run — fix that first:\n" + bout[-1500:])
        return 1
    data = {k: {"rc": rc, "errors": sorted(err_lines(out))} for k, (rc, out) in checks_all().items()}
    rc, out = run([PY, str(V_SCHEMA), "--all", "--theme"])
    data["schema_theme"] = {"rc": rc, "errors": sorted(err_lines(out))}
    # Per-dir errors for the theme's own main-*/group sections: a port issue that maps a design section onto
    # an existing src/pages/<x>/main-* (or a group) must not fail on findings that were there before the run.
    paths = {}
    for sch in sorted(list((ROOT / "src/pages").glob("**/schema.js")) + list((ROOT / "src/groups").glob("**/schema.js"))):
        rel = str(sch.parent.relative_to(ROOT))
        prc, pout = run([PY, str(V_SCHEMA), rel])
        if prc != 0:
            paths[rel] = sorted(err_lines(pout))
    data["schema_paths"] = {"rc": 0, "errors": [], "paths": paths}
    (AP / "BASELINE.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    for k, v in data.items():
        print(f"baseline {k}: exit {v['rc']} · {len(v['errors'])} pre-existing error line(s)")


def new_errors(name: str, rc: int, out: str) -> list[str]:
    if rc == 0:
        return []
    base = set(baseline().get(name, {}).get("errors", []))
    fresh = sorted(err_lines(out) - base)
    return fresh or ([] if base else [f"{name}: exit {rc} (no error line matched)"])


def skin_check(*args) -> list[str]:
    """skin-coverage.py: [] when the theme has no skin setting (feature off) or every checked unit carries its skin
    rules; otherwise the missing lines."""
    if not SKIN_COV.is_file():
        return []
    rc, out = run([PY, str(SKIN_COV), *args])
    if rc == 0:
        return []
    lines = [l.strip() for l in out.splitlines() if l.strip().startswith("✗") or "MISSING" in l]
    return lines or [f"skin-coverage exit {rc}"]


def report(results: list[tuple[str, list[str]]]) -> int:
    bad = 0
    for name, errs in results:
        if errs:
            bad += 1
            print(f"✗ {name}")
            for e in errs[:15]:
                print(f"    {e}")
        else:
            print(f"✓ {name}")
    return 1 if bad else 0


def cmd_gate(argv):
    if not argv:
        sys.exit("gate tokens|feature|port|templates|review|final")
    kind, rest = argv[0], argv[1:]
    results = []
    if kind == "tokens":
        rc, out = build()
        results.append(("build", [] if rc == 0 else [out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"]))
        rc, out = run([PY, str(V_SCHEMA), "--all", "--theme"])
        results.append(("validate-schema --all --theme", new_errors("schema_theme", rc, out)))
    elif kind == "port":
        if not rest:
            sys.exit("gate port <design-name>...")
        m = map_entries()
        for name in rest:
            path = m.get(name)
            if not path:
                results.append((f"map {name}", [f"no SECTION-MAP entry — run `map add {name} <src-path>`"]))
                continue
            if not (ROOT / path).exists():
                results.append((f"map {name}", [f"{path} missing"]))
                continue
            sargs = [PY, str(V_SCHEMA), path] + (["--strict"] if path.startswith("src/sections/") else [])
            if (ROOT / path / "schema.js").is_file():
                rc, out = run(sargs)
                pre = set(baseline().get("schema_paths", {}).get("paths", {}).get(path.rstrip("/"), []))
                errs = sorted(err_lines(out) - pre)
                results.append((f"schema {path}", [] if rc == 0 or (pre and not errs) else errs or [f"exit {rc}"]))
            rc, out = run([PY, str(V_LIQUID), path])
            results.append((f"liquid {path}", [] if rc == 0 else sorted(err_lines(out)) or [f"exit {rc}"]))
        results.append(("skin rules carried over", skin_check(*rest)))
        rc, out = build()
        results.append(("build", [] if rc == 0 else [out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"]))
    elif kind == "templates":
        targets = rest or ["--all"]
        for t in targets:
            rc, out = run([PY, str(V_TEMPLATES), t])
            results.append((f"templates {t}", new_errors("templates", rc, out) if t == "--all"
                            else ([] if rc == 0 else sorted(err_lines(out)) or [f"exit {rc}"])))
        rc, out = build()
        results.append(("build", [] if rc == 0 else [out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"]))
    elif kind == "review":
        res = checks_all().get("review")
        if res is None:
            results.append(("theme-store-review", []))
        else:
            results.append(("theme-store-review FAIL items", new_errors("review", *res)))
    elif kind == "feature":
        if not rest or rest[0] not in FEATURE_SETTING:
            sys.exit(f"gate feature <{'|'.join(FEATURE_SETTING)}> [preset-N=value ...]")
        name, sid = rest[0], FEATURE_SETTING[rest[0]]
        want = dict(x.split("=", 1) for x in rest[1:] if "=" in x)
        rc, out = build()
        results.append(("build", [] if rc == 0 else [out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"]))
        errs, setting = [], None
        try:
            for grp_ in json.loads((ROOT / "shopify/config/settings_schema.json").read_text(encoding="utf-8")):
                for st in grp_.get("settings", []):
                    if st.get("id") == sid:
                        setting = st
        except (OSError, ValueError) as e:
            errs.append(f"shopify/config/settings_schema.json unreadable: {e}")
        if setting is None:
            errs.append(f"no theme setting `{sid}` in the compiled settings_schema (add a src/config/global-schema file)")
        elif name == "skin":
            opts = {o.get("value") for o in setting.get("options", [])}
            for v in sorted({v for v in want.values()} | {"none"}):
                if v not in opts:
                    errs.append(f"setting `skin` has no option `{v}`")
        results.append((f"setting {sid}", errs))
        lay = ROOT / "src/layout/theme.liquid"
        lay_txt = lay.read_text(encoding="utf-8") if lay.is_file() else ""
        results.append(("theme.liquid reads it", [] if f"settings.{sid}" in lay_txt
                        else [f"src/layout/theme.liquid never reads settings.{sid}"]))
        perrs = []
        for slot, v in want.items():
            f = ROOT / "src/config/presets" / f"{slot}.js"
            if not f.is_file():
                perrs.append(f"{f.relative_to(ROOT)} missing")
                continue
            m = re.search(rf"\b{sid}\s*:\s*([\"']?)([\w-]+)\1", f.read_text(encoding="utf-8"))
            got = m.group(2) if m else None
            exp = {"on": "true", "off": "false"}.get(v, v) if name == "section-stack" else v
            if got != exp and not (got is None and v in ("none", "off")):
                perrs.append(f"{slot}.js: {sid} is {got or 'unset'}, design wants {exp}")
        results.append(("preset values", perrs))
        if name == "skin":
            results.append(("skin foundation (root vars + mixins)", skin_check("--base")))
        rc, out = run([PY, str(V_SCHEMA), "--all", "--theme"])
        results.append(("validate-schema --all --theme", new_errors("schema_theme", rc, out)))
    elif kind == "final":
        rc, out = build()
        results.append(("build", [] if rc == 0 else [out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"]))
        for name, (rc, out) in checks_all().items():
            results.append((f"{name} (new errors only)", new_errors(name, rc, out)))
        results.append(("skin rules carried over (all ported units)", skin_check("--base", "--all")))
        results.append(("state check", check_errors(final=True)))
    else:
        sys.exit(f"unknown gate {kind}")
    return report(results)


# ---------------------------------------------------------------- check / status
def check_errors(final=False) -> list[str]:
    errs = []
    iss = issues()
    for k, (p, fm) in iss.items():
        if fm.get("status") == "claimed" and not LOCK.exists():
            errs.append(f"{p.name}: claimed without a LOCK (stale — run `release`)")
        if fm.get("status") == "done" and "· done" not in p.read_text(encoding="utf-8") \
                and "accepted by the user" not in p.read_text(encoding="utf-8") and k != "001":
            errs.append(f"{p.name}: done without a done/accept Log line")
        for d in as_list(fm.get("blocked_by", "")):
            if d not in iss:
                errs.append(f"{p.name}: blocked_by {d} does not exist")
        if final and k != "999" and fm.get("status") not in DONE_LIKE:
            errs.append(f"{p.name}: still {fm.get('status')}")
    return errs


def cmd_check(_):
    goal()
    errs = check_errors()
    for e in errs:
        print("✗ " + e)
    print("✓ state ok" if not errs else f"{len(errs)} problem(s)")
    return 1 if errs else 0


def cmd_status(argv):
    g = goal()
    iss = issues()
    counts = {}
    for _, (_, fm) in iss.items():
        counts[fm.get("status", "?")] = counts.get(fm.get("status", "?"), 0) + 1
    print(f"autopilot · status {g.get('status')}{' (' + g.get('reason') + ')' if g.get('reason') else ''} · "
          f"iterations {g.get('iterations')}/{g.get('budget_iterations')} · spent ${g.get('spent_usd')}")
    print("issues: " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    old = sys.stdout
    try:
        import io
        sys.stdout = io.StringIO()
        rc = cmd_next([])
        nxt = sys.stdout.getvalue().strip()
    finally:
        sys.stdout = old
    print(f"next: {nxt} (exit {rc})")
    hitl = [p.name for _, (p, fm) in iss.items() if fm.get("status") == "blocked"]
    if hitl:
        print("blocked (HITL): " + ", ".join(hitl))
    print(f"lock: {kv(LOCK).get('owner', 'none')}")
    print(f"commits: {g.get('commit') or 'on'} · branch {g.get('branch') or '-'} · since {g.get('start_commit') or '-'}")
    if "--full" in argv:
        for k, (p, fm) in sorted(iss.items()):
            print(f"  {k} {fm.get('status', '?'):8} {fm.get('skill', ''):18} {unq(fm.get('title', ''))}")
        log = (AP / "LOG.md").read_text(encoding="utf-8").splitlines() if (AP / "LOG.md").is_file() else []
        last = [l for l in log if l.startswith("## ")]
        if last:
            print("last LOG: " + last[-1][3:])
        dec = (AP / "decisions.md").read_text(encoding="utf-8") if (AP / "decisions.md").is_file() else ""
        print(f"decisions: {len(re.findall(r'^## D-', dec, re.M))}")


CMDS = {
    "init": cmd_init, "scan": cmd_scan, "seed": cmd_seed, "baseline": cmd_baseline, "new": cmd_new,
    "next": cmd_next, "claim": cmd_claim, "done": cmd_done, "fail": cmd_fail, "unblock": cmd_unblock,
    "release": cmd_release, "set-status": cmd_set_status, "lock": cmd_lock, "lock-alive": cmd_lock_alive,
    "unlock": cmd_unlock, "active": cmd_active, "add-cost": cmd_add_cost, "map": cmd_map,
    "gate": cmd_gate, "check": cmd_check, "status": cmd_status,
    "git-check": cmd_git_check, "commit": cmd_commit,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(2)
    rc = CMDS[sys.argv[1]](sys.argv[2:])
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
