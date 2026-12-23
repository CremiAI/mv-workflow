"""Money gate: run ONE `cremi image|video` command under the project's credit cap. Every paid command in the workflow
goes through here (mv-render-cremi's cremi-submit.py checks the cap itself with the same rule). The hook
`.claude/hooks/block-uncapped-cremi.py` blocks `cremi image|video` typed directly.

  python3 -I .claude/skills/mv-make/scripts/cremi-spend.py <project> [--estimate N] [--id S01] [--asset NAME] \
      -- cremi [--json] image|video …

--asset NAME (sheets): on success, write the image URL, the -o file and `status: rendered` into assets/assets.json[NAME].

Order (exit ≠ 0 BEFORE the paid command):
  1. `<project>/project.json` has no `credit_cap` (a number > 0) ⇒ exit 3. No flag can replace the project file.
  2. Price: video ⇒ run the same command with `--quote` (0 credits) · image ⇒ live price from the `generate_image` tool
     description (`cremi tools`, 0 credits; the image CLI has no --quote — scripts/_live_prices.py) or `--estimate N`.
     No price ⇒ exit 5.
  3. spent (spend-log.jsonl) + price > cap ⇒ exit 4.
  4. Run the command and append one `spend-log.jsonl` line (credit = `Credits charged` when the CLI reports it,
     otherwise the estimate).

Pre-0.15 names still work and print a notice: the script name chi-cremi.py, the flag --uoc, and project folders with
du-an.json / tran_credit (upgraded in place before the cap is read).
"""
import json
import os
import re
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    from _cremi_argv import substitute_cremi  # noqa: E402 — Windows: cremi.cmd ⇒ call node + the package's JS
except ImportError:  # skill copied out of the repo
    def substitute_cremi(a):
        return list(a)
try:
    from _live_prices import image_price as live_image_price  # noqa: E402 — live prices; the repo keeps no price table
except ImportError:  # skill copied out of the repo ⇒ no image price, pass --estimate N
    def live_image_price(model, res, quality=None):
        return None
try:
    from _project_migration import migrate_if_needed  # noqa: E402 — pre-0.15 project folders
except ImportError:  # skill copied out of the repo: no upgrade of old project folders
    def migrate_if_needed(project_dir, stream=None):
        return []
try:
    from _legacy_names import translate_argv  # noqa: E402 — pre-0.15 flag names
except ImportError:  # skill copied out of the repo: old flag names are not accepted
    def translate_argv(argv, prog, subcommands=None, flags=None, stream=None):
        return list(argv)

LEGACY_FLAGS = {"--uoc": "--estimate"}


def flag_value(a, name, default=None):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def read_cap(project):
    p = os.path.join(project, "project.json")
    try:
        t = json.load(open(p, encoding="utf-8")).get("credit_cap")
    except (OSError, ValueError):
        return None
    return t if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 else None


def spent(project):
    """spend-log.jsonl (this gate) + credits.jsonl (the lyric-music-video package's own scripts, same project)."""
    total = 0
    for name, field in (("spend-log.jsonl", "credit"), ("credits.jsonl", "credits")):
        p = os.path.join(project, name)
        if os.path.exists(p):
            total += sum(json.loads(l).get(field, 0) or 0 for l in open(p, encoding="utf-8") if l.strip())
    return total


def command_kind(cmd):
    """Return 'image' | 'video' | None — the first subcommand that is not a global flag."""
    if not cmd or os.path.basename(cmd[0]) != "cremi":
        return None
    i = 1
    while i < len(cmd) and cmd[i].startswith("-"):
        i += 2 if cmd[i] in ("--api-key", "--server", "--site") else 1
    return cmd[i] if i < len(cmd) and cmd[i] in ("image", "video") else None


def image_price(cmd):
    return live_image_price(flag_value(cmd, "--model", "imagen-4-fast"), flag_value(cmd, "--resolution", "1K"),
                            flag_value(cmd, "--quality"))


def video_quote(cmd):
    q = list(cmd) + ([] if "--quote" in cmd else ["--quote"])
    if "--json" not in q:
        q.insert(1, "--json")
    p = subprocess.run(substitute_cremi(q), capture_output=True, text=True)
    m = re.search(r"Quote: (\d+) credits", p.stdout + p.stderr)
    return int(m.group(1)) if m else None


