"""Measure the cuts / transitions of a video (deterministic, $0): hard cuts, dissolves, flashes, dips to black, shot
lengths, cuts on the beat.

Usage:  python -I measure-cuts.py <video.mp4> --out m.json [--audio a.m4a] [--label name] [--seams s.json] [--t0 s --t1 s]

Method (the same for every source so results compare):
  - Decode EVERY frame at the native fps, scaled to 64x36 (blurred grey for luma, HSV for the colour histogram).
  - Hard cut: a one-frame peak of (a) the luma difference against a ±15-frame rolling median OR (b) the colour histogram
    distance (Bhattacharyya) — (b) catches cuts that change colour but keep brightness, which a brightness-only score
    misses (recipe book MQ2-35).
  - Flash: 1–4 frames jump bright and come back; dip to black: near-black frames between two bright frames.
  - Dissolve: the middle frame ≈ a linear blend of the frames on either side (residual < 0.3) with no cut peak.
  - Beats: librosa beat_track on 22,050 Hz audio (44.1 kHz reads the tempo wrong by 3:2), hop 256 (11.6 ms).
  - On the beat: |cut − nearest beat| ≤ 42 ms (= ±1 frame at 24 fps, our MV fps; ±1 native frame is recorded too).
    The chance level is measured by circularly shifting the whole cut sequence by a uniform U(0, beat period) 400 times;
    phase concentration (vector strength R, Rayleigh z = nR²) still works when the librosa grid is half a beat out of
    phase with the editor.
The machine count is a LOWER BOUND for soft cuts/dissolves; compare against hand labels for precision/recall.
"""
import argparse
import json
import subprocess

import cv2
import librosa
import numpy as np

W, H = 64, 36
TOL_S = 0.042


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate,start_time:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    a, b = j["streams"][0]["r_frame_rate"].split("/")
    return float(a) / float(b), float(j["format"]["duration"]), float(j["streams"][0].get("start_time") or 0)


def frames(path, t0, t1):
    ss = ["-ss", f"{t0:.3f}"] if t0 else []
    tt = ["-t", f"{t1 - t0:.3f}"] if t1 else []
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *ss, "-i", path, *tt, "-an", "-vf",
                        f"scale={W}:{H}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    buf = np.frombuffer(p.stdout, np.uint8)
    n = buf.size // (W * H * 3)
    return buf[: n * W * H * 3].reshape(n, H, W, 3)


def signals(fr):
    gray = np.stack([cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (3, 3), 0) for f in fr]).astype(np.float32)
    hists = []
    for f in fr:
        hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
        h = cv2.calcHist([hsv], [0, 1, 2], None, [16, 4, 4], [0, 180, 0, 256, 0, 256]).ravel()
        hists.append(h / (h.sum() + 1e-9))
    hists = np.array(hists, np.float32)
    n = len(fr)
    dl, dh = np.zeros(n), np.zeros(n)
    dl[1:] = np.abs(gray[1:] - gray[:-1]).mean(axis=(1, 2))
    bc = np.sqrt(hists[1:] * hists[:-1]).sum(axis=1)
    dh[1:] = np.sqrt(np.clip(1 - bc, 0, 1))
    return gray, hists, dl, dh


def rolling_median(v, r=15):
    return np.array([np.median(v[max(0, i - r):i + r + 1]) for i in range(len(v))])


