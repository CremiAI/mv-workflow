"""Draw text on video whether ffmpeg HAS the `drawtext` filter or NOT (Homebrew ffmpeg / macOS runners lack libfreetype).

Three modes, detected automatically, no configuration:
  1. `drawtext` — ffmpeg has the filter ⇒ use it as before (best looking, keeps accents).
  2. `pillow`   — no drawtext, Pillow available ⇒ render a PNG label (transparent background), then `overlay`; keeps
     accents.
  3. `pixel`    — neither ⇒ PNG label from the built-in 5×7 pixel font (pixel_font.py, standard library, UPPER CASE
     without accents only: "Über" → "UBER"); still `overlay`.
A label image that fails to render (write error…) ⇒ that label is dropped, a WARNING goes to stderr, the edit goes on.

Force a mode (to test a fallback on a machine that has drawtext): env var `CREMI_LABEL_MODE=drawtext|pillow|pixel|none`.

  text_mode()                           → the mode in use
  text_filter(base, labels, folder, …)  → (extra image inputs, filter_complex parts) for a list of labels on branch `base`
"""
import functools
import os
import shutil
import subprocess
import sys
import unicodedata
import zlib
import struct

from pixel_font import GLYPH, HEIGHT as G_HEIGHT, WIDTH as G_WIDTH

MODES = ("drawtext", "pillow", "pixel", "none")
COLOR_NAMES = {"black": (0, 0, 0), "white": (255, 255, 255), "yellow": (255, 255, 0), "red": (255, 0, 0)}


@functools.lru_cache(maxsize=None)
def has_drawtext(ffmpeg="ffmpeg"):
    """Whether ffmpeg has the drawtext filter (reads `ffmpeg -filters`)."""
    if not shutil.which(ffmpeg):
        return False
    try:
        out = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(len(d.split()) > 1 and d.split()[1] == "drawtext" for d in out.splitlines())


def has_pillow():
    try:
        import PIL.ImageDraw  # noqa: F401  (only checks that Pillow is there)
        return True
    except ImportError:
        return False


def text_mode():
    forced = os.environ.get("CREMI_LABEL_MODE", "").strip()
    if forced:
        if forced not in MODES:
            raise ValueError(f"CREMI_LABEL_MODE={forced!r} — accepted values: {', '.join(MODES)}")
        return forced
    if has_drawtext():
        return "drawtext"
    return "pillow" if has_pillow() else "pixel"


