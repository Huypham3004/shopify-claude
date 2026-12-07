#!/usr/bin/env python3
"""
skin-coverage.py — did the port bring the design's skin rules along?

A design skin (`html.xo-skin-<s>`, design-to-liquid references/theme-features.md §3) is mostly NOT in
`styles/skins/<s>.scss`: that file holds the root variables and shared mixins, while the real styling sits as
`@include skin(<s>) { … }` blocks (or calls to the skin's own mixins, e.g. `glass-pane`) inside ~50 section and
component SCSS files. A port that drops those blocks still builds and validates — the skin just silently does less.
This script compares, per design unit, which skins its SCSS styles against the theme files that unit landed in.

Usage (from the theme root; design/ beside src/):
  python3 .claude/skills/design-to-liquid/scripts/skin-coverage.py [names…] [--base] [--all] [--json]

  names    design section / component names to check (e.g. the ones a port issue just mapped)
  --all    every design section and component that references a skin
  --base   the skin's foundation: each `--var` and `@mixin` defined in design/src/styles/skins/<s>.scss
           exists somewhere under the theme's src/ SCSS
  (no names, no --all → --base + --all)

How a design unit is located in the theme: `.agent-state/SECTION-MAP.md` (autopilot runs), else
`src/sections/<name>/`, else — for components, which become snippets — every theme SCSS file containing the
component's root class at the top level (its first `.xo-…` selector). Not found → `not ported` (not counted).
Which skins count: the options of the theme's `skin` setting (src/config/global-schema/*.js); with no skin setting
the theme has the feature off and there is nothing to check (exit 0).

Exit 0 = every checked unit styles each theme skin its design file styles, and (with --base) the foundation is
there · 1 = something missing (listed) · 2 = no design/ found.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SKIN_CALL = re.compile(r"@include\s+skin(?:-variant)?\(\s*([a-z0-9-]+)")
SKIN_EACH = re.compile(r"@each\s+\$skin\s+in\s+\(([^)]*)\)")
SKIN_CLASS = re.compile(r"xo-skin-([a-z0-9-]+)")
MIXIN_DEF = re.compile(r"@mixin\s+([a-z0-9-]+)")
MIXIN_CALL = re.compile(r"@include\s+([a-z0-9-]+)")
VAR_DEF = re.compile(r"(--[a-z0-9-]+)\s*:", re.I)
ROOT_CLASS = re.compile(r"^\s*\.(xo-[a-z0-9-]+)", re.M)
MAP_LINE = re.compile(r"^- `[^`]+` ← design `([^`]+)` · `([^`]+)`", re.M)


def find_root() -> Path:
    if "--theme-root" in sys.argv:
        return Path(sys.argv[sys.argv.index("--theme-root") + 1]).resolve()
    p = Path.cwd().resolve()
    for d in (p, *p.parents):
        if (d / "src").is_dir() and (d / "design").exists():
            return d
    return p


ROOT = find_root()


def design_src() -> Path | None:
    base = ROOT / "design"
    if (base / "src" / "styles").is_dir():
        return base / "src"
    if base.is_dir():
        for e in sorted(base.iterdir()):
            if (e / "src" / "styles").is_dir():
                return e / "src"
    return None


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def skins_in(text: str, mixin_owner: dict[str, str]) -> set[str]:
    found = set(SKIN_CALL.findall(text)) | set(SKIN_CLASS.findall(text))
    for group in SKIN_EACH.findall(text):
        found |= {s.strip() for s in group.split(",") if s.strip()}
    for m in MIXIN_CALL.findall(text):
        if m in mixin_owner:
            found.add(mixin_owner[m])
    return found


def theme_skins() -> list[str]:
    for f in sorted((ROOT / "src/config/global-schema").glob("*.js")):
        t = read(f)
        m = re.search(r"id:\s*[\"']skin[\"']", t)
        if m:
            opts = re.findall(r"value:\s*[\"']([a-z0-9-]+)[\"']", t[m.start():])
            return [o for o in dict.fromkeys(opts) if o != "none"]
    return []


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--theme-root" in sys.argv:
        args = [a for a in args if a != sys.argv[sys.argv.index("--theme-root") + 1]]
    as_json = "--json" in sys.argv
    do_all = "--all" in sys.argv or (not args and "--base" not in sys.argv)
    do_base = "--base" in sys.argv or (not args and "--all" not in sys.argv)

    dsrc = design_src()
    if not dsrc:
        print("no design/src/styles under the theme root")
        return 2
    skin_files = {f.stem: f for f in sorted((dsrc / "styles/skins").glob("*.scss"))}
    wanted = theme_skins()
    out = {"theme_skins": wanted, "design_skins": sorted(skin_files), "base": [], "units": []}
    if not wanted:
        msg = "the theme has no `skin` setting — feature off, nothing to check"
        print(json.dumps(out | {"note": msg}, indent=2) if as_json else msg)
        return 0

    mixin_owner = {}
    for s, f in skin_files.items():
        for m in MIXIN_DEF.findall(read(f)):
            mixin_owner[m] = s

    theme_scss = [p for p in (ROOT / "src").rglob("*.scss")]
    theme_text = {p: read(p) for p in theme_scss}
    all_theme = "\n".join(theme_text.values())

    bad = 0
    if do_base:
        for s in wanted:
            f = skin_files.get(s)
            if not f:
                out["base"].append({"skin": s, "missing": ["design has no styles/skins/%s.scss" % s]})
                continue
            t = read(f)
            need = sorted(set(VAR_DEF.findall(t))) + ["@mixin " + m for m in sorted(set(MIXIN_DEF.findall(t)))]
            miss = [n for n in need if (n[7:] if n.startswith("@mixin ") else n) not in all_theme
                    or (n.startswith("@mixin ") and not re.search(r"@mixin\s+%s\b" % re.escape(n[7:]), all_theme))]
            out["base"].append({"skin": s, "checked": len(need), "missing": miss})
            bad += bool(miss)

    smap = {d: p.rstrip("/") for d, p in MAP_LINE.findall(read(ROOT / ".agent-state/SECTION-MAP.md"))}
    units = []
    for kind in ("sections", "components"):
        for d in sorted((dsrc / kind).glob("*/")) if (dsrc / kind).is_dir() else []:
            units.append((kind, d.name, d))
    if not do_all:
        units = [u for u in units if u[1] in args]
        for a in args:
            if not any(u[1] == a for u in units):
                out["units"].append({"name": a, "status": "no such design section/component"})

    for kind, name, d in units:
        dtext = "\n".join(read(p) for p in d.glob("*.scss"))
        dskins = skins_in(dtext, mixin_owner) & set(wanted)
        if not dskins:
            if not do_all:
                out["units"].append({"name": name, "kind": kind, "status": "no skin rules in the design"})
            continue
        where, files = None, []
        if name in smap and (ROOT / smap[name]).exists():
            where = smap[name]
            files = list((ROOT / where).rglob("*.scss"))
        elif (ROOT / "src/sections" / name).is_dir():
            where = f"src/sections/{name}"
            files = list((ROOT / where).rglob("*.scss"))
        else:
            roots = ROOT_CLASS.findall(dtext)
            cls = next((c for c in roots if name in c), roots[0] if roots else None)
            if cls:
                # Only files that define the class at the top level — a section nesting `.xo-button` is not
                # where the button component's skin rules live.
                top = re.compile(r"^\.%s(?![\w-])" % re.escape(cls), re.M)
                files = [p for p, t in theme_text.items() if top.search(t)]
                where = f".{cls} in {len(files)} file(s)" if files else None
        if not files:
            out["units"].append({"name": name, "kind": kind, "status": "not ported", "design_skins": sorted(dskins)})
            continue
        tskins = skins_in("\n".join(theme_text.get(p, read(p)) for p in files), mixin_owner)
        miss = sorted(dskins - tskins)
        out["units"].append({"name": name, "kind": kind, "where": where, "design_skins": sorted(dskins),
                             "status": "missing" if miss else "ok", "missing": miss})
        bad += bool(miss)

    if as_json:
        print(json.dumps(out, indent=2))
    else:
        print(f"theme skins: {', '.join(wanted)}")
        for b in out["base"]:
            print(f"  base {b['skin']}: " + ("ok" if not b["missing"] else "MISSING " + ", ".join(b["missing"][:12])
                                              + (" …" if len(b["missing"]) > 12 else "")))
        miss = [u for u in out["units"] if u["status"] == "missing"]
        ok = [u for u in out["units"] if u["status"] == "ok"]
        rest = [u for u in out["units"] if u["status"] not in ("missing", "ok")]
        if do_all or args:
            print(f"  units: {len(ok)} ok · {len(miss)} missing skin rules · {len(rest)} not checked")
        for u in miss:
            print(f"    ✗ {u['kind'][:-1]} {u['name']} ({u['where']}): no rules for {', '.join(u['missing'])}")
        if not do_all:
            for u in rest:
                print(f"    · {u['name']}: {u['status']}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
