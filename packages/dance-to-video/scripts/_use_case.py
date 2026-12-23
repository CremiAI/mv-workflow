"""Route the 4 use cases (README §4 use cases): do you have music / choreography / a character yet ⇒ which extra
branch to take, then which step of stages ③④ comes next. Standard library, tested. Detects files in mv/<slug>/; the
user's answers override the file detection.
"""
import glob
import json
import os

BRANCHES = {
    2: "NO MUSIC → make it on Suno with your own account (references/suno-music.md), save it to mv/<slug>/audio/",
    3: "NO CHOREOGRAPHY → pick + join from the library (pick-choreo.py) — or film it yourself, then sync.py",
    4: "NO CHARACTER → suggestion + sheet from a dance template (suggest-character.py), draw the sheet with mv-character-sheet",
}


def detect(project):
    """Detect files: {music, song, choreo (library|self-filmed|None), character, character_approved, dance_look, blocks,
    previs, ref, quote, jobs, cap, clips_downloaded, qa, edl}."""
    dance_dir = os.path.join(project, "dance")
    audio = [p for p in glob.glob(os.path.join(project, "audio", "*"))
             if p.lower().endswith((".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"))]
    choreo = "library" if os.path.exists(os.path.join(dance_dir, "choreo.json")) else \
        "self-filmed" if glob.glob(os.path.join(dance_dir, "*.synced.depth.mp4")) or glob.glob(os.path.join(dance_dir, "self-filmed*")) \
        else None
    has_char = char_approved = has_look = False
    try:
        with open(os.path.join(project, "assets", "assets.json"), encoding="utf-8") as f:
            a = {k: v for k, v in json.load(f).items() if not k.startswith("_") and isinstance(v, dict)}
        has_char = any(v.get("kind") == "character" for v in a.values())
        char_approved = any(v.get("kind") == "character" and v.get("status") == "approved" for v in a.values())
        has_look = any(v.get("kind") == "wardrobe" and k.endswith("dance look") for k, v in a.items())
    except (OSError, ValueError, AttributeError):
        pass
    jobs, downloaded = _jobs_downloaded(project)
    return {"music": bool(audio), "song": os.path.exists(os.path.join(project, "song.json")), "choreo": choreo,
            "character": has_char, "character_approved": char_approved, "dance_look": has_look,
            "blocks": os.path.exists(os.path.join(dance_dir, "blocks.json")),
            "previs": bool(glob.glob(os.path.join(dance_dir, "previs", "*.previs.mp4"))),
            "ref": bool(glob.glob(os.path.join(dance_dir, "ref", "*.mp4"))),
            "quote": os.path.exists(os.path.join(dance_dir, "cost-table.md")),
            "jobs": jobs, "cap": _has_cap(project), "clips_downloaded": downloaded,
            "qa": os.path.exists(os.path.join(dance_dir, "qa", "dance.md")),
            "edl": os.path.exists(os.path.join(project, "edit", "edl.json"))}


def _has_cap(project):
    try:
        with open(os.path.join(project, "project.json"), encoding="utf-8") as f:
            t = json.load(f).get("credit_cap")
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0


def _jobs_downloaded(project):
    """(number of dance jobs in dance/jobs.jsonl, number of jobs whose clip is downloaded — cremi-submit.py's
    manifest.jsonl)."""
    def read_rows(p):
        try:
            with open(p, encoding="utf-8") as f:
                return [json.loads(x) for x in f if x.strip()]
        except (OSError, ValueError):
            return []
    ids = {j.get("id") for j in read_rows(os.path.join(project, "dance", "jobs.jsonl"))}
    st = {}
    for r in read_rows(os.path.join(project, "manifest.jsonl")):
        if r.get("status"):
            st[r.get("id")] = r["status"]
    return len(ids), sum(1 for i in ids if st.get(i) == "downloaded")


def use_case(has_music, has_choreo, has_character):
    """(main use case number, [extra branches in the order to do them]). All three present ⇒ (1, []). Several
    missing ⇒ music first (choreography is picked to fit the music), then choreography, then the character (suggested
    from the music + choreography style)."""
    missing = [n for n, have in ((2, has_music), (3, has_choreo), (4, has_character)) if not have]
    return (missing[0] if missing else 1), missing


def next_steps(state, slug):
    """List of remaining tasks (text + command) for the detected state."""
    S, d = "$S", f"mv/{slug}"
    out = []
    if not state["music"]:
        out.append(f"music: {BRANCHES[2]}")
    elif not state["song"]:
        out.append(f"song analysis: mv-song-analysis → {d}/song.json (heard BPM: confirm by ear)")
    if not state["choreo"]:
        out.append(f"choreography: python3 -I {S}/dance-script.py {d} (prints the phrases needed) → {S}/pick-choreo.py … "
                   f"--type depth and --type pose; ★ listen-count.py watch <id> to confirm the BPM of the entry used")
    if not state["character"]:
        out.append(f"character: python3 -I {S}/suggest-character.py {d}")
    elif not state["character_approved"]:
        out.append(f"character: sheet not 'approved' yet — draw + approve: cd {d} && bash assets/sheet-commands.sh "
                   "(mv-character-sheet, through cremi-spend.py, project cap). To adjust outfit / makeup first: python3 -I "
                   f"{S}/suggest-character.py {d} --from <key> --outfit … --makeup …")
    elif not state.get("dance_look"):
        out.append(f"(optional) adjust outfit / makeup for the dance scenes: python3 -I {S}/suggest-character.py {d} "
                   "--from <key> --outfit …")
    if state["song"] and state["choreo"]:
        if not state["blocks"]:
            out.append(f"script: python3 -I {S}/dance-script.py {d} [--sing verse] ★ approve shot-plan.md")
        elif not state["previs"]:
            out.append(f"previs: python3 -I {S}/previs.py {d} ★ watch the previs")
        elif not state["ref"]:
            out.append(f"compose refs: python3 -I {S}/compose-ref.py {d}")
        elif not state["quote"]:
            out.append(f"cost table: python3 -I {S}/cost-table.py {d} ★ you approve the price")
        else:
            out += _gen_steps(state, S, d)
    return out


def _gen_steps(state, S, d):
    """Stages ⑤⑥ + edit: dry run → cap → submit → QA → join → export."""
    if not state.get("jobs"):
        return [f"gen DRY RUN: python3 -I {S}/generate-blocks.py {d} [--ab] → ★ you approve the TOTAL cost table "
                "(dance/dry-run.md) + the A/B plan (dance/ab-plan.md)"]
    if not state.get("cap"):
        return [f"cap: ask the user ONCE → python3 -I .claude/skills/mv-make/scripts/project.py cap {d} <credit>"]
    if state.get("clips_downloaded", 0) < state["jobs"]:
        return [f"gen: python3 -I {S}/generate-blocks.py {d} … --submit --yes (money gate) → python3 -I "
                f".claude/skills/mv-render-cremi/scripts/cremi-submit.py poll {d} --jobs dance/jobs.jsonl --wait "
                f"({state.get('clips_downloaded', 0)}/{state['jobs']} clips downloaded)"]
    if not state.get("qa"):
        return [f"QA: python3 -I {S}/dance-qa.py {d} --blind ★ read dance/qa/dance.md + score the blind versions"]
    if not state.get("edl"):
        return [f"join blocks: python3 -I {S}/join-blocks.py {d} [--sing 1=clips/S01.mp4] --run "
                "(singing clips: mv-video-prompt H3)"]
    return [f"export: python3 -I .claude/skills/mv-edit/scripts/assemble-mv.py export {d}/edit/assembled.mp4 {d}/edit/mv.mp4"]
