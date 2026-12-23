"""Apply a post-production look to the assembled MV, 0 credits, ffmpeg only. Runs on macOS and Windows.

  python3 -I .claude/skills/mv-edit/scripts/looks/apply-look.py <look> <in.mp4> <out.mp4> [start_s] [duration_s]

look: warm-dark-single-source | teal-orange | soft-film-print | deep-black-high-contrast
Order (recipe book MQ1-16): colour/tone LUT → diffusion (less micro detail) → halation blended in RGB (gbrp; blending in
YUV gives a magenta cast) → edge blur (fake depth of field) → vignette (light falloff) → grain LAST, luma only.
Decode/encode forced to BT.709 (Cremi's assembled files carry no colour tags; letting ffmpeg guess uses BT.601 and shifts colours).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]  # <repo>/.claude/skills/mv-edit/scripts/looks

# diffusion(opacity sigma) halation(threshold sigma opacity) edge-blur(sigma) vignette(angle in radians: 0.628 = PI/5
# darkens the whole frame 17 %, corners keep 52 %; 0.30 corners keep ~86 %) grain
LOOKS = {
    "warm-dark-single-source":  (("0", "1"), ("170", "14", "0.45"), 3, "0.45", 5),
    "teal-orange":              (("0", "1"), ("0", "0", "0"), 0, "0.30", 3),
    "soft-film-print":          (("0.20", "4"), ("165", "10", "0.35"), 3, "0.30", 7),
    "deep-black-high-contrast": (("0", "1"), ("0", "0", "0"), 0, "0.30", 4),
}


def filter_path(p):
    """File path inside a filtergraph: '/' and '\\:' so a Windows drive (C:) is not read as an option separator."""
    return "'" + Path(p).resolve().as_posix().replace(":", "\\:") + "'"


def venv_python():
    if os.environ.get("MV_PY"):
        return os.environ["MV_PY"]
    p = REPO / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(p) if p.exists() else sys.executable


def probe(path, entries, stream=True):
    a = ["ffprobe", "-v", "error"] + (["-select_streams", "v:0"] if stream else []) + \
        ["-show_entries", entries, "-of", "csv=p=0", path]
    return subprocess.run(a, capture_output=True, text=True, check=True).stdout.strip()


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    look, src, dst = argv[0], argv[1], argv[2]
    ss = argv[3] if len(argv) > 3 and argv[3] else ""
    dur = argv[4] if len(argv) > 4 and argv[4] else ""
    if look not in LOOKS:
        sys.exit(f"unknown look: {look} (choose from {', '.join(LOOKS)})")
    cube = HERE / f"{look}.cube"
    if not cube.exists():  # the LUT is generated once by make-look-luts.py (numpy + scipy in the repo venv)
        r = subprocess.run([venv_python(), str(HERE / "make-look-luts.py"), str(HERE)], capture_output=True)
        if r.returncode or not cube.exists():
            sys.exit(f"could not generate {cube} (needs numpy + scipy)")
    (dop, dsg), (ht, hsg, hop), edge, vig, grain = LOOKS[look]
    w, h = probe(src, "stream=width,height").split(",")[:2]
    with tempfile.TemporaryDirectory() as tmp:
        mask = os.path.join(tmp, "mask.png")
        # edge-blur mask: white at the edges, black in the middle
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        f"color=white:s={w}x{h},format=gray,vignette=angle=PI/2.4",
                        "-vf", "negate,lut=c0='val*val/255'", "-frames:v", "1", mask], check=True)
        g = f"[0:v]scale=in_color_matrix=bt709:in_range=tv,format=gbrp,lut3d=file={filter_path(cube)}[g];"
        cur = "g"
        if dop != "0":
            g += f"[{cur}]split[da][db];[db]gblur=sigma={dsg}[dbb];[da][dbb]blend=all_mode=normal:all_opacity={dop}[d];"
            cur = "d"
        if ht != "0":
            g += (f"[{cur}]split[ha][hb];[hb]lutrgb=r='clip((val-{ht})*3,0,255)':g='clip((val-{ht})*1.3,0,255)'"
                  f":b='clip((val-{ht})*0.45,0,255)',format=gbrp,gblur=sigma={hsg}[hg];")
            g += f"[ha][hg]blend=all_mode=screen:all_opacity={hop}[h];"
            cur = "h"
        if edge:
            g += f"[1:v]format=gray,format=gbrp[m];[{cur}]split[ea][eb];[eb]gblur=sigma={edge}[ebb];[ea][ebb][m]maskedmerge[e];"
            cur = "e"
        g += f"[{cur}]vignette=angle={vig},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,noise=c0s={grain}:c0f=t[out]"
        cat = (["-ss", ss] if ss else []) + (["-t", dur] if dur else [])
        # the mask is only loaded when the look uses edge blur: an endlessly looping input not connected to the graph makes ffmpeg run forever
        d_mask = dur or probe(src, "format=duration", stream=False)
        mask_in = ["-loop", "1", "-t", d_mask, "-i", mask] if edge else []
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *cat, "-i", src, *mask_in,
                        "-filter_complex", g, "-map", "[out]", "-map", "0:a?", "-shortest", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "18", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-colorspace", "bt709", "-color_range", "tv", "-c:a", "copy", dst], check=True)
    print(f"done {look} → {dst}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except subprocess.CalledProcessError as e:
        sys.exit(f"ffmpeg/ffprobe failed (exit {e.returncode})")
