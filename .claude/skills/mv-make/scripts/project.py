"""MV project folder: create the skeleton, set the credit cap, show which step the project is at. $0, reads and writes
only files inside the project.

  python3 -I project.py create mv/<slug> --song <audio file> [--template A|B] [--type no_lipsync]
  python3 -I project.py cap    mv/<slug> <credit> [--note "approved by <who>, 2026-11-25 14:05"]   # only after you approve
  python3 -I project.py status mv/<slug>
  python3 -I project.py source <file.mp4>     # which branch / version / commit an exported file was made from

`status` reads the files each skill leaves behind (references/project-folder.md) and prints the steps done, the next
step, where a person must approve, and credits spent against the cap (sum of `spend-log.jsonl`). It warns when every
clip is in but nothing was exported (MQ1-30: more than half of the projects that paid for renders never exported).

Provenance (branch `main`, a release branch or a personal branch): `create` writes a `workflow: {branch, version, commit,
dirty}` block; `create`, `cap` and mv-edit's export step append a `workflow_log` entry (with a timestamp, because the
branch can change midway); `status` prints the branch + version, warns when the current branch differs from the one at
creation, and appends a log entry when the source changed since the last entry. ZIP copy / no git ⇒ `branch: "zip"`,
no crash.

Pre-0.15 names still work and print a notice: the script name du-an.py, the subcommands tao/tran/xem/nguon, the flags
--bai/--khuon/--loai/--ghi-chu, and project folders with du-an.json (upgraded in place once).
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    import _workflow_source as ws  # noqa: E402
except ImportError:  # skill copied out of the repo: source unknown, still runs
    ws = None
try:
    from _project_migration import migrate_if_needed  # noqa: E402 — pre-0.15 project folders
except ImportError:  # skill copied out of the repo: no upgrade of old project folders
    def migrate_if_needed(project_dir, stream=None):
        return []
try:
    from _legacy_names import translate_argv  # noqa: E402 — pre-0.15 subcommand and flag names
except ImportError:  # skill copied out of the repo: old names are not accepted
    def translate_argv(argv, prog, subcommands=None, flags=None, stream=None):
        return list(argv)

LEGACY_SUBCOMMANDS = {"tao": "create", "tran": "cap", "xem": "status", "nguon": "source"}
LEGACY_FLAGS = {"--bai": "--song", "--khuon": "--template", "--loai": "--type", "--ghi-chu": "--note"}
# qa/publish-gate.md (written by mv-clip-qa publish-gate.py): any of these words ⇒ the gate is not passed yet.
# The last two are the same words in gate files written before 0.15 (the migration does not rewrite .md files).
GATE_NOT_PASSED = ("FAIL", "not measured", "TRƯỢT", "chưa đo")


def current_source():
    return ws.source_info() if ws else {"branch": None, "version": None, "commit": None, "dirty": None}


def add_log(d, step, info):
    d.setdefault("workflow_log", []).append(ws.log_entry(step, info) if ws else {"step": step, **info})


def read_json(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def read_jsonl(p):
    try:
        return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    except (OSError, ValueError):
        return []


def create(o):
    D = o.project
    for sub in ("audio", "assets", "concept", "prompts/image", "prompts/video", "frames", "clips", "qa", "edit"):
        os.makedirs(os.path.join(D, sub), exist_ok=True)
    if o.song:
        dst = os.path.join(D, "audio", os.path.basename(os.path.normpath(D)) + os.path.splitext(o.song)[1])
        if not os.path.exists(dst):
            shutil.copy2(o.song, dst)
    p = os.path.join(D, "project.json")
    if not os.path.exists(p):
        info = current_source()
        d = {"slug": os.path.basename(os.path.normpath(D)), "template": o.template, "mv_type": o.mv_type,
             "credit_cap": None, "cap_history": [], "created_at": datetime.datetime.now().isoformat(timespec="minutes"),
             "workflow": info}
        add_log(d, "create", info)
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"source: branch {info['branch']} · version {info['version']} · commit {info['commit']}"
              + (" · uncommitted changes" if info.get("dirty") else ""))
    print("created", D, "— write brief.md, then run mv-song-analysis")


def set_cap(o):
    p = os.path.join(o.project, "project.json")
    d = read_json(p, {})
    if not d:  # no project.json yet (e.g. a copied example): start one with the same fields `create` writes
        info = current_source()
        d = {"slug": os.path.basename(os.path.normpath(o.project)), "credit_cap": None,
             "created_at": datetime.datetime.now().isoformat(timespec="minutes"), "workflow": info}
        add_log(d, "create", info)
        os.makedirs(o.project, exist_ok=True)
        print(f"created {p}")
    d.setdefault("cap_history", []).append({"at": datetime.datetime.now().isoformat(timespec="minutes"),
                                            "old": d.get("credit_cap"), "new": o.credit, "note": o.note})
    d["credit_cap"] = o.credit
    add_log(d, "cap", current_source())
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lo, hi = o.credit * 0.0125, o.credit * 0.016  # $/credit at the customer top-up price (2026-11)
    print(f"credit cap = {o.credit} credits (≈ ${lo:.{0 if hi >= 100 else 2}f}–{hi:.{0 if hi >= 100 else 2}f})")


def status(o):
    D = o.project
    f = lambda *a: os.path.join(D, *a)  # noqa: E731
    data = read_json(f("project.json"), {})
    sb = read_json(f("storyboard.json"), {}) or {}
    sc = sb.get("scenes", [])
    ids = [s["id"] for s in sc]
    song = read_json(f("song.json"), {}) or {}
    assets = {k: v for k, v in (read_json(f("assets", "assets.json"), {}) or {}).items() if isinstance(v, dict)}
    vjobs = {x.get("scene") or x.get("id") for x in read_jsonl(f("prompts", "video", "jobs.jsonl"))}
    clips = {os.path.basename(c)[:-4] for c in glob.glob(f("clips", "*.mp4")) if not re.search(r"\.a\d+\.mp4$", c)}
    approvals = open(f("qa", "approvals.md"), encoding="utf-8").read() if os.path.exists(f("qa", "approvals.md")) else ""
    undecided = len(re.findall(r"^\| S\d+ \|[^|]*\|[^|]*\|[^|]*\|\s*\|", approvals, re.M))
    gate = open(f("qa", "publish-gate.md"), encoding="utf-8").read() if os.path.exists(f("qa", "publish-gate.md")) else ""
    end_ms = sc[-1]["audio_end_ms"] if sc else 0
    dur_ms = int(song.get("duration_ms") or song.get("duration_s", 0) * 1000 or 0)
    steps = [
        ("1 mv-song-analysis", os.path.exists(f("song.json")), "song.json"),
        ("2 mv-concept", os.path.exists(f("concept.md")), "★ you pick 1 of 3 concepts, approve the concept image"),
        ("3–4 sheets", bool(assets) and all(v.get("url") for v in assets.values() if v.get("kind") == "character"),
         "★ you approve faces, clothes, pets, props against the concept image"),
        ("5 mv-storyboard", bool(sc) and (not dur_ms or abs(end_ms - dur_ms) < 100),
         f"{len(sc)} scenes, ends {end_ms / 1000:.1f} s / song {dur_ms / 1000:.1f} s · ★ you review each chapter"),
        ("6 mv-image-prompt", bool(sc) and all((s.get("image") or {}).get("url") or (s.get("image") or {}).get("file")
                                               for s in sc), "★ you approve the scene images (clips follow the images)"),
        ("7 mv-video-prompt", bool(ids) and set(ids) <= vjobs, f"{len(vjobs & set(ids))}/{len(ids)} scenes have a job"),
        ("8 mv-render-cremi", bool(ids) and set(ids) <= clips, f"{len(clips & set(ids))}/{len(ids)} clips"),
        ("9 mv-clip-qa triage", bool(approvals) and undecided == 0, f"{undecided} clips undecided · ★ you drop / redo"),
        ("10 mv-edit", os.path.exists(f("edit", "mv.mp4")), "edit/mv.mp4 · ★ title card, Shorts segment"),
        ("11 publish gate", bool(gate) and not any(w in gate for w in GATE_NOT_PASSED),
         "qa/publish-gate.md + blind comparison with 5 people"),
    ]
    if not steps[1][1] and steps[3][1]:  # a storyboard written without concept.md (e.g. examples/): concept is skipped
        steps[1] = ("2 mv-concept", None, "skipped — no concept.md, the storyboard was written without one")
    nxt = next((s for s in steps if s[1] is False), None)
    print_source(f("project.json"), data, "status after " + next((s[0] for s in reversed(steps) if s[1]), "create"))
    for name, ok, note in steps:
        print(f"{'✓' if ok else '–' if ok is None else '·'} {name:20} {note}")
    total = sum(x.get("credit", 0) for x in read_jsonl(f("spend-log.jsonl")))
    cap = data.get("credit_cap")
    print(f"\nCredits: spent {total} cr / cap "
          f"{cap if cap is not None else 'NOT SET — ask the user once before the first paid step'}")
    if ids and set(ids) <= clips and not os.path.exists(f("edit", "mv.mp4")):
        print("! Every clip is in but the MV is not exported — export before optimizing further (MQ1-30)")
    print("Next step:", nxt[0] if nxt else "done — waiting for your decision to publish")


def print_source(p, data, step):
    """Print branch/version, warn on a branch change, append a log entry when the source differs from the last one
    (writes nothing when it did not change)."""
    now, origin = current_source(), data.get("workflow")
    line = f"Workflow: branch {now['branch']} · version {now['version']} · commit {now['commit']}"
    print(line + (" · uncommitted changes" if now.get("dirty") else ""))
    if not origin:
        print("  (project.json has no record of the workflow version it was made with — made by hand or by an old"
              " version)")
    else:
        if origin.get("branch") != now["branch"]:
            print(f"! Branch changed: project created on `{origin.get('branch')}`, now on `{now['branch']}` — later"
                  " steps follow a different version of the skills; go back with `git switch "
                  + str(origin.get("branch")) + "` if that was not intended")
        if origin.get("version") != now["version"]:
            print(f"  version at creation {origin.get('version')} → now {now['version']}")
    last = (data.get("workflow_log") or [{}])[-1]
    # empty data = file missing or broken: do not overwrite it
    if data and any(last.get(k) != now.get(k) for k in ("branch", "version", "commit", "dirty")):
        add_log(data, step, now)
        try:
            json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except OSError:
            pass
    print()


def source_of_file(o):
    """Read back the comment metadata of an mp4 (written by mv-edit's export steps)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of",
                            "default=nw=1:nk=1", o.file], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        sys.exit(f"could not run ffprobe: {e}")
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr.strip()[:200]}")
    s = r.stdout.strip()
    info = ws.parse_source_string(s) if ws else None
    if not info:
        print(f"{o.file}: carries no workflow source (comment: {s or 'empty'})")
        sys.exit(1)
    if o.json:
        print(json.dumps(info, ensure_ascii=False))
        return
    print(f"{o.file}\n  branch  {info['branch']}\n  version {info['version']}\n  commit  {info['commit']}"
          + ("\n  uncommitted changes at export" if info.get("dirty") else ""))