def color_rgb(color):
    if color in COLOR_NAMES:
        return COLOR_NAMES[color]
    s = color.lower().removeprefix("0x").removeprefix("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def escape(s):
    """Escape text for drawtext / paths inside a filtergraph."""
    return s.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def strip_accents(s):
    s = s.replace("đ", "d").replace("Đ", "D").replace("—", "-").replace("–", "-")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def _write_png(p, w, h, px):
    """px: RGBA bytearray w*h*4 → PNG (standard library)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(p, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def pixel_font_image(p, txt, size, color, spacing=10):
    """5×7 pixel font scaled to the font size; multi-line; unknown characters ⇒ '?'. Returns (w, h)."""
    k = max(1, int(size / (G_HEIGHT + 2)))  # floor: pixel letters are wider than a TTF of the same size, do not overflow the panel
    rows = strip_accents(txt).upper().split("\n")
    cell_w, cell_h = (G_WIDTH + 1) * k, G_HEIGHT * k
    w = max(1, max(len(d) for d in rows) * cell_w)
    h = len(rows) * cell_h + (len(rows) - 1) * spacing
    px = bytearray(w * h * 4)
    r, g, b = color_rgb(color)
    for i, d in enumerate(rows):
        y0 = i * (cell_h + spacing)
        for j, c in enumerate(d):
            for gy, row in enumerate(GLYPH.get(c, GLYPH["?"])):
                for gx in range(G_WIDTH):
                    if row >> (G_WIDTH - 1 - gx) & 1:
                        for yy in range(y0 + gy * k, y0 + (gy + 1) * k):
                            a = (yy * w + j * cell_w + gx * k) * 4
                            px[a:a + 4 * k] = bytes((r, g, b, 255)) * k
    _write_png(p, w, h, px)
    return w, h


def pillow_image(p, txt, size, color, font=None, spacing=10):
    from PIL import Image, ImageDraw, ImageFont
    try:
        f = ImageFont.truetype(font, size) if font else ImageFont.load_default(size=size)
    except (OSError, TypeError):
        f = ImageFont.load_default()
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new("RGBA", (1, 1))).multiline_textbbox((0, 0), txt, font=f, spacing=spacing)
    w, h = max(1, x1 - min(0, x0)), max(1, y1 - min(0, y0))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).multiline_text((-min(0, x0), -min(0, y0)), txt, font=f, fill=color_rgb(color) + (255,), spacing=spacing)
    im.save(p)
    return w, h


def label_image(p, txt, size, color, font=None, mode=None):
    """Render a label image in mode `mode` (pillow | pixel). Error ⇒ None + a warning."""
    mode = mode or text_mode()
    try:
        return pillow_image(p, txt, size, color, font) if mode == "pillow" else pixel_font_image(p, txt, size, color)
    except Exception as e:  # labels are secondary: a broken one is dropped, not the whole video
        warnings(f"could not render the label image {txt[:30]!r} ({type(e).__name__}: {e}) — label dropped")
        return None


@functools.lru_cache(maxsize=None)
def _report_mode(mode):
    if os.environ.get("CREMI_LABEL_MODE", "").strip():
        warnings(f"label mode forced with CREMI_LABEL_MODE={mode}")
    elif mode == "pillow":
        warnings("ffmpeg has no drawtext filter — labels drawn as Pillow images + overlay")
    elif mode == "pixel":
        warnings("ffmpeg has no drawtext and Python has no Pillow — labels use the built-in pixel font (UPPER CASE, "
                 "no accents). Nicer text: install an ffmpeg with libfreetype, or run with a .venv that has Pillow")


def warnings(msg):
    print(f"  ⚠ label WARNING: {msg}", file=sys.stderr)


def text_filter(base, labels, folder, n_inputs, out="vlabel", font=None):
    """Labels `labels` on filter branch `base` (e.g. "0:v" or "n2") → (extra ffmpeg inputs, filter parts, output label).

    labels: [{"txt", "size", "color", "x", "y"}] (top-left corner), or "box": (x, y, w, h) instead of x, y to centre in
    the box; add "enable": an ffmpeg expression so the label only shows in a time range. `n_inputs` = number of inputs
    already there (the label images are appended after them).
    """
    mode, inputs, fil, cur = text_mode(), [], [], base
    if labels:
        _report_mode(mode)
    if mode == "none" and labels:
        warnings(f"CREMI_LABEL_MODE=none — {len(labels)} label(s) dropped")
    for i, c in enumerate(labels):
        en = f":enable='{c['enable']}'" if c.get("enable") else ""
        if mode == "drawtext":
            p = os.path.join(folder, f"label-{i}.txt")  # textfile: no character escaping needed, keeps accents
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(c["txt"])
            if "box" in c:
                x, y, w, h = c["box"]
                pos = f"x={x}+({w}-text_w)/2:y={y}+({h}-text_h)/2"
            else:
                pos = f"x={c['x']}:y={c['y']}"
            ff = f"fontfile='{escape(font)}':" if font else ""
            fil.append(f"[{cur}]drawtext={ff}textfile='{escape(os.path.abspath(p))}':expansion=none:"
                       f"fontcolor={c.get('color', 'white')}:fontsize={c['size']}:line_spacing=10:{pos}{en}[{out}{i}]")
        elif mode == "none":
            continue
        else:
            p = os.path.join(folder, f"label-{i}.png")
            size_wh = label_image(p, c["txt"], c["size"], c.get("color", "white"), font, mode)
            if not size_wh:
                continue
            if "box" in c:
                x, y, w, h = c["box"]
                x, y = x + (w - size_wh[0]) // 2, y + (h - size_wh[1]) // 2
            else:
                x, y = c["x"], c["y"]
            inputs += ["-i", p]
            fil.append(f"[{cur}][{n_inputs + len(inputs) // 2 - 1}:v]overlay={x}:{y}{en}[{out}{i}]")
        cur = f"{out}{i}"
    return inputs, fil, cur
