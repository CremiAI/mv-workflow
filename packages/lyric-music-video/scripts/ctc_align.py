"""Exact lyric line starts by CTC forced alignment (torchaudio MMS_FA), once Whisper has found roughly where a line is.

Used by align_lyrics.py. Whisper's word times run early or late by 0.3-1.5 s on sung vocals (test 2026-12-08: mean
0.42 s, worst 1.4 s); forced alignment knows the words already and only has to find where each letter is sung.
Each line is aligned inside a window around Whisper's rough time, wrapped in "star" tokens that soak up whatever else
is in the window (the end of the previous line, an ad-lib, the band). The score of the letters it placed (0-1) says
how sure it is; align_lyrics.py flags low scores in its table.

The alignment itself (romanize, tokens, viterbi, line_result) is plain Python so it is tested without torch; only
Model needs torch + torchaudio 2.8 (pinned in requirements.txt). The MMS_FA weights (1.2 GB, multilingual, no
account) download once into the torch cache the first time lyric timing runs.
"""
import math
import unicodedata

STAR = "*"


def romanize(text):
    """Lower-case Latin letters for the aligner: accents dropped (Vietnamese included), curly quotes straightened."""
    t = text.replace("đ", "d").replace("Đ", "D").replace("’", "'").replace("‘", "'")
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def tokens(text, vocab):
    """Token ids of every letter the model knows, words in order (empty words dropped)."""
    out = []
    for w in romanize(text).replace("-", " ").split():
        out += [vocab[c] for c in w if c in vocab and c not in (STAR, "-")]
    return out


def viterbi(logp, targets, blank=0, lead_by=None):
    """CTC forced alignment. logp: T rows of log-probabilities per class; targets: token ids without blanks.
    lead_by: frame by which targets[1] must have started (keeps a star-led line near where Whisper heard it).
    Returns (per-frame index into targets, -1 for blank) and the path score, or (None, -inf) if it cannot fit."""
    T, L = len(logp), len(targets)
    S = 2 * L + 1
    if T == 0 or L == 0 or T < L:
        return None, -math.inf
    ext = [blank if s % 2 == 0 else targets[s // 2] for s in range(S)]
    neg = -math.inf
    prev = [neg] * S
    prev[0] = logp[0][ext[0]]
    prev[1] = logp[0][ext[1]]
    back = []
    for t in range(1, T):
        row, cur, bp = logp[t], [neg] * S, [0] * S
        lo = max(0, S - 2 * (T - t))                 # states that can still reach the end
        if lead_by is not None and t > lead_by:
            lo = max(lo, 3)                          # past lead_by the path must already be on targets[1] or later
        for s in range(lo, min(S, 2 * t + 2)):
            best, arg = prev[s], s
            if s >= 1 and prev[s - 1] > best:
                best, arg = prev[s - 1], s - 1
            if s >= 2 and ext[s] != blank and ext[s] != ext[s - 2] and prev[s - 2] > best:
                best, arg = prev[s - 2], s - 2
            if best > neg:
                cur[s], bp[s] = best + row[ext[s]], arg
        back.append(bp)
        prev = cur
    end = S - 1 if prev[S - 1] >= prev[S - 2] else S - 2
    if prev[end] == neg:
        return None, -math.inf
    score, path = prev[end], [end]
    for t in range(T - 2, -1, -1):
        end = back[t][end]
        path.append(end)
    path.reverse()
    return [s // 2 if s % 2 else -1 for s in path], score


def line_result(logp, toks, star, hop, t0, start_by=None):
    """Align one line (letters `toks`) inside a window whose first frame is at t0 s, frames `hop` s apart.
    start_by: latest allowed start, in seconds. -> {"start", "end", "conf"} (seconds, 0-1) or None.
    Star tokens before and after absorb the rest of the window."""
    if not toks:
        return None
    targets = [star] + toks + [star]
    lead = None if start_by is None else max(0, int((start_by - t0) / hop))
    path, _ = viterbi(logp, targets, lead_by=lead)
    if path is None:
        return None
    first, last, probs = {}, {}, {}
    for f, k in enumerate(path):
        if 0 < k < len(targets) - 1:                 # a letter of the line (not a star, not a blank)
            first.setdefault(k, f)
            last[k] = f
            probs.setdefault(k, []).append(math.exp(logp[f][targets[k]]))
    if len(first) < len(toks):
        return None
    conf = sum(sum(p) / len(p) for p in probs.values()) / len(probs)
    f, tok = first[1], targets[1]                    # the star keeps a letter to its peak frames: give the first
    while f > 0 and max(range(len(logp[f - 1]) - 1), key=logp[f - 1].__getitem__) == tok:   # letter its lead-in back
        f -= 1
    return {"start": round(t0 + f * hop, 3), "end": round(t0 + (last[len(toks)] + 1) * hop, 3),
            "conf": round(conf, 3)}


class Model:
    """MMS_FA acoustic model: 16 kHz mono float samples -> per-frame log-probabilities (+ a star column)."""

    def __init__(self):
        import torch
        import torchaudio
        self.torch = torch
        bundle = torchaudio.pipelines.MMS_FA
        self.sr = bundle.sample_rate
        self.model = bundle.get_model(with_star=True).eval()
        self.vocab = bundle.get_dict(star=STAR)
        self.star = self.vocab[STAR]

    def emission(self, samples):
        """(rows, hop seconds) for a numpy float32 mono array at self.sr."""
        with self.torch.inference_mode():
            e, _ = self.model(self.torch.from_numpy(samples).float()[None])
        rows = e[0].tolist()
        return rows, (len(samples) / self.sr) / max(1, len(rows))

    def align(self, samples, t0, text, start_by=None):
        toks = tokens(text, self.vocab)
        if not toks or len(samples) < self.sr * 0.3:
            return None
        rows, hop = self.emission(samples)
        return line_result(rows, toks, self.star, hop, t0, start_by)


def available():
    """(True, "") when torch + torchaudio with MMS_FA can be imported, else (False, reason)."""
    try:
        import torchaudio
        torchaudio.pipelines.MMS_FA  # noqa: B018  (attribute check only)
        return True, ""
    except Exception as e:  # ImportError, or a torchaudio without the pipeline
        return False, f"{type(e).__name__}: {str(e)[:120]}"
