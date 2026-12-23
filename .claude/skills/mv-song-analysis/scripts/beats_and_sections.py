"""Beats, energy and sections of a song ($0, runs locally).

Beats: beat_this when a LOCAL checkpoint exists (never downloads); otherwise librosa + downbeat = beats[::4] (the
Cremi Studio method, downbeat phase right on only 47.5 % of songs — recipe book MQ1-08), flagged
downbeat_phase_reliable=False.
Sections: audio boundaries (librosa agglomerative clustering on beat-synced chroma+MFCC), used to split long lyric
blocks and for songs without lyrics.
"""
import os

import librosa
import numpy as np

SR = 22050
BEAT_THIS_CKPT = os.path.expanduser("~/.cache/torch/hub/checkpoints/beat_this-final0.ckpt")
LOUDNESS = ("quietest", "quiet", "medium", "loud", "loudest")


def load_audio(path):
    y, sr = librosa.load(path, sr=SR, mono=True)
    return y, sr, len(y) / sr


def check_file(y, dur):
    """SP-05: stop before analysis when the file is < 1 s or all silence."""
    if dur < 1.0:
        return "audio file is shorter than 1 s"
    peak_db = 20 * np.log10(np.max(np.abs(y)) + 1e-12)
    if peak_db < -60:
        return f"audio file is almost silent (peak {peak_db:.0f} dBFS)"
    return None


def _bpm(beats_ms):
    iv = np.diff(beats_ms)
    iv = iv[iv > 0]
    return round(60000.0 / float(np.median(iv)), 2) if len(iv) else 0.0


def detect_beats(path, y, sr, ckpt=None):
    ckpt = ckpt or (BEAT_THIS_CKPT if os.path.exists(BEAT_THIS_CKPT) else None)
    if ckpt and os.path.exists(ckpt):
        try:
            from beat_this.inference import File2Beats  # noqa: gated optional dep
            beats, downs = File2Beats(checkpoint_path=ckpt, device="cpu", dbn=False)(path)
            b = [int(round(t * 1000)) for t in beats]
            d = [int(round(t * 1000)) for t in downs]
            return {"engine": "beat_this", "checkpoint": ckpt, "beats_ms": b, "downbeats_ms": d,
                    "downbeat_phase_reliable": True, "bpm_detected": _bpm(b)}
        except Exception as exc:  # fall back to librosa, record why
            note = f"beat_this failed: {exc}"
    else:
        note = "no local beat_this checkpoint"
    _, frames = librosa.beat.beat_track(y=y, sr=sr)
    b = [int(round(t * 1000)) for t in librosa.frames_to_time(frames, sr=sr)]
    return {"engine": "librosa", "note": note, "beats_ms": b, "downbeats_ms": b[::4],
            "downbeat_phase_reliable": False, "bpm_detected": _bpm(b)}


def felt_tempo(bpm):
    """Machines often read slow songs at double tempo (C1: 144 ⇒ felt ~72). Returns candidates; a human settles it by ear."""
    out = {"detected": bpm, "felt_candidates": [bpm]}
    if bpm >= 120:
        out["felt_candidates"] = [round(bpm / 2, 2), bpm]
    elif 0 < bpm < 60:
        out["felt_candidates"] = [round(bpm * 2, 2), bpm]
    out["felt"] = out["felt_candidates"][0]
    return out


def energy_curve(y, sr, hop_ms=500):
    rms = librosa.feature.rms(y=y, hop_length=512)[0]
    t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
    n = int(np.ceil(t[-1] * 1000 / hop_ms)) + 1
    db = []
    for i in range(n):
        m = (t * 1000 >= i * hop_ms) & (t * 1000 < (i + 1) * hop_ms)
        v = float(np.mean(rms[m])) if m.any() else 1e-9
        db.append(round(20 * np.log10(v + 1e-9), 1))
    lo, hi = np.percentile(db, 5), np.percentile(db, 95)
    lvl = [round(float(np.clip((x - lo) / (hi - lo + 1e-9), 0, 1)), 3) for x in db]
    return {"hop_ms": hop_ms, "rms_db": db, "level": lvl}


def _features(y, sr, hop=512):
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop)
    return np.vstack([librosa.util.normalize(chroma, axis=0), librosa.util.normalize(mfcc, axis=1)])


def audio_boundaries(y, sr, beats_ms, dur, feat=None):
    """Section boundaries from the audio (no lyrics needed): agglomerative clustering on beat-synced features,
    k ≈ duration / 14 s."""
    feat = _features(y, sr) if feat is None else feat
    bf = librosa.time_to_frames(np.asarray(beats_ms) / 1000, sr=sr, hop_length=512)
    sync = librosa.util.sync(feat, bf, aggregate=np.median)
    k = int(np.clip(round(dur / 14), 4, 24))
    k = min(k, sync.shape[1] - 1) if sync.shape[1] > 2 else 1
    idx = librosa.segment.agglomerative(sync, k) if k > 1 else np.array([0])
    edges = sorted({0} | {int(beats_ms[min(max(i - 1, 0), len(beats_ms) - 1)]) for i in idx if i > 0})
    return [e for e in edges if 2000 <= e < dur * 1000 - 2000] or []


def section_features(y, sr, segs, energy, feat=None):
    """Per section: group of similar-sounding sections (A, B…; cosine ≥ 0.97 with an earlier section), energy,
    loudness (quintile)."""
    feat = _features(y, sr) if feat is None else feat
    means = []
    for s in segs:
        fa, fb = librosa.time_to_frames([s["start_ms"] / 1000, s["end_ms"] / 1000], sr=sr, hop_length=512)
        means.append(np.mean(feat[:, fa:max(fb, fa + 1)], axis=1))
    letters, names = [], iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    for i, m in enumerate(means):
        best, sim = None, 0.0
        for j in range(i):
            v = float(np.dot(m, means[j]) / (np.linalg.norm(m) * np.linalg.norm(means[j]) + 1e-9))
            if v > sim:
                best, sim = j, v
        letters.append(letters[best] if best is not None and sim >= 0.97 else next(names, "Z"))
    hop_e = energy["hop_ms"]
    for s, L in zip(segs, letters):
        i0 = s["start_ms"] // hop_e
        i1 = max(s["end_ms"] // hop_e, i0 + 1)
        s["group"] = L
        s["energy"] = round(float(np.mean(energy["level"][i0:i1])), 3)
        s["rms_db"] = round(float(np.mean(energy["rms_db"][i0:i1])), 1)
    q = np.percentile([s["rms_db"] for s in segs], [20, 40, 60, 80]) if segs else []
    for s in segs:
        s["loudness"] = LOUDNESS[int(np.searchsorted(q, s["rms_db"]))]
    return segs
