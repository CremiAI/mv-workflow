#!/usr/bin/env python3
"""Lyric music video renderer, driven by <project>/project.json (see references/project_schema.md).

  python3 render.py <project_dir> lyrics          -> build/lyrics_16x9.ass, build/lyrics_9x16.ass
  python3 render.py <project_dir> preview [N] [fmt] -> build/preview_<fmt>.mp4 (first N cuts, song + lyrics; fmt 16x9 or 9x16)
  python3 render.py <project_dir> edit             -> build/edit_16x9.mp4, build/edit_9x16.mp4 (picture + transitions)
  python3 render.py <project_dir> final            -> <output_name>_16x9.mp4, _9x16.mp4 (edit + lyrics + song)
  python3 render.py <project_dir> stills           -> build/check/*.jpg (contact sheets + 9:16 safe-zone overlay)
  python3 render.py <project_dir> shorts           -> shorts/<output_name>_Short_<name>.mp4 (full-screen 9:16)
  python3 render.py <project_dir> all              -> lyrics, edit, final, stills

Segments are cached in build/segments*/ with a key file, so changing a shot's clip, the EDL or a cut
time only re-renders the affected segments. Nothing here calls a paid API.

v2: before building the edit (preview / edit / all / shorts) every cut is snapped to the nearest beat within a
small window (beats.py); lyric timing never moves. Off: "beat_snap": false in project.json.
v2.1: no "dissolve" transition any more (ffmpeg's is a random-pixel speckle, not a film dissolve): it renders as
"fade", also where an older project.json names it. A project without an edl gets one from auto_edl.py.
"""
import json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402
_env.ensure(("numpy", "PIL", "imageio_ffmpeg"))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402
import imageio_ffmpeg  # noqa: E402
import beats  # noqa: E402  (same folder; v2 beat snap)

FF = imageio_ffmpeg.get_ffmpeg_exe()

# ---------------------------------------------------------------- config
if len(sys.argv) < 3:
    print(__doc__); sys.exit(1)
os.chdir(os.path.abspath(sys.argv[1]))
P = json.load(open("project.json"))
STEP = sys.argv[2]
FPS = P.get("fps", 30)
TITLE, ARTIST = P["title"], P["artist"].upper()
SONG = P["song"]
OUT = P.get("output_name") or f"{P['artist']}_{P['title']}".replace(" ", "_")
SHOTS = {s["n"]: s for s in P["shots"]}
EDL = [tuple(e) for e in P["edl"]]                     # (start, shot, use_tail)
TITLES = [tuple(t) for t in P.get("title_cards", [])]  # (start, end) of ARTIST / TITLE cards
CX = {int(k): v for k, v in P.get("cx", {}).items()}   # subject centre 0..1 for the 9:16 1:1 window
CXF = {int(k): v for k, v in P.get("cx_full", P.get("cx", {})).items()}  # for full-screen 9:16 crops
SECTIONS = sorted(P.get("sections", [{"start": 0, "kind": "verse"}]), key=lambda s: s["start"])
ALIAS = {"dissolve": "fade"}                            # v2.1: never the speckle dissolve
FX_OVERRIDE = {float(k): ALIAS.get(v, v) for k, v in P.get("fx_override", {}).items()}
CREAM = P.get("lyric_color_ass", "&H00C8E7F7")        # #F7E7C8 in ASS BGR
CLIP_SECS = P.get("video", {}).get("duration", 5)
os.makedirs("build/check", exist_ok=True)
if STEP in ("preview", "edit", "all", "shorts"):       # v2: cuts land on the beat (beats.py); lyrics never move
    _edl, P["shorts"], _fxo, _report = beats.snap_project(P, SONG)
    print("\n".join(_report), flush=True)
    EDL = [tuple(e) for e in _edl]
    FX_OVERRIDE = {float(k): ALIAS.get(v, v) for k, v in _fxo.items()}


def probe_dur(path):
    r = subprocess.run([FF, "-i", path], capture_output=True, text=True)
    for ln in r.stderr.splitlines():
        if "Duration:" in ln:
            h, m, s = ln.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(f"cannot read duration of {path}")


DUR = P.get("duration") or probe_dur(SONG)


def clip(n):
    s = SHOTS[n]
    if s.get("clip"):
        return s["clip"]
    v = s.get("version", 1)
    return f"clips/{n:02d}_{s['name']}{'_v%d' % v if v > 1 else ''}.mp4"


