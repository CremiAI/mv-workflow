"""Stage ③b — "clay render" PREVIS: plain block scene, dancers are cylinders/blocks bouncing on the beat, the camera
follows the shot plan exactly, beat-grid HUD (counts 1–8, phrase, cuts). Outputs an mp4 with the exact fps + block
length, with the music slice. $0, local.

  python3 -I $S/previs.py check                 # node, ffmpeg, Chrome, previs node_modules
  python3 -I $S/previs.py install                  # ★ ask first: npm ci ~54 MB into .packages-cache/dance-to-video/previs-node
  python3 -I $S/previs.py mv/<slug> [--blocks 1,2] [--no-hud] [--frame-size 1280x720] [--music <file>]

Reads dance/blocks.json (dance-script.py). Writes dance/previs/block-NN.previs.mp4. ★ You watch the previs before the
ref is composed. Exit 0 · 1 error / missing tool.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _dance_project as proj  # noqa: E402
import _previs as P  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", help="check | install | <project folder mv/<slug>>")
    parser.add_argument("--blocks", default=""); parser.add_argument("--no-hud", action="store_true")
    parser.add_argument("--frame-size", default="1280x720"); parser.add_argument("--music")
    o = parser.parse_args(argv)
    if o.target in ("check", "install"):
        if o.target == "install":
            P.install()
        missing = P.check()
        print("previs: ready (Chrome: %s)" % P.find_chrome() if not missing else "previs MISSING:\n  " + "\n  ".join(missing))
        return 0 if not missing else 1
    missing = P.check()
    if missing:
        print("previs MISSING:\n  " + "\n  ".join(missing), file=sys.stderr)
        return 1
    script = proj.read_script(o.target)
    w, h = (int(x) for x in o.frame_size.split("x"))
    music = proj.music_file(o.target, o.music)
    if not music:
        print("  ⚠ no music file found — silent previs (--music <file>)")
    out_dir = proj.folder(o.target, "previs")
    for k in proj.pick_blocks(script, o.blocks):
        cfg = P.config(k, script["dancers"], script["fps"], w, h, hud=not o.no_hud,
                         audio={"file": os.path.abspath(music), "t0": k["t0"]} if music else None)
        out = os.path.join(out_dir, f"block-{k['i']:02d}.previs{'' if not o.no_hud else '.clean'}.mp4")
        try:
            r = P.render(cfg, out)
        except RuntimeError as e:
            print(f"ERROR block {k['i']}: {e}", file=sys.stderr)
            return 1
        print(f"block {k['i']:02d}: {r['frames']} frames ({r['frames'] / script['fps']:.3f} s = block {k['length_s']:.3f} s) · "
              f"{r['s_per_frame']} s/frame → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
