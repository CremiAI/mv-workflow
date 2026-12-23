"""Read a dance project: dance/blocks.json (written by dance-script.py), the song's music file, pick blocks by number.
Standard library only."""
import glob
import json
import os

AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg")


def read_script(project):
    p = os.path.join(project, "dance", "blocks.json")
    if not os.path.exists(p):
        raise SystemExit(f"{p} does not exist yet — run dance-script.py {project} first")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def music_file(project, explicit=None):
    """Music file: --music > song.json source.file (relative to the repo root or the project) > the project's audio/."""
    if explicit:
        return explicit
    try:
        with open(os.path.join(project, "song.json"), encoding="utf-8") as f:
            src = (json.load(f).get("source") or {}).get("file")
    except (OSError, ValueError):
        src = None
    for p in ([src, os.path.join(project, src)] if src else []):
        if p and os.path.exists(p):
            return p
    for p in sorted(glob.glob(os.path.join(project, "audio", "*"))):
        if p.lower().endswith(AUDIO_EXTS):
            return p
    return None


def pick_blocks(script, spec="", kind="dance"):
    """list "1,3" ⇒ blocks 1 and 3 (must be of that kind); empty ⇒ every block of that kind."""
    wanted = {int(x) for x in spec.split(",") if x.strip()}
    out = [k for k in script["blocks"] if k["kind"] == kind and (not wanted or k["i"] in wanted)]
    if wanted and len(out) != len(wanted):
        raise SystemExit(f"block {sorted(wanted - {k['i'] for k in out})} does not exist or is not a {kind} block")
    return out


def folder(project, *parts):
    p = os.path.join(project, "dance", *parts)
    os.makedirs(p, exist_ok=True)
    return p
