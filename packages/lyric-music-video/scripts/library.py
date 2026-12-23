#!/usr/bin/env python3
"""Asset library per idol: everything made for one AI idol, kept across MVs so good images and clips get reused.

  python3 library.py list <project_dir> [--json]       # at brief time: what already exists for this idol
  python3 library.py list --idol "Luna Vale" [--library DIR] [--json]
  python3 library.py save <project_dir>                 # copy this MV in (safe to re-run after every round)
  python3 library.py spend <project_dir> <credits> "<what>"   # log credits spent (images, moodboards, re-dos)

Where: project.json "library_dir" (default ~/Documents/Lyric Video Library), one folder per idol
("idol" in project.json, default = "artist"):

  <library>/<Idol>/index.json                 the idol's MVs: title, date, concept (locations, outfits, palette),
                                              shots (keyframe + clip + URL), credits used
  <library>/<Idol>/refs/                      character refs (from the project's refs/)
  <library>/<Idol>/mvs/<Title>/keyframes/     approved keyframes, local copy (the URL is kept too)
  <library>/<Idol>/mvs/<Title>/clips/         the clips
  <library>/<Idol>/mvs/<Title>/prompts.json   keyframe + motion prompt per shot
  <library>/<Idol>/mvs/<Title>/credits.jsonl  credits actually spent (make_clips.py logs clips, `spend` the rest)

Free: copies files and downloads keyframe images that are already public URLs. Never calls a paid API.
"""
import datetime, json, os, re, shutil, sys, urllib.request

DEFAULT_LIBRARY = "~/Documents/Lyric Video Library"
LEDGER = "credits.jsonl"


def safe(name):
    return re.sub(r"[^\w\- ]+", "", name).strip().replace(" ", "_") or "untitled"


def idol_dir(P=None, idol=None, library=None):
    lib = os.path.expanduser(library or (P or {}).get("library_dir") or DEFAULT_LIBRARY)
    return os.path.join(lib, safe(idol or P.get("idol") or P["artist"]))


