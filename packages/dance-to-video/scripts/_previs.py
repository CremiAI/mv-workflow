"""Run the clay-render previs (Three.js in headless Chrome via node + puppeteer-core). Standard library + ffmpeg.

Three.js chosen over Blender (2026-11-30): most machines do not have Blender (~1 GB), while node + Chrome usually are
there already; node_modules (three + puppeteer-core, ~54 MB, pinned in previs/package-lock.json) install into
.packages-cache/dance-to-video/previs-node. Python computes the camera path + beats for EVERY FRAME (_camera_path), the
page only draws ⇒ deterministic, beat alignment is checked by tests.
"""
import glob
import json
import os
import shutil
import subprocess
import tempfile

import _paths
import _camera_path as Q
import _camera_plan as M

PREVIS = os.path.join(_paths.ROOT, "packages", _paths.PACKAGE_NAME, "previs")
NODE_DIR = os.path.join(_paths.CACHE, "previs-node")
NODE_MODULES = os.path.join(NODE_DIR, "node_modules")
CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    os.path.expanduser("~/.cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell"),
    os.path.expanduser("~/.cache/puppeteer/chrome/*/chrome-*/Google Chrome for Testing.app/Contents/MacOS/"
                       "Google Chrome for Testing"),
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def find_chrome():
    if os.environ.get("CHROME_PATH") and os.path.exists(os.environ["CHROME_PATH"]):
        return os.environ["CHROME_PATH"]
    for p in CHROME_CANDIDATES:
        for x in sorted(glob.glob(p), reverse=True):
            if os.path.exists(x):
                return x
    return None


def check():
    """List of what is missing (empty = ready to run)."""
    missing = [x for x in ("node", "ffmpeg") if not shutil.which(x)]
    if not os.path.isdir(os.path.join(NODE_MODULES, "three")) or \
            not os.path.isdir(os.path.join(NODE_MODULES, "puppeteer-core")):
        missing.append(f"node_modules previs ({os.path.relpath(NODE_DIR, _paths.ROOT)}) — previs.py install")
    if not find_chrome():
        missing.append("Chrome / Chromium (set CHROME_PATH if it is somewhere unusual)")
    return missing


def install():
    """npm ci from the pinned package-lock — downloads ~54 MB from the npm registry (ask the user first)."""
    os.makedirs(NODE_DIR, exist_ok=True)
    for f in ("package.json", "package-lock.json"):
        shutil.copy2(os.path.join(PREVIS, f), os.path.join(NODE_DIR, f))
    subprocess.run(["npm", "ci", "--no-audit", "--no-fund", "--ignore-scripts"], cwd=NODE_DIR, check=True,
                   shell=os.name == "nt")


def config(block, dancers, fps, w, h, hud=True, audio=None, depth=None):
    shots = block["shots"]
    return {"w": w, "h": h, "fps": fps, "block": f"{block['i']:02d}", "n_shots": len(shots), "dancers": dancers,
            "labels": [f"{M.SIZES[s['size']]['name'].split(' (')[0].upper()} · {M.MOVES[s['camera']]}" for s in shots],
            "hud": hud, "audio": audio, "depth": depth, "frames": Q.trajectory(block, shots, fps, dancers),
            "chrome": find_chrome(), "node_modules": NODE_MODULES}


def extract_choreo_frames(video, choreo_t0, choreo_t1, speed, n, fps, folder, height=540, thicken=0, crop=None):
    """Choreography window [choreo_t0, choreo_t1] → exactly n JPEG images at the block fps (played at ×speed so both
    ends land on the block's beats). thicken: number of dilation passes — thin pose sticks get lost in a wide shot."""
    c = f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}," if crop else ""
    vf = f"setpts=(PTS-STARTPTS)/{speed},fps={fps},{c}scale=-2:{height}" + ",dilation" * thicken
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{choreo_t0:.4f}", "-to", f"{choreo_t1 + 1.0:.4f}", "-i", video,
                    "-vf", vf, "-frames:v", str(n), "-pix_fmt", "yuvj420p", "-q:v", "3",
                    os.path.join(folder, "%05d.jpg")], check=True)
    got = len(glob.glob(os.path.join(folder, "*.jpg")))
    if got < n:   # choreography video ends a few frames early ⇒ repeat the last frame (the caller prints a warning)
        last = os.path.join(folder, f"{got:05d}.jpg")
        for i in range(got + 1, n + 1):
            shutil.copy2(last, os.path.join(folder, f"{i:05d}.jpg"))
    return got


def render(cfg, out):
    """Write a temporary config → node render.mjs → mp4. Returns {frames, seconds, s_per_frame}."""
    if not cfg["chrome"]:
        raise RuntimeError("Chrome / Chromium not found — set CHROME_PATH")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(cfg, f)
    try:
        p = subprocess.run(["node", os.path.join(PREVIS, "render.mjs"), f.name, out], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    if p.returncode != 0:
        raise RuntimeError(f"previs render failed: {p.stderr.strip()[-800:]}")
    return json.loads(p.stdout.strip().splitlines()[-1])
