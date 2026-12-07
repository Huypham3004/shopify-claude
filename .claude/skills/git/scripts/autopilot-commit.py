#!/usr/bin/env python3
"""
autopilot-commit.py — the non-interactive committer /autopilot calls once per issue (git skill, "Autopilot mode").

Usage (from the theme root; autopilot-state.py `commit` wraps it):
  python3 .claude/skills/git/scripts/autopilot-commit.py <NNN> [--blocked] [--dry-run]

One commit per autopilot issue, on the branch the run started on. It only runs while an /autopilot run holds
the LOCK (`.agent-state/autopilot/LOCK` + `autopilot-state.py lock-alive`; GOAL status may already be done or
paused for the closing commit) — outside a run commits go through the interactive /git flow.

What it stages (never `git add -A` on the whole tree):
  - dirty paths under src/, theme-config/, .agent-state/ and vite.config.js;
  - with team_size > 1 (waves) only the issue's `owns:` paths, the src paths SECTION-MAP gives its `design:`
    names, and .agent-state/ — teammates' unfinished work stays out;
  - never shopify/ (build output), design/ (separate repo), .claude/ (shared system, /git), run-ephemeral
    files (LOCK, STOP, .build.lock, .stop-state, runner.log, runs/).
Dirty paths it leaves out are printed so the agent can mention them.

Message: `<type>(<scope>): <issue title> (autopilot NNN)` (≤ 70 chars, the issue title is shortened, never the
suffix) + a body naming the issue file and the scopes touched. --blocked commits an issue's partial work when
it went HITL: `chore(<scope>): partial <title> — blocked (autopilot NNN)`. No co-author trailer, no
--no-verify, no amend, no push.

Exit codes: 0 committed or nothing to commit · 1 git commit failed (hook output printed, index reset)
· 2 not allowed here (not a git repo, no run holds the LOCK) · 3 secret-looking file in the change set (nothing staged)
· 4 the index already held staged changes, or a staged path fell outside the set · 5 current branch differs from
GOAL.md `branch` · 6 issue file not found.
"""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ALLOWED_PREFIXES = ("src/", "theme-config/", ".agent-state/")
ALLOWED_FILES = {"vite.config.js"}
EPHEMERAL = (".agent-state/autopilot/LOCK", ".agent-state/autopilot/STOP", ".agent-state/autopilot/.build.lock",
             ".agent-state/autopilot/.stop-state", ".agent-state/autopilot/runner.log",
             ".agent-state/autopilot/runs/")
SECRET_GLOBS = (".env", ".env.*", "*.key", "*.pem", "credentials*", "*-secret*", "id_rsa*")
TYPE_OF_PHASE = {"preflight": "chore", "tokens": "feat", "feature": "feat", "group": "feat", "port": "feat",
                 "template": "feat", "polish": "fix", "review": "fix", "fix": "fix", "final": "chore"}
MAX_SUBJECT = 70


def find_root() -> Path:
    env = os.environ.get("AUTOPILOT_ROOT")
    if env:
        return Path(env).resolve()
    p = Path.cwd().resolve()
    for d in (p, *p.parents):
        if (d / "package.json").is_file() and (d / "src").is_dir():
            return d
    sys.exit("autopilot-commit: no theme root (package.json + src/) at or above the current directory")


ROOT = find_root()
AP = ROOT / ".agent-state" / "autopilot"


