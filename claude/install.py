#!/usr/bin/env python3
"""Install the FPOC Forge skills into an agent's skills folder.

  python install.py                 # Claude Code user skills  (~/.claude/skills)
  python install.py --copilot       # GitHub Copilot user skills (~/.copilot/skills)
  python install.py --dest DIR      # any folder (e.g. <repo>/.claude/skills for a team repo)
  python install.py --force         # replace an existing install
"""

import argparse
import shutil
import sys
from pathlib import Path

SKILLS = ["fpoc", "fpoc-hw-guard", "fpoc-sdk-scout", "fpoc-bringup", "fpoc-deliver"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copilot", action="store_true")
    ap.add_argument("--dest")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    src = Path(__file__).resolve().parent / "skills"
    dest = Path(a.dest).expanduser() if a.dest else Path("~/.copilot/skills" if a.copilot else "~/.claude/skills").expanduser()
    dest.mkdir(parents=True, exist_ok=True)
    for s in SKILLS:
        t = dest / s
        if t.exists():
            if not a.force:
                print("SKIP %s exists (use --force to replace)" % t)
                continue
            shutil.rmtree(str(t))
        shutil.copytree(str(src / s), str(t), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        print("INSTALLED %s" % t)
    print("Restart the agent / reload VS Code so it reads the skills, then ask: \"start an FPOC for <customer use case> on <board>\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
