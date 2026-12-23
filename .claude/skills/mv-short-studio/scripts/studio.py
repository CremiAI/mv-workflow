#!/usr/bin/env python3
"""Short-video shortcut path — STUDIO preset: a character sitting and lip-syncing in a recording studio, vertical 9:16.

  python3 -I studio.py create    mv/<slug> --song <audio> --from 45 --to 75 --name Mai --character "<English description>"
                                    [--room "<room description>"] [--models a,b,c]                 # $0
  python3 -I studio.py upload    mv/<slug>             # song slices + existing images -> URL (free)
  python3 -I studio.py quote     mv/<slug> [--no-quote]   # prompts + jobs.jsonl + quote.md (cremi --quote, 0 cr)
  python3 -I studio.py images    mv/<slug>             # 2 images through the cremi-spend.py cap gate (COSTS CREDITS, ~28 cr)
  python3 -I studio.py submit    mv/<slug> --model M [--only L01] --yes   # clips through cremi-submit.py (COSTS CREDITS)
  python3 -I studio.py assemble  mv/<slug> --model M   # join slices + lay the original song under -> edit/<model>.mp4 ($0)

Only a thin orchestration layer: the project folder and the cap come from mv-make/project.py, the video prompt from
mv-video-prompt/build-video-prompts.py (lip-sync rules), submit/poll/spend log from mv-render-cremi/cremi-submit.py.
Every command that costs credits goes through the cap gate: no `credit_cap` yet => exit != 0 BEFORE the first cremi
command.
"""
import argparse
import json
import os
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
sys.path.append(os.path.join(SKILLS, "..", "..", "scripts"))
import _studio_templates as M  # noqa: E402
try:
    from _cremi_argv import substitute_cremi  # noqa: E402 — Windows: cremi.cmd => call node + the package JS
    from _live_prices import image_price  # noqa: E402 — live image price (the image CLI has no --quote yet)
except ImportError:  # skill copied out of the repo
    def substitute_cremi(a):
        return list(a)

    def image_price(*_a, **_k):
        return None
try:
    from _project_migration import migrate_if_needed  # noqa: E402 — pre-0.15 studio folders (phong-thu.json, ...)
except ImportError:
    def migrate_if_needed(project_dir, stream=None):
        return []

PY = sys.executable
PROJECT_PY = os.path.join(SKILLS, "mv-make", "scripts", "project.py")
SPEND_PY = os.path.join(SKILLS, "mv-make", "scripts", "cremi-spend.py")
SUBMIT_PY = os.path.join(SKILLS, "mv-render-cremi", "scripts", "cremi-submit.py")
BUILD_PY = os.path.join(SKILLS, "mv-video-prompt", "scripts", "build-video-prompts.py")
USD_PER_CREDIT = (0.0125, 0.016)
CONFIG = "studio.json"
CHARACTER_PNG, STUDIO_PNG = "frames/character.png", "frames/studio.png"


def p(d, *a):
    return os.path.join(d, *a)


def read_json(f, default=None):
    try:
        with open(f, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(f, d):
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)


def cfg_of(d):
    migrate_if_needed(d)
    c = read_json(p(d, CONFIG))
    if not c:
        sys.exit(f"{d} has no {CONFIG} — run `studio.py create` first")
    return c


def ffmpeg(*a):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed: {r.stderr.strip()[-300:]}")


