"""Generate 4 .cube LUTs (33³, Rec.709 display) for the 4 post-production looks. The spatial parts (vignette, halation,
diffusion, edge blur, grain) are not in the LUT — see `apply-look.py`.

Usage:  python make-look-luts.py <out_dir>     → <out_dir>/<look>.cube
The LUTs open in DaVinci Resolve, Premiere/After Effects (Lumetri), CapCut, Final Cut, and ffmpeg `lut3d=file=…`.

Each look = tone curve on LUMA (keeps chroma when darkening, keeps absolute saturation when lifting blacks) → white
balance → shadow / highlight split-tone → saturation by tonal zone → (some looks) skin protection.
"""
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator

N = 33
W = np.array([0.2126, 0.7152, 0.0722])

LOOKS = {
    # Warm dark, single light source (template A, NoviVibes "My Song For You" style): keeps the exposure at the median of
    # our footage (Y≈0.2 — measured 2026-11-21, a curve that pulls this zone down made the MV 35 % darker), blacks lifted
    # slightly like film (~9/255), rolled-off highlights (max white ~235/255), warm balance, warm brown shadows, amber
    # highlights, less saturation in the shadows.
    "warm-dark-single-source": dict(
        curve=[(0, .035), (.1, .10), (.2, .195), (.35, .34), (.5, .49), (.75, .73), (.9, .85), (1, .92)],
        gain=(1.03, 1.0, 0.93), sh_tint=(1.0, 0.55, 0.30), sh_amt=.008, hi_tint=(1.0, 0.62, 0.25), hi_amt=.025,
        sat=(.95, 1.08, 1.05), skin_protect=0.0),
    # Teal-orange: complementary split-tone — teal shadows, orange highlights; gentle S-curve; keeps skin from turning teal.
    "teal-orange": dict(
        curve=[(0, 0), (.1, .09), (.2, .2), (.5, .52), (.75, .78), (.9, .9), (1, .96)],
        gain=(1.0, 1.0, 1.0), sh_tint=(0.0, 0.55, 0.62), sh_amt=.075, hi_tint=(1.0, 0.58, 0.22), hi_amt=.055,
        sat=(1.05, 1.10, 1.0), skin_protect=0.8),
    # Soft film print (Billie Eilish "What Was I Made For?" style): blacks lifted to grey (~23/255 — fade), compressed
    # highlights (~224/255), low contrast, slightly green-cyan shadows, cream highlights, lower saturation (blue lowered more).
    "soft-film-print": dict(
        curve=[(0, .09), (.15, .19), (.3, .33), (.5, .53), (.85, .82), (1, .90)],
        gain=(1.02, 1.0, 0.95), sh_tint=(0.30, 0.62, 0.55), sh_amt=.018, hi_tint=(1.0, 0.85, 0.62), hi_amt=.022,
        sat=(.78, .86, .82), skin_protect=0.0, blue_desat=0.35),
    # Deep black, high contrast (The Weeknd / Chris Stapleton style): blacks crushed below ~6 %, steep midtones,
    # cool neutral shadows, saturation kept (darkening pulls chroma down, so it is compensated).
    "deep-black-high-contrast": dict(
        curve=[(0, 0), (.05, 0), (.2, .17), (.5, .5), (.75, .78), (.9, .92), (1, .98)],
        gain=(1.0, 1.0, 1.0), sh_tint=(0.35, 0.5, 0.75), sh_amt=.012, hi_tint=(1.0, 0.9, 0.78), hi_amt=.010,
        sat=(1.0, 1.05, 1.0), skin_protect=0.0),
}


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def chroma_vec(rgb):
    v = np.array(rgb, float)
    return v - v @ W  # colour offset without brightness


def skin_mask(rgb):
    """Human skin: R > G > B, orange hue 10–55° in the YCbCr plane, saturated enough."""
    y = rgb @ W
    cb, cr = (rgb[..., 2] - y) / 1.8556, (rgb[..., 0] - y) / 1.5748
    hue = (np.degrees(np.arctan2(cr, -cb)) + 360) % 360  # 0° = yellow–orange
    c = np.hypot(cb, cr)
    in_hue = smooth(0, 15, hue) * (1 - smooth(55, 75, hue))
    return in_hue * smooth(0.02, 0.06, c) * smooth(0.08, 0.2, y)


def apply_look(rgb, p):
    rgb = rgb * np.array(p["gain"])
    y = rgb @ W
    curve = PchipInterpolator(*zip(*p["curve"]))
    y2 = np.clip(curve(np.clip(y, 0, 1)), 0, 1)
    s = np.where(y2 < y, (y2 / np.maximum(y, 1e-4)) ** 0.8, 1.0)
    rgb = y2[..., None] + (rgb - y[..., None]) * s[..., None]
    y = y2
    lo, hi = 1 - smooth(0.05, 0.5, y), smooth(0.45, 0.95, y)
    protect = 1 - p.get("skin_protect", 0) * skin_mask(np.clip(rgb, 0, 1))
    rgb = rgb + (chroma_vec(p["sh_tint"]) * p["sh_amt"] * (lo * protect)[..., None]
                 + chroma_vec(p["hi_tint"]) * p["hi_amt"] * hi[..., None])
    sat = p["sat"][0] * lo + p["sat"][2] * hi + p["sat"][1] * np.clip(1 - lo - hi, 0, 1)
    yy = rgb @ W
    if p.get("blue_desat"):
        blue = smooth(0.0, 0.08, rgb[..., 2] - np.maximum(rgb[..., 0], rgb[..., 1]))
        sat = sat * (1 - p["blue_desat"] * blue)
    rgb = yy[..., None] + (rgb - yy[..., None]) * sat[..., None]
    return np.clip(rgb, 0, 1)


def write_cube(path, title, p):
    g = np.linspace(0, 1, N)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # .cube: R varies fastest
    rgb = np.stack([r, gg, b], -1).reshape(-1, 3)
    out = apply_look(rgb, p)
    with open(path, "w") as fh:
        fh.write(f'TITLE "{title}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        fh.writelines(f"{x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in out)


if __name__ == "__main__":
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    for name, p in LOOKS.items():
        write_cube(os.path.join(out_dir, f"{name}.cube"), name, p)
        print("wrote", name)
