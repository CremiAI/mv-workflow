"""COARSE checks with ffmpeg + standard Python ($0). They only catch gross defects (black, frozen, wrong length, grid
leak); they do NOT score a clip good/bad — recipe book MQ1-26, STD-17, MQ2-19: ffmpeg pixel/motion scores have failed
three times, do not rebuild them.
"""
import json
import re
import subprocess

W, H = 160, 90


def probe(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,bit_rate,"
                                   "sample_aspect_ratio,color_primaries,color_transfer,color_space",
                                   "-of", "json", p], capture_output=True, text=True, check=True).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    n, d = (v.get("r_frame_rate") or "0/1").split("/")
    return {"dur": float(j["format"].get("duration") or 0), "w": v.get("width"), "h": v.get("height"),
            "fps": round(float(n) / float(d or 1), 3), "sar": v.get("sample_aspect_ratio"), "audio": a,
            "tags": [v.get("color_primaries"), v.get("color_transfer"), v.get("color_space")]}


def intervals(p, vf, key_start, key_dur, dur=None):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-vf", vf, "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    s = [float(x) for x in re.findall(key_start + r"[:=]\s*([\d.]+)", err)]
    d = [float(x) for x in re.findall(key_dur + r"[:=]\s*([\d.]+)", err)]
    if dur and len(s) == len(d) + 1:  # a freeze/black that runs to the end of the file has no duration in the log
        d.append(dur - s[-1])
    return [(round(a, 2), round(b, 2)) for a, b in zip(s, d)]


def black(p, min_s=0.5, dur=None):
    """Near-black stretches ≥ min_s seconds: [(start, length)]."""
    return intervals(p, f"blackdetect=d={min_s}:pix_th=0.10", "black_start", "black_duration", dur)


def frozen(p, min_s=1.0, dur=None):
    """Frozen stretches ≥ min_s seconds (C3: unintended black/frozen frames > 1 s)."""
    return intervals(p, f"freezedetect=n=0.003:d={min_s}", "freeze_start", "freeze_duration", dur)


def gray_frames(p, fps=2):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-vf", f"fps={fps},scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(raw) // (W * H)
    return [raw[i * W * H:(i + 1) * W * H] for i in range(n)]


def _midline_ratio(f):
    """Ratio of the edge strength exactly ACROSS the frame's centre line to the median edge strength at the other
    columns/rows (both axes)."""
    def col(x):
        return sum(abs(f[y * W + x] - f[y * W + x + 1]) for y in range(H)) / H

    def row(y):
        return sum(abs(f[y * W + x] - f[(y + 1) * W + x]) for x in range(W)) / W
    cs = sorted(col(x) for x in range(4, W - 5) if abs(x - (W // 2 - 1)) > 2)
    rs = sorted(row(y) for y in range(4, H - 5) if abs(y - (H // 2 - 1)) > 2)
    mid_c = max(col(W // 2 - 1), col(W // 2 - 2), col(W // 2))
    mid_r = max(row(H // 2 - 1), row(H // 2 - 2), row(H // 2))
    return mid_c / (cs[len(cs) // 2] + 1), mid_r / (rs[len(rs) // 2] + 1), min(mid_c, mid_r)


def grid_leak(p, ratio=6.0, floor=6.0):
    """Suspected leaked 2×2 grid (MQ2-03: ~2 % of clips; edge energy exactly on the centre line on BOTH axes, and an
    absolute difference ≥ `floor` grey levels so a flat frame is not divided by ~0). Calibration: see
    references/grid-leak-calibration.md — no production labels yet ⇒ a flag means 'open the sheet and look', not a
    verdict (MQ1-41)."""
    hits = []
    for i, f in enumerate(gray_frames(p)):
        c, r, absolute = _midline_ratio(f)
        if c >= ratio and r >= ratio and absolute >= floor:
            hits.append(round(i / 2, 1))
    return hits


def contact_sheet(p, dst, dur, n=12, cols=6):
    """12 evenly spaced frames (top row 0→6, bottom row 6→12) for a person to look at; Claude reading this image is $0."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf",
                    f"fps={n / max(dur, 0.1):.4f},scale=320:-2,tile={cols}x{-(-n // cols)}:padding=4:color=white",
                    "-frames:v", "1", "-q:v", "3", dst], check=True)
    return dst