def run(cmd):
    print(" ".join(str(c) for c in cmd[:6]), "...", flush=True)
    subprocess.run(cmd, check=True)


def ts(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


# ---------------------------------------------------------------- fonts
F = P.get("fonts", {})
SERIF, SANS = F.get("serif", "Baskerville"), F.get("sans", "Avenir Next")
SERIF_F = (F.get("serif_file", "fonts/Baskerville.ttc"), F.get("serif_index", 3))   # Bold Italic face
SANS_F = (F.get("sans_file", "fonts/Avenir Next.ttc"), F.get("sans_index", 7))      # Regular face
os.makedirs("fonts", exist_ok=True)
for path, sysf in ((SERIF_F[0], "/System/Library/Fonts/Supplemental/Baskerville.ttc"),
                   (SANS_F[0], "/System/Library/Fonts/Avenir Next.ttc")):
    if not os.path.exists(path) and os.path.exists(sysf):
        subprocess.run(["cp", sysf, path])
_fc = {}


def text_w(text, font, size, spacing=0):
    """approximate rendered width in PlayRes px (libass sizes fonts by ascent+descent)."""
    if font not in _fc:
        _fc[font] = ImageFont.truetype(font[0], 200, index=font[1])
    f = _fc[font]; a, d = f.getmetrics()
    return f.getlength(text) * size / (a + d) + spacing * len(text)


def fit(text, font, size, maxw, spacing_ratio=0.0, minsize=20):
    s = size
    while s > minsize and text_w(text, font, s, int(s * spacing_ratio)) > maxw:
        s -= 2
    return s


# ---------------------------------------------------------------- lyrics (style: "stacked poster")
# small spaced caps lead-in + big bold-italic serif payoff (last 1-3 words)
SAFE9 = dict(top=270, bottom=1250, left=190, right=890)   # strictest of TikTok / Shorts / Reels
LAYOUT = {
    # an, x, y_pay (bottom of payoff line), big, small, max text width
    "16x9": dict(an=1, x=120, y_pay=1000, big=138, small=32, maxw=1680, W=1920, H=1080, tag=34, tag_pos="\\an7\\pos(120,70)"),
    "9x16": dict(an=2, x=540, y_pay=1238, big=108, small=30, maxw=680, W=1080, H=1920, tag=38, tag_pos="\\pos(540,310)"),
}


def split_poster(text):
    w = text.split(); n = len(w); k = min(3, max(1, n // 2))
    return " ".join(w[:-k]).upper(), " ".join(w[-k:])


def build_ass(lines, titles, total, fmt, path, tag=False):
    L = LAYOUT[fmt]; an, x, yp, big, small, maxw = L["an"], L["x"], L["y_pay"], L["big"], L["small"], L["maxw"]
    sp = int(small * 0.42)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {L['W']}
PlayResY: {L['H']}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Lead,{SANS},{small},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,{sp},0,1,0,0,{an},0,0,0,1
Style: Pay,{SERIF},{big},{CREAM},{CREAM},&H00000000,&H00000000,1,1,0,0,100,100,0,0,1,0,0,{an},0,0,0,1
Style: LeadSh,{SANS},{small},&H28000000,&H28000000,&H00000000,&H00000000,0,0,0,0,100,100,{sp},0,1,0,0,{an},0,0,0,1
Style: PaySh,{SERIF},{big},&H60000000,&H60000000,&H00000000,&H00000000,1,1,0,0,100,100,0,0,1,0,0,{an},0,0,0,1
Style: Tag,{SANS},{L['tag']},&H20FFFFFF,&H20FFFFFF,&H60000000,&H90000000,0,0,0,0,100,100,6,0,1,1,1,8,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev, widest = [], 0

    def put(t0, t1, lead, pay):
        nonlocal widest
        ps = fit(pay, SERIF_F, big, maxw, 0, int(big * 0.5))
        ls = fit(lead, SANS_F, small, maxw, 0.42) if lead else small
        widest = max(widest, text_w(pay, SERIF_F, ps), text_w(lead, SANS_F, ls, int(ls * 0.42)) if lead else 0)
        yl = yp - int(ps * 0.95) - 4
        for sh, dx, dy, lay in (("Sh", 3, 5, 0), ("", 0, 0, 1)):
            bl, bp = ("\\blur4", "\\blur10") if sh else ("\\blur0.4", "\\blur0.5")
            if lead:
                ev.append(f"Dialogue: {lay},{ts(t0)},{ts(t1)},Lead{sh},,0,0,0,,"
                          f"{{\\fad(350,300)\\fs{ls}\\fsp{int(ls * 0.42)}{bl}\\move({x + dx},{yl + dy + 10},{x + dx},{yl + dy},0,400)}}{lead}")
            ev.append(f"Dialogue: {lay},{ts(t0 + 0.12)},{ts(t1)},Pay{sh},,0,0,0,,"
                      f"{{\\fad(420,300)\\fs{ps}{bp}\\move({x + dx},{yp + dy + 16},{x + dx},{yp + dy},0,500)}}{pay}")

    for i, l in enumerate(lines):
        t0 = max(0.0, l["start"] - 0.2)
        nxt = lines[i + 1]["start"] - 0.25 if i + 1 < len(lines) else l["end"] + 2
        t1 = min(nxt, l["end"] + 1.4, total - 0.05)
        for a, b in titles:                       # a lyric never runs under a title card
            if t0 < a < t1:
                t1 = a - 0.15
        if t1 - t0 > 0.4:
            put(t0, t1, *split_poster(l["text"]))
    for a, b in titles:
        put(a, b, ARTIST, TITLE)
    if tag:
        ev.append(f"Dialogue: 2,{ts(0)},{ts(total)},Tag,,0,0,0,,{{{L['tag_pos']}\\fad(400,400)}}"
                  f"{ARTIST}  ·  {TITLE.upper()}")
    open(path, "w").write(head + "\n".join(ev) + "\n")
    return widest


def lyrics():
    lines = json.load(open("timed_lines.json"))
    for fmt in ("16x9", "9x16"):
        w = build_ass(lines, TITLES, DUR, fmt, f"build/lyrics_{fmt}.ass", tag=bool(P.get("title_tag")))
        print(f"build/lyrics_{fmt}.ass  widest text {w:.0f}px (limit {LAYOUT[fmt]['maxw']})")


# ---------------------------------------------------------------- segments
FEATHER = 170


def feather_mask():
    p = "build/feather_mask.png"
    if not os.path.exists(p):
        m = Image.new("L", (1080, 1080), 255); px = m.load()
        for y in range(FEATHER):
            t = y / FEATHER; v = int(255 * t * t * (3 - 2 * t))
            for x in range(1080):
                px[x, y] = v; px[x, 1079 - y] = v
        m.save(p)
    return p


def segment(n, dur, tail, out, mode):
    """mode: 16x9 | 9x16 (sharp 1:1 window, feathered edges, over blur) | full9 (full-screen 9:16 crop)."""
    key = f"{clip(n)}|{os.path.getmtime(clip(n)):.0f}|{dur:.3f}|{tail}|{mode}|{CX.get(n)}|{CXF.get(n)}"
    if os.path.exists(out) and os.path.exists(out + ".key") and open(out + ".key").read() == key:
        return
    speed = max(0.5, min(0.8, CLIP_SECS / dur))          # gentle slow motion
    src_len = min(CLIP_SECS, dur * speed)
    ss = (CLIP_SECS - src_len - 0.05) if tail else 0.0
    pad = max(0.0, dur - src_len / speed)
    base = (f"trim=start={ss:.3f}:duration={src_len:.3f},setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS},"
            "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
            f"tpad=stop_mode=clone:stop_duration={pad + 0.1:.3f},trim=duration={dur:.3f},"
            "eq=saturation=0.9:contrast=1.03,setsar=1")
    ins = ["-i", clip(n)]
    if mode == "16x9":
        vf = base
    elif mode == "full9":
        cx = CXF.get(n, 0.5)
        vf = (f"{base},scale=-2:1920:flags=lanczos,crop=1080:1920:x='min(max(0\\,{cx}*iw-540)\\,iw-1080)':y=0,"
              "unsharp=5:5:0.4,setsar=1")
    else:
        cx = CX.get(n, 0.5)
        ins += ["-loop", "1", "-i", feather_mask()]
        vf = (f"{base},split[a][b];[a]scale=-2:1920,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.08[bg];"
              f"[b]crop=1080:1080:x='min(max(0\\,{cx}*1920-540)\\,840)':y=0,scale=1080:1080,format=yuva420p[f0];"
              "[1:v]format=gray[m];[f0][m]alphamerge[fg];[bg][fg]overlay=0:300:shortest=1,format=yuv420p,setsar=1")
    run([FF, "-y", "-loglevel", "error", *ins, "-filter_complex", vf, "-an", "-t", f"{dur:.3f}",
         "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", out])
    open(out + ".key", "w").write(key)


# ---------------------------------------------------------------- transitions
CHORUS_FX = ["smoothleft", "smoothup", "smoothright", "smoothdown"]
CALM_FX = ["fade", "hblur"]
DUR_FX = {"fadewhite": 0.45, "fadeblack": 0.7, "fadeslow": 1.0, "fade": 0.7, "hblur": 0.7}
_CHORUSES = [s["start"] for s in SECTIONS if s["kind"] == "chorus"]
LAST_CHORUS = max(_CHORUSES) if len(_CHORUSES) > 1 else 1e9   # zoom punch on every cut of the LAST of 2+ choruses


def section_at(t):
    cur = SECTIONS[0]
    for s in SECTIONS:
        if s["start"] <= t + 0.3:
            cur = s
    return cur


def fx_for(t, k_chorus, k_calm):
    """(transition, duration, zoom_punch) for a cut at time t, chosen from the song section."""
    if round(t, 2) in FX_OVERRIDE:
        nm = FX_OVERRIDE[round(t, 2)]; return nm, DUR_FX.get(nm, 0.45), nm == "fadewhite"
    s = section_at(t); entry = abs(s["start"] - t) < 0.3; kind = s["kind"]
    if kind == "chorus" and entry:
        return "fadewhite", 0.45, True                     # flash + punch into each chorus
    if kind == "pre" and entry:
        return "fadeblack", 0.7, False                     # dip to black before the build
    if kind in ("break", "bridge") and entry:
        return "fadeslow", 1.0, False
    if kind == "chorus":
        return CHORUS_FX[k_chorus % 4], 0.45, s["start"] >= LAST_CHORUS
    if kind == "bridge":
        return "fadeslow", 1.0, False
    if kind == "break":
        return "fade", 0.8, False
    return CALM_FX[k_calm % len(CALM_FX)], 0.7, False


def plan(cut_times):
    out, kc, kk = [], 0, 0
    for t in cut_times:
        f = fx_for(t, kc, kk); out.append(f)
        if f[0] in CHORUS_FX: kc += 1
        if f[0] in CALM_FX: kk += 1
    return out


def light_leak(W, H, secs=1.8):
    """warm light leak sweeping across (black = transparent under a screen blend)."""
    path = f"build/leak_{W}x{H}.mp4"
    if os.path.exists(path):
        return path
    n = int(secs * FPS); w, h = W // 4, H // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tmp = path + "_frames"; os.makedirs(tmp, exist_ok=True)
    for i in range(n):
        p = i / (n - 1); a = math.sin(math.pi * p)
        cx = w * (-0.2 + 1.4 * p); cy = h * (0.35 + 0.15 * math.sin(p * 3))
        d = np.sqrt(((xx - cx) / (w * 0.45)) ** 2 + ((yy - cy) / (h * 0.75)) ** 2)
        g = np.clip(1 - d, 0, 1) ** 1.6 * a
        img = np.stack([g * 255, g * 150, g * 70], -1).astype(np.uint8)
        Image.fromarray(img).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR).save(f"{tmp}/{i:04d}.png")
    run([FF, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/%04d.png",
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", path])
    return path


def assemble(segs, rel_cuts, fx, total, W, H, leak_times, fade_in, out, ass=None, audio=None):
    """xfade chain centred on each original cut (so lyric sync is untouched) + light leaks (+ lyrics + audio)."""
    n = len(segs); ins, fl = [], []
    for i, sg in enumerate(segs):
        ins += ["-i", sg]
        head = fx[i - 1][1] / 2 if i > 0 else 0
        tl = fx[i][1] / 2 if i < n - 1 else 0
        f = (f"[{i}:v]settb=AVTB,fps={FPS},format=yuv420p,"
             f"tpad=start_mode=clone:start_duration={head:.3f}:stop_mode=clone:stop_duration={tl:.3f}")
        if i > 0 and fx[i - 1][2]:          # zoom punch-in on the new shot
            z = f"if(lt(t\\,{head:.3f})\\,1.12\\,1+0.12*max(0\\,1-(t-{head:.3f})/0.55))"
            f += f",scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame,crop={W}:{H}"
        fl.append(f + f"[s{i}]")
    prev = "s0"
    for k in range(n - 1):
        nm, d, _ = fx[k]
        fl.append(f"[{prev}][s{k + 1}]xfade=transition={nm}:duration={d:.3f}:offset={rel_cuts[k + 1] - d / 2:.3f}[x{k}]")
        prev = f"x{k}"
    leak = light_leak(W, H)
    leak_times = [t for t in leak_times if 0 <= t < total - 1]
    base = n
    ins += ["-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={FPS}:d={total:.3f}"]
    fl.append(f"[{base}:v]format=gbrp[lb0]")
    for j, t in enumerate(leak_times):
        ins += ["-itsoffset", f"{t:.3f}", "-i", leak]
        fl.append(f"[lb{j}][{base + 1 + j}:v]overlay=eof_action=pass:format=gbrp[lb{j + 1}]")
    # blend in RGB: a screen blend in YUV turns the whole picture magenta
    tail = f",ass={ass}:fontsdir=fonts" if ass else ""
    fl.append(f"[{prev}]format=gbrp[vid];[lb{len(leak_times)}]format=gbrp[lk];[vid][lk]blend=all_mode=screen:all_opacity=0.5,"
              f"format=yuv420p,fade=t=in:st=0:d={fade_in},fade=t=out:st={max(0, total - 2.5):.2f}:d=2.5,setsar=1{tail}[out]")
    amap = []
    if audio:
        a, b = audio
        ins += ["-ss", f"{a:.3f}", "-t", f"{total:.3f}", "-i", SONG]
        ai = base + 1 + len(leak_times)
        fl.append(f"[{ai}:a]afade=t=in:st=0:d=0.15,afade=t=out:st={total - 1.4:.2f}:d=1.4[aout]")
        amap = ["-map", "[aout]", "-c:a", "aac", "-b:a", "256k"]
    run([FF, "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(fl), "-map", "[out]", *amap,
         "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", out])


def leak_times_full():
    t = [0.3] + [s["start"] - 0.6 for s in SECTIONS if s["kind"] in ("break", "bridge", "outro")]
    return sorted(set(round(x, 2) for x in t))


def edit(fmts=("16x9", "9x16"), limit=None, with_audio=False):
    n = min(limit or len(EDL), len(EDL))                 # `preview 14` on a 12-cut video renders all 12
    cuts = [e[0] for e in EDL[:n]]
    fx = plan(cuts[1:])
    total = (EDL[n][0] if n < len(EDL) else DUR) - cuts[0]
    outs = []
    for fmt in fmts:
        W, H = (1920, 1080) if fmt == "16x9" else (1080, 1920)
        sd = f"build/segments_{fmt}"; os.makedirs(sd, exist_ok=True)
        segs = []
        for i in range(n):
            t0, shot, tail = EDL[i]
            t1 = EDL[i + 1][0] if i + 1 < len(EDL) else DUR
            sg = f"{sd}/{i:02d}.mp4"; segment(shot, t1 - t0, tail, sg, fmt); segs.append(sg)
        out = f"build/edit_{fmt}.mp4" if limit is None else f"build/preview_{fmt}.mp4"
        assemble(segs, cuts, fx, total, W, H, leak_times_full(), 1.2, out,
                 ass=(f"build/lyrics_{fmt}.ass" if with_audio else None), audio=((0, total) if with_audio else None))
        outs.append(out)
    for c, f in zip(cuts[1:], fx):
        print(f"  cut {c:7.2f}  {f[0]:<11} {f[1]:.2f}s{'  + zoom punch' if f[2] else ''}")
    return outs


def final():
    for fmt in ("16x9", "9x16"):
        out = f"{OUT}_{fmt}.mp4"
        run([FF, "-y", "-loglevel", "error", "-i", f"build/edit_{fmt}.mp4", "-i", SONG,
             "-vf", f"setsar=1,ass=build/lyrics_{fmt}.ass:fontsdir=fonts", "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out])
        print("wrote", out)


# ---------------------------------------------------------------- checks
def grab(src, t, path, scale=None):
    vf = ["-vf", f"scale={scale}"] if scale else []
    run([FF, "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", *vf, path])


def safe_sheet(src, times, out):
    """9:16 frames with the platform-UI zones shaded red: no lyric may touch red."""
    tiles = []
    for t in times:
        f = f"build/check/_f{t:.1f}.png"; grab(src, t, f)
        im = Image.open(f).convert("RGBA"); ov = Image.new("RGBA", im.size); d = ImageDraw.Draw(ov)
        red = (255, 40, 40, 90); W, H = im.size
        d.rectangle([0, 0, W, SAFE9["top"]], fill=red); d.rectangle([0, SAFE9["bottom"], W, H], fill=red)
        d.rectangle([SAFE9["right"], SAFE9["top"], W, SAFE9["bottom"]], fill=red)
        d.rectangle([0, SAFE9["top"], 65, SAFE9["bottom"]], fill=red)
        tiles.append(Image.alpha_composite(im, ov).convert("RGB").resize((360, 640)))
    sheet = Image.new("RGB", (360 * len(tiles), 640))
    for i, t in enumerate(tiles):
        sheet.paste(t, (360 * i, 0))
    sheet.save(out, quality=88); print("wrote", out)


def contact(src, times, out, h=270):
    tiles = []
    for t in times:
        f = f"build/check/_c{t:.1f}.jpg"; grab(src, t, f, f"-2:{h}"); tiles.append(Image.open(f))
    cols = 5; rows = math.ceil(len(tiles) / cols); w = tiles[0].width
    sheet = Image.new("RGB", (w * cols, h * rows))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * w, (i // cols) * h))
    sheet.save(out, quality=85); print("wrote", out)


def stills():
    times = [DUR * k / 11 for k in range(1, 11)]
    contact(f"{OUT}_16x9.mp4", times, "build/check/contact_16x9.jpg")
    contact(f"{OUT}_9x16.mp4", times, "build/check/contact_9x16.jpg", 480)
    lines = json.load(open("timed_lines.json"))
    pick = [lines[int(len(lines) * k / 5)]["start"] + 1.0 for k in range(5)]
    safe_sheet(f"{OUT}_9x16.mp4", pick, "build/check/safe_zone_9x16.jpg")


# ---------------------------------------------------------------- shorts
def shorts():
    os.makedirs("shorts", exist_ok=True); os.makedirs("build/segments_shorts", exist_ok=True)
    all_lines = json.load(open("timed_lines.json"))
    for sh in P.get("shorts", []):
        name, a, b, cuts = sh["name"], sh["in"], sh["out"], sh["cuts"]
        total = b - a; rel = [c[0] - a for c in cuts]; n = len(cuts)
        fx = []
        for k in range(1, n):
            nm = ALIAS.get(cuts[k][3], cuts[k][3]) if len(cuts[k]) > 3 and cuts[k][3] else "fade"
            fx.append((nm, DUR_FX.get(nm, 0.45), nm == "fadewhite"))
        segs = []
        for i, c in enumerate(cuts):
            t1 = rel[i + 1] if i + 1 < n else total
            sg = f"build/segments_shorts/{name}_{i:02d}.mp4"; segment(c[1], t1 - rel[i], c[2], sg, "full9"); segs.append(sg)
        lines = [dict(l, start=l["start"] - a, end=l["end"] - a) for l in all_lines if a - 0.3 <= l["start"] < b - 0.6]
        ass = f"build/short_{name}.ass"
        w = build_ass(lines, [], total, "9x16", ass, tag=sh.get("tag", True))
        leaks = [rel[k] - 0.9 for k in range(1, n) if fx[k - 1][0] in ("fadeslow", "fadeblack")][:2] or [max(0.0, total - 4)]
        out = f"shorts/{OUT}_Short_{name}.mp4"
        assemble(segs, rel, fx, total, 1080, 1920, leaks, 0.25, out, ass=ass, audio=(a, b))
        safe_sheet(out, [1.5, total * 0.3, total * 0.55, total * 0.8, total - 2], f"build/check/safe_short_{name}.jpg")
        print(f"wrote {out}  {total:.1f}s  widest text {w:.0f}px")


if __name__ == "__main__":
    if STEP in ("lyrics", "all"): lyrics()
    if STEP == "preview":
        lyrics(); edit((sys.argv[4] if len(sys.argv) > 4 else "16x9",),
                       int(sys.argv[3]) if len(sys.argv) > 3 else 14, with_audio=True)
    if STEP in ("edit", "all"): edit()
    if STEP in ("final", "all"): final()
    if STEP in ("stills", "all"): stills()
    if STEP == "shorts": shorts()
