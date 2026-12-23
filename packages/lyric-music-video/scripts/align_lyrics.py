#!/usr/bin/env python3
"""Time each lyric line to the singing.

  python3 align_lyrics.py <project_dir> [--model small] [--head 35] [--no-suno] [--no-ctc]

Reads project.json ("song") and lyrics.txt (one sung line per line, [Section] headers allowed, blank lines ignored).
Writes timed_lines.json: [{"text","section","start","end","matched","conf","how","check","note"}] and prints a table.

How (v2.1):
  1. Find each line roughly. A Suno timestamped-lyrics file in the project folder (suno_lyrics.py) if there is one,
     else faster-whisper word timestamps on the full mix. difflib matches the lyric words to the heard words.
  2. Set the start and end with CTC forced alignment (ctc_align.py, torchaudio MMS_FA): the words are known, it only
     has to find where each letter is sung. The search is anchored on the END of the line's first heard word,
     because Whisper's word ends are reliable while its starts snap back to the previous word.
  3. A line that looks doubtful (low score for this song, the search hit its edge, or words were sung around it that
     are not in lyrics.txt) gets a second opinion when Demucs is installed (setup.py --with demucs): that line
     alone is separated from the music and aligned again. Agreement (within 0.25 s) clears the doubt; otherwise
     the full-mix time stays and the note gives both.
  4. Whatever is still doubtful is flagged "<-- check: <why>" in the table. Listen to those lines in the preview.
Measured 2026-12-08 against line onsets read off the vocal spectrogram (Hold Me Higher, 12 lines / Back Porch, 5):
mean line-start error 0.42 / 0.73 s with v2.0 (worst 1.40 / 1.48 s), 0.15 / 0.12 s with this (worst 0.50 / 0.17 s).
--no-ctc gives the Whisper-only timing of v2.0 (every line flagged).

--head N re-transcribes the first N seconds with the medium model and the first lyric lines as a prompt (Whisper
often misses a soft intro). Fix a flagged line by hand in timed_lines.json, then `render.py <project> lyrics`.
"""
import difflib, json, os, re, statistics, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402
import ctc_align, suno_lyrics, vocals  # noqa: E402,E401

# Where a line may start (seconds), tuned 2026-12-08 on two songs (17 lines, see the docstring): from BEFORE ahead
# of its first heard word to AFTER past that word's end, not before the previous line's end (else it slips into a
# held note), unless that end overruns this word by more than CAP (a silent final letter can stretch an end).
BEFORE, AFTER, CAP, TAIL = 0.3, 0.3, 0.5, 1.0
norm = lambda w: re.sub(r"[^a-z0-9']", "", ctc_align.romanize(w))  # noqa: E731


def read_lines(path="lyrics.txt"):
    lines, section = [], ""
    for raw in open(path, encoding="utf-8"):
        raw = raw.strip()
        if raw.startswith("["):
            section = raw.strip("[]")
        elif raw:
            lines.append({"text": raw, "section": section, "toks": [norm(t) for t in raw.split() if norm(t)]})
    return lines


def transcribe(path, model, prompt=None, language="en"):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, compute_type="int8")
    segs, _ = m.transcribe(path, word_timestamps=True, vad_filter=False, initial_prompt=prompt, language=language)
    return [{"w": w.word, "s": w.start, "e": w.end} for s in segs for w in (s.words or [])]


def locate(lines, words):
    """Rough place of each line from the heard words: s, e, fws/fwe (its first word), ratio, extras."""
    hyp, ref, owner = [norm(w["w"]) for w in words], [], []
    for i, l in enumerate(lines):
        ref += l["toks"]; owner += [i] * len(l["toks"])
    sm = difflib.SequenceMatcher(None, ref, hyp, autojunk=False)
    mp = {x + k: y + k for x, y, n in sm.get_matching_blocks() for k in range(n)}
    out = []
    for i, l in enumerate(lines):
        idx = [j for j, o in enumerate(owner) if o == i]
        hits = [mp[j] for j in idx if j in mp]
        out.append({"s": words[min(hits)]["s"] if hits else None, "e": words[max(hits)]["e"] if hits else None,
                    "fwe": words[mp[idx[0]]]["e"] if idx and idx[0] in mp else None,
                    "fws": words[mp[idx[0]]]["s"] if idx and idx[0] in mp else None,
                    "ratio": len(hits) / len(idx) if idx else 0, "matched": f"{len(hits)}/{len(idx)}", "extra": []})
    for tag, i1, i2, j1, j2 in sm.get_opcodes():   # heard words not in lyrics.txt: a repeat or an ad-lib
        if tag in ("insert", "replace") and j2 - j1 > (i2 - i1):
            heard = " ".join(words[j]["w"].strip() for j in range(j1, j2))
            for k in {owner[max(0, i1 - 1)], owner[min(len(owner) - 1, i1)]} if owner else ():
                out[k]["extra"].append(heard)
    for i, r in enumerate(out):                     # unheard lines: between their neighbours
        if r["s"] is None:
            prev = next((out[k]["e"] for k in range(i - 1, -1, -1) if out[k]["e"]), 0)
            nxt = next((out[k]["s"] for k in range(i + 1, len(out)) if out[k]["s"]), prev + 4)
            r["s"], r["e"] = prev + 0.2, max(prev + 0.4, nxt - 0.2)
    return out


