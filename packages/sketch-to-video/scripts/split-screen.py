"""Step 4 — edit both halves with mv-edit, then compose the STORYBOARD / FINAL split-screen layout (9:16). Local ffmpeg, $0.

  python3 -I split-screen.py <project> [--labels STORYBOARD,FINAL] [--W 1080 --H 1920] [--label-h 120] [--compose-only]

1. `assemble-mv.py assemble` (mv-edit) twice with the SAME segments t0/t1: edit/edl.json → edit/final.mp4,
   edit/edl-storyboard.json → edit/storyboard.mp4. The same frame maths from absolute times ⇒ both halves change
   picture on the same frame.
2. Stack vertically: a label above each panel, audio from the FINAL half (= the original song, fixes the window
   length), `comment` metadata = workflow source.
Writes edit/reel.mp4 + reel/layout.json (panel coordinates, so qa-reel.py can detect the cuts in each half).
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from _paths import ASSEMBLE_MV  # noqa: E402
from comparison_layout import layout, compose_command  # noqa: E402


def final_size(aspect):
    """'16:9' → (1920, 1080); vertical/square formats are 1080 wide."""
    a, b = (int(x) for x in aspect.split(":"))
    return (1920, round(1920 * b / a / 2) * 2) if a > b else (1080, round(1080 * b / a / 2) * 2)


def assemble(D, edl, out, size, t0, t1):
    p = subprocess.run([sys.executable, "-I", ASSEMBLE_MV, "assemble", D, "--edl", edl, "--out", out, "--size", size,
                        "--t0", f"{t0}", "--t1", f"{t1}"], capture_output=True, text=True)
    sys.stdout.write(p.stdout)
    if p.returncode:
        sys.exit(f"assemble-mv.py assemble failed ({edl}):\n{p.stderr.strip()[-600:]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--labels", default="STORYBOARD,FINAL")
    parser.add_argument("--W", type=int, default=1080)
    parser.add_argument("--H", type=int, default=1920)
    parser.add_argument("--label-h", type=int, default=120)
    parser.add_argument("--compose-only", action="store_true", help="skip step 1, use the existing edit/final.mp4 + storyboard.mp4")
    o = parser.parse_args()
    D = o.project
    R._paths.upgrade_project(D)
    sl = R.read(os.path.join(D, "reel", "shot-list.json"))
    plan = R.read(os.path.join(D, "reel", "cut-plan.json"))
    t0, t1 = plan["t0"], plan["t1"]
    fw, fh = final_size(sl.get("final_aspect", "16:9"))
    if not o.compose_only:
        missing = [s for s in dict.fromkeys(x["setup"] for x in plan["shots"])
                 if not os.path.exists(os.path.join(D, "clips", f"{s}.mp4"))]
        if missing:
            print(f"  ! no clip yet: {', '.join(missing)} — that panel will be black (mv-render-cremi)")
        assemble(D, os.path.join("edit", "edl.json"), os.path.join("edit", "final.mp4"), f"{fw}x{fh}", t0, t1)
        assemble(D, os.path.join("edit", "edl-storyboard.json"), os.path.join("edit", "storyboard.mp4"), "1920x1080", t0, t1)
    labels = [x.strip() for x in o.labels.split(",")]
    panels = layout(o.W, o.H, [1920 / 1080, fw / fh], label_h=o.label_h)
    source_str = R.source_string()
    meta = ["-metadata", f"comment={source_str}"] if source_str else []
    out = os.path.join(D, "edit", "reel.mp4")
    cmd = compose_command([os.path.join(D, "edit", "storyboard.mp4"), os.path.join(D, "edit", "final.mp4")], labels, panels, out,
                    o.W, o.H, audio_from=1, seconds=t1 - t0, meta=meta)
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit("ffmpeg layout compose failed:\n" + "\n".join(p.stderr.strip().splitlines()[-5:]))
    R.write(os.path.join(D, "reel", "layout.json"), {"W": o.W, "H": o.H, "labels": labels, "panels": panels, "t0": t0, "t1": t1,
                                                  "file": "edit/reel.mp4"})
    R.log_step(D, "split-screen", {"file": "edit/reel.mp4"})
    print(f"edit/reel.mp4: {o.W}×{o.H}, {t1 - t0:.2f} s, panels {' / '.join(labels)} · source: {source_str}")
    print("next: qa-reel.py (cut-on-beat + both halves in sync) ★ then a person watches the split-screen")


if __name__ == "__main__":
    main()
