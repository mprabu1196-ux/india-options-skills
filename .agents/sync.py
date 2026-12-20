#!/usr/bin/env python3
"""Rebuild the signposts in .agents/skills from the real skills in .claude/skills.

  python .agents/sync.py           write them
  python .agents/sync.py --check   only say whether they are up to date
Run it after adding a skill or changing a skill's name or description.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL, SIGNS = os.path.join(ROOT, ".claude", "skills"), os.path.join(ROOT, ".agents", "skills")
BODY = """
# %(name)s

The full instructions are in `.claude/skills/%(name)s/SKILL.md`, counted from the project's top folder. Read that file now
and follow it. Read `AGENTS.md` in the top folder too: its rules always apply.

Run every command from the top folder.
"""


def wanted():
    """{skill name: signpost text}"""
    out = {}
    for name in sorted(os.listdir(REAL)):
        path = os.path.join(REAL, name, "SKILL.md")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            head = re.match(r"---\n(.*?)\n---\n", fh.read(), re.S).group(1)
        keep = re.search(r"^description:.*(?:\n[ \t]+.*)*", head, re.M).group(0)
        out[name] = "---\nname: %s\n%s\n---\n%s" % (name, keep, BODY % dict(name=name))
    return out


def stale():
    bad = []
    want = wanted()
    for name, text in want.items():
        try:
            with open(os.path.join(SIGNS, name, "SKILL.md"), encoding="utf-8") as fh:
                if fh.read() != text:
                    bad.append(name)
        except OSError:
            bad.append(name)
    have = os.listdir(SIGNS) if os.path.isdir(SIGNS) else []
    return bad + ["%s (no such skill any more)" % n for n in have if n not in want]


def main():
    if "--check" not in sys.argv[1:]:
        for name, text in wanted().items():
            os.makedirs(os.path.join(SIGNS, name), exist_ok=True)
            with open(os.path.join(SIGNS, name, "SKILL.md"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
    bad = stale()
    print("Out of date: " + ", ".join(bad) if bad else "All %d signposts are up to date." % len(wanted()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
