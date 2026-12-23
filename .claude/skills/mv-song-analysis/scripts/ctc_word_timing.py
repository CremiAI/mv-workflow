"""Per-word timings by CTC forced alignment (torchaudio wav2vec2 base 960h, English) on the vocal stem.

Settling rule from R3 (measured on 12 vocal-entry points): take CTC when its confidence is ≥ 0.1 and it comes after
the previous word; otherwise take that word's whisper timing; failing that, interpolate evenly within the line. A
line's first word stuck to the window edge ⇒ do not trust CTC (the "Maybe" case, −600 ms). Force strictly
increasing by ≥ 60 ms. Word end = next word's start if the gap is < 0.45 s, otherwise ≤ 0.8 s.
Only valid for English lyrics (alphabet A–Z'); other languages: skip this step, keep the whisper timings and say so.
"""
import re

import numpy as np
import soundfile as sf

MIN_SCORE, EDGE_MS, PAD_MS, GAP1_MS = 0.1, 40, 600, 1200


def ctc_align_lines(lines, vocals_wav):
    import torch
    import torchaudio
    from torchaudio.pipelines import WAV2VEC2_ASR_BASE_960H as B
    a, sr = sf.read(vocals_wav, dtype="float32", always_2d=True)
    w = torchaudio.functional.resample(torch.from_numpy(a.mean(1)).unsqueeze(0), sr, B.sample_rate)
    model, labels = B.get_model().eval(), B.get_labels()
    d = {c: i for i, c in enumerate(labels)}
    for i, l in enumerate(lines):
        lo = max(0, l["start_ms"] - PAD_MS)
        hi = (lines[i + 1]["start_ms"] if i + 1 < len(lines) else l["end_ms"]) + PAD_MS
        seg = w[:, int(lo / 1000 * B.sample_rate): int(hi / 1000 * B.sample_rate)]
        keys = [(k, re.sub(r"[^A-Z']", "", x["text"].upper())) for k, x in enumerate(l["words"])]
        keys = [(k, t) for k, t in keys if t]
        if not keys or seg.shape[1] < B.sample_rate // 4:
            continue
        toks = torch.tensor([[d[c] for c in "|".join(t for _, t in keys)]], dtype=torch.int32)
        with torch.inference_mode():
            em, _ = model(seg)
            em = torch.log_softmax(em, -1)
        if toks.shape[1] > em.shape[1]:
            continue
        try:
            ali, sc = torchaudio.functional.forced_align(em, toks, blank=0)
        except Exception:
            continue
        spans = torchaudio.functional.merge_tokens(ali[0], sc[0].exp())
        ratio = seg.shape[1] / em.shape[1] / B.sample_rate * 1000
        groups, cur = [], []
        for s in spans:
            if labels[s.token] == "|":
                if cur:
                    groups.append(cur)
                    cur = []
            else:
                cur.append(s)
        if cur:
            groups.append(cur)
        for (k, _), g in zip(keys, groups):
            x = l["words"][k]
            x["ctc_ms"] = int(lo + g[0].start * ratio)
            x["ctc_end_ms"] = int(lo + g[-1].end * ratio)
            x["ctc_score"] = round(float(np.mean([s.score for s in g])), 3)
        k0 = keys[0][0]
        w0 = l["words"][k0]
        w1 = l["words"][keys[1][0]] if len(keys) > 1 else None
        if "ctc_ms" in w0 and (w0["ctc_ms"] - lo < EDGE_MS  # stuck to the window edge (R3 "Maybe")
                               or (w1 and "ctc_ms" in w1 and w1["ctc_ms"] - w0["ctc_ms"] > GAP1_MS)):
            # CTC packs the gap before the line into the first word (measured 2026-11-25: "I'm" 2–3 s early)
            w0["ctc_score"] = 0.0
    return lines


def settle_word_times(lines):
    """Anchor first, fill after: trusted CTC words (score ≥ 0.1, increasing) are anchors; the other words take whisper
    when it falls between two anchors, otherwise are interpolated evenly between two known timings — so an
    interpolated word never jumps ahead of a good CTC word."""
    counts = {"ctc": 0, "whisper": 0, "interpolated": 0}
    flat = [(li, x) for li, l in enumerate(lines) for x in l["words"]]
    last = -1
    for _, x in flat:
        x.pop("start_ms", None)
        if x.get("ctc_score", 0) >= MIN_SCORE and x["ctc_ms"] > last + 60:
            x["start_ms"], x["src"], last = x["ctc_ms"], "ctc", x["ctc_ms"]
    i = 0
    while i < len(flat):
        if "start_ms" in flat[i][1]:
            i += 1
            continue
        j = i
        while j < len(flat) and "start_ms" not in flat[j][1]:
            j += 1
        li0, n = flat[i][0], j - i
        floor = flat[i - 1][1]["start_ms"] + 60 if i > 0 else 0
        hi = flat[j][1]["start_ms"] - 60 if j < len(flat) else lines[flat[j - 1][0]]["end_ms"]
        lo = floor
        if i == 0 or flat[i - 1][0] != li0:  # line start: follow the line timing, but not past the next CTC anchor
            lo = max(floor, min(lines[li0]["start_ms"], hi - 250 * n))
        hi = max(hi, lo)
        for k in range(n):
            x = flat[i + k][1]
            w = x.get("whisper_ms")
            if w is not None and lo <= w <= hi:
                x["start_ms"], x["src"] = int(w), "whisper"
            else:
                x["start_ms"], x["src"] = int(lo + (hi - lo) * k / max(n, 1)), "interpolated"
            lo = max(lo, x["start_ms"] + 60) if x["src"] == "whisper" else lo
        i = j
    prev = -1
    for _, x in flat:  # force increasing by ≥ 60 ms
        x["start_ms"] = int(max(x["start_ms"], prev + 60))
        prev = x["start_ms"]
        counts[x["src"]] += 1
    flat = [x for _, x in flat]
    for i, x in enumerate(flat):
        nxt = flat[i + 1]["start_ms"] if i + 1 < len(flat) else None
        if nxt is not None and nxt - x["start_ms"] < 450:
            x["end_ms"] = nxt
        else:
            x["end_ms"] = int(min(max(x.get("ctc_end_ms", 0), x["start_ms"] + 120), x["start_ms"] + 800))
    out = []
    for l in lines:
        ws = [{"text": x["text"], "start_ms": x["start_ms"], "end_ms": x["end_ms"], "src": x["src"],
               **({"ctc_score": x["ctc_score"]} if "ctc_score" in x else {})} for x in l["words"]]
        out.append({"text": l["text"], "start_ms": ws[0]["start_ms"] if ws else l["start_ms"],
                    "end_ms": ws[-1]["end_ms"] if ws else l["end_ms"], "line_src": l["line_src"], "words": ws})
    return out, counts
