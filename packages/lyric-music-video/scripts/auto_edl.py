#!/usr/bin/env python3
"""Build a default edit from timed_lines.json and the song sections, so nobody writes cut lists by hand. Free.

  python3 auto_edl.py <project_dir>            # show the plan and save it to build/auto_edl.json; changes nothing
  python3 auto_edl.py <project_dir> --write    # also fill the missing edit fields of project.json
  python3 auto_edl.py <project_dir> --write --force   # replace edl, sections, title cards/tag and shorts

What it makes:
- sections: from the [Section] headers of lyrics.txt (Pre-Chorus -> pre, Hook -> chorus, ...), an intro when the
  voice starts after 3 s, a break for any gap of 6 s+ between lines, an outro after the last line.
- edl: a cut on lyric line starts, one shot per line or two (shots of 2-5 s, 1.6-4 s in choruses), long gaps split
  evenly; shots rotate, preferring the shots planned for that section, never the same shot twice in a row, and a
  shot used again shows the other half of its clip.
- title cards in the instrumental slots (intro, breaks, outro); when the song starts on the voice there is no slot,
  so "title_tag": true puts a small artist/title tag in the corner instead.
- one Short on the longest chorus: 15-31 s, starting on its first line, one shot per line.
Then: python3 render.py <project_dir> preview 14   (fine-tune cut times or shots in project.json by hand if needed)
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402

CHORUS_FX = ["smoothleft", "smoothup", "smoothright", "smoothdown"]
SPAN = {"chorus": (1.6, 4.0)}                       # (shortest, longest) shot per section kind; default below
DEFAULT_SPAN = (2.0, 5.0)


def kind_of(name):
    n = (name or "").lower()
    for k, pat in (("pre", r"pre"), ("chorus", r"chorus|hook|refrain"), ("bridge", r"bridge"), ("intro", r"intro"),
                   ("outro", r"outro|ending|end\b"), ("break", r"break|instrumental|interlude|solo")):
        if re.search(pat, n):
            return k
    return "verse"


def sections(lines, dur):
    out = [{"start": 0.0, "kind": "intro"}] if lines and lines[0]["start"] > 3.0 else []
    for i, l in enumerate(lines):
        if i and l["start"] - lines[i - 1]["end"] >= 6.0:
            out.append({"start": round(lines[i - 1]["end"] + 0.5, 2), "kind": "break"})
        if i == 0 or l.get("section") != lines[i - 1].get("section") or out[-1]["kind"] == "break":
            t = 0.0 if not out else round(l["start"], 2)     # no intro: the first section starts the video
            out.append({"start": t, "kind": kind_of(l.get("section"))})
    if lines and dur - lines[-1]["end"] > 4.0:
        out.append({"start": round(lines[-1]["end"] + 0.5, 2), "kind": "outro"})
    return out


def kind_at(secs, t):
    k = secs[0]["kind"] if secs else "verse"
    for s in secs:
        if s["start"] <= t + 0.01:
            k = s["kind"]
    return k


def cut_times(lines, secs, dur):
    """Cut times: line starts grouped into 2-5 s shots, section starts always cut, long stretches split evenly."""
    marks = sorted({0.0} | {round(l["start"], 2) for l in lines if l["start"] > 0.3} | {s["start"] for s in secs})
    cuts = [0.0]
    for t in marks[1:]:
        lo, _ = SPAN.get(kind_at(secs, cuts[-1]), DEFAULT_SPAN)
        new_section = any(abs(s["start"] - t) < 0.01 for s in secs)
        if t - cuts[-1] >= lo or (new_section and t - cuts[-1] >= 1.2):
            cuts.append(t)
    out, ends = [], cuts[1:] + [dur]
    for a, b in zip(cuts, ends):                    # split anything longer than the section's longest shot
        _, hi = SPAN.get(kind_at(secs, a), DEFAULT_SPAN)
        k = max(1, int((b - a) / hi + 0.999))
        out += [round(a + (b - a) * j / k, 2) for j in range(k)]
    return out


def assign(times, secs, shots, kinds=None):
    """[[t, shot n, tail], ...]: section-matched shots first, least used, never twice in a row, halves alternate."""
    uses, last, edl, prev = {s["n"]: 0 for s in shots}, {s["n"]: -1 for s in shots}, [], None
    for i, t in enumerate(times):
        k = kinds[i] if kinds else kind_at(secs, t)
        pool = [s["n"] for s in shots if kind_of(s.get("section")) == k] or [s["n"] for s in shots]
        pool = [n for n in pool if n != prev] or [n for n in (s["n"] for s in shots) if n != prev] or pool
        n = min(pool, key=lambda x: (uses[x], last[x], x))
        edl.append([t, n, uses[n] % 2])
        uses[n] += 1; last[n] = i; prev = n
    return edl


def titles(lines, secs, dur):
    """(title_cards, title_tag) from the instrumental slots."""
    cards = []
    if lines and lines[0]["start"] >= 3.0:
        cards.append([0.4, round(min(lines[0]["start"] - 0.3, 4.5), 2)])
    for a, b in zip(lines, lines[1:]):
        if b["start"] - a["end"] >= 6.0:
            cards.append([round(a["end"] + 0.8, 2), round(min(b["start"] - 0.8, a["end"] + 6.0), 2)])
    if lines and dur - lines[-1]["end"] >= 3.0:
        cards.append([round(lines[-1]["end"] + 0.6, 2), round(min(dur - 0.3, lines[-1]["end"] + 6.6), 2)])
    return cards, not (lines and lines[0]["start"] >= 3.0)


def short(lines, shots, dur):
    """One Short on the longest chorus, 15-31 s, one shot per line; None when the song has no chorus."""
    blocks = []                                      # runs of consecutive lines under one chorus header
    for i, l in enumerate(lines):
        if kind_of(l.get("section")) != "chorus":
            continue
        if blocks and blocks[-1][-1] == i - 1 and l.get("section") == lines[i - 1].get("section"):
            blocks[-1].append(i)
        else:
            blocks.append([i])
    if not blocks:
        return None
    b = max(blocks, key=lambda ix: lines[ix[-1]]["end"] - lines[ix[0]]["start"])
    a = max(0.0, round(lines[b[0]]["start"] - 0.1, 2))
    last = b[-1]
    while lines[last]["end"] + 0.8 - a > 31 and last > b[0]:
        last -= 1
    while (lines[last]["end"] + 0.8 - a < 15 and last + 1 < len(lines) and lines[last + 1]["end"] + 0.8 - a <= 31
           and lines[last + 1]["start"] - lines[last]["end"] < 2.0):   # only through continuous singing
        last += 1
    out = min(dur, max(a + 15, lines[last]["end"] + 0.8), a + 31)
    if out - a < 15:                                 # song too short after the chorus: start earlier
        a = max(0.0, out - 15)
    times = [a] + [round(l["start"], 2) for l in lines if a + 0.5 < l["start"] < out - 1.0]
    edl = assign(times, [], shots, ["chorus"] * len(times))
    cuts = [[t, n, tail, None if i == 0 else CHORUS_FX[(i - 1) % 4]] for i, (t, n, tail) in enumerate(edl)]
    return {"name": "1_chorus", "in": round(a, 2), "out": round(out, 2), "tag": True, "cuts": cuts}


def song_duration(path):
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def plan(P, lines, dur, keep_sections=True):
    secs = (keep_sections and P.get("sections")) or sections(lines, dur)
    edl = assign(cut_times(lines, secs, dur), secs, P["shots"])
    cards, tag = titles(lines, secs, dur)
    sh = short(lines, P["shots"], dur)
    return {"sections": secs, "edl": edl, "title_cards": cards, "title_tag": tag, "shorts": [sh] if sh else []}


def main(argv):
    _env.ensure(("imageio_ffmpeg",))
    os.chdir(os.path.abspath(argv[0]))
    P = json.load(open("project.json", encoding="utf-8"))
    lines = json.load(open("timed_lines.json", encoding="utf-8"))
    dur = P.get("duration") or song_duration(P["song"])
    new = plan(P, lines, dur, keep_sections="--force" not in argv)
    os.makedirs("build", exist_ok=True)
    json.dump(new, open("build/auto_edl.json", "w", encoding="utf-8"), indent=1)
    used = {e[1] for e in new["edl"]}
    print(f"{len(new['edl'])} cuts over {dur:.1f} s, {len(used)}/{len(P['shots'])} shots used; sections: "
          + ", ".join(f"{s['kind']}@{s['start']:.1f}" for s in new["sections"]))
    print("title cards: " + (", ".join(f"{a:.1f}-{b:.1f}" for a, b in new["title_cards"]) or "none")
          + ("; small artist/title tag (the song starts on the voice)" if new["title_tag"] else ""))
    for s in new["shorts"]:
        print(f"Short {s['name']}: {s['in']:.1f}-{s['out']:.1f} s ({s['out'] - s['in']:.1f} s), {len(s['cuts'])} cuts")
    if "--write" not in argv:
        print("plan saved to build/auto_edl.json; add --write to put it into project.json")
        return 0
    force, done = "--force" in argv, []
    for k in ("sections", "edl", "title_cards", "title_tag", "shorts"):
        if force or not P.get(k):
            P[k] = new[k]; done.append(k)
    json.dump(P, open("project.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("project.json: wrote " + (", ".join(done) or "nothing (all set already; --force replaces them)"))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
