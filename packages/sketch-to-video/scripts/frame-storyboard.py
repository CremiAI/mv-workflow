"""Step 2b — frame the storyboard sheets: normalise to 1920×1080, stamp the shot number, make a still video for the
STORYBOARD half. ffmpeg, $0.

  python3 -I frame-storyboard.py <project> [--draft]

For each setup in the order it appears in reel/cut-plan.json (shot number = that order, matching "Shot N" in the prompt):
  - `reel/sheets/<setup>.png` exists (sheet drawn by the model) ⇒ fit into 1920×1080 on white, stamp a "#N" number
    label top right (the number is always right even if the model wrote the text wrong);
  - missing and `--draft` ⇒ draw a blank template sheet with ffmpeg (5 panels, title, settings, notes; the sketch panel
    left empty) — for reviewing the layout and running end to end without spending credits.
Writes `reel/sheets/<setup>-framed.png` and `reel/sheets/<setup>.mp4` (2 s still at 24 fps; assemble-mv.py assemble
holds the frame to fill the slot).
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from comparison_layout import find_font  # noqa: E402
from text_overlay import text_filter  # noqa: E402  (drawtext, or label image + overlay)

W, H = 1920, 1080


def sheet_layout():
    """Coordinates of the storyboard sheet's 5 panels (x, y, w, h) on 1920×1080 — the same layout the prompt describes."""
    return {
        "title": (40, 24, 1600, 72),
        "sketch": (40, 110, 1220, 620),
        "settings": (1290, 110, 590, 620),
        "diagram": (40, 760, 600, 290),
        "framing": (660, 760, 600, 290),
        "note": (1280, 760, 600, 290),
        "number": (1700, 20, 180, 80),
    }


def _label(c, txt, x, y, size, color="black"):
    """Add a label (text_overlay.text_filter draws it with drawtext, or a label image + overlay when ffmpeg has no drawtext)."""
    c.append({"txt": txt, "x": x, "y": y, "size": size, "color": color})


def draft_filters(st, number):
    """(frame filters, labels) that draw a blank template sheet for one setup."""
    k, f, c = sheet_layout(), [], []
    for panel in ("sketch", "settings", "diagram", "framing", "note"):
        x, y, w, h = k[panel]
        f.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x333333:t=3")
    x, y, _, _ = k["title"]
    _label(c, f"Shot {number} — {st.get('name', '')}", x, y + 14, 48)
    ts = st.get("settings") or {}
    lines = ["Camera / Suggested Settings", "", f"Lens: {st.get('lens', '35mm')}", f"FPS: {ts.get('fps', '24')}",
            f"Shutter: {ts.get('shutter', '1/50')}", f"Aperture: {ts.get('aperture', 'f/2.8')}",
            f"ISO: {ts.get('iso', '800')}", f"WB: {ts.get('wb', '4500K')}"]
    x, y, _, _ = k["settings"]
    _label(c, "\n".join(lines), x + 24, y + 24, 34)
    x, y, w, h = k["sketch"]
    _label(c, "[no sketch yet]\n" + _wrap(f"{st.get('camera', '')} · {st.get('height', '')} · {st.get('movement', '')}", 52),
         x + 30, y + 30, 36, color="0x777777")
    x, y, _, _ = k["diagram"]
    _label(c, f"Camera Setup ({st.get('diagram', 'Top View')})", x + 16, y + 14, 28)
    x, y, _, _ = k["framing"]
    _label(c, "Framing", x + 16, y + 14, 28)
    x, y, _, _ = k["note"]
    notes = "\n".join(_wrap(t, 34) for t in (st.get("note"), st.get("action")) if t)
    _label(c, "Notes\n" + notes, x + 16, y + 14, 26)
    return f, c


def _wrap(s, n):
    out, lines = [], ""
    for w in s.split():
        if len(lines) + len(w) + 1 > n:
            out.append(lines)
            lines = w
        else:
            lines = (lines + " " + w).strip()
    return "\n".join(out + [lines])


def number_filters(number):
    x, y, w, h = sheet_layout()["number"]
    c = []
    _label(c, f"#{number:02d}", x + 30, y + 14, 52, color="white")
    return [f"drawbox=x={x}:y={y}:w={w}:h={h}:color=black:t=fill"], c


def frame_cmd(inputs, vf, labels, tmp, framed):
    """One-frame ffmpeg: inputs `inputs` → filters `vf` → labels `labels` → PNG `framed`."""
    os.makedirs(tmp, exist_ok=True)
    extra_inputs, fc, cur = text_filter("k0", labels, tmp, 1, out="c", font=find_font())
    fil = ";".join([f"[0:v]{','.join(vf)}[k0]"] + fc)
    return ["ffmpeg", "-v", "error", "-y", *inputs, *extra_inputs, "-filter_complex", fil, "-map", f"[{cur}]",
            "-frames:v", "1", "-update", "1", framed]


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit("ffmpeg error:\n" + "\n".join(p.stderr.strip().splitlines()[-4:]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--draft", action="store_true", help="draw a blank template sheet for setups that have no model-drawn sheet yet")
    o = parser.parse_args()
    D = o.project
    R._paths.upgrade_project(D)
    sl = R.read(os.path.join(D, "reel", "shot-list.json"))
    plan = R.read(os.path.join(D, "reel", "cut-plan.json"), {})
    if not plan:
        sys.exit("STOP: no reel/cut-plan.json yet — run plan-cuts.py first")
    setups = {s["id"]: s for s in sl["setups"]}
    order = list(dict.fromkeys(x["setup"] for x in plan["shots"]))
    tdir = os.path.join(D, "reel", "sheets")
    tmp = os.path.join(tdir, ".labels")
    os.makedirs(tmp, exist_ok=True)
    missing = []
    for number, sid in enumerate(order, 1):
        model_sheet = os.path.join(tdir, f"{sid}.png")
        framed = os.path.join(tdir, f"{sid}-framed.png")
        if os.path.exists(model_sheet):
            vf, labels = number_filters(number)
            vf = [f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos",
                  f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=white"] + vf
            run(frame_cmd(["-i", model_sheet], vf, labels, os.path.join(tmp, sid), framed))
            source = "model"
        elif o.draft:
            vf, labels = draft_filters(setups[sid], number)
            vf2, labels2 = number_filters(number)
            run(frame_cmd(["-f", "lavfi", "-i", f"color=white:s={W}x{H}"], vf + vf2, labels + labels2,
                            os.path.join(tmp, sid), framed))
            source = "draft"
        else:
            missing.append(sid)
            continue
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "24", "-i", framed, "-t", "2",
              "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", os.path.join(tdir,
                                                                                                         f"{sid}.mp4")])
        print(f"#{number:02d} {sid}: {source} → reel/sheets/{sid}-framed.png, reel/sheets/{sid}.mp4")
    if missing:
        sys.exit(f"missing sheets: {', '.join(missing)} — run reel/prompts/image-commands.sh (costs credits) or --draft")
    R.log_step(D, "frame-storyboard", {"sheets": len(order), "draft": o.draft})
    print("★ stop: have reel/sheets/*-framed.png approved")


if __name__ == "__main__":
    main()
