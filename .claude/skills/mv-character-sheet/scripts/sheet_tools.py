"""Local $0 jobs around design sheets: crop panels, put a sheet beside the concept image for review, log spend.
Needs ImageMagick (`magick`).

  python3 -I sheet_tools.py crop <sheet.png> <out_dir> [--face x,y,w,h] [--body x,y,w,h]
      Crop face.png + body.png from a character sheet (LAYOUT_PERSON in build_sheet_prompt.py). Defaults by frame ratio:
      face = top-left panel of the left half (0,0,.25,.5) · body = front-facing figure, left side of the right half
      (.5,0,.25,1). The model does not place panels exactly ⇒ look again, adjust with --face/--body (fractions 0–1).
  python3 -I sheet_tools.py compare <concept.png> <sheet.png> <out.png>
      Put the two images side by side at a height of 1024 for review (RS2-29: scoring without the concept image beside
      it is too lenient).
  python3 -I sheet_tools.py log <mv_dir> --id <sheet:key> --credit N --model M [--url U] [--file F] [--status S]
      Append one line to spend-log.jsonl + manifest.jsonl (same record shape as mv-render-cremi/scripts/_common.py).
"""
import datetime
import json
import os
import subprocess
import sys

for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def magick(*args):
    try:
        return subprocess.run(["magick", *args], check=True, capture_output=True, text=True).stdout
    except FileNotFoundError:
        sys.exit("ImageMagick is missing: brew install imagemagick")
    except subprocess.CalledProcessError as e:
        sys.exit(f"magick failed: {e.stderr.strip()}")


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def box(spec):
    vals = [float(v) for v in spec.split(",")]
    if len(vals) != 4 or not all(0 <= v <= 1 for v in vals):
        sys.exit(f"box must be 4 fractions 0–1: {spec}")
    return vals


def crop(argv):
    sheet, out = argv[0], argv[1]
    os.makedirs(out, exist_ok=True)
    w, h = (int(v) for v in magick("identify", "-format", "%w %h", sheet).split())
    for name, default in (("face", "0,0,0.25,0.5"), ("body", "0.5,0,0.25,1")):
        x, y, bw, bh = box(opt(argv, f"--{name}", default))
        geo = f"{int(bw * w)}x{int(bh * h)}+{int(x * w)}+{int(y * h)}"
        dst = os.path.join(out, f"{name}.png")
        magick(sheet, "-crop", geo, "+repage", dst)
        print(f"{dst}  {geo}")


def compare(argv):
    concept, sheet, out = argv[:3]
    magick(concept, sheet, "-resize", "x1024", "-background", "white", "-splice", "16x0", "+append", "-chop", "16x0", "+repage", out)
    print(out)


def log(argv):
    mv = argv[0]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rec = {"ts": now, "id": opt(argv, "--id"), "kind": "image", "model": opt(argv, "--model"),
           "credit": int(opt(argv, "--credit", "0")), "url": opt(argv, "--url"), "file": opt(argv, "--file"),
           "status": opt(argv, "--status", "done")}
    if not rec["id"]:
        sys.exit("--id is required")
    # spend-log.jsonl: same shape as mv-render-cremi ({ts, id, kind: "charge", credit, model}); manifest keeps the full record
    spend = {"ts": rec["ts"], "id": rec["id"], "kind": "charge", "credit": rec["credit"], "model": rec["model"]}
    for f in ("spend-log.jsonl", "manifest.jsonl"):
        with open(os.path.join(mv, f), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec if f == "manifest.jsonl" else spend, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("crop", "compare", "log"):
        sys.exit(__doc__)
    {"crop": crop, "compare": compare, "log": log}[sys.argv[1]](sys.argv[2:])
