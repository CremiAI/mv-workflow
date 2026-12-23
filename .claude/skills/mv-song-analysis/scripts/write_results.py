"""Sections from lyrics (guessed labels), cut points inside vocal pauses, writes music-timeline.md."""
import collections
import random
import re

norm_line = lambda s: re.sub(r"[^a-z ]", "", s.lower()).strip()  # noqa: E731


def mmss(ms):
    return f"{int(ms // 60000)}:{ms % 60000 / 1000:04.1f}"


def sections_from_lyrics(lines, audio_edges, dur_ms, split_ms=25000):
    """LYRICS FIRST: a line repeated ≥3 times is a hook ⇒ hook block = chorus, other blocks = verse; a block longer than
    25 s is split at the line start nearest an audio boundary; the first non-hook block after the second chorus, in
    the second half of the song, = bridge; before the first line is intro, after the last line is outro. Song
    without lyrics: split on audio boundaries, label "section". Labels are still a GUESS."""
    counts = collections.Counter(norm_line(l["text"]) for l in lines)
    hooks = {t for t, c in counts.items() if c >= 3 and t}
    if not lines:
        edges = [0] + list(audio_edges) + [dur_ms]
        return [{"start_ms": x, "end_ms": y, "label": "section"} for x, y in zip(edges, edges[1:])], []
    blocks = []
    for i, l in enumerate(lines):
        kind = "chorus" if norm_line(l["text"]) in hooks else "verse"
        if blocks and blocks[-1][0] == kind:
            blocks[-1][1].append(i)
        else:
            blocks.append([kind, [i]])
    out = []
    for kind, idx in blocks:
        todo, done = [idx], []
        while todo:
            cur = todo.pop(0)
            if lines[cur[-1]]["end_ms"] - lines[cur[0]]["start_ms"] <= split_ms or len(cur) <= 2:
                done.append(cur)
                continue
            a0, b0 = lines[cur[0]]["start_ms"], lines[cur[-1]]["end_ms"]
            mid = (a0 + b0) / 2  # split at a line start in the middle half, nearest an audio edge; else nearest the middle
            inner = [k for k in cur[1:] if a0 + (b0 - a0) / 4 <= lines[k]["start_ms"] <= b0 - (b0 - a0) / 4] or cur[1:]
            near = [k for k in inner if any(abs(lines[k]["start_ms"] - e) <= 1500 for e in audio_edges)]
            k = min(near or inner, key=lambda k: abs(lines[k]["start_ms"] - mid))
            todo[:0] = [cur[:cur.index(k)], cur[cur.index(k):]]
        out += [[kind, p] for p in done]
    chor = [i for i, (k, _) in enumerate(blocks) if k == "chorus"]
    if len(chor) >= 2:  # bridge: first non-hook block after the second chorus block, in the second half of the song
        for kind, idx in blocks[chor[1] + 1:]:
            if kind == "verse" and lines[idx[0]]["start_ms"] >= 0.5 * dur_ms:
                for o in out:
                    if o[1][0] in idx:
                        o[0] = "bridge"
                break
    secs = []
    first = lines[out[0][1][0]]["start_ms"]
    if first > 2000:
        secs.append({"start_ms": 0, "label": "intro"})
    for kind, idx in out:
        secs.append({"start_ms": 0 if not secs else lines[idx[0]]["start_ms"], "label": kind})
    last_end = lines[-1]["end_ms"]
    if dur_ms - last_end > 2000:
        secs.append({"start_ms": last_end, "label": "outro"})
    for a, b in zip(secs, secs[1:] + [{"start_ms": dur_ms}]):
        a["end_ms"] = b["start_ms"]
    return [s for s in secs if s["end_ms"] > s["start_ms"]], sorted(hooks)


def annotate_sections(sections, lines, activity):
    total, seen = collections.Counter(s["label"] for s in sections), collections.Counter()
    for i, s in enumerate(sections):
        seen[s["label"]] += 1
        s["id"] = f"SEC{i + 1:02d}"
        s["name"] = f"{s['label']} {seen[s['label']]}" if total[s["label"]] > 1 else s["label"]
        s["label_source"] = "auto"
        s["lines"] = [k for k, l in enumerate(lines) if s["start_ms"] <= l["start_ms"] < s["end_ms"]]
        v = sum(max(0, min(b, s["end_ms"]) - max(a, s["start_ms"])) for a, b in activity)
        s["vocal_ratio"] = round(v / max(1, s["end_ms"] - s["start_ms"]), 2) if activity else None
        s["has_vocal"] = bool(s["lines"]) or bool(s["vocal_ratio"] and s["vocal_ratio"] > 0.2)
    return sections


