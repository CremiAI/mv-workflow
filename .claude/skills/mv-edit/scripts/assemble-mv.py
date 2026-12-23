"""Assemble an MV from separate clips following the EDL, export the delivery file, cut vertical versions. ffmpeg only, $0.

  python3 -I assemble-mv.py assemble <project> [--edl edit/edl.json] [--out edit/assembled.mp4] [--size 1920x1080] [--t0 s --t1 s]
  python3 -I assemble-mv.py export <src.mp4> <dst.mp4> [--letterbox 2.39] [--lut x.cube --grain 3] [--intermediate]
  python3 -I assemble-mv.py vertical <src.mp4> <dst.mp4> --t0 s --t1 s [--cx 0.5]     # 9:16 version 1080×1920

assemble: cuts each clip with `trim` on frames already normalised to 24 fps (NOT concat `outpoint`: 4–5 frames late at
every seam, NG2-01); audio = the whole original song laid on top, length locked to the song (MQ1-12); a clip shorter than
its slot holds its last frame; a missing clip becomes black frames.
Transitions keep the timeline: "after" uses the spare tail of the previous clip, "center" needs the next segment to have
in ≥ dur/2.
export: libx264 CRF 18, -maxrate 12M -bufsize 24M (NG1-10), AAC 256k (MQ1-14), BT.709 tags (NG1-02), SAR 1:1 (MQ1-15).
Source: export and vertical write `-metadata comment="cremi-mv-workflow <branch> <version> <commit>"` into the output file;
export also writes a `workflow` block into `edit/edl.json` and one `workflow_log` line into `project.json` of the
project that holds the output file (searched up to 3 folder levels). Read it back: `project.py source <file.mp4>`.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    import _workflow_source as wsrc  # noqa: E402
except ImportError:  # skill copied out of the repo
    wsrc = None

XF = {"dissolve": "fade", "dip_black": "fadeblack", "dip_white": "fadewhite", "whip": "hblur"}
TAG = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
# the output -color_* flags alone do NOT tag the stream after a filtergraph (measured 2026-11-25: "unknown") ⇒ tag the frames
SETP = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"


def filter_script_flag():
    """Flag that reads the filtergraph from a file: FFmpeg ≥7 uses `-/filter_complex <file>`; FFmpeg 8 REMOVED
    `-filter_complex_script` ("Option not found" on brew ffmpeg 8, CI 2026-11-28); FFmpeg ≤6 only has `-filter_complex_script`."""
    try:
        v = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split()[2]
        major = int(v.lstrip("n").split(".")[0])
    except (OSError, IndexError, ValueError):
        return "-/filter_complex"  # a git build (no version number) is a recent one
    return "-/filter_complex" if major >= 7 else "-filter_complex_script"


def probe(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,"
                                   "codec_name,bit_rate,width,height", "-of", "json", p],
                                  capture_output=True, text=True, check=True).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
    return float(j["format"]["duration"]), v, a


def assemble(o):
    D = o.project
    edl = json.load(open(os.path.join(D, o.edl)))
    fps, (W, H) = edl.get("fps", 24), map(int, o.size.split("x"))
    segs = edl["segments"]
    song = os.path.join(D, edl["audio"])
    song_s = probe(song)[0]
    t0, t1 = o.t0, (o.t1 or song_s)
    tr = {round(t["at"], 3): t for t in edl.get("transitions") or [] if t["type"] in XF or t["type"] == "flash"}
    # length of each segment in the output (extended when a transition overlaps) and the source in-point
    plan = []
    for k, s in enumerate(segs):
        if s["t1"] <= t0 or s["t0"] >= t1:
            continue
        a, b = max(s["t0"], t0), min(s["t1"], t1)
        if s.get("in", 0.0) < 0:
            sys.exit(f"{s['id']}: negative \"in\" was removed (0.3.1) — the picture is delayed by the measured offset "
                     f"instead: measure-lipsync-offset.py writes \"lipsync_comp_ms\"")
        # slice (seconds, make-edl.py from clips/audio/slices.json): the clip starts at the slice edge = vocal entry, after
        #   the scene edge ⇒ the gap before the vocals holds the clip's first frame, the cut stays at t0 (NG5-01).
        # lipsync_comp_ms (measure-lipsync-offset.py per clip, safety net): positive = mouth early ⇒ delay the picture by that much
        src_in = s.get("in", 0.0) - s.get("slice", 0.0) - s.get("lipsync_comp_ms", 0.0) / 1000 + (a - s["t0"])
        src_len = probe(os.path.join(D, s["src"]))[0] if s.get("src") else 0
        # length counted in FRAMES from absolute timestamps ⇒ no drift accumulates over 30+ seams
        n = round((b - t0) * fps) - round((a - t0) * fps)
        plan.append({"seg": s, "a": a, "b": b, "in": src_in, "len": n / fps, "src_len": src_len, "x": None})
    for p, q in zip(plan, plan[1:]):
        t = tr.get(round(q["a"], 3))
        if not t or t["type"] == "flash":
            q["flash"] = t["dur"] if t else 0
            continue
        h = round(t["dur"] * fps / 2) / fps
        if t.get("align") == "center" and q["in"] >= h:
            d = 2 * h
            p["len"] += h; q["in"] -= h; q["len"] += h
        else:  # after: use the spare tail of the previous clip
            spare = p["src_len"] - (p["in"] + p["len"]) if p["src_len"] else 0
            d = min(round(t["dur"] * fps), int(spare * fps)) / fps
            if d < 0.25:
                print(f"  ! {q['seg']['id']}: previous clip has no spare tail for {t['type']} — hard cut")
                continue
            p["len"] += d
        q["x"] = (XF[t["type"]], d)
    cmd, fil = ["ffmpeg", "-v", "error", "-y"], []
    for i, p in enumerate(plan):
        src = p["seg"].get("src")
        L = p["len"]
        if src:
            cmd += ["-i", os.path.join(D, src)]
            # tpad BEFORE trim: with trim=start before tpad, tpad cannot pad (measured 2026-11-25, ffmpeg 7.1) ⇒ short clip under-fills its slot
            # negative in-point (from slice / lipsync_comp_ms) = hold the first frame |in| seconds, then run the clip
            pre = f"tpad=start_mode=clone:start_duration={-p['in']:.4f}," if p["in"] < 0 else ""
            f = (f"[{i}:v]fps={fps},{pre}tpad=stop_mode=clone:stop_duration={L + 1:.4f},"
                 f"trim=start={max(0.0, p['in']):.4f}:duration={L:.4f},setpts=PTS-STARTPTS,"
                 f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}")
            z = p["seg"].get("zoom", 1.0)
            if z and z > 1.001:  # punch-in 120–130 % on one beat to break up a long take (R2 T4)
                cx, cy = p["seg"].get("zc", [0.5, 0.45])
                f += f",crop=iw/{z}:ih/{z}:(iw-iw/{z})*{cx}:(ih-ih/{z})*{cy},scale={W}:{H}:flags=lanczos"
            f += ",setsar=1,format=yuv420p"
        else:
            cmd += ["-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={fps}:d={L:.4f}"]
            f = f"[{i}:v]setsar=1,format=yuv420p"
        if p.get("flash"):
            f += f",fade=t=in:st=0:d={p['flash']:.4f}:color=white"
        fil.append(f + f",settb=1/{fps},fps={fps}[v{i}]")
    acc, acc_len = "v0", plan[0]["len"]
    for i, p in enumerate(plan[1:], 1):
        out = f"m{i}"
        if p["x"]:
            fil.append(f"[{acc}][v{i}]xfade=transition={p['x'][0]}:duration={p['x'][1]:.4f}:"
                       f"offset={acc_len - p['x'][1]:.4f}[{out}]")
            acc_len += p["len"] - p["x"][1]
        else:
            fil.append(f"[{acc}][v{i}]concat=n=2:v=1:a=0,settb=1/{fps},fps={fps}[{out}]")  # xfade needs a fixed fps + timebase
            acc_len += p["len"]
        acc = out
    want = t1 - t0
    fil.append(f"[{acc}]tpad=stop_mode=clone:stop_duration={max(0, want - acc_len) + 1:.3f},"
               f"trim=duration={want:.4f},{SETP}[vout]")
    if abs(want - acc_len) > 1 / fps:
        print(f"  ! picture {acc_len:.3f} s ≠ song {want:.3f} s — locked to the song")
    gf = os.path.join(D, "edit", ".assemble-filter.txt")
    os.makedirs(os.path.dirname(gf), exist_ok=True)
    open(gf, "w").write(";\n".join(fil))
    cmd += ["-ss", f"{t0:.3f}", "-i", song, filter_script_flag(), gf, "-map", "[vout]", "-map", f"{len(plan)}:a",
            "-t", f"{want:.4f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", *TAG,
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", os.path.join(D, o.out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed (filtergraph in edit/.assemble-filter.txt):\n" + "\n".join(r.stderr.splitlines()[:4]))
    print(f"{o.out}: {len(plan)} segments, {sum(1 for p in plan if p['x'])} transitions, {want:.2f} s")


def meta():
    """ffmpeg flags that write the workflow source + the source block (None when the skill runs outside the repo)."""
    if not wsrc:
        return [], None
    info = wsrc.source_info()
    return ["-metadata", "comment=" + wsrc.source_string(info)], info


def find_project(dst):
    d = os.path.dirname(os.path.abspath(dst))
    for _ in range(4):
        if os.path.exists(os.path.join(d, "project.json")):
            return d
        d = os.path.dirname(d)
    return None


def record_source(dst, info, step):
    """Write the workflow block into edit/edl.json and a workflow_log line into project.json. A write error only warns;
    it never breaks the exported file."""
    D = info and find_project(dst)
    if not D:
        return
    rel = os.path.relpath(os.path.abspath(dst), D).replace(os.sep, "/")
    try:
        entry = wsrc.log_entry(step, info)
        p = os.path.join(D, "edit", "edl.json")
        if os.path.exists(p):
            edl = json.load(open(p))
            edl["workflow"] = {**info, "export": rel, "at": entry["at"]}
            json.dump(edl, open(p, "w"), indent=1, ensure_ascii=False)
        p = os.path.join(D, "project.json")
        proj = json.load(open(p))
        proj.setdefault("workflow_log", []).append({**entry, "file": rel})
        json.dump(proj, open(p, "w"), ensure_ascii=False, indent=1)
    except (OSError, ValueError) as e:
        print(f"  ! could not record the source in the project: {e}")


def export(o):
    _, v, a = probe(o.src)
    f = "scale=1920:1080:flags=lanczos,setsar=1"
    if o.lut:  # '/' and '\\:' so a Windows drive (C:) is not read as a filtergraph option separator
        lut = Path(o.lut).resolve().as_posix().replace(":", "\\:")
        f = f"scale=in_color_matrix=bt709:in_range=tv,format=gbrp,lut3d=file='{lut}'," + f
    if o.letterbox:  # bars go AFTER the grade (the LUT lifts blacks) and BEFORE text (NG3-08)
        f += f",drawbox=x=0:y=0:w=iw:h=(ih-iw/{o.letterbox})/2:color=black:t=fill" \
             f",drawbox=x=0:y=ih-(ih-iw/{o.letterbox})/2:w=iw:h=(ih-iw/{o.letterbox})/2:color=black:t=fill"
    f += ",format=yuv420p" + (f",noise=c0s={o.grain}:c0f=t" if o.grain else "") + "," + SETP
    q = ["-crf", "14"] if o.intermediate else ["-crf", "18", "-maxrate", "12M", "-bufsize", "24M"]
    audio_args = ["-c:a", "copy"] if a.get("codec_name") == "aac" and int(a.get("bit_rate") or 0) >= 190000 else \
        ["-c:a", "aac", "-b:a", "256k"]
    m, info = meta()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", o.src, "-vf", f, "-c:v", "libx264", "-preset", "medium", *q,
                    *TAG, *audio_args, *m, "-movflags", "+faststart", o.dst], check=True)
    record_source(o.dst, info, "mv-edit export")
    print("done", o.dst, f"({wsrc.source_string(info)})" if info else "")


def vertical(o):
    d = o.t1 - o.t0
    f = (f"crop=ih*9/16:ih:(iw-ih*9/16)*{o.cx}:0,scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p,"
         f"fade=t=in:st=0:d=0.3,fade=t=out:st={d - 0.5:.3f}:d=0.5,{SETP}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{o.t0:.3f}", "-i", o.src, "-t", f"{d:.3f}", "-vf", f,
                    "-af", f"afade=t=in:d=0.3,afade=t=out:st={d - 0.5:.3f}:d=0.5", "-c:v", "libx264", "-preset",
                    "medium", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", *TAG, "-c:a", "aac", "-b:a", "256k",
                    *meta()[0], "-movflags", "+faststart", o.dst], check=True)
    print("done", o.dst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Assemble, export and cut vertical versions of an MV (ffmpeg only, $0).")
    sp = ap.add_subparsers(dest="cmd", required=True)
    g = sp.add_parser("assemble", help="assemble edit/edl.json into edit/assembled.mp4")
    g.add_argument("project"); g.add_argument("--edl", default="edit/edl.json")
    g.add_argument("--out", default="edit/assembled.mp4"); g.add_argument("--size", default="1920x1080")
    g.add_argument("--t0", type=float, default=0.0); g.add_argument("--t1", type=float, default=0.0)
    x = sp.add_parser("export", help="encode the 16:9 delivery file")
    x.add_argument("src"); x.add_argument("dst"); x.add_argument("--letterbox", type=float)
    x.add_argument("--lut"); x.add_argument("--grain", type=int, default=0)
    x.add_argument("--intermediate", action="store_true", help="CRF 14 without a bitrate cap (before a text pass)")
    v = sp.add_parser("vertical", help="cut a 9:16 Shorts version")
    v.add_argument("src"); v.add_argument("dst"); v.add_argument("--t0", type=float, required=True)
    v.add_argument("--t1", type=float, required=True); v.add_argument("--cx", type=float, default=0.5)
    o = ap.parse_args()
    if o.cmd == "assemble" and not os.path.isdir(o.project):
        sys.exit("project folder not found")
    if o.cmd != "assemble":
        os.makedirs(os.path.dirname(os.path.abspath(o.dst)), exist_ok=True)
    {"assemble": assemble, "export": export, "vertical": vertical}[o.cmd](o)