def create(o):
    d = o.project_dir
    try:
        edges = M.split_slices(o.from_s, o.to_s)
    except ValueError as e:
        sys.exit(f"STOP: {e}")
    subprocess.run([PY, "-I", PROJECT_PY, "create", d, "--song", o.song], check=True)
    os.makedirs(p(d, "clips", "audio"), exist_ok=True)
    section = p(d, "clips", "audio", "section.wav")  # the selected section, 48 kHz — source of every slice and of the assembly
    ffmpeg("-ss", f"{o.from_s:.3f}", "-t", f"{o.to_s - o.from_s:.3f}", "-i", o.song, "-ar", str(M.SR), "-ac", "2",
           "-c:a", "pcm_s16le", section)
    slices = []
    for i, (a, b, sa, sb) in enumerate(edges, 1):
        sid = f"L{i:02d}"
        f = p("clips", "audio", f"{sid}.wav")
        ffmpeg("-i", section, "-af", f"atrim=start_sample={sa}:end_sample={sb},asetpts=N/SR/TB", "-c:a", "pcm_s16le", p(d, f))
        slices.append({"id": sid, "start_s": round(a, 4), "end_s": round(b, 4), "samples": sb - sa, "file": f})
    models = o.models.split(",") if o.models else M.DEFAULT_MODELS
    cfg = {"preset": "studio", "song": os.path.basename(o.song), "from_s": o.from_s, "to_s": o.to_s, "name": o.name,
           "character": o.character, "room": o.room or M.DEFAULT_ROOM, "models": models, "slices": slices}
    write_json(p(d, CONFIG), cfg)
    os.makedirs(p(d, "prompts", "image"), exist_ok=True)
    for name, txt in (("character", M.character_prompt(o.name, o.character)), ("studio", M.studio_prompt(o.name, cfg["room"]))):
        with open(p(d, "prompts", "image", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
    build_board(d, cfg)
    print(f"{len(slices)} slices: " + ", ".join(f"{x['id']} {x['end_s'] - x['start_s']:.3f} s" for x in slices))
    print(f"total {sum(x['samples'] for x in slices) / M.SR:.4f} s = selected section {o.to_s - o.from_s:.4f} s · "
          f"models: {', '.join(models)}")
    print("Next: upload -> quote (0 credits). Generating images/clips needs a cap: project.py cap " + d + " <credit>")


def build_board(d, cfg):
    cache = read_json(p(d, "prompts", "upload-cache.json"), {})
    board, assets = M.board_and_assets(cfg, cache.get(CHARACTER_PNG, ""), cache.get(STUDIO_PNG, ""))
    write_json(p(d, "storyboard.json"), board)
    os.makedirs(p(d, "assets"), exist_ok=True)
    write_json(p(d, "assets", "assets.json"), assets)


def upload(o):
    d, cfg = o.project_dir, cfg_of(o.project_dir)
    cp = p(d, "prompts", "upload-cache.json")
    cache = read_json(cp, {})
    needed = [x["file"] for x in cfg["slices"]] + [f for f in (CHARACTER_PNG, STUDIO_PNG) if os.path.exists(p(d, f))]
    for f in needed:
        if f in cache:
            continue
        r = subprocess.run(substitute_cremi(["cremi", "--json", "--quiet", "upload", p(d, f)]), capture_output=True, text=True)
        try:
            url = json.loads(r.stdout).get("url")
        except ValueError:
            url = None
        if not url:
            sys.exit(f"upload {f} failed: {(r.stderr or r.stdout).strip()[-300:]}")
        cache[f] = url
        write_json(cp, cache)
        print("upload", f, "-> ok")
    build_board(d, cfg)
    print(f"{len(needed)} files have a URL")


def quote(o):
    d, cfg = o.project_dir, cfg_of(o.project_dir)
    cache = read_json(p(d, "prompts", "upload-cache.json"), {})
    build_board(d, cfg)
    jp = p(d, "prompts", "video", "jobs.jsonl")
    rows, failed = [], False
    for m in cfg["models"]:
        for sl in cfg["slices"]:
            url = cache.get(sl["file"])
            if not url:
                sys.exit(f"{sl['file']} has no URL — run `studio.py upload {d}` first (free)")
            a = [PY, "-I", BUILD_PY, p(d, "storyboard.json"), "--scene", sl["id"], "--model", m, "--resolution", "720p",
                 "--audio", url] + ([] if o.no_quote else ["--quote"])
            r = subprocess.run(a, capture_output=True, text=True)
            if r.returncode:
                print(f"ERROR {sl['id']} [{m}]: {r.stdout.strip()[-300:]}")
                failed = True
                continue
            jobs = [json.loads(x) for x in open(jp, encoding="utf-8") if x.strip()]
            j = jobs[-1]
            j.update(id=f"{sl['id']}.{m}", lane="cremi", aspect_ratio="9:16")
            with open(jp, "w", encoding="utf-8") as fh:
                fh.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in jobs)
            rows.append((m, sl, j))
    md = price_table(d, cfg, rows)
    print(md)
    sys.exit(1 if failed else 0)


def price_table(d, cfg, rows):
    proj = read_json(p(d, "project.json"), {})
    image_prices = [image_price(x["model"], x["resolution"]) for x in (M.CHARACTER_IMAGE, M.STUDIO_IMAGE)]
    images = sum(image_prices) if all(g is not None for g in image_prices) else 0
    images_txt = f"{images}" if images else "? (live price unreadable)"
    lines = ["| Model | Slice | Clip seconds | Credit | cr/s | $ (customer price) |", "|---|---|---|---|---|---|"]
    per_model = {}
    unpriced = 0
    for m, sl, j in rows:
        cr = j.get("credit_quote") or j.get("credit_estimate")
        if cr is None:  # no quote and no live price
            unpriced += 1
            lines.append(f"| {m} | {sl['id']} | {j['duration']} | ? | ? | ? |")
            continue
        src = "" if j.get("credit_quote") else " (est.)"
        per_model[m] = per_model.get(m, 0) + cr
        lines.append(f"| {m} | {sl['id']} | {j['duration']} | {cr}{src} | {cr / j['duration']:.1f} | "
                     f"{cr * USD_PER_CREDIT[0]:.2f}–{cr * USD_PER_CREDIT[1]:.2f} |")
    lines += ["", "| Model | Clips for the whole section | + 2 images | Total | $ |", "|---|---|---|---|---|"]
    for m, cr in per_model.items():
        lines.append(f"| {m} | {cr} | {images_txt} | {cr + images} | "
                     f"{(cr + images) * USD_PER_CREDIT[0]:.2f}–{(cr + images) * USD_PER_CREDIT[1]:.2f} |")
    grand = sum(per_model.values()) + images
    lines += ["", f"Whole matrix ({len(per_model)} models): **{grand} credits** ≈ "
              f"${grand * USD_PER_CREDIT[0]:.2f}–{grand * USD_PER_CREDIT[1]:.2f}. "
              f"Project cap: {proj.get('credit_cap') or 'NOT SET — ask once before generating'}. "
              "Redo estimate +20 % (MQ1-32). Images: live price from `cremi tools` (the image CLI has no --quote yet)."]
    if unpriced:
        lines.append(f"⚠ {unpriced} rows have no price (cremi not logged in / offline?) — the totals above are MISSING those rows.")
    md = "\n".join(lines) + "\n"
    with open(p(d, "quote.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Studio quote — {cfg['song']} {cfg['from_s']}–{cfg['to_s']} s\n\n" + md)
    return md


def images(o):
    d, cfg = o.project_dir, cfg_of(o.project_dir)
    os.makedirs(p(d, "frames"), exist_ok=True)
    for name, spec, ref in (("character", M.CHARACTER_IMAGE, None), ("studio", M.STUDIO_IMAGE, CHARACTER_PNG)):
        if os.path.exists(p(d, "frames", name + ".png")):
            print(f"frames/{name}.png exists — skipped")
            continue
        with open(p(d, "prompts", "image", name + ".txt"), encoding="utf-8") as fh:
            prompt = fh.read().strip()
        cmd = ["cremi", "image", prompt, "--model", spec["model"], "--resolution", spec["resolution"],
               "--aspect-ratio", spec["aspect"], "-o", p(d, "frames", name + ".png")]
        if ref:
            url = read_json(p(d, "prompts", "upload-cache.json"), {}).get(ref)
            if not url:
                upload(o)
                url = read_json(p(d, "prompts", "upload-cache.json"), {}).get(ref)
            cmd += ["--reference", url]
        r = subprocess.run([PY, "-I", SPEND_PY, d, "--id", name, "--", *cmd])
        if r.returncode:
            sys.exit(r.returncode)  # 3 no cap · 4 over the cap · 5 no price — nothing spent
    upload(o)


def submit(o):
    d = o.project_dir
    ids = [f"{x['id']}.{o.model}" for x in cfg_of(d)["slices"] if not o.only or x["id"] in o.only.split(",")]
    for step in (["quote"], ["submit", "--yes"] if o.yes else None, ["poll", "--wait"] if o.yes else None):
        if step:
            r = subprocess.run([PY, "-I", SUBMIT_PY, step[0], d, "--model", o.model, "--only", ",".join(ids), *step[1:]])
            if r.returncode:
                sys.exit(r.returncode)
    if not o.yes:
        print("Not submitted: check the quote above, then run again with --yes")


from _studio_assemble import assemble  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("create")
    t.add_argument("project_dir")
    t.add_argument("--song", required=True)
    t.add_argument("--from", dest="from_s", type=float, required=True,
                   help="start second of the selected section (best right at a vocal entry)")
    t.add_argument("--to", dest="to_s", type=float, required=True)
    t.add_argument("--name", required=True, help="the character's name in the prompt (@Name)")
    t.add_argument("--character", required=True, help="appearance, in English")
    t.add_argument("--room", help="the recording studio; empty = the default template")
    t.add_argument("--models", help="comma-separated; default " + ",".join(M.DEFAULT_MODELS))
    t.set_defaults(f=create)
    for name, f in (("upload", upload), ("images", images)):
        s = sub.add_parser(name)
        s.add_argument("project_dir")
        s.set_defaults(f=f)
    s = sub.add_parser("quote")
    s.add_argument("project_dir")
    s.add_argument("--no-quote", action="store_true", help="do not call cremi (estimate from the table) — for tests")
    s.set_defaults(f=quote)
    for name, f in (("submit", submit), ("assemble", assemble)):
        s = sub.add_parser(name)
        s.add_argument("project_dir")
        s.add_argument("--model", required=True)
        s.add_argument("--only", help="only these slices, e.g. L01")
        s.add_argument("--yes", action="store_true")
        s.set_defaults(f=f)
    o = parser.parse_args()
    o.f(o)


if __name__ == "__main__":
    main()
