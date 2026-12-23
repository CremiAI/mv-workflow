"""Shared by cremi-submit.py: read jobs, manifest, spend log, credit cap. Standard library only.

Project folder (mv/<slug>/):
  prompts/video/jobs.jsonl  input (written by mv-video-prompt, append-only) — or storyboard.json scenes[].video
  manifest.jsonl            status log, append-only; the last line of each id is its current status
  spend-log.jsonl           credit spend log, append-only (charge = +, refund = −)
  project.json              {"credit_cap": N, ...} written by mv-make once you approve the cap
  clips/<id>.mp4, clips/<id>-last.png
"""
import datetime
import json
import os
import shlex
import subprocess

# field names other skills may use → the canonical name used here
ALIAS = {"job_id": "id", "scene_id": "scene", "image_url": "image", "first_frame": "image",
         "end_image_url": "end_image", "reference_image_urls": "ref_images", "refs": "ref_images",
         "reference_audio_urls": "audio", "reference_video_urls": "video", "aspect": "aspect_ratio"}


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def is_daytime(t=None):
    h = (t or datetime.datetime.now()).hour
    return 7 <= h < 20


MEDIA_FLAGS = {"--image": "image", "--end-image": "end_image", "--ref-image": "ref_images", "--audio": "audio",
               "--video": "video", "--aspect-ratio": "aspect_ratio"}


def media_from_cmd(cmd):
    """Pull the media out of mv-video-prompt's `cmd` string (`cremi video "$(cat …)" --model … --image … --ref-image a b`)."""
    out, cur = {}, None
    for tok in shlex.split(cmd):
        if tok.startswith("--"):
            cur = MEDIA_FLAGS.get(tok)
            continue
        if cur in ("ref_images", "audio", "video"):
            out.setdefault(cur, []).append(tok)
        elif cur:
            out[cur] = tok
            cur = None
    return out


def default_lane(model):
    """Lane for a job that names none: every clip renders through the cremi CLI."""
    return "cremi"


def norm(j, project):
    j = {ALIAS.get(k, k): v for k, v in j.items()}
    if j.get("cmd"):
        for k, v in media_from_cmd(j["cmd"]).items():
            j.setdefault(k, v)
    j.setdefault("id", j.get("scene"))
    j.setdefault("scene", j.get("id"))
    j.setdefault("lane", default_lane(j.get("model", "minimax-h3")))
    for k in ("ref_images", "audio", "video"):
        if isinstance(j.get(k), str):
            j[k] = [j[k]]
    if not j.get("prompt") and j.get("prompt_file"):
        j["prompt"] = open(os.path.join(project, j["prompt_file"]), encoding="utf-8").read().strip()
    return j


def jobs_from_storyboard(project):
    """No job file: build jobs from storyboard.json scenes[].video (mv-storyboard's format). Duration = ceil(window),
    rounded UP, then trimmed back at assembly (STD-20)."""
    p = os.path.join(project, "storyboard.json")
    if not os.path.exists(p):
        return []
    sb, out = json.load(open(p, encoding="utf-8")), []
    for s in sb.get("scenes", []):
        v = s.get("video") or {}
        if not (v.get("prompt") or v.get("prompt_file")):
            continue
        img = (s.get("image") or {})
        model = v.get("model") or sb.get("video_model")
        out.append({"id": s["id"], "scene": s["id"], "lane": v.get("lane") or default_lane(model), "model": model, "resolution": v.get("resolution", "720p"),
                    "aspect_ratio": v.get("aspect_ratio") or sb.get("aspect_ratio", "16:9"),
                    "duration": v.get("duration") or -(-(s["audio_end_ms"] - s["audio_start_ms"]) // 1000),
                    "prompt": v.get("prompt"), "prompt_file": v.get("prompt_file"),
                    "image": v.get("image") or img.get("url") or img.get("file"),
                    "ref_images": v.get("ref_images") or [], "audio": v.get("audio") or [],
                    "end_image": v.get("end_image"), "chain_mode": (s.get("continues_from") or {}).get("mode")})
    return out


def read_jobs(project, path=None, model=None):
    """Lookup order: --jobs · prompts/video/jobs.jsonl (written by mv-video-prompt, append-only) ·
    prompts/video-jobs.jsonl · storyboard.json scenes[].video. Several lines for one scene: the LAST line wins (filter
    with --model to pick a model)."""
    # paths are relative to the project folder (before 0.3.1 the project was joined twice ⇒ broke on a relative path)
    cands = [path] if path else [os.path.join("prompts", "video", "jobs.jsonl"), os.path.join("prompts", "video-jobs.jsonl")]
    p = next((c for c in cands if c and os.path.exists(os.path.join(project, c))), None)
    raw = ([json.loads(l) for l in open(os.path.join(project, p), encoding="utf-8") if l.strip()] if p
           else jobs_from_storyboard(project))
    if not raw:
        raise SystemExit("no jobs: prompts/video/jobs.jsonl and storyboard.json scenes[].video are both missing — "
                         "run mv-video-prompt")
    jobs = {}
    for j in (norm(x, project) for x in raw):
        if not model or j.get("model") == model:
            jobs[j["id"]] = j
    return list(jobs.values())


def manifest(project):
    """Current status of each id (last line wins) + number of submissions so far."""
    cur, submits = {}, {}
    p = os.path.join(project, "manifest.jsonl")
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            if not l.strip():
                continue
            r = json.loads(l)
            cur[r["id"]] = {**cur.get(r["id"], {}), **r}
            if r.get("status") == "submitted":
                submits[r["id"]] = submits.get(r["id"], 0) + 1
    for k in cur:
        cur[k]["attempt"] = submits.get(k, 0)
    return cur


def append_manifest(project, rec):
    rec = {"ts": now(), **rec}
    with open(os.path.join(project, "manifest.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def append_spend(project, rec):
    with open(os.path.join(project, "spend-log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now(), **rec}, ensure_ascii=False) + "\n")


def spent(project):
    p = os.path.join(project, "spend-log.jsonl")
    if not os.path.exists(p):
        return 0
    return sum(json.loads(l).get("credit", 0) for l in open(p, encoding="utf-8") if l.strip())


def read_cap(project, cli_cap=None):
    """Cap from project.json (required). `--cap` can only lower the cap; it cannot replace the project file."""
    p = os.path.join(project, "project.json")
    try:
        t = json.load(open(p, encoding="utf-8")).get("credit_cap") if os.path.exists(p) else None
    except ValueError:
        t = None
    if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
        return None
    return min(t, cli_cap) if cli_cap is not None else t


def is_local_file(x):
    return bool(x) and not str(x).startswith(("http://", "https://"))


def download(url, dst):
    """Download with curl (the CLI does not download videos). Keeps the old copy: moved to <name>.a<N>.<ext>, never
    overwritten."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        base, ext = os.path.splitext(dst)
        n = 1
        while os.path.exists(f"{base}.a{n}{ext}"):
            n += 1
        os.rename(dst, f"{base}.a{n}{ext}")
    subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", dst, url], check=True)
    return dst


def last_frame(clip, dst):
    """Last frame of the file with ffmpeg — only when the model returns no last_frame_url. For a seamless chain take the
    frame AT THE CUT POINT (grab-frame.py), not the last frame of the file (NG2-10)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.25", "-i", clip, "-update", "1", "-q:v", "2", dst],
                   check=True)
    return dst
