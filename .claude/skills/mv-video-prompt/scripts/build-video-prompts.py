#!/usr/bin/env python3
"""Assemble the final video prompt from storyboard.json per model and count characters against the cap ($0; --quote
only fetches a quote).

python3 -I build-video-prompts.py mv/<slug>/storyboard.json (--scene S02 | --all) [--model minimax-h3]
    [--resolution 720p] [--mode ref|first-frame] [--audio <url>] [--no-downbeats] [--quote] [--quote-only] [--force]
Writes prompts/video/<id>.<model>.txt + one line in prompts/video/jobs.jsonl, prints the cremi video command.
A singing scene with --audio and a record in `clips/audio/slices.json` (cut-audio-slices.py): shot marks, downbeats,
lyrics and duration are timed from the SLICE EDGE (the vocal entry, R5 section 7 / NG5-01), not from the scene edge —
the clip opens exactly where the slice opens.
--quote-only: quote without writing anything (compare models/prices without overwriting the job in use). A job without
audio may not overwrite a job with audio for the same scene + model unless --force.
--quote: runs `cremi video … --quote` (public URLs only; local files would be uploaded, so they are refused).
"""
import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True  # no __pycache__ inside the skill folder
sys.path.insert(0, HERE)  # -I drops the script folder from sys.path; load the skill's own modules explicitly
from video_prompt_h3 import h3, h3_preview  # noqa: E402
from video_prompt_parts import pick_refs, seedance  # noqa: E402
from _vocal_slice import scene_from_slice, read_slices  # noqa: E402
sys.path.append(os.path.join(HERE, "..", "..", "..", "..", "scripts"))
try:
    from _cremi_argv import substitute_cremi  # noqa: E402 — Windows: cremi.cmd => call node + the package JS
except ImportError:  # skill copied out of the repo
    def substitute_cremi(a):
        return list(a)
try:
    from _live_prices import video_price_table, estimate_video  # noqa: E402 — live prices; the repo keeps no price table
except ImportError:
    def video_price_table():
        return {}

    def estimate_video(model, res, seconds, table=None):
        return None

MODELS = json.load(open(os.path.join(HERE, "..", "references", "video-models.json"), encoding="utf-8"))


def downbeats_of(board, root, scene):
    try:
        raw = json.load(open(os.path.join(root, board["song"]), encoding="utf-8"))
    except (KeyError, OSError, json.JSONDecodeError):
        return []
    beats = raw.get("downbeats_ms") or raw.get("downbeats") or (raw.get("beat_grid") or {}).get("downbeat_ms") or []
    a, b = scene["audio_start_ms"], scene["audio_end_ms"]
    return [(d - a) / 1000 for d in beats if a < d < b]


def lyrics_per_shot(board, root, scene, flagged):
    """{shot: lyrics} — each lyric line (song.json lyric_lines) goes to the singing shot that holds the line's midpoint,
    so <d>…</d> sits in the shot that is lip-syncing. A line that falls in a non-singing shot goes to the nearest
    singing shot."""
    try:
        lines = json.load(open(os.path.join(root, board["song"]), encoding="utf-8")).get("lyric_lines") or []
    except (KeyError, OSError, json.JSONDecodeError):
        return {}
    a, b = scene["audio_start_ms"], scene["audio_end_ms"]
    out = {}
    for ln in lines:
        mid = (ln["start_ms"] + ln["end_ms"]) / 2
        if not a <= mid < b:
            continue
        t = (mid - a) / 1000
        j = next((i for i, sh in enumerate(scene["shots"]) if sh["start"] <= t < sh["end"]), len(scene["shots"]) - 1)
        if j not in flagged:
            j = min(flagged, key=lambda i: abs(i - j))
        out.setdefault(j, []).append(ln["text"])
    return {j: " / ".join(v) for j, v in out.items()}


def state_of(scene):
    last = (scene.get("description") or "").strip().splitlines()[-1:] or [""]
    return last[0][6:].strip() if last[0].startswith("State:") else ""