def git(*args: str, inp: bytes | None = None, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", *args], cwd=ROOT, input=inp, capture_output=True)
    if check and r.returncode != 0:
        sys.stderr.write(r.stderr.decode(errors="replace"))
        sys.exit(1)
    return r


def frontmatter(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return out
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = re.sub(r"\s+#.*$", "", v.strip())
    return out


def as_list(v: str) -> list[str]:
    v = v.strip().strip("[]")
    return [x.strip().strip("'\"") for x in v.split(",") if x.strip()]


def unq(v: str) -> str:
    v = v.strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"" else v


def dirty_paths() -> list[str]:
    """Paths with any change vs HEAD (staged, unstaged, untracked), both sides of a rename."""
    raw = git("status", "--porcelain", "-z", "-uall").stdout.decode(errors="replace")
    parts = raw.split("\0")
    out, i = [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        xy, path = entry[:2], entry[3:]
        out.append(path)
        if "R" in xy or "C" in xy:  # rename/copy: the next field is the source path
            if i < len(parts) and parts[i]:
                out.append(parts[i])
            i += 1
    return out


def allowed(path: str) -> bool:
    if any(path == e or path.startswith(e) for e in EPHEMERAL):
        return False
    return path in ALLOWED_FILES or path.startswith(ALLOWED_PREFIXES)


def is_secret(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(name, g) for g in SECRET_GLOBS)


def scope_of(path: str) -> str:
    """The /git skill's scope map (SKILL.md Step 2), for the paths an autopilot issue can write."""
    p = path.split("/")
    if path.startswith(".agent-state/"):
        return "state"
    if path == "vite.config.js":
        return "root"
    if path.startswith("theme-config/"):
        return "theme-config"
    if path.startswith("src/sections/") and len(p) > 3:
        return f"sections/{p[2]}"
    if path.startswith("src/snippets/") and len(p) > 3:
        return "snippets/_base" if p[2] == "_base" else f"snippets/{p[2]}"
    if path.startswith("src/blocks/") and len(p) > 4:
        return f"blocks/{p[3]}"
    if path.startswith("src/groups/") and len(p) > 4:
        return f"groups/{p[3]}"
    if path.startswith("src/layout/"):
        return "layout"
    if path.startswith("src/pages/") and len(p) > 3:
        return f"pages/{p[2]}"
    if path.startswith("src/config/global-schema/"):
        return "config/global-schema"
    if path.startswith("src/config/presets/"):
        return "config/presets"
    if path.startswith("src/config/"):
        return "config"
    if path.startswith("src/styles/"):
        return "styles"
    if path.startswith("src/scripts/"):
        return "scripts"
    if path.startswith("src/locales/"):
        return "locales"
    return "src"


def section_map() -> dict[str, str]:
    f = ROOT / ".agent-state" / "SECTION-MAP.md"
    out: dict[str, str] = {}
    if f.is_file():
        # autopilot-state.py `map add` line: - `<src name>` ← design `<design name>` · `<src path>` · <time>
        for m in re.finditer(r"^- `[^`]+` ← design `([^`]+)` · `([^`]+)`", f.read_text(encoding="utf-8"), re.M):
            out[m.group(1)] = m.group(2).rstrip("/")
    return out


def pick_scope(paths: list[str], primary: list[str]) -> str:
    scopes = [scope_of(p) for p in paths]
    work = [s for s in scopes if s != "state"]
    if not work:
        return "state"
    if len(set(work)) == 1:
        return work[0]
    for prim in primary:  # the issue's own mapped section/group wins over helpers it touched
        s = scope_of(prim.rstrip("/") + "/x/y")
        if s in work:
            return s
    return Counter(work).most_common(1)[0][0]


def subject(kind: str, scope: str, title: str, nnn: str, blocked: bool) -> str:
    title = title[:1].lower() + title[1:]
    head, tail = ("partial ", " — blocked") if blocked else ("", "")
    suffix = f" (autopilot {nnn})"
    prefix = f"{kind}({scope}): "
    room = MAX_SUBJECT - len(prefix) - len(suffix) - len(head) - len(tail)
    if len(title) > room:  # shorten the title only — the blocked marker and the issue id must survive
        title = title[: max(room - 1, 8)].rstrip() + "…"
    return prefix + head + title + tail + suffix


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip().split("\n\n")[1])
        return 2
    nnn = argv[0].zfill(3)
    blocked, dry = "--blocked" in argv, "--dry-run" in argv

    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        print("not a git repository — nothing committed")
        return 2
    # A run owns the theme while it holds the LOCK — status may already be done/paused for the closing commit.
    state = ROOT / ".claude/skills/autopilot/scripts/autopilot-state.py"
    held = (AP / "LOCK").is_file() and subprocess.run(
        [sys.executable, str(state), "lock-alive"], cwd=ROOT, capture_output=True).returncode == 0
    if not held:
        print("no /autopilot run holds the LOCK — commit with the interactive /git flow instead")
        return 2

    goal = frontmatter(AP / "GOAL.md") if (AP / "GOAL.md").is_file() else {}
    if goal.get("commit", "on") == "off":
        print("commits are off for this run (GOAL.md commit: off) — nothing committed")
        return 0
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip()
    want = goal.get("branch", "")
    if want and branch != want:
        print(f"current branch '{branch}' is not the run's branch '{want}' — not committing")
        return 5

    found = sorted((AP / "issues").glob(f"{nnn}-*.md"))
    if not found:
        print(f"issue {nnn} not found under {AP.relative_to(ROOT)}/issues")
        return 6
    issue = found[0]
    fm = frontmatter(issue)

    if git("diff", "--cached", "--name-only").stdout.strip():
        print("the index already holds staged changes — unstage or commit them before the run continues:")
        print(git("diff", "--cached", "--name-only").stdout.decode())
        return 4

    dirty = dirty_paths()
    cands = [p for p in dirty if allowed(p)]
    smap = section_map()
    primary = [smap[d] for d in as_list(fm.get("design", "")) if d in smap]
    if int(goal.get("team_size", "1") or 1) > 1:
        roots = [r.rstrip("/") for r in as_list(fm.get("owns", ""))] + primary + [".agent-state"]
        cands = [p for p in cands if any(p == r or p.startswith(r + "/") for r in roots)]
    left_out = [p for p in dirty if p not in cands]

    secrets = [p for p in cands if is_secret(p)]
    if secrets:
        print("secret-looking files in the change set — nothing staged:\n  " + "\n  ".join(secrets))
        return 3
    if not cands:
        print(f"nothing to commit for {nnn}")
        if left_out:
            print("left uncommitted (outside the issue's paths):\n  " + "\n  ".join(left_out))
        return 0

    kind = "chore" if blocked else TYPE_OF_PHASE.get(fm.get("phase", ""), "chore")
    scope = pick_scope(cands, primary)
    subj = subject(kind, scope, unq(fm.get("title", issue.stem)), nnn, blocked)
    scopes = sorted({scope_of(p) for p in cands})
    body = (f"Autopilot issue: {issue.relative_to(ROOT)}\n"
            f"Scopes: {', '.join(scopes)} · files: {len(cands)}\n")

    if dry:
        print(subj + "\n\n" + body)
        print("would stage:\n  " + "\n  ".join(cands))
        if left_out:
            print("left out:\n  " + "\n  ".join(left_out))
        return 0

    git("add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul", inp="\0".join(cands).encode(), check=True)
    staged = git("diff", "--cached", "--name-only", "-z").stdout.decode().split("\0")
    leak = [p for p in staged if p and p not in cands]
    if leak:
        git("reset", "-q")
        print("staged paths outside the issue's set — index reset, nothing committed:\n  " + "\n  ".join(leak))
        return 4
    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tf:
        tf.write(subj + "\n\n" + body)
    r = git("commit", "-q", "-F", tf.name)
    os.unlink(tf.name)
    if r.returncode != 0:
        git("reset", "-q")
        print((r.stdout + r.stderr).decode(errors="replace").strip())
        print(f"\ngit commit failed for {nnn} — index reset, the changes are still in the working tree")
        return 1
    sha = git("rev-parse", "--short", "HEAD").stdout.decode().strip()
    print(f"committed {sha} {subj}")
    if left_out:
        print("left uncommitted (outside the issue's paths):\n  " + "\n  ".join(left_out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
