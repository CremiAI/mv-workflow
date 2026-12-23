"""Vocals and lyrics ($0, local): HDemucs vocal separation → vocal regions → whisper (rough timings) → fit the correct
lyrics onto line timings → CTC forced alignment for per-word timings. Follows R3 T1. Models must already be in the
cache; nothing is downloaded.
"""
import json
import os
import re
import subprocess
from difflib import SequenceMatcher

import numpy as np
import soundfile as sf

norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())  # noqa: E731


def ffmpeg_wav(src, dst, sr, ch):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", str(ch), "-ar", str(sr), dst], check=True)
    return dst


def separate_vocals(mix_wav, out_wav):
    """torchaudio HDEMUCS_HIGH_MUSDB_PLUS, 10 s windows with 1 s overlap (taken from the R3 separation script)."""
    import torch
    import torchaudio
    from torchaudio.pipelines import HDEMUCS_HIGH_MUSDB_PLUS as B
    model = B.get_model().eval()
    a, sr = sf.read(mix_wav, dtype="float32", always_2d=True)
    wav = torch.from_numpy(a.T.copy())
    if sr != B.sample_rate:
        wav = torchaudio.functional.resample(wav, sr, B.sample_rate)
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    ref = wav.mean(0)
    wn = (wav - ref.mean()) / ref.std()
    seg, ov, T = B.sample_rate * 10, B.sample_rate, wn.shape[1]
    outs, nrm = torch.zeros(4, 2, T), torch.zeros(T)
    fade = torch.ones(seg + ov)
    fade[:ov], fade[-ov:] = torch.linspace(0, 1, ov), torch.linspace(1, 0, ov)
    s = 0
    with torch.no_grad():
        while s < T:
            e = min(T, s + seg + ov)
            ch = wn[:, s:e]
            if ch.shape[1] < seg + ov:
                ch = torch.nn.functional.pad(ch, (0, seg + ov - ch.shape[1]))
            y = model(ch[None])[0]
            w = fade.clone()
            if s == 0:
                w[:ov] = 1
            outs[..., s:e] += y[..., : e - s] * w[: e - s]
            nrm[s:e] += w[: e - s]
            s += seg
    outs = outs / nrm.clamp(min=1e-6) * ref.std() + ref.mean()
    sf.write(out_wav, outs[model.sources.index("vocals")].numpy().T, B.sample_rate)
    return out_wav


def vocal_regions(vocals_wav, frame_ms=20, gap_ms=300, min_ms=150):
    """Voiced frame = stem RMS > (p95 − 25 dB). Merge gaps < 0.3 s, drop fragments < 0.15 s."""
    a, sr = sf.read(vocals_wav, dtype="float32", always_2d=True)
    x = a.mean(1)
    n = int(sr * frame_ms / 1000)
    fr = x[: len(x) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    on = db > (np.percentile(db, 95) - 25)
    spans, start = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            spans.append([start * frame_ms, i * frame_ms])
            start = None
    merged = []
    for sp in spans:
        if merged and sp[0] - merged[-1][1] < gap_ms:
            merged[-1][1] = sp[1]
        else:
            merged.append(sp)
    spans = [s for s in merged if s[1] - s[0] >= min_ms]
    dur = int(len(x) / sr * 1000)
    pauses, t = [], 0
    for a0, b0 in spans:
        if a0 - t >= 250:
            pauses.append([t, a0])
        t = b0
    if dur - t >= 250:
        pauses.append([t, dur])
    return {"activity": spans, "pauses": pauses, "first_in_ms": spans[0][0] if spans else None,
            "last_out_ms": spans[-1][1] if spans else None}


def whisper_words(wav16k, model, out_prefix, lang="en", prompt=None):
    cmd = ["whisper-cli", "-m", model, "-f", wav16k, "-l", lang, "-ml", "1", "-sow", "-oj", "-of", out_prefix, "-np"]
    if prompt:
        cmd += ["--prompt", prompt[:600]]
    if not os.path.exists(out_prefix + ".json"):  # cached in song/; --fresh clears the cache
        subprocess.run(cmd, check=True, capture_output=True)
    words = []
    for s in json.load(open(out_prefix + ".json"))["transcription"]:
        t = s["text"].strip()
        if norm(t):
            words.append({"text": t, "start_ms": s["offsets"]["from"], "end_ms": s["offsets"]["to"]})
    return words


def align_lyrics_to_whisper(lines_text, wwords):
    """Place the correct lyrics (supplied by the user) on whisper timings by word-sequence matching; lines that do not
    match are interpolated later."""
    lw = [(norm(w), li, wi) for li, l in enumerate(lines_text) for wi, w in enumerate(l.split()) if norm(w)]
    sm = SequenceMatcher(a=[x[0] for x in lw], b=[norm(w["text"]) for w in wwords], autojunk=False)
    hit = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            hit[(lw[a + k][1], lw[a + k][2])] = wwords[b + k]
    lines, prev_end = [], -10 ** 9
    for li, text in enumerate(lines_text):
        n = len(text.split())
        got = [(wi, hit[(li, wi)]) for wi in range(n) if (li, wi) in hit]
        clusters = []  # stray far-off matches (whisper hallucination / mismatch) are dropped: keep the tightest cluster
        for wi, h in got:
            if clusters and 0 <= h["start_ms"] - clusters[-1][-1][1]["start_ms"] < 4000:
                clusters[-1].append((wi, h))
            else:
                clusters.append([(wi, h)])
        best = max(clusters, key=len) if clusters else []
        if best and (len(best) < max(1, n // 3) or best[0][1]["start_ms"] < prev_end - 500):
            best = []  # too few words matched, or going backwards from the previous line ⇒ treat as not heard by whisper
        keep = {wi for wi, _ in best}
        ws = [{"text": w, **({"whisper_ms": hit[(li, wi)]["start_ms"]} if wi in keep else {})}
              for wi, w in enumerate(text.split())]
        lines.append({"text": text, "words": ws, "matched": len(best), "n_words": n,
                      "start_ms": best[0][1]["start_ms"] if best else None,
                      "end_ms": best[-1][1]["end_ms"] if best else None})
        if best:
            prev_end = best[-1][1]["end_ms"]
    return lines


def interpolate_missing_lines(lines, activity, dur_ms):
    """Lines whisper missed (C1: whisper dropped the first 5 lines): spread evenly over the VOICED TIME between the two
    nearest known lines."""
    known = [i for i, l in enumerate(lines) if l["start_ms"] is not None]
    for i, l in enumerate(lines):
        l["line_src"] = "whisper" if l["start_ms"] is not None else "interpolated"
    i = 0
    while i < len(lines):
        if lines[i]["start_ms"] is not None:
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j]["start_ms"] is None:
            j += 1
        prv = max([k for k in known if k < i], default=None)
        a = lines[prv]["end_ms"] if prv is not None else 0
        b = lines[j]["start_ms"] if j < len(lines) else dur_ms
        spans = [(max(a, x), min(b, y)) for x, y in activity if min(b, y) > max(a, x)] or [(a, b)]
        total, n = sum(y - x for x, y in spans), j - i
        def at(v):  # position v (ms of voiced time) ⇒ absolute ms
            for x, y in spans:
                if v <= y - x:
                    return int(x + v)
                v -= y - x
            return int(spans[-1][1])
        for k in range(n):
            lines[i + k]["start_ms"], lines[i + k]["end_ms"] = at(total * k / n), at(total * (k + 1) / n)
        i = j
    return lines