def main(argv):
    argv = translate_argv(argv, "project.py", subcommands=LEGACY_SUBCOMMANDS, flags=LEGACY_FLAGS)
    parser = argparse.ArgumentParser(prog="project.py", description="MV project folder: create, cap, status, source.")
    sp = parser.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("create", help="create the project skeleton and project.json")
    a.add_argument("project", help="project folder, mv/<slug>")
    a.add_argument("--song", help="audio file, copied to audio/<slug>.<ext>")
    a.add_argument("--template", default="A", help="A (cinematic, many scenes) or B (lyric video, one camera move)")
    a.add_argument("--type", dest="mv_type", default="no_lipsync", help="MV type (default no_lipsync)")
    b = sp.add_parser("cap", help="set the credit cap for the whole project (only after the user approves)")
    b.add_argument("project")
    b.add_argument("credit", type=int)
    b.add_argument("--note", default="", help="who approved it and when")
    c = sp.add_parser("status", help="steps done, next step, credits spent against the cap")
    c.add_argument("project")
    n = sp.add_parser("source", help="which branch / version / commit an exported mp4 was made from")
    n.add_argument("file")
    n.add_argument("--json", action="store_true")
    o = parser.parse_args(argv)
    if o.cmd in ("cap", "status") and not os.path.isdir(o.project):
        sys.exit("project folder not found")
    if o.cmd == "source" and not os.path.isfile(o.file):
        sys.exit("file not found: " + o.file)
    if o.cmd != "source":
        migrate_if_needed(o.project)  # pre-0.15 folder (du-an.json, tran_credit, ...) ⇒ English names, once
    {"create": create, "cap": set_cap, "status": status, "source": source_of_file}[o.cmd](o)


if __name__ == "__main__":
    main(sys.argv[1:])