def decode16(path):
    import imageio_ffmpeg, numpy as np
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", "16000", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def refine(lines, rough, song):
    """CTC start/end per line, a doubt list per line, and stem retries for the doubtful ones."""
    M, audio = ctc_align.Model(), decode16(song)
    dur, prev_end, res = len(audio) / 16000, 0.0, []
    for l, r in zip(lines, rough):
        if r["fwe"] is None:                         # Whisper did not hear its first word: a wider search
            lo, by = r["s"] - 0.5, r["s"] + 1.5
        else:
            lo, by = max(r["fws"] - BEFORE, r["fwe"] - 2.5), r["fwe"] + AFTER
        w0 = max(0.0, lo, min(prev_end, by - CAP))
        w1 = min(dur, max(r["e"] + TAIL, by + TAIL, w0 + 1.5))
        by = max(by, w0 + 0.1)
        a = M.align(audio[int(w0 * 16000):int(w1 * 16000)], w0, l["text"], start_by=by)
        res.append({"a": a, "w": (w0, w1, by), "how": "ctc"})
        if a:
            prev_end = a["end"]
    confs = [x["a"]["conf"] for x in res if x["a"]]
    floor = 0.5 * statistics.median(confs) if confs else 0

    def doubts(x, r):
        w0, _, by = x["w"]; a = x["a"]
        why = [] if a else ["could not align it"]
        if a and a["conf"] < floor:
            why.append(f"low score {a['conf']:.2f}")
        if a and (a["start"] <= w0 + 0.04 or a["start"] >= by - 0.04):
            why.append("start at the edge of its search window")
        if r["ratio"] < 0.6:
            why.append(f"Whisper heard {r['matched']} words")
        if r["extra"]:
            why.append("sung but not in lyrics.txt: " + " / ".join(f"'{e[:40]}'" for e in r["extra"][:2]))
        return why

    for x, l, r in zip(res, lines, rough):
        x["why"] = doubts(x, r)
        acoustic = any(not w.startswith(("Whisper", "sung")) for w in x["why"])
        if acoustic or r["extra"]:                  # Whisper-side doubts alone: a stem cannot fix the locator
            w0, w1, by = x["w"]
            v, _ = vocals.vocal_window(song, w0, w1)
            b = M.align(v, w0, l["text"], start_by=by) if v is not None else None
            if b and (x["a"] is None or abs(b["start"] - x["a"]["start"]) <= 0.25):
                x["a"], x["how"] = b, "ctc+stem"     # a second opinion that agrees: the cleaner result
                x["why"] = doubts(x, r)
            elif b:                                  # they disagree: keep the full-mix result, say both
                x["why"].append(f"voice-only retry says {b['start']:.2f} s")
    return res


def main(argv):
    _env.ensure(("faster_whisper", "imageio_ffmpeg", "numpy"))
    os.chdir(os.path.abspath(argv[0]))
    a = argv[1:]
    model = a[a.index("--model") + 1] if "--model" in a else "small"
    head = float(a[a.index("--head") + 1]) if "--head" in a else 0
    P = json.load(open("project.json", encoding="utf-8"))
    song, lines, lang = P["song"], read_lines(), P.get("language", "en")   # "language": "vi" for Vietnamese
    os.makedirs("build", exist_ok=True)
    suno_path, words = (None, []) if "--no-suno" in a else suno_lyrics.find_timed_file(".")
    if suno_path:
        source = f"Suno timestamps from {os.path.basename(suno_path)}"
    else:
        source = f"Whisper {model} on the full mix"
        st = os.stat(song); key = f"{os.path.abspath(song)}|{st.st_size}|{int(st.st_mtime)}|{head}"
        cache = f"build/words_{model}.json"
        old = json.load(open(cache, encoding="utf-8")) if os.path.exists(cache) else {}
        words = old.get("words") if isinstance(old, dict) and old.get("key") == key else None
        if words is None:
            print(f"listening with {source} ...", flush=True)
            words = transcribe(song, model, language=lang)
            if head:
                import imageio_ffmpeg
                wav = "build/head.wav"
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", song, "-t", str(head),
                                "-ac", "1", "-ar", "16000", wav], check=True)
                first = transcribe(wav, "medium", " ".join(l["text"] for l in lines[:6]), lang)
                words = [w for w in first if w["s"] < head - 1.0] + [w for w in words if w["s"] >= head - 1.0]
            json.dump({"key": key, "words": words}, open(cache, "w", encoding="utf-8"))
    rough = locate(lines, words)
    ok, why_not = (False, "--no-ctc given") if "--no-ctc" in a else ctc_align.available()
    res = refine(lines, rough, song) if ok else None
    out = []
    for i, (l, r) in enumerate(zip(lines, rough)):
        x = res[i] if res else {"a": None, "how": "suno" if suno_path else "whisper",
                                "why": [] if suno_path else [f"not forced-aligned ({why_not})"]}
        s, e = (x["a"]["start"], x["a"]["end"]) if x["a"] else (r["s"], r["e"])
        out.append({"text": l["text"], "section": l["section"], "start": round(s, 3), "end": round(max(e, s + 0.3), 3),
                    "matched": r["matched"], "conf": x["a"]["conf"] if x["a"] else None, "how": x["how"],
                    "check": bool(x["why"]), "note": "; ".join(x["why"])})
    json.dump(out, open("timed_lines.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("  start     end  conf  how       [section] text")
    for l in out:
        c = f"{l['conf']:.2f}" if l["conf"] is not None else "  - "
        print(f"{l['start']:7.2f} {l['end']:7.2f}  {c}  {l['how']:<8}  [{l['section']}] {l['text']}"
              + (f"   <-- check: {l['note']}" if l["check"] else ""))
    flagged = sum(l["check"] for l in out)
    print(f"timing source: {source} found the lines; "
          + ("CTC forced alignment (MMS_FA) set the starts" if res else f"no forced alignment ({why_not})"))
    print(f"{flagged} of {len(out)} lines flagged" + (": listen to them in the preview; fix start/end by hand in "
                                                        "timed_lines.json if needed" if flagged else ""))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