def detect(fps, fr, gray, dl, dh):
    n = len(dl)
    # Repeated frames (24→60 fps pulldown, held frames) give a difference ≈ 0: drop them from the median, otherwise
    # every small motion after a repeated frame becomes a "peak". The median uses the nearest ±12 DISTINCT frames.
    live = np.where(~((dl < 0.6) & (dh < 0.02)))[0]
    ml, mh = np.zeros(n), np.zeros(n)
    for j, i in enumerate(live):
        w = live[max(0, j - 12):j + 13]
        ml[i], mh[i] = np.median(dl[w]), np.median(dh[w])
    lum = gray.mean(axis=(1, 2))
    events = []
    k = max(2, round(fps / 12))  # frames on each side to see a flash/dip
    for j, i in enumerate(live):
        if i < 2 or i >= n - 1:
            continue
        w = live[max(0, j - 3):j + 4]
        rl, rh = dl[i] / (ml[i] + 1.0), dh[i] / (mh[i] + 0.02)
        luma_cut = rl >= 2.5 and dl[i] >= 6.0 and (dh[i] >= 0.12 or dl[i] >= 18) and dl[i] >= dl[w].max()
        hist_cut = rh >= 2.5 and dh[i] >= 0.30 and dh[i] >= dh[w].max()
        if not (luma_cut or hist_cut):
            continue
        a, b = max(0, i - 1 - k), min(n - 1, i + k)
        across = np.abs(gray[b] - gray[a]).mean()
        flash = lum[i:min(n, i + 4)].max() > max(lum[a], lum[b]) + 40
        dip = lum[i:min(n, i + 4)].min() < 12 and min(lum[a], lum[b]) > 30
        kind = "hard"
        if flash:
            kind = "flash" if across < 0.5 * dl[i] else "flash_cut"
        elif dip:
            kind = "dip" if across < 0.5 * dl[i] else "dip_cut"
        events.append({"frame": int(i), "t": round(i / fps, 3), "kind": kind, "dl": round(float(dl[i]), 2),
                       "dh": round(float(dh[i]), 3), "by": "luma" if luma_cut else "hist"})
    # merge close peaks (≤2 frames: blended frame at the cut; ≤k+2 for a flash/dip) into the strongest single event
    merged = []
    for e in events:
        if merged and (e["frame"] - merged[-1]["frame"] <= 2 or (e["frame"] - merged[-1]["frame"] <= k + 2 and
                                                                   "hard" not in (e["kind"], merged[-1]["kind"]))):
            m = merged[-1]
            if e["kind"] != "hard" and m["kind"] == "hard":
                m["kind"] = e["kind"]
            continue
        merged.append(e)
    cut_frames = {e["frame"] for e in merged}
    # dissolve: linear-blend residual
    f32 = fr.astype(np.float32)
    dis = []
    for half in sorted({max(3, round(fps * s)) for s in (0.17, 0.33, 0.5)}):
        for t in range(half + 3, n - half - 3, max(1, half // 3)):
            if any(abs(t - c) <= half + 2 for c in cut_frames):
                continue
            A, B, F = f32[t - half], f32[t + half], f32[t]
            dAB = np.abs(A - B).mean()
            if dAB < 22 or np.abs(f32[t - half - 3] - A).mean() > 0.35 * dAB or np.abs(f32[t + half + 3] - B).mean() > 0.35 * dAB:
                continue
            u = (A - B).ravel()
            alpha = float(np.clip(np.dot((F - B).ravel(), u) / (np.dot(u, u) + 1e-9), 0, 1))
            res = np.abs(F - (alpha * A + (1 - alpha) * B)).mean() / dAB
            if res < 0.30 and 0.25 < alpha < 0.75:
                dis.append({"frame": t, "t": round(t / fps, 3), "kind": "dissolve", "half_s": round(half / fps, 2),
                            "res": round(float(res), 3)})
    for d in sorted(dis, key=lambda x: x["frame"]):
        if not merged or all(abs(d["frame"] - m["frame"]) > fps * 0.6 for m in merged):
            merged.append(d)
    return sorted(merged, key=lambda x: x["frame"])


def beats_of(audio):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", "22050", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    y = np.frombuffer(raw, dtype=np.float32)
    tempo, beats = librosa.beat.beat_track(y=y, sr=22050, hop_length=256, units="time")
    env = librosa.onset.onset_strength(y=y, sr=22050, hop_length=256)
    onsets = librosa.onset.onset_detect(onset_envelope=env, sr=22050, hop_length=256, units="time")
    return float(np.atleast_1d(tempo)[0]), np.asarray(beats), np.asarray(onsets), env


def near_rate(c, grid, tol):
    if len(c) == 0 or len(grid) == 0:
        return None
    idx = np.clip(np.searchsorted(grid, c), 1, len(grid) - 1)
    d = np.minimum(np.abs(c - grid[idx - 1]), np.abs(c - grid[idx]))
    return float(np.mean(d <= tol))


def onset_pctl(cuts, env, rng):
    """Mean percentile of the onset strength at the cuts (peak within ±42 ms) against random times.
    50 = random; >50 = cuts land where the music has accents (no beat grid needed, phase-independent)."""
    hop_s = 256 / 22050
    w = int(round(TOL_S / hop_s))
    peak = np.array([env[max(0, i - w):i + w + 1].max() for i in range(len(env))])
    ref = np.sort(peak[rng.integers(0, len(peak), 4000)])
    idx = np.clip((cuts / hop_s).astype(int), 0, len(peak) - 1)
    return round(float(np.mean(np.searchsorted(ref, peak[idx]) / len(ref) * 100)), 1)


def beat_stats(cuts, beats, onsets, fps, env=None):
    if len(beats) < 8 or len(cuts) < 3:
        return None
    ibi = float(np.median(np.diff(beats)))
    inside = cuts[(cuts > beats[0]) & (cuts < beats[-1])]
    half = np.sort(np.concatenate([beats, (beats[1:] + beats[:-1]) / 2]))
    rng = np.random.default_rng(7)
    out = {"tempo": None, "ibi_s": round(ibi, 3), "n_cuts": int(len(inside))}
    for name, grid in (("beat", beats), ("half", half), ("onset", onsets)):
        for tag, tol in (("42ms", TOL_S), ("1f", 1.0 / fps)):
            obs = near_rate(inside, grid, tol)
            null = [near_rate(inside + rng.uniform(0, ibi), grid, tol) for _ in range(400)]
            out[f"{name}_{tag}"] = round(obs, 3)
            out[f"{name}_{tag}_null"] = round(float(np.mean(null)), 3)
    idx = np.clip(np.searchsorted(beats, inside) - 1, 0, len(beats) - 2)
    ph = (inside - beats[idx]) / np.diff(beats)[idx]
    z = np.exp(2j * np.pi * ph)
    R = float(np.abs(z.mean()))
    if env is not None:
        out["onset_pctl"] = onset_pctl(inside, env, rng)
    out.update({"R": round(R, 3), "rayleigh_z": round(len(ph) * R * R, 2),
                "mean_phase": round(float(np.angle(z.mean()) / (2 * np.pi)) % 1, 3),
                "phase_hist8": np.histogram(ph % 1, bins=8, range=(0, 1))[0].tolist()})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("--out", required=True); ap.add_argument("--audio")
    ap.add_argument("--label"); ap.add_argument("--seams", help="json list of seconds: seams between clips (our MVs)")
    ap.add_argument("--t0", type=float, default=0.0); ap.add_argument("--t1", type=float, default=0.0)
    a = ap.parse_args()
    fps, dur, _ = probe(a.video)
    fr = frames(a.video, a.t0, a.t1)
    gray, _, dl, dh = signals(fr)
    ev = detect(fps, fr, gray, dl, dh)
    for e in ev:
        # ffmpeg's CFR decode fills timestamp gaps (including 0→start_time) with repeated frames, so frame index i
        # maps exactly to display time i/fps; do NOT add start_time (it would count twice). Gaps at seams are filled the same way.
        e["t"] = round(e["t"] + a.t0, 3)
    span = (a.t0, a.t0 + len(fr) / fps)
    bounds = [span[0]] + [e["t"] for e in ev if e["kind"] in ("hard", "flash_cut", "dip_cut", "dissolve")] + [span[1]]
    shots = np.diff(bounds)
    res = {"video": a.video, "label": a.label, "fps": round(fps, 3), "span": [round(x, 3) for x in span],
           "events": ev, "counts": {k: sum(e["kind"] == k for e in ev) for k in
                                    ("hard", "flash", "flash_cut", "dip", "dip_cut", "dissolve")},
           "shot_s": [round(float(s), 3) for s in shots]}
    if len(shots):
        q = np.percentile(shots, [10, 25, 50, 75, 90])
        res["shot_stats"] = {"n": int(len(shots)), "p10": q[0], "p25": q[1], "median": q[2], "p75": q[3], "p90": q[4],
                             "mean": float(shots.mean()), "cv": float(shots.std() / shots.mean()),
                             "per_min": float(60 * len(shots) / (span[1] - span[0]))}
    # Motion around hard cuts: mean frame difference 0.25 s before / after, divided by the median difference of the
    # whole video (repeated frames dropped). >1 = cut while the picture moves ("cut on action"); <1 = cut between two still moments.
    live = dl[(dl >= 0.6)]
    base = float(np.median(live)) if len(live) else 1.0
    w = max(2, int(round(fps * 0.25)))
    hard_i = [e["frame"] for e in ev if e["kind"] == "hard"]
    before = [float(np.mean(dl[max(1, i - w):i])) / base for i in hard_i if i - w > 1]
    after = [float(np.mean(dl[i + 1:i + 1 + w])) / base for i in hard_i if i + 1 + w < len(dl)]
    if before and after:
        res["cut_motion"] = {"before_med": round(float(np.median(before)), 2), "after_med": round(float(np.median(after)), 2),
                             "after_still_pct": round(100 * float(np.mean(np.array(after) < 0.5)))}
    if a.seams:
        seams = np.array(json.load(open(a.seams)))
        hard = np.array([e["t"] for e in ev if e["kind"] != "dissolve"])
        # the cut nearest a seam within ±0.45 s = the cut at that seam; lag = cut − scheduled seam
        lags = [float(hard[np.argmin(np.abs(hard - x))] - x) for x in seams if len(hard) and np.min(np.abs(hard - x)) <= 0.45]
        at_seam = [bool(len(seams) and np.min(np.abs(seams - t)) <= 0.45) for t in hard]
        res["seams"] = {"n_seams": int(len(seams)), "cuts_at_seam": int(sum(at_seam)),
                        "cuts_in_clip": int(len(hard) - sum(at_seam)),
                        "lag_s": [round(x, 3) for x in lags],
                        "lag_median": round(float(np.median(lags)), 3) if lags else None}
    audio = a.audio or a.video
    try:
        tempo, beats, onsets, env = beats_of(audio)
        cuts = np.array([e["t"] for e in ev if e["kind"] in ("hard", "flash_cut", "dip_cut", "flash")])
        res["beats"] = beat_stats(cuts, beats, onsets, fps, env)
        if res["beats"]:
            res["beats"]["tempo"] = round(tempo, 1)
            if a.seams:
                seams = np.array(json.load(open(a.seams)))
                res["beats_seams"] = beat_stats(seams, beats, onsets, fps, env)  # seams as scheduled
                delivered = np.array([c for c in cuts if np.min(np.abs(seams - c)) <= 0.45])
                res["beats_seams_delivered"] = beat_stats(delivered, beats, onsets, fps, env)  # as in the delivered file
        res["beat_times"] = [round(float(b), 3) for b in beats]
    except subprocess.CalledProcessError:
        res["beats"] = None
    json.dump(res, open(a.out, "w"), default=float)
    s, b = res.get("shot_stats", {}), res.get("beats") or {}
    print(f"{a.label or a.video}: fps={fps:.2f} {res['counts']} shot med={s.get('median', 0):.2f}s cv={s.get('cv', 0):.2f} "
          f"/min={s.get('per_min', 0):.1f} | beat42={b.get('beat_42ms')} (null {b.get('beat_42ms_null')}) "
          f"half42={b.get('half_42ms')} (null {b.get('half_42ms_null')}) R={b.get('R')} z={b.get('rayleigh_z')} onsetP={b.get('onset_pctl')}")


if __name__ == "__main__":
    main()