def main(argv):
    if "--" not in argv or argv.index("--") < 1:
        sys.exit(__doc__)
    head, cmd = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    head = translate_argv(head, "cremi-spend.py", flags=LEGACY_FLAGS)  # only before `--`: the cremi command stays as is
    project = head[0]
    kind = command_kind(cmd)
    if kind is None:
        print("only `cremi [flags] image|video …` is accepted after `--`", file=sys.stderr)
        return 2
    migrate_if_needed(project)
    cap = read_cap(project)
    if cap is None:
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project.py")
        try:
            here = os.path.relpath(here)
        except ValueError:  # Windows: another drive
            pass
        print(f"STOP: {project}/project.json has no credit_cap. Ask the user ONCE for a cap for the whole project, "
              f"record it with `python3 -I {here} cap {project} <credits>`, then run again. Nothing was run.",
              file=sys.stderr)
        return 3
    if "--quote" in cmd:  # a quote costs nothing: run it directly
        return subprocess.run(substitute_cremi(cmd)).returncode
    estimate = flag_value(head, "--estimate")
    price = int(estimate) if estimate else (video_quote(cmd) if kind == "video" else image_price(cmd))
    if price is None:
        print("STOP: no price (unknown model, the quote failed, or `cremi tools` could not be read) — pass "
              "--estimate N if you know the price. Nothing was spent.", file=sys.stderr)
        return 5
    already = spent(project)
    if already + price > cap:
        print(f"STOP: spent {already} + {price} > cap {cap} credits. Ask the user to raise the cap; never go over it.",
              file=sys.stderr)
        return 4
    print(f"[cremi-spend] ~{price} cr · spent {already}/{cap} · running cremi {kind} now "
          f"({'about a minute' if kind == 'image' else 'several minutes'}; output appears as it comes)", file=sys.stderr)
    sys.stderr.flush()
    code, out = run_streaming(substitute_cremi(cmd))
    if code == 0:
        m = re.search(r"Credits charged: (\d+)", out)
        rec = {"id": flag_value(head, "--id") or kind, "kind": "charge", "command": kind,
               "model": flag_value(cmd, "--model"), "credit": int(m.group(1)) if m else price, "estimate": price,
               "source": "cremi-spend"}
        url = result_url(out)
        if url:
            rec["url"] = url
        with open(os.path.join(project, "spend-log.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"[cremi-spend] {rec['credit']} cr · spent {already + rec['credit']}/{cap}", file=sys.stderr)
        asset = flag_value(head, "--asset")
        if asset:
            record_asset(project, asset, url, flag_value(cmd, "-o") or flag_value(cmd, "--output"))
    return code


def run_streaming(argv):
    """Run the paid command with its stdout shown line by line as it comes (a capture made the terminal sit silent for
    the whole render, then print in the wrong order — preview run 2026-12-22) and kept for the charge/URL parse.
    stderr goes straight to the terminal."""
    try:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)
    except OSError as exc:
        print(f"cannot run {argv[0]}: {exc}", file=sys.stderr)
        return 127, ""
    out = []
    for line in p.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        out.append(line)
    return p.wait(), "".join(out)


def result_url(out):
    """The media URL the CLI reports (`URL: …` in text mode, a url inside the --json payload), or None."""
    m = re.search(r"URL: (https://[^\s\"\\]+)", out) or re.search(r"\"url\":\s*\"(https://[^\"\\]+)\"", out)
    return m.group(1) if m else None


def record_asset(project, name, url, file):
    """--asset NAME: write the new sheet's url, file and `status: rendered` into assets/assets.json, so the scene-image
    builder can send it as the identity reference without a hand edit."""
    path = os.path.join(project, "assets", "assets.json")
    try:
        with open(path, encoding="utf-8") as f:
            assets = json.load(f)
    except (OSError, ValueError) as exc:
        print(f"[cremi-spend] could not update {path}: {exc}", file=sys.stderr)
        return
    if not isinstance(assets.get(name), dict) or not url:
        print(f"[cremi-spend] {name!r} not updated in assets.json ("
              f"{'no such asset' if not isinstance(assets.get(name), dict) else 'the CLI printed no URL'})"
              " — record its url by hand", file=sys.stderr)
        return
    assets[name].update({"url": url, "status": "rendered", **({"file": file} if file else {})})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(assets, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"[cremi-spend] assets.json: {name} url recorded, status rendered", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