def duration_for(seconds, model):
    lo, hi = model["durations"]
    d = max(lo, math.ceil(seconds - 0.02))  # longer than the scene: the edit trims the tail; shorter: the MV runs out before the song (MQ1-12)
    return d if d <= hi else None


def build_one(args, board, root, assets, scene, prev, model_id):
    m = MODELS[model_id]
    slice_note = None
    r = read_slices(root).get(scene["id"]) if args.audio and scene.get("performance") == "lipsync" else None
    if r and r["start_ms"] > r["scene_ms"]:
        if r["scene_ms"] != scene["audio_start_ms"]:
            return None, (f"scene edge changed ({r['scene_ms']} -> {scene['audio_start_ms']} ms) after the slice was cut "
                          "— run cut-audio-slices.py again")
        try:
            scene = scene_from_slice(scene, r["start_ms"])
        except ValueError as exc:
            return None, str(exc)
        slice_note = (f"slice opens at the vocal entry {r['start_ms']} ms (scene edge {r['scene_ms']}): shot marks shifted "
                      f"-{r['hold_s']:.3f} s, the edit holds the first frame {r['hold_s']:.3f} s (NG5-01)")
    if not (scene.get("video") or {}).get("shots"):
        return None, "no video block yet (mv-video-prompt has not written it)"
    if len(scene["video"]["shots"]) != len(scene["shots"]):
        return None, f"video.shots {len(scene['video']['shots'])} ≠ shots {len(scene['shots'])}"
    frame_mode = args.mode == "first-frame"
    if frame_mode and m["image_is"] != "first_frame":
        return None, f"{model_id} treats image_url as a reference and has no first frame (list_video_models)"
    refs, dropped, text_only = pick_refs(scene, assets, m["max_images"], frame_mode and m["first_frame_excludes_refs"])
    if m.get("image_required") and not refs:
        return None, f"{model_id} requires at least one image (image_url)"
    lyrics = [l for l in (scene.get("lyrics") or "").splitlines() if l.strip()]
    lipsync = scene.get("performance") == "lipsync"
    if m["dialect"] == "h3" and any(k == "scene_ref" for k, _n, _u in refs):
        # a scene image as the look reference: no Ref2VA, no `<d>`; the scene image is Image 1
        refs = [r for r in refs if r[0] == "scene_ref"] + [r for r in refs if r[0] != "scene_ref"]
        text, unknown, seen = h3_preview(scene, board, refs, assets, lyrics if lipsync else [], bool(args.audio))
    elif m["dialect"] == "h3":
        flagged = [i for i, v in enumerate(scene["video"]["shots"]) if v.get("sings")] or [0]
        sung = lyrics_per_shot(board, root, scene, flagged) if lipsync else {}
        if lipsync and lyrics and not sung:  # no line timing in song.json: put all lyrics on the first singing shot
            sung = {flagged[0]: " ".join(lyrics)}
        beats = None if args.no_downbeats or not m["downbeats"] else downbeats_of(board, root, scene)
        text, unknown, seen = h3(scene, board, refs, assets, beats, sung, bool(args.audio))
    else:
        singer = [f"@Image {i} ({n})" for i, (k, n, _u) in enumerate(refs, 1) if n in scene.get("characters", [])[:1]] \
            or scene.get("characters", [])[:1]
        sung = ([f"{singer[0]} sings to the audio with exact lip-sync: tight, natural mouth shapes, each word clearly "
                 "formed."] + (["Lyrics sung in the attached audio, word for word: " + " / ".join(lyrics)]
                                                 if lyrics else [])) if lipsync and singer else []
        text, unknown, seen = seedance(scene, board, refs, assets, m, state_of(prev) if prev else "", sung)
    problems = []
    if unknown:
        problems.append(f"unregistered @name: {', '.join(sorted(set(unknown)))}")
    missing = [n for n in scene.get("characters", []) if n not in seen]
    if missing:
        problems.append(f"characters in the scene that the text never calls by @name: {', '.join(missing)} (MQ1-04)")
    cap = m["cap_chars"] - m.get("margin_chars", 0)
    if len(text) > cap and not args.force:
        problems.append(f"{len(text)} chars > {cap} (cap {m['cap_chars']}): trim the static parts, keep the scene narration (SP-13)")
    if problems:
        return None, "; ".join(problems)
    seconds = scene["shots"][-1]["end"]
    dur = duration_for(seconds, m)
    if dur is None:
        return None, f"scene {seconds:.2f} s is longer than the {m['durations'][1]} s cap of {model_id}"
    live = (video_price_table().get(model_id) or {}).get("price")  # None when cremi cannot be read: skip the check, --quote catches it
    res = args.resolution or ("720p" if not live or "720p" in live else next(iter(live)))
    if live and res not in live:
        return None, f"{model_id} has no {res}; available: {', '.join(live)} (list_video_models)"
    words = len(re.findall(r"\S+", " ".join(v.get("text", "") for v in scene["video"]["shots"])))
    warn = [slice_note] if slice_note else []
    lo, hi = m["director_words"]
    if not lo <= words <= hi:
        warn.append(f"shot text {words} words, suggested range {lo}–{hi} (warning, not blocking; MS-01, NG4-09)")
    if dropped:
        warn.append(f"refs dropped by the {m['max_images']}-image cap: {', '.join(dropped)}")
    if text_only:
        warn.append(f"text only (no image sent): {', '.join(text_only)}")
    urls = [u for _k, _n, u in refs]
    cli = ["--model", model_id, "--duration", str(dur), "--resolution", res, "--aspect-ratio", board.get("aspect_ratio", "16:9")]
    if frame_mode and m["first_frame_excludes_refs"]:
        cli += ["--image", urls[0]] if urls else []
        end = (scene.get("image") or {}).get("end_url")
        cli += ["--end-image", end] if end and m["end_image"] else []
    elif m["image_is"] == "first_frame":
        cli += ["--ref-image", *urls] if urls else []  # 2.0 r2v: sheets are references, not passed as --image
    else:
        cli += (["--image", urls[0]] if urls else []) + (["--ref-image", *urls[1:]] if len(urls) > 1 else [])
    cli += ["--audio", args.audio] if args.audio else []
    est = estimate_video(model_id, res, dur)  # None: live price unreadable
    return {"text": text, "cli": cli, "dur": dur, "res": res, "est": est, "warn": warn, "cap": m["cap_chars"],
            "slice_start_ms": scene["audio_start_ms"]}, None


