"""Build and run cremi CLI commands and read their --json output (`texts[]`: the text blocks of the Cremi MCP server's
answer). Shared by cremi-submit.py."""
import hashlib
import json
import os
import subprocess
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    from _cremi_argv import substitute_cremi  # noqa: E402 — Windows: cremi.cmd ⇒ call node + the package's JS
except ImportError:  # skill copied out of the repo
    def substitute_cremi(a):
        return list(a)

import _common as C

MEDIA = ("image", "end_image", "ref_images", "audio", "video")


def upload_cache(project):
    p = os.path.join(project, "prompts", "upload-cache.json")
    return (json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}), p


def url_of(project, x, cmap):
    if not C.is_local_file(x):
        return x
    return cmap.get(x) or cmap.get(os.path.relpath(os.path.join(project, x), project))


def build_command(j, project, cmap, quote):
    """(argv, local files not uploaded yet) for one job."""
    a = ["cremi", "--json", "--quiet", "video", j["prompt"], "--model", j["model"], "--duration", str(j["duration"])]
    for k, flag in (("resolution", "--resolution"), ("aspect_ratio", "--aspect-ratio")):
        if j.get(k):
            a += [flag, str(j[k])]
    missing = []
    for k, flag in (("image", "--image"), ("end_image", "--end-image"), ("ref_images", "--ref-image"),
                    ("audio", "--audio"), ("video", "--video")):
        vals = j.get(k) if isinstance(j.get(k), list) else ([j[k]] if j.get(k) else [])
        urls = [url_of(project, v, cmap) for v in vals]
        missing += [v for v, u in zip(vals, urls) if not u]
        if vals:
            a += [flag] + [u or v for u, v in zip(urls, vals)]
    if quote:
        a.append("--quote")
    return a, missing


def run_cremi(a):
    p = subprocess.run(substitute_cremi(a), capture_output=True, text=True)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = {"ok": False, "texts": [p.stdout.strip()], "error": (p.stderr or p.stdout).strip()[-400:]}
    out["exit"] = p.returncode
    out["text"] = "\n".join(out.get("texts") or [])
    return out


def hit_daily_limit(out):
    t = (out.get("error") or out.get("text") or "").lower()
    # "ngày" (Vietnamese for "day"): the server may answer in Vietnamese
    return "limit" in t and ("daily" in t or "per-user" in t or "ngày" in t)


def params_key(a):
    return hashlib.sha1(json.dumps([x for x in a if x != "--quote"]).encode()).hexdigest()[:12]
