"""Measure the colour of a video (deterministic, $0): contrast, black/white levels, saturation, colour temperature/tint,
k-means palette, split-tone, skin vs background, grain/noise, halation/bloom, vignette, colour consistency across shots.

Usage:  python measure-color.py <video.mp4> --out <metrics.json> [--every 2] [--frames-dir <dir>] [--label <name>]

Method (the same for every source so results compare):
  - Take 1 frame every `--every` seconds, force YUV decoding as BT.709 limited (our files carry no colour tags; YouTube
    tags 709), scaled to 480 px high. Black letterbox bars (rows/columns dark in every frame) are cropped before measuring.
  - Shots are cut with ffmpeg `select=gt(scene,0.30)` on a 160 px copy; each sampled frame is assigned to its shot.
  - Frame metric = median over frames. Luma Y' = Rec.709 on gamma-encoded values (0–255).
"""
import argparse
import json
import os
import re
import subprocess

import cv2
import numpy as np
from sklearn.cluster import KMeans

H_OUT = 480


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return s["width"], s["height"], float(j["format"]["duration"])


def cut_times(path, thr=0.30):
    """Hard-cut times from the ffmpeg scene score (slow dissolves are missed)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-an", "-vf",
                        f"scale=160:-2,select='gt(scene,{thr})',metadata=print:file=-", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stdout)]


def frames(path, every, w_src, h_src):
    w = int(round(w_src * H_OUT / h_src / 2)) * 2
    vf = (f"fps=1/{every},scale={w}:{H_OUT}:flags=area:in_color_matrix=bt709:in_range=tv,format=rgb24")
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-an", "-vf", vf,
                        "-f", "rawvideo", "-"], capture_output=True, check=True)
    buf = np.frombuffer(p.stdout, np.uint8)
    n = buf.size // (w * H_OUT * 3)
    return buf[: n * w * H_OUT * 3].reshape(n, H_OUT, w, 3)


def letterbox(fr):
    """Crop edge rows/columns that are dark in EVERY frame (p99 < 20)."""
    y = fr.mean(axis=3)
    rows = np.percentile(y, 99, axis=(0, 2))
    cols = np.percentile(y, 99, axis=(0, 1))
    def span(v):
        idx = np.where(v >= 20)[0]
        return (idx[0], idx[-1] + 1) if idx.size else (0, v.size)
    r0, r1 = span(rows)
    c0, c1 = span(cols)
    return fr[:, r0:r1, c0:c1], dict(top=int(r0), bottom=int(rows.size - r1), left=int(c0), right=int(cols.size - c1))


def srgb_to_lab(rgb):
    lab = cv2.cvtColor((rgb.astype(np.float32) / 255.0), cv2.COLOR_RGB2LAB)  # L 0..100, a/b ~ -128..127
    return lab


def luma(rgb):
    f = rgb.astype(np.float32)
    return 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]


def mccamy_cct(rgb_mean_lin):
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    X, Y, Z = m @ rgb_mean_lin
    s = X + Y + Z
    if s <= 0:
        return None
    x, y = X / s, Y / s
    n = (x - 0.3320) / (0.1858 - y)
    return float(449 * n ** 3 + 3525 * n ** 2 + 6823.3 * n + 5520.33)


def to_lin(v):
    v = v / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def hue_deg(a, b):
    return float((np.degrees(np.arctan2(b, a)) + 360) % 360)


def frame_metrics(rgb):
    Y = luma(rgb)
    lab = srgb_to_lab(rgb)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(A, B)
    p = np.percentile(Y, [1, 2, 5, 50, 95, 98, 99])
    m = dict(Y_mean=float(Y.mean()), Y_std=float(Y.std()), Y_p1=p[0], Y_p2=p[1], Y_p5=p[2], Y_p50=p[3],
             Y_p95=p[4], Y_p98=p[5], Y_p99=p[6], range_5_95=p[4] - p[2],
             crushed=float((Y <= 6).mean()), clipped=float((Y >= 249).mean()), dark_share=float((Y < 50).mean()),
             C_mean=float(C.mean()), C_p90=float(np.percentile(C, 90)), a_mean=float(A.mean()), b_mean=float(B.mean()))
    f = rgb.astype(np.float32)
    rg, yb = f[..., 0] - f[..., 1], 0.5 * (f[..., 0] + f[..., 1]) - f[..., 2]
    m["colorfulness"] = float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))  # Hasler–Süsstrunk
    mid = L > 35
    if mid.mean() > 0.05:
        m["cct"] = mccamy_cct(to_lin(f[mid].mean(axis=0)))
    # split-tone: colour of the shadows vs the highlights
    sh, hi = L < 25, L > 70
    if sh.mean() > 0.03:
        m["sh_a"], m["sh_b"] = float(A[sh].mean()), float(B[sh].mean())
    if hi.mean() > 0.03:
        m["hi_a"], m["hi_b"] = float(A[hi].mean()), float(B[hi].mean())
    # skin vs background (coarse YCrCb skin mask)
    ycc = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb)
    skin = (ycc[..., 1] >= 138) & (ycc[..., 1] <= 173) & (ycc[..., 2] >= 80) & (ycc[..., 2] <= 125) & (ycc[..., 0] > 50)
    skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
    m["skin_share"] = float(skin.mean())
    if 0.01 < skin.mean() < 0.6:
        bg = ~skin & (C > 4)
        m["skin_L"], m["skin_a"], m["skin_b"] = float(L[skin].mean()), float(A[skin].mean()), float(B[skin].mean())
        if bg.mean() > 0.05:
            m["bg_a"], m["bg_b"], m["bg_L"] = float(A[bg].mean()), float(B[bg].mean()), float(L[bg].mean())
    # grain/noise: std of the high-frequency residual in flat midtone areas
    Yb = cv2.GaussianBlur(Y, (0, 0), 1.0)
    res = Y - Yb
    gx, gy = cv2.Sobel(cv2.GaussianBlur(Y, (0, 0), 2.0), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(Y, (0, 0), 2.0), cv2.CV_32F, 0, 1)
    g = np.hypot(gx, gy)
    tone = (Y > 40) & (Y < 200)
    if tone.mean() > 0.05:
        flat = tone & (g < np.percentile(g[tone], 25))
        m["grain"] = float(res[flat].std()) if flat.sum() > 500 else None
    # halation/bloom: brightness of the ring around highlights (2–8 px) vs the far ring (16–32 px), and the redness of the near ring
    hmask = (Y >= 235).astype(np.uint8)
    if 0.0005 < hmask.mean() < 0.08:
        d = lambda k: cv2.dilate(hmask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
        r1 = (d(8) - d(2)).astype(bool)
        r2 = (d(32) - d(16)).astype(bool)
        if r1.sum() > 200 and r2.sum() > 200:
            hY = Y[hmask.astype(bool)].mean()
            m["bloom"] = float((Y[r1].mean() - Y[r2].mean()) / max(hY - Y[r2].mean(), 1.0))
            m["halo_red"] = float((f[..., 0] - f[..., 2])[r1].mean() - (f[..., 0] - f[..., 2])[r2].mean())
    # sharpness: Laplacian energy (biased by compression) and SHARP AREA % (relative within the frame, less biased by
    # compression): computed at 240 lines, local energy blurred σ=4, sharp area = share of the frame with energy ≥ 25 % of
    # the frame's own p99
    lap = np.abs(cv2.Laplacian(Y, cv2.CV_32F, ksize=3))
    m["lap_energy"] = float(lap.mean())
    small = cv2.resize(Y, (Y.shape[1] // 2, Y.shape[0] // 2), interpolation=cv2.INTER_AREA)
    en = cv2.GaussianBlur(np.abs(cv2.Laplacian(small, cv2.CV_32F, ksize=3)), (0, 0), 4)
    if np.percentile(en, 99) > 1:
        m["sharp_area"] = float((en >= 0.25 * np.percentile(en, 99)).mean())
    # local / global contrast: an "HDR" look (detail everywhere) has a high ratio
    mu = cv2.blur(Y, (15, 15))
    local_sd = np.sqrt(np.maximum(cv2.blur(Y * Y, (15, 15)) - mu * mu, 0))
    m["lc_ratio"] = float(local_sd.mean() / max(Y.std(), 1.0))
    # vignette: corner / centre brightness
    h, w = Y.shape
    cy, cx = np.mgrid[0:h, 0:w]
    rr = np.hypot((cy - h / 2) / (h / 2), (cx - w / 2) / (w / 2))
    centre, corner = Y[rr < 0.45].mean(), Y[rr > 1.15].mean()
    m["vignette"] = float(corner / max(centre, 1.0))
    return m, lab


def hex_of_lab(lab):
    rgb = cv2.cvtColor(np.array([[lab]], np.float32), cv2.COLOR_LAB2RGB)[0, 0]
    rgb = np.clip(rgb * 255, 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(rgb)


def palette(labs, k=5, seed=0):
    km = KMeans(n_clusters=k, n_init=4, random_state=seed).fit(labs)
    share = np.bincount(km.labels_, minlength=k) / len(labs)
    order = np.argsort(-share)
    return [dict(hex=hex_of_lab(km.cluster_centers_[i]), lab=[round(float(x), 1) for x in km.cluster_centers_[i]],
                 share=round(float(share[i]), 3)) for i in order]


def pal_dist(p, q):
    """Palette distance: weighted mean ΔE76 from each colour to the nearest colour of the other palette, symmetric."""
    def one(x, y):
        return sum(c["share"] * min(np.linalg.norm(np.array(c["lab"]) - np.array(d["lab"])) for d in y) for c in x)
    return float((one(p, q) + one(q, p)) / 2)


def hue_family_share(labs):
    C = np.hypot(labs[:, 1], labs[:, 2])
    col = labs[C > 12]
    if len(col) < 100:
        return None, None
    hue = (np.degrees(np.arctan2(col[:, 2], col[:, 1])) + 360) % 360
    hist = np.bincount((hue // 30).astype(int), minlength=12) / len(col)
    top = np.sort(hist)[::-1]
    return float(top[:2].sum()), float(len(col) / len(labs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=float, default=2.0)
    ap.add_argument("--frames-dir")
    ap.add_argument("--label")
    ap.add_argument("--skip-head", type=float, default=0.0, help="skip the first N seconds (title card / black opening)")
    a = ap.parse_args()
    w, h, dur = probe(a.video)
    fr = frames(a.video, a.every, w, h)
    t = np.arange(len(fr)) * a.every
    keep = t >= a.skip_head
    fr, t = fr[keep], t[keep]
    fr, bars = letterbox(fr)
    # drop almost fully black frames (fades) from the frame metrics, but still count them in the black-frame share
    ymeans = np.array([luma(x).mean() for x in fr])
    live = ymeans > 4
    cuts = cut_times(a.video)
    per, labs_all, rng = [], [], np.random.default_rng(0)
    for i, x in enumerate(fr):
        if not live[i]:
            continue
        m, lab = frame_metrics(x)
        m["t"] = float(t[i])
        per.append(m)
        flat = lab.reshape(-1, 3)
        labs_all.append(flat[rng.choice(len(flat), 2500, replace=False)])
        if a.frames_dir:
            os.makedirs(a.frames_dir, exist_ok=True)
            cv2.imwrite(os.path.join(a.frames_dir, f"f{int(t[i]):04d}.jpg"), cv2.cvtColor(x, cv2.COLOR_RGB2BGR),
                        [cv2.IMWRITE_JPEG_QUALITY, 88])
    labs = np.concatenate(labs_all)
    agg = {}
    for k in per[0].keys() | set().union(*[p.keys() for p in per]):
        vals = [p[k] for p in per if p.get(k) is not None]
        if k != "t" and vals:
            agg[k] = float(np.median(vals))
            agg[k + "_n"] = len(vals)
    # split-tone, skin vs background: hue angles
    if "sh_a" in agg and "hi_a" in agg:
        agg["sh_hue"], agg["hi_hue"] = hue_deg(agg["sh_a"], agg["sh_b"]), hue_deg(agg["hi_a"], agg["hi_b"])
        agg["split_dE"] = float(np.hypot(agg["hi_a"] - agg["sh_a"], agg["hi_b"] - agg["sh_b"]))
    if "skin_a" in agg and "bg_a" in agg:
        agg["skin_hue"], agg["bg_hue"] = hue_deg(agg["skin_a"], agg["skin_b"]), hue_deg(agg["bg_a"], agg["bg_b"])
        dh = abs(agg["skin_hue"] - agg["bg_hue"])
        agg["skin_bg_hue_sep"] = float(min(dh, 360 - dh))
        agg["skin_bg_dE_ab"] = float(np.hypot(agg["skin_a"] - agg["bg_a"], agg["skin_b"] - agg["bg_b"]))
    pal = palette(labs[rng.choice(len(labs), min(len(labs), 120000), replace=False)])
    top2, colored = hue_family_share(labs)
    # per shot
    edges = [0.0] + cuts + [dur + 1]
    shots = []
    for s0, s1 in zip(edges[:-1], edges[1:]):
        idx = [i for i, p in enumerate(per) if s0 <= p["t"] < s1]
        if not idx:
            continue
        L_ = np.concatenate([labs_all[i] for i in idx])
        sp = palette(L_[rng.choice(len(L_), min(len(L_), 6000), replace=False)], k=3)
        shots.append(dict(t0=s0, t1=min(s1, dur), n=len(idx), lab=[float(x) for x in L_.mean(axis=0)], pal=sp,
                          Y=float(np.mean([per[i]["Y_mean"] for i in idx]))))
    cons = {}
    # per frame (independent of the shot detector, still valid when the MV uses dissolves): samples are `every` seconds apart
    fc = np.array([x.mean(axis=0) for x in labs_all])
    fmean = fc.mean(axis=0)
    cons["frame_centroid_dE_mean"] = float(np.linalg.norm(fc - fmean, axis=1).mean())
    cons["frame_ab_dE_mean"] = float(np.hypot(fc[:, 1] - fmean[1], fc[:, 2] - fmean[2]).mean())
    cons["frame_L_std"] = float(fc[:, 0].std())
    if len(shots) >= 3:
        cen = np.array([s["lab"] for s in shots])
        wts = np.array([s["t1"] - s["t0"] for s in shots])
        mvc = (cen * wts[:, None]).sum(0) / wts.sum()
        dE = np.linalg.norm(cen - mvc, axis=1)
        cons.update(n_shots_sampled=len(shots), shot_centroid_dE_mean=float((dE * wts).sum() / wts.sum()),
                    shot_L_std=float(np.sqrt(((cen[:, 0] - mvc[0]) ** 2 * wts).sum() / wts.sum())),
                    shot_ab_dE_mean=float((np.hypot(cen[:, 1] - mvc[1], cen[:, 2] - mvc[2]) * wts).sum() / wts.sum()),
                    adjacent_dE_median=float(np.median(np.linalg.norm(np.diff(cen, axis=0), axis=1))),
                    adjacent_pal_dist_median=float(np.median([pal_dist(shots[i]["pal"], shots[i + 1]["pal"])
                                                              for i in range(len(shots) - 1)])))
    out = dict(label=a.label or os.path.basename(a.video), video=a.video, src_wh=[w, h], duration=dur,
               n_frames=int(len(fr)), black_frames=int((~live).sum()), letterbox=bars, n_cuts=len(cuts),
               asl_median=float(np.median(np.diff(edges[:-1] + [dur]))) if cuts else dur,
               agg=agg, palette=pal, hue_top2_share=top2, colored_share=colored, consistency=cons,
               strip=[hex_of_lab(s["lab"]) for s in shots], shots=shots)
    json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1, default=float)
    g = agg
    print(f"{out['label'][:22]:22s} Y {g['Y_mean']:.0f} sd {g['Y_std']:.1f} p5-95 {g['range_5_95']:.0f} p1 {g['Y_p1']:.1f} "
          f"p99 {g['Y_p99']:.0f} C {g['C_mean']:.1f} b* {g['b_mean']:.1f} grain {g.get('grain', 0):.2f} "
          f"shots {cons.get('n_shots_sampled')} dE {cons.get('shot_centroid_dE_mean', 0):.1f}")


if __name__ == "__main__":
    main()
