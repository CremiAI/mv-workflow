"""Lint the repo's skills ($0, read-only) — "never trigger outside this workflow" rule + the AGENTS.md index.

  python3 -I scripts/lint-skills.py            # check .claude/skills/*/SKILL.md of this repo
  python3 -I scripts/lint-skills.py <folder>   # check another skills folder (used by the tests)

Every skill needs: frontmatter `name` equal to its folder name · a `description` that STARTS with the gate sentence
`GATE` (so an agent does not load the skill while you work in a different workflow) · the `REPO_CHECK` paragraph in
its body (a copy installed outside a clone — `npx skills add`, a plugin, a global copy — has no money hook and no repo
scripts, so it must stop) · an `## Example` section (what the user says, what they get) · a `` `<name>` `` line in AGENTS.md at the repo root (Codex reads that table). Anything missing => one line per error, exit 1. Clean => exit 0.
"""
import glob
import os
import re
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "Use only when working in the cremi-mv-workflow repo"
REPO_CHECK = "> **Repo check first.**"
EXAMPLE = re.compile(r"^## Example$", re.M)


def read_frontmatter(path):
    """{key: value} of the leading `---` frontmatter block (single-line values)."""
    with open(path, encoding="utf-8") as f:
        s = f.read()
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    if not m:
        return None
    return dict(re.findall(r"^([A-Za-z_-]+):\s*(.*)$", m.group(1), re.M))


def lint(skills_dir, agents_md):
    errors = []
    try:
        with open(agents_md, encoding="utf-8") as f:
            agents = f.read()
    except OSError:
        agents = None
        errors.append(f"missing {agents_md}")
    files = sorted(glob.glob(os.path.join(skills_dir, "*", "SKILL.md")))
    texts = {}
    for f in files:
        with open(f, encoding="utf-8") as fh:
            texts[f] = fh.read()
    if not files:
        errors.append(f"no skill in {skills_dir}")
    for f in files:
        name = os.path.basename(os.path.dirname(f))
        head = read_frontmatter(f)
        if head is None:
            errors.append(f"{name}: missing --- frontmatter")
            continue
        if head.get("name") != name:
            errors.append(f"{name}: name '{head.get('name')}' != folder name")
        if not (head.get("description") or "").startswith(GATE):
            errors.append(f"{name}: description does not start with the gate sentence '{GATE}…'")
        if REPO_CHECK not in texts[f]:
            errors.append(f"{name}: body has no '{REPO_CHECK}' paragraph (copy it from another skill)")
        if not EXAMPLE.search(texts[f]):
            errors.append(f"{name}: body has no '## Example' section (what the user says, what they get)")
        if agents is not None and f"`{name}`" not in agents:
            errors.append(f"{name}: not listed in AGENTS.md")
    return errors, len(files)


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, ".claude", "skills")
    agents = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(d))), "AGENTS.md")
    errors, n = lint(d, agents)
    for x in errors:
        print("ERROR", x)
    print(f"{n} skills · {len(errors)} errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