def quote(prompt, cli):
    if any(not x.startswith("http") for i, x in enumerate(cli) if i and cli[i - 1] in ("--image", "--end-image", "--audio")):
        return None, "skipped --quote: local file present (it would be uploaded)"
    try:
        out = subprocess.run(substitute_cremi(["cremi", "video", prompt, *cli, "--quote", "--json"]), capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"quote failed: {exc}"
    raw = (out.stdout or out.stderr).strip()
    found = re.findall(r"Quote:\s*(\d+)\s*credits", raw)  # 'Quote: 28 credits for minimax-h3 720p, 5s.' 
    return (int(found[0]) if found else None), raw[-400:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard")
    parser.add_argument("--scene")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--model", help="default: the board's video_model; available: " + ", ".join(k for k in MODELS if k[0] != "_"))
    parser.add_argument("--resolution")
    parser.add_argument("--mode", choices=("ref", "first-frame"), default="ref")
    parser.add_argument("--audio", help="URL of a 2–15 s vocal slice for a singing scene (lipsync.md)")
    parser.add_argument("--allow-placeholder", action="store_true", help="send placeholder urls too (only for trying --quote)")
    parser.add_argument("--assets")
    parser.add_argument("--no-downbeats", action="store_true")
    parser.add_argument("--quote", action="store_true", help="run cremi video --quote (0 credits)")
    parser.add_argument("--quote-only", action="store_true",
                    help="quote only (implies --quote): does NOT write the prompt/jobs.jsonl — compare prices without "
                         "overwriting the job in use")
    parser.add_argument("--force", action="store_true", help="write even over the character cap / even when a job without audio overwrites one with audio")
    args = parser.parse_args()
    args.quote = args.quote or args.quote_only
    root = os.path.dirname(os.path.abspath(args.storyboard))
    try:
        board = json.load(open(args.storyboard, encoding="utf-8"))
        assets = json.load(open(args.assets or os.path.join(root, "assets", "assets.json"), encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"Cannot read file: {exc}")
    assets = {k: (dict(v, url="") if v.get("placeholder") and not args.allow_placeholder else v)
              for k, v in assets.items() if isinstance(v, dict) and not k.startswith("_")}
    model_id = args.model or board.get("video_model", "minimax-h3")
    if model_id not in MODELS or model_id.startswith("_"):
        sys.exit(f"No profile for model: {model_id}. Available: {', '.join(k for k in MODELS if k[0] != '_')}")
    os.makedirs(os.path.join(root, "prompts", "video"), exist_ok=True)
    scenes = board["scenes"]
    picked = [i for i, s in enumerate(scenes) if args.all or s["id"] == args.scene]
    if not picked:
        sys.exit("No scenes picked: use --scene Sxx or --all")
    jobs_p = os.path.join(root, "prompts", "video", "jobs.jsonl")
    last = {}  # (scene, model) -> last job line: mv-render-cremi takes the last line per scene
    for line in open(jobs_p, encoding="utf-8") if os.path.exists(jobs_p) else []:
        if line.strip():
            j = json.loads(line)
            last[(j.get("scene"), j.get("model"))] = j
    failed, total, unpriced = False, 0, False
    for i in picked:
        s = scenes[i]
        res, err = build_one(args, board, root, assets, s, scenes[i - 1] if i else None, model_id)
        if err:
            print(f"ERROR {s['id']} [{model_id}]: {err}")
            failed = True
            continue
        rel = f"prompts/video/{s['id']}.{model_id}.txt"
        prev = last.get((s["id"], model_id)) or {}
        if not args.quote_only and not args.audio and " --audio " in prev.get("cmd", "") and not args.force:
            # dry run 2026-11-26: a --quote without audio to compare prices overwrote S01's job with audio and nearly
            # submitted a job without audio
            print(f"ERROR {s['id']} [{model_id}]: the last job of this scene has --audio; writing a job without audio "
                  "would overwrite it (the last line wins). To compare prices use --quote-only; to drop audio on purpose "
                  "use --force")
            failed = True
            continue
        if not args.quote_only:
            open(os.path.join(root, rel), "w", encoding="utf-8").write(res["text"] + "\n")
        cmd = f'cremi video "$(cat {rel})" ' + " ".join(shlex.quote(x) for x in res["cli"])
        job = {"scene": s["id"], "model": model_id, "duration": res["dur"], "resolution": res["res"], "chars": len(res["text"]),
               "cap": res["cap"], "credit_estimate": res["est"], "prompt_file": rel, "cmd": cmd, "warn": res["warn"],
               "slice_start_ms": res["slice_start_ms"]}
        if args.quote:
            job["credit_quote"], job["quote_raw"] = quote(res["text"], res["cli"])
        if not args.quote_only:
            with open(jobs_p, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(job, ensure_ascii=False) + "\n")
        total += job.get("credit_quote") or res["est"] or 0
        unpriced = unpriced or not (job.get("credit_quote") or res["est"])
        print(f"{s['id']} [{model_id}] {len(res['text'])}/{res['cap']} chars · {res['dur']} s {res['res']} · estimate "
              f"{res['est'] if res['est'] is not None else '?'} cr"
              + (f" · quote {job.get('credit_quote')} cr" if args.quote else "") + (" · QUOTE ONLY, no job written" if args.quote_only else ""))
        for w in res["warn"]:
            print("  HINT", w)
        print("  " + cmd + " --quote")
    try:
        here = os.path.relpath(root)
    except ValueError:  # Windows: another drive
        here = root
    here = root if here.startswith("..") else here
    print(f"Total: {total} credits (quote when available, else estimated from live prices)"
          + (" — MISSING prices for some scenes: `cremi` could not be read, run again with --quote" if unpriced else "")
          + f". The quote lines above are free and run from {here} (or add --quote to this script). Submitting is paid:"
          " mv-render-cremi's cremi-submit.py, after the user has set the project's credit cap.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
