#!/usr/bin/env python3
"""Build the two files the Playwright MCP runs, under .keyboard-qa/ (gitignored).

The MCP echoes the whole script into the transcript on every browser_run_code_unsafe
call, so a ~30 KB probe per page burns context fast. Instead:

  .keyboard-qa/tab-probe.load.js  run ONCE per session: stores the probe function on
                                  the MCP's BrowserContext object (globalThis is NOT kept between calls; the context is) and returns "loaded".
  .keyboard-qa/tab-probe.min.js   the probe itself (comment-free), fallback if the
                                  server does not keep globals between calls.

Then each page is walked with the tiny code  `async (page) => page.context().__kqaProbe(page)`.
Only whole-line `//` comments and indentation are stripped; the code is untouched.
Run from the theme root: python3 .claude/skills/keyboard-qa/scripts/build-min.py
"""
import pathlib

src = pathlib.Path(__file__).with_name("tab-probe.js").read_text()
lines = [ln.strip() for ln in src.splitlines()]
body = "\n".join(ln for ln in lines if ln and not ln.startswith("//")).rstrip().rstrip(";")
out = pathlib.Path(".keyboard-qa")
out.mkdir(exist_ok=True)
(out / "tab-probe.min.js").write_text(body + "\n")
(out / "tab-probe.load.js").write_text(
    "async (page) => {\npage.context().__kqaProbe = (" + body + ");\nreturn 'loaded';\n}\n"
)
print("built .keyboard-qa/tab-probe.load.js + tab-probe.min.js")
