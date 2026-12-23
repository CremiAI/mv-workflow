"""Shared "process ↔ result" comparison layout: N synced videos stacked vertically, one label per panel. Local ffmpeg, $0.

sketch-to-video uses 2 panels (STORYBOARD / FINAL); dance-to-video uses 3 (RESULT / DEPTH / PREVIS). The panels MUST
have the same length, the same fps and the same zero point (edited from the same EDL — e.g. `assemble-mv.py assemble`
with the same segments) for their picture changes to land on the same frame.

  layout(W, H, ratio, label_h)                     → label strip + picture panel coordinates (even pixels), pure maths, tested
  compose_command(inputs, labels, panels, out, …)  → ffmpeg argument list (labels: drawtext or image + overlay, text_overlay.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from text_overlay import text_filter, escape  # noqa: E402

# bold font for the labels: tried in order, else fontconfig picks one (Windows usually has no fontconfig ⇒ a file is needed)
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/impact.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]


def _even(x):
    return int(round(x / 2.0)) * 2


def layout(W, H, ratio, label_h=120, margin=0):
    """Stack len(ratio) panels vertically in a W×H frame; each panel = a label strip label_h high + a picture with aspect
    ratio[i] (width/height).

    Pictures span the full W (minus a `margin` on both sides); if the total height exceeds H ⇒ every picture shrinks by
    the same factor, centred horizontally. Leftover space is spread evenly above/below/between the panels.
    Returns [{"label": (x, y, w, h), "panel": (x, y, w, h)}], all even integers, inside the frame.
    """
    if not ratio or any(r <= 0 for r in ratio):
        raise ValueError("ratio must be a list of aspect ratios > 0")
    n = len(ratio)
    width = W - 2 * margin
    heights = [width / r for r in ratio]
    remaining = H - n * label_h
    if remaining <= 0:
        raise ValueError(f"a frame {H} high has no room for {n} label strips of {label_h}")
    k = min(1.0, remaining / sum(heights))
    heights = [_even(c * k) for c in heights]
    widths = [_even(width * k if k < 1 else width) for _ in ratio]
    spare = H - n * label_h - sum(heights)
    gap = max(0, spare) / (n + 1)
    out, y = [], gap
    for c, w in zip(heights, widths):
        x = _even((W - w) / 2)
        out.append({"label": (0, _even(y), W, label_h), "panel": (x, _even(y) + label_h, w, c)})
        y += label_h + c + gap
    for b in out:  # keep it inside the frame after rounding
        x, yy, w, h = b["panel"]
        if yy + h > H:
            b["panel"] = (x, H - h - (H - h) % 2, w, h)
    return out


def find_font():
    for f in FONT_CANDIDATES:
        if os.path.exists(f):
            return f
    return None


def _escape(s):
    """Kept for older code — see text_overlay.escape."""
    return escape(s)


def compose_command(inputs, labels, panels, out, W, H, fps=24, audio_from=None, seconds=None, meta=(), font_size=None, text_color="white",
              folder=None):
    """ffmpeg: black W×H background, each video fitted into its panel (aspect kept, black padding), label centred in its
    strip. Audio comes from input audio_from.

    Labels go through text_overlay: drawtext if ffmpeg has it, else a label image + overlay (label files in `folder`,
    default `<output folder>/.labels`).
    """
    folder = folder or os.path.join(os.path.dirname(os.path.abspath(out)), ".labels")
    os.makedirs(folder, exist_ok=True)
    font_size = font_size or max(24, int(panels[0]["label"][3] * 0.55))
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for v in inputs:
        cmd += ["-i", v]
    fil = [f"color=black:s={W}x{H}:r={fps}[n0]"]
    cur = "n0"
    for i, b in enumerate(panels[:len(inputs)]):
        x, y, w, h = b["panel"]
        fil.append(f"[{i}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                   f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[o{i}]")
        nxt = f"n{i + 1}"
        fil.append(f"[{cur}][o{i}]overlay={x}:{y}:shortest=1[{nxt}]")
        cur = nxt
    labels_spec = [{"txt": txt, "size": font_size, "color": text_color, "box": b["label"]} for b, txt in zip(panels, labels)]
    extra_inputs, fc, cur = text_filter(cur, labels_spec, folder, len(inputs), out="t", font=find_font())
    cmd += extra_inputs
    fil += fc
    fil.append(f"[{cur}]format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv[vout]")
    cmd += ["-filter_complex", ";".join(fil), "-map", "[vout]"]
    if audio_from is not None:
        cmd += ["-map", f"{audio_from}:a?", "-c:a", "aac", "-b:a", "256k"]
    if seconds:
        cmd += ["-t", f"{seconds:.4f}"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M",
            "-pix_fmt", "yuv420p", *meta, "-movflags", "+faststart", out]
    return cmd


if __name__ == "__main__":
    sys.exit("library — call it through a package script (e.g. sketch-to-video/scripts/split-screen.py)")