def read_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def write_text(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def load_index(d):
    p = os.path.join(d, "index.json")
    return read_json(p) if os.path.exists(p) else {"idol": os.path.basename(d), "mvs": []}


def clip_path(s):                                     # same rule as make_clips.py / render.py
    if s.get("clip"):
        return s["clip"]
    v = s.get("version", 1)
    return f"clips/{s['n']:02d}_{s['name']}{'_v%d' % v if v > 1 else ''}.mp4"


def fetch(url, dest):
    """Download a public URL (or copy a local path) to dest. True on success."""
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.exists(url):
            shutil.copy2(url, dest); return True
        req = urllib.request.Request(url, headers={"User-Agent": "lyric-music-video"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dest + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(dest + ".part", dest); return True
    except Exception as e:
        print(f"  ! could not fetch {url[:80]}: {e}"); return False


def ledger(proj="."):
    p = os.path.join(proj, LEDGER)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def spend(proj, credits, what, task=None):
    row = {"t": datetime.datetime.now().isoformat(timespec="seconds"), "credits": credits, "what": what}
    if task:
        row["task"] = task
    with open(os.path.join(proj, LEDGER), "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def save(proj):
    os.chdir(proj)
    P = read_json("project.json")
    d = idol_dir(P); mv_rel = f"mvs/{safe(P['title'])}"; mv = os.path.join(d, mv_rel)
    for sub in ("refs", f"{mv_rel}/keyframes", f"{mv_rel}/clips"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    refs = []
    for f in sorted(os.listdir("refs")) if os.path.isdir("refs") else []:
        if os.path.isfile(f"refs/{f}") and not f.startswith("."):
            dst = os.path.join(d, "refs", f)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(f"refs/{f}"):
                shutil.copy2(f"refs/{f}", dst)
            refs.append(f)
    shots, prompts = [], []
    for s in P.get("shots", []):
        stem = os.path.splitext(os.path.basename(clip_path(s)))[0]
        row = {"n": s["n"], "name": s["name"], "section": s.get("section", ""), "image_url": s.get("image_url"),
               "keyframe": None, "clip": None}
        url = s.get("image_url")
        if url:
            ext = os.path.splitext(url.split("?")[0])[1].lower() or ".png"
            rel = f"{mv_rel}/keyframes/{stem}{ext if len(ext) <= 5 else '.png'}"
            local = [f for f in (s.get("keyframe_file"), f"build/keyframes/{stem}{ext}") if f and os.path.exists(f)]
            src = local[0] if local else url          # a local copy (critique sheet download) saves a download
            if os.path.exists(os.path.join(d, rel)) or fetch(src, os.path.join(d, rel)):
                row["keyframe"] = rel
        if os.path.exists(clip_path(s)):
            rel = f"{mv_rel}/clips/{os.path.basename(clip_path(s))}"
            dst = os.path.join(d, rel)
            if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(clip_path(s)):
                shutil.copy2(clip_path(s), dst)
            row["clip"] = rel
        shots.append(row)
        prompts.append({"n": s["n"], "name": s["name"], "prompt": s.get("prompt"), "motion": s.get("motion")})
    write_json(os.path.join(mv, "prompts.json"), {"video_suffix": P.get("video", {}).get("prompt_suffix"), "shots": prompts})
    rows = ledger()
    if rows:
        shutil.copy2(LEDGER, os.path.join(mv, LEDGER))
    idx = load_index(d)
    old = next((m for m in idx["mvs"] if m.get("folder") == mv_rel), None)
    entry = {"title": P["title"], "folder": mv_rel, "project": os.getcwd(), "output_name": P.get("output_name"),
             "first_saved": (old or {}).get("first_saved") or datetime.date.today().isoformat(),
             "saved": datetime.datetime.now().isoformat(timespec="seconds"),
             "concept": P.get("concept"), "refs": refs, "shots": shots,
             "credits": {"total": sum(r.get("credits", 0) for r in rows), "items": len(rows)}}
    idx["mvs"] = [m for m in idx["mvs"] if m.get("folder") != mv_rel] + [entry]
    idx["idol"] = P.get("idol") or P["artist"]
    write_json(os.path.join(d, "index.json"), idx)
    k = sum(1 for s in shots if s["keyframe"]); c = sum(1 for s in shots if s["clip"])
    print(f"saved to {mv}: {k} keyframes, {c} clips, {len(refs)} refs, {entry['credits']['total']} credits logged")


def show(d, as_json=False):
    idx = load_index(d)
    if as_json:
        print(json.dumps(idx, indent=1, ensure_ascii=False)); return
    if not idx["mvs"]:
        print(f"No library yet for this idol ({d}). This will be the first MV; it is saved there at the end."); return
    refs = sorted(os.listdir(os.path.join(d, "refs"))) if os.path.isdir(os.path.join(d, "refs")) else []
    print(f"Library {d}: {len(idx['mvs'])} MV(s), {len(refs)} ref(s){': ' + ', '.join(refs) if refs else ''}")
    for m in sorted(idx["mvs"], key=lambda m: m.get("first_saved", "")):
        c = m.get("concept") or {}
        k = sum(1 for s in m["shots"] if s.get("keyframe")); n = sum(1 for s in m["shots"] if s.get("clip"))
        print(f"\n{m.get('first_saved')}  {m['title']}" + (f'  · concept "{c["name"]}"' if c.get("name") else "")
              + f"  · {k} keyframes, {n} clips, {m.get('credits', {}).get('total', 0)} credits")
        for key in ("locations", "outfits", "palette"):
            if c.get(key):
                print(f"   {key}: {', '.join(c[key])}")
        for s in m["shots"]:
            print(f"   #{s['n']:02d} {s.get('section', ''):<13} {s['name']:<24} "
                  f"{'keyframe' if s.get('keyframe') else '-':<8} {'clip' if s.get('clip') else '-':<4} {s.get('image_url') or ''}")
    print("\nReuse: put an approved image_url on a new shot (no image credits); copy a clip into clips/ under the "
          "new shot's file name (no video credits). Files are under the library folder above.")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env  # noqa: E402  (v2.1: run inside the skill's env made by setup.py)
    _env.ensure()
    a = sys.argv[1:]
    if not a or a[0] not in ("list", "save", "spend"):
        print(__doc__); sys.exit(1)
    if a[0] == "list":
        if "--idol" in a:
            d = idol_dir(idol=a[a.index("--idol") + 1], library=a[a.index("--library") + 1] if "--library" in a else None)
        else:
            d = idol_dir(read_json(os.path.join(a[1], "project.json")))
        show(d, "--json" in a)
    elif a[0] == "save":
        save(os.path.abspath(a[1]))
    else:
        spend(os.path.abspath(a[1]), float(a[2]) if "." in a[2] else int(a[2]), " ".join(a[3:]) or "credits")
        print(f"logged {a[2]} credits: {' '.join(a[3:])} (total {sum(r['credits'] for r in ledger(a[1]))})")