def section_of(t, sections):
    return next((s["id"] for s in sections if s["start_ms"] <= t < s["end_ms"]), sections[-1]["id"])


def cut_windows(vocal, downs, min_ms=600):
    """Beats inside vocal pauses ≥ 0.6 s: places to change scene without cutting through a sung line."""
    out = []
    for a, b in (vocal or {}).get("pauses", []):
        if b - a >= min_ms:
            out.append({"pause": [a, b], "beats_in_pause": [d for d in downs if a + 100 <= d <= b - 100]})
    return out


def write_timeline(path, song):
    L = []
    secs, lines = song["sections"], song["lyric_lines"]
    L.append(f"# Music timeline — {song['source']['title']}\n")
    L.append(f"- Duration {mmss(song['duration_ms'])} · detected BPM {song['bpm']} · felt BPM (guess) {song['bpm_felt']}"
             f" · beat engine `{song['beat_engine']}` · downbeat phase reliable: {song['downbeat_phase_reliable']}")
    if song.get("vocal_in_ms") is not None:
        L.append(f"- Vocals in {mmss(song['vocal_in_ms'])} · vocals out {mmss(song['vocal_out_ms'])}")
    for w in song["checks"]["warnings"]:
        L.append(f"- ⚠ {w}")
    L.append("\n## Sections (labels are a GUESS — settle them by lyrics + ear, edit in song.json)\n")
    L.append("| id | label (guess) | sound group | start–end | loudness | vocals | lyric lines |")
    L.append("|---|---|---|---|---|---|---|")
    for s in secs:
        ln = f"L{s['lines'][0] + 1:02d}–L{s['lines'][-1] + 1:02d}" if s["lines"] else "—"
        L.append(f"| {s['id']} | {s['name']} | {s['group']} | {mmss(s['start_ms'])}–{mmss(s['end_ms'])} | "
                 f"{s['loudness']} | {s['vocal_ratio']} | {ln} |")
    L.append("\n## Lyrics by line timing\n")
    L.append("| # | start | end | section | line | line timing | words CTC/whisper/interpolated |")
    L.append("|---|---|---|---|---|---|---|")
    for i, l in enumerate(lines):
        c = collections.Counter(w["src"] for w in l["words"])
        L.append(f"| L{i + 1:02d} | {mmss(l['start_ms'])} | {mmss(l['end_ms'])} | {l['section']} | {l['text']} | "
                 f"{l['line_src']} | {c.get('ctc', 0)}/{c.get('whisper', 0)}/{c.get('interpolated', 0)} |")
    L.append("\n## Scene changes that do not cut through a sung line (vocal pauses ≥ 0.6 s)\n")
    for c in song["cut_windows"]:
        beats = ", ".join(mmss(d) for d in c["beats_in_pause"][:4]) or "no downbeat inside the pause"
        L.append(f"- {mmss(c['pause'][0])}–{mmss(c['pause'][1])}: {beats}")
    L.append("\n## Ear check (R3 T1: ≥5 lines) — suspect lines first, then random; tick each one once heard\n")
    weak = [i for i, l in enumerate(lines) if l["line_src"] == "interpolated" or not l["words"]
            or l["words"][0]["src"] != "ctc" or sum(w["src"] == "interpolated" for w in l["words"]) * 3 > len(l["words"])]
    rest = [i for i in range(len(lines)) if i not in weak]
    pick = weak[:8] + random.Random(len(lines)).sample(rest, max(0, min(len(rest), 5 - len(weak[:8]))))
    if weak:
        L.append(f"Suspect ({len(weak)} lines, first word not CTC or ≥⅓ of words interpolated): "
                 + ", ".join(f"L{i + 1:02d}" for i in weak) + "\n")
    for i in sorted(pick):
        l = lines[i]
        L.append(f"- [ ] L{i + 1:02d} {mmss(l['start_ms'])} \"{l['text']}\" — "
                 f"`ffplay -nodisp -autoexit -ss {max(0, l['start_ms'] - 500) / 1000:.1f} -t 5 {song['source']['file']}`")
    open(path, "w").write("\n".join(L) + "\n")
