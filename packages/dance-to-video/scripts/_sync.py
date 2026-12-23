"""Sync SELF-FILMED choreography video to the song: the dancer danced to the song played on a speaker ⇒ the video's
sound is the song (mixed with room noise). Correlating the onset envelopes (rising energy) of both sounds ⇒ the offset.
Standard library only (no numpy), tested.

  onset_envelope(samples, sr, hz)          → onset every 1/hz seconds: positive rise of the (log) RMS, mean removed
  best_offset(song, vid, sr, max_s)        → {offset_s, points, confidence}: offset = song second − video second of
                                             the same sound
Coarse-to-fine: sweep ±max_s at 25 Hz, refine ±0.12 s at 200 Hz.
"""
import array
import math


def onset_envelope(samples, sr, hz):
    """samples: sequence of mono PCM integers. Returns the onset envelope at hz samples/second."""
    box = max(1, int(sr / hz))
    rms = []
    for i in range(0, len(samples) - box + 1, box):
        s = 0
        for x in samples[i:i + box]:
            s += x * x
        rms.append(math.log1p(math.sqrt(s / box)))
    rises = [max(0.0, b - a) for a, b in zip([rms[0]] + rms[:-1], rms)] if rms else []
    mean = sum(rises) / len(rises) if rises else 0.0
    return [x - mean for x in rises]


def _score(a, b, lag):
    """Normalised correlation of a[i] with b[i − lag] over the overlap."""
    i0, i1 = max(0, lag), min(len(a), len(b) + lag)
    if i1 - i0 < 10:
        return -1.0
    s = sum_a = sum_b = 0.0
    for i in range(i0, i1):
        x, y = a[i], b[i - lag]
        s += x * y
        sum_a += x * x
        sum_b += y * y
    return s / math.sqrt(sum_a * sum_b) if sum_a > 0 and sum_b > 0 else -1.0


def best_offset_env(song, vid, hz, max_s, around=None, width_s=None):
    """Envelopes ready ⇒ (offset_s, score, runner-up score ≥ 0.1 s away). around/width_s: only sweep around one
    value."""
    if around is None:
        lags = range(-int(max_s * hz), int(max_s * hz) + 1)
    else:
        c = int(round(around * hz))
        lags = range(c - int(width_s * hz), c + int(width_s * hz) + 1)
    scores = {L: _score(song, vid, L) for L in lags}
    L = max(scores, key=scores.get)
    second = max([v for k, v in scores.items() if abs(k - L) >= 0.1 * hz] or [-1.0])
    return L / hz, scores[L], second


def best_offset(song_samples, video_samples, sr, max_s=10.0):
    """Mono PCM of both sounds (same sr) ⇒ {offset_s, points, confidence}. points = correlation at the peak;
    confidence = (peak − runner-up peak ≥ 0.1 s away) / peak — steady-beat music is usually ~0.1–0.2 (runner-up 1 beat
    off), close to 0 ⇒ ambiguous."""
    coarse = best_offset_env(onset_envelope(song_samples, sr, 25), onset_envelope(video_samples, sr, 25), 25, max_s)
    off, score, second = best_offset_env(onset_envelope(song_samples, sr, 200), onset_envelope(video_samples, sr, 200), 200, max_s,
                                  around=coarse[0], width_s=0.12)
    return {"offset_s": round(off, 3), "points": round(score, 3), "confidence": round((coarse[1] - coarse[2]) / coarse[1], 3)
            if coarse[1] > 0 else 0.0}


def read_pcm(raw):
    """bytes s16le → array('h')."""
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    return a
