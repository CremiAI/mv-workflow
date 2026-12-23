"""Stage ④ — COMPOSE REFS: one reference video per dance block = choreography + camera + music slice, aligned to the
beat. $0, local.

  python3 -I $S/compose-ref.py mv/<slug> [--blocks 2,3] [--layout side-by-side|overlay|both] [--choreo-video <mp4>] [--music <f>]

Layouts (A/B in P3, reasons in _compose_ref.py + README): A side-by-side = depth ‖ previs (1920×540); B overlay = pose
stick figure (default; --overlay-from depth) standing in the previs scene (1280×720) — needs a pose join of the same
plan (pick-choreo --type pose). Writes dance/ref/block-NN.<layout>.mp4 + block-NN.music.wav; checks frame count =
block, ≤ 15 s, has music. Choreography: the pick-choreo join (blocks.json → choreo.video) or a synced self-filmed
video. Exit 0 · 1 error.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _dance_project as proj  # noqa: E402
import _paths  # noqa: E402
import _dancer_box as dancer_box  # noqa: E402
import _compose_ref as G  # noqa: E402
import _previs as P  # noqa: E402


def block_box(k, script, video):
    """Dancer box in the block's choreography window (pixels of the joined video), or None (no joint points ⇒ keep
    the full frame)."""
    source = script.get("choreo") or {}
    if source.get("kind") == "self-filmed":
        base = video[:-len(".depth.mp4")] if video.endswith(".depth.mp4") else os.path.splitext(video)[0]
        plan, files_dir = {"segments": [{"id": os.path.basename(base), "t0": 0.0, "out_t0": 0.0, "out_t1": 1e9, "speed": 1.0}]}, \
            os.path.dirname(base)
    elif source.get("plan") and os.path.exists(source["plan"]):
        with open(source["plan"], encoding="utf-8") as f:
            plan = json.load(f)
        files_dir = _paths.library()[1]
    else:
        return None
    w, h = G.frame_size(video)
    return dancer_box.box(dancer_box.boxes_from_plan(plan, files_dir, k["choreo_t0"], k["choreo_t1"], w, h), w, h)


def one_block(k, script, layout, video, overlay_video, music, out_dir):
    fps, outputs, errors = script["fps"], [], []
    crop = block_box(k, script, video)
    n = G.frame_count(k, fps)
    wav = os.path.join(out_dir, f"block-{k['i']:02d}.music.wav")
    subprocess.run(G.audio_slice_cmd(music, k, wav), check=True)
    audio = {"file": os.path.abspath(music), "t0": k["t0"]}
    if layout in ("side-by-side", "both"):
        with tempfile.TemporaryDirectory() as tmp:
            clean = os.path.join(tmp, "previs.mp4")
            r = P.render(P.config(k, script["dancers"], fps, 960, 540, hud=False), clean)
            p = os.path.join(out_dir, f"block-{k['i']:02d}.side-by-side.mp4")
            subprocess.run(G.side_by_side_cmd(video, clean, music, k, fps, p, crop=crop), check=True)
        d, errs = G.check(p, k, fps, script["cap_s"])
        outputs.append((p, d, r["s_per_frame"]))
        errors += errs
    if layout in ("overlay", "both"):
        with tempfile.TemporaryDirectory() as tmp:
            stick = overlay_video.endswith(".pose.mp4")
            got = P.extract_choreo_frames(overlay_video, k["choreo_t0"], k["choreo_t1"], k["speed"], n, fps, tmp, thicken=2 if stick else 0,
                                     crop=crop)
            if got < n:
                print(f"  ⚠ block {k['i']}: choreography ends {n - got} frames early — repeating the last frame")
            cfg = P.config(k, script["dancers"], fps, 1280, 720, hud=False, audio=audio,
                             depth={"dir": tmp, "height_m": 2.1, "stick": stick,
                                    "ratio": crop[2] / crop[3] if crop else 16 / 9})
            p = os.path.join(out_dir, f"block-{k['i']:02d}.{'overlay' if stick else 'overlay-depth'}.mp4")  # A/B/C get different names
            r = P.render(cfg, p)
        d, errs = G.check(p, k, fps, script["cap_s"])
        outputs.append((p, d, r["s_per_frame"]))
        errors += errs
    print(f"  block {k['i']:02d}: dancer box {crop or 'none (full frame kept)'}")
    return outputs, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--blocks", default="")
    parser.add_argument("--layout", default="both", choices=["side-by-side", "overlay", "both"])
    parser.add_argument("--choreo-video"); parser.add_argument("--music")
    parser.add_argument("--overlay-from", default="pose", choices=["pose", "depth"],
                    help="video placed in the scene in layout B: pose stick figure (clean key, default) or depth")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    for x in ("ffmpeg", "ffprobe"):
        if not shutil.which(x):
            print(f"missing {x}", file=sys.stderr)
            return 1
    missing = P.check()
    if missing:
        print("previs MISSING:\n  " + "\n  ".join(missing), file=sys.stderr)
        return 1
    script = proj.read_script(o.project)
    video = o.choreo_video or (script.get("choreo") or {}).get("video")
    music = proj.music_file(o.project, o.music)
    if not video or not os.path.exists(video):
        print(f"choreography video missing ({video}) — pick-choreo.py --render … or --choreo-video", file=sys.stderr)
        return 1
    if not music:
        print("music file missing — --music <file>", file=sys.stderr)
        return 1
    overlay_video = video if o.overlay_from == "depth" else video.replace(".depth.mp4", ".pose.mp4")
    if o.layout != "side-by-side" and not os.path.exists(overlay_video):
        print(f"missing {overlay_video} — re-run pick-choreo.py (same arguments) with --type pose --render {overlay_video}, "
              "or --overlay-from depth", file=sys.stderr)
        return 1
    out_dir, errors = proj.folder(o.project, "ref"), []
    for k in proj.pick_blocks(script, o.blocks):
        if "choreo_t0" not in k:
            print(f"block {k['i']}: no choreography placed yet (re-run dance-script.py)", file=sys.stderr)
            return 1
        try:
            outputs, errs = one_block(k, script, o.layout, video, overlay_video, music, out_dir)
        except (RuntimeError, subprocess.CalledProcessError) as e:
            print(f"ERROR block {k['i']}: {e}", file=sys.stderr)
            return 1
        errors += errs
        for p, d, s in outputs:
            print(f"block {k['i']:02d}: {p} · {d['frames']} frames · {d['length_s']:.3f} s · choreography {k['choreo_t0']:.2f}–"
                  f"{k['choreo_t1']:.2f} s ×{k['speed']:g} · render {s} s/frame")
    for x in errors:
        print("  ✗", x)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
