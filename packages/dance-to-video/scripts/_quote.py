"""Ask for a `cremi video --quote` price (0 credits) with PLACEHOLDER references of the same length: black video,
silent wav, grey image. The price depends on the reference seconds, not the content (measured 2026-11-30: adding 2
character images still quotes 202 cr per 12 s Seedance 2.5 480p block) ⇒ the real depth, music and character faces are
never sent out just to get a price. Shared by cost-table.py and generate-blocks.py.

Prices are cached in dance/quotes.json under the key `model|res|gen_s|ref_s` (_costs.key).
"""
import concurrent.futures as CF
import json
import os
import subprocess

import _costs as C
import _paths  # noqa: F401  (puts the repo's scripts/ on sys.path)
from _cremi_argv import substitute_cremi


def placeholders(folder, ref_s):
    """(black 320×180 video, silent wav, grey image) — video/wav exactly ref_s seconds long, created once."""
    v, a = os.path.join(folder, f"black-{ref_s:.2f}.mp4"), os.path.join(folder, f"silent-{ref_s:.2f}.wav")
    image = os.path.join(folder, "gray.png")
    if not os.path.exists(v):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=320x180:r=24", "-t",
                        f"{ref_s:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", v], check=True)
    if not os.path.exists(a):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t",
                        f"{ref_s:.3f}", a], check=True)
    if not os.path.exists(image):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=640x360", "-frames:v", "1",
                        image], check=True)
    return v, a, image


def quote_cmd(model, res, gen_s, ref_s, folder, with_video=True):
    """Placeholder --quote command. with_video=False: sing scene (H3: image required + music, no reference video)."""
    v, a, image = placeholders(folder, ref_s)
    cmd = ["cremi", "video", "price quote", "--model", model, "--duration", str(gen_s), "--resolution", res]
    cmd += ["--video", v] if with_video else ["--image", image]
    return cmd + ["--audio", a, "--quote", "--json"]


def ask_price(model, res, gen_s, ref_s, folder, with_video=True):
    try:
        p = subprocess.run(substitute_cremi(quote_cmd(model, res, gen_s, ref_s, folder, with_video)), capture_output=True,
                           text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        return None, "could not run cremi"
    try:
        text = " ".join(json.loads(p.stdout).get("texts") or [])
    except ValueError:
        text = p.stdout + p.stderr
    return C.parse_quote(text), text.strip()[:200]


def read_cache(p):
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def ask_many(jobs, cache, folder, cache_path=None, verbose=True):
    """jobs: {key: (model, res, gen_s, ref_s, with_video)}. Only asks for keys without a price; 4 in parallel; writes
    the cache."""
    todo_left = {k: v for k, v in jobs.items() if cache.get(k) is None}
    with CF.ThreadPoolExecutor(4) as ex:
        fut = {ex.submit(ask_price, *v[:4], folder, v[4] if len(v) > 4 else True): k for k, v in todo_left.items()}
        for f in CF.as_completed(fut):
            c, text = f.result()
            cache[fut[f]] = c
            if verbose:
                print(f"  {fut[f]}: {c if c is not None else '?'}  {'' if c is not None else text}")
    if cache_path and todo_left:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=1)
    return {k: cache.get(k) for k in jobs}
