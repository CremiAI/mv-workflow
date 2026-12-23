#!/usr/bin/env python3
"""Read a Suno timestamped-lyrics file, if one happens to be in the project, as timed words.

  python3 suno_lyrics.py <project_dir>     # which file would be used, and the first words it holds

Optional, never asked for. align_lyrics.py uses it instead of Whisper when found. Accepted, in the project folder
(not build/): any .json holding timed words (Suno's "aligned_words" / "alignedWords" / "alignment" lists, with
start_s/end_s, startS/endS or start/end, in seconds or milliseconds), or a .lrc / .srt / .vtt lyric file.
Words Suno itself marks "success": false are dropped, so the matcher interpolates them like any unheard word.
"""
import json
import os
import re
import sys

SKIP = {"project.json", "timed_lines.json"}
_TAG = re.compile(r"\[[^\]]*\]")                     # [Verse 1], [Chorus] inside Suno words
_LRC = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")
_LRC_WORD = re.compile(r"<(\d+):(\d+(?:\.\d+)?)>([^<]*)")
_SRT = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
_VTT_SHORT = re.compile(r"(?<![\d:])(\d+):(\d+)\.(\d+)\s*-->\s*(\d+):(\d+)\.(\d+)")


def _num(d, *keys):
    for k in keys:
        if isinstance(d.get(k), (int, float)):
            return float(d[k])
    return None


def _word_lists(node):
    """Yield every list of dicts that look like timed words, anywhere in the JSON."""
    if isinstance(node, list):
        items = [x for x in node if isinstance(x, dict)]
        if items and sum(1 for x in items if ("word" in x or "text" in x)
                         and _num(x, "start_s", "startS", "start", "start_ms") is not None) >= max(3, len(items) // 2):
            yield items
        for x in node:
            yield from _word_lists(x)
    elif isinstance(node, dict):
        for v in node.values():
            yield from _word_lists(v)


def _spread(text, s, e):
    """Timed words for a text span: one entry per word, the span split evenly."""
    toks = _TAG.sub(" ", text).split()
    if not toks:
        return []
    step = max(0.05, (e - s) / len(toks))
    return [{"w": t, "s": s + i * step, "e": s + (i + 1) * step} for i, t in enumerate(toks)]


def _from_json(data):
    best = max(_word_lists(data), key=len, default=None)
    if not best:
        return []
    out = []
    for x in best:
        if x.get("success") is False:
            continue
        s = _num(x, "start_s", "startS", "start", "start_ms")
        e = _num(x, "end_s", "endS", "end", "end_ms")
        if s is None:
            continue
        out += _spread(str(x.get("word", x.get("text", ""))), s, e if e is not None and e > s else s + 0.3)
    if out and (max(w["e"] for w in out) > 1500 or "start_ms" in best[0]):   # milliseconds -> seconds
        out = [{"w": w["w"], "s": w["s"] / 1000, "e": w["e"] / 1000} for w in out]
    return out


def _from_lrc(text):
    rows = []                                          # (time, line text)
    for ln in text.splitlines():
        stamps = _LRC.findall(ln)
        body = _LRC.sub("", ln).strip()
        for m, s in stamps:
            rows.append((int(m) * 60 + float(s.replace(":", ".")), body))
    rows.sort()
    out = []
    for i, (t, body) in enumerate(rows):
        nxt = rows[i + 1][0] if i + 1 < len(rows) else t + 4
        words = _LRC_WORD.findall(body)
        if words:                                      # enhanced LRC: <mm:ss.xx>word
            for j, (m, s, w) in enumerate(words):
                ws = int(m) * 60 + float(s)
                we = int(words[j + 1][0]) * 60 + float(words[j + 1][1]) if j + 1 < len(words) else min(nxt, ws + 1)
                out += _spread(w, ws, we)
        else:
            out += _spread(body, t, min(nxt, t + 8))
    return out


def _from_subs(text):
    out = []
    for block in re.split(r"\n\s*\n", text):
        m = _SRT.search(block)
        if m:
            g = [int(x) for x in m.groups()]
            s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 10 ** len(m.group(4))
            e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 10 ** len(m.group(8))
        else:
            m = _VTT_SHORT.search(block)
            if not m:
                continue
            g = [int(x) for x in m.groups()]
            s = g[0] * 60 + g[1] + g[2] / 10 ** len(m.group(3))
            e = g[3] * 60 + g[4] + g[5] / 10 ** len(m.group(6))
        lines = block.strip().splitlines()
        k = next(i for i, ln in enumerate(lines) if "-->" in ln)
        out += _spread(re.sub(r"<[^>]+>", "", " ".join(lines[k + 1:])), s, e)
    return out


def load_words(path):
    """[{"w","s","e"}] from one file, [] if it holds no usable timing."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        ext = os.path.splitext(path)[1].lower()
        if ext == ".json":
            return _from_json(json.loads(text))
        if ext == ".lrc":
            return _from_lrc(text)
        if ext in (".srt", ".vtt"):
            return _from_subs(text)
    except (OSError, ValueError):
        pass
    return []


def find_timed_file(proj="."):
    """(path, words) of the first usable timed-lyrics file in the project folder, or (None, [])."""
    names = sorted(os.listdir(proj))
    # likely names first: suno*, *aligned*, *timestamp*, then any other candidate
    names.sort(key=lambda n: 0 if re.search(r"suno|align|timestamp|\.lrc$", n, re.I) else 1)
    for n in names:
        p = os.path.join(proj, n)
        if (n in SKIP or n.lower().startswith(("timed_lines", "project")) or not os.path.isfile(p)
                or os.path.splitext(n)[1].lower() not in (".json", ".lrc", ".srt", ".vtt")):   # our own files, backups too
            continue
        words = load_words(p)
        if len(words) >= 5:
            return p, words
    return None, []


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env  # noqa: E402  (v2.1: run inside the skill's env made by setup.py)
    _env.ensure()
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    path, words = find_timed_file(sys.argv[1])
    if not path:
        print("no Suno / LRC / SRT timed-lyrics file in the project (Whisper will be used)"); sys.exit(2)
    print(f"{os.path.basename(path)}: {len(words)} timed words, {words[0]['s']:.2f}s .. {words[-1]['e']:.2f}s")
    print(" ".join(w["w"] for w in words[:20]))
