"""Analyze a song for an MV, $0, runs locally.

Writes <project>/song.json + <project>/music-timeline.md (+ side files in <project>/song/).

Usage (a python with librosa + torch + torchaudio; see SKILL.md "Environment"):
  $PY -I analyze-song.py --audio mv/<slug>/audio/<song>.mp3 --project mv/<slug> [--lyrics mv/<slug>/lyrics.txt]
      [--beat-this-ckpt <file.ckpt>] [--whisper-model <ggml.bin>] [--lang en] [--no-stem] [--no-words]
"""
import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WHISPER_MODELS = [os.path.expanduser("~/.cache/hyperframes/whisper/models/ggml-large-v3.bin"),
                  os.path.expanduser("~/.cache/hyperframes/whisper/models/ggml-small.en.bin")]


def log(msg, t0=[time.time()]):
    print(f"[{time.time() - t0[0]:6.1f}s] {msg}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Analyze a song for an MV ($0, local): beats, sections, vocals, "
                                             "lyric line and word timings -> song.json + music-timeline.md.")
    ap.add_argument("--audio", required=True, help="the original audio file (full length, intro not trimmed)")
    ap.add_argument("--project", required=True, help="project folder mv/<slug>")
    ap.add_argument("--lyrics", help="correct lyrics, one sung line per line (default: <project>/lyrics.txt)")
    ap.add_argument("--title", help="song title (default: audio file name)")
    ap.add_argument("--beat-this-ckpt", help="local beat_this checkpoint (for correct downbeat phase)")
    ap.add_argument("--whisper-model", help="ggml whisper model file")
    ap.add_argument("--lang", default="en", help="lyrics language; not en ⇒ no CTC, word timings = whisper")
    ap.add_argument("--whisper-prompt", action="store_true",
                    help="prime whisper with the lyrics (measured 2026-11-25: fewer matches, drops repeated choruses)")
    ap.add_argument("--no-stem", action="store_true", help="skip vocal separation (no vocal regions or pauses)")
    ap.add_argument("--no-words", action="store_true", help="skip CTC word alignment")
    ap.add_argument("--fresh", action="store_true", help="drop the song/vocals.wav + song/whisper.json cache")
    a = ap.parse_args()
    # imported after parsing so --help works without numpy/librosa/torch installed
    import vocals_and_lyrics as VL
    import ctc_word_timing as CTC
    import beats_and_sections as BS
    import write_results as WR
    proj, side = a.project, os.path.join(a.project, "song")
    os.makedirs(side, exist_ok=True)
    if a.fresh:
        for f in ("vocals.wav", "whisper.json"):
            if os.path.exists(os.path.join(side, f)):
                os.remove(os.path.join(side, f))
    lyr = a.lyrics or (os.path.join(proj, "lyrics.txt") if os.path.exists(os.path.join(proj, "lyrics.txt")) else None)
    warnings = []

    y, sr, dur = BS.load_audio(a.audio)
    bad = BS.check_file(y, dur)
    if bad:
        sys.exit(f"STOP (SP-05): {bad}")
    dur_ms = int(dur * 1000)
    log(f"loaded {dur:.1f} s")
    beat = BS.detect_beats(a.audio, y, sr, a.beat_this_ckpt)
    if not beat["downbeat_phase_reliable"]:
        warnings.append("downbeat = librosa beats[::4]: the downbeat phase is right on only ~47.5 % of songs (MQ1-08). "
                        "Use them as BEAT timings, not as bar starts. For the right phase: beat_this + checkpoint final0.")
    bpm = BS.felt_tempo(beat["bpm_detected"])
    energy = BS.energy_curve(y, sr)
    feat = BS._features(y, sr)
    edges = BS.audio_boundaries(y, sr, beat["beats_ms"], dur, feat)
    log(f"beat {beat['engine']} {len(beat['beats_ms'])} beats, bpm {bpm['detected']} → felt {bpm['felt']}; "
        f"{len(edges)} audio boundaries")

    vocal, vocals_wav = None, None
    if not a.no_stem:
        mix = VL.ffmpeg_wav(a.audio, os.path.join(side, "mix-44k.wav"), 44100, 2)
        vocals_wav = os.path.join(side, "vocals.wav")
        if not os.path.exists(vocals_wav):
            VL.separate_vocals(mix, vocals_wav)
        vocal = VL.vocal_regions(vocals_wav)
        log(f"vocals separated; vocals in at {vocal['first_in_ms']} ms; {len(vocal['pauses'])} pauses")
    else:
        warnings.append("no vocal separation (--no-stem): no vocal regions/pauses; whisper runs on the full mix")

    wm = a.whisper_model or next((m for m in WHISPER_MODELS if os.path.exists(m)), None)
    lines_text = [x.strip() for x in open(lyr).read().splitlines() if x.strip()] if lyr else None
    lines, counts = [], {}
    if wm:
        w16 = VL.ffmpeg_wav(vocals_wav or a.audio, os.path.join(side, "asr-16k.wav"), 16000, 1)
        prompt = " ".join(lines_text or [])[:600] if a.whisper_prompt else None
        ww = VL.whisper_words(w16, wm, os.path.join(side, "whisper"), a.lang, prompt)
        log(f"whisper {os.path.basename(wm)}: {len(ww)} words")
        if not lines_text:
            warnings.append("NO lyrics supplied: the lyric lines are ASR text (whisper); fix them to the correct lyrics "
                            "and run again")
            lines_text, cur, last = [], [], None
            for w in ww:
                if cur and (w["start_ms"] - last > 600 or len(cur) >= 10):
                    lines_text.append(" ".join(cur))
                    cur = []
                cur.append(w["text"])
                last = w["end_ms"]
            if cur:
                lines_text.append(" ".join(cur))
        lines = VL.interpolate_missing_lines(VL.align_lyrics_to_whisper(lines_text, ww),
                                             vocal["activity"] if vocal else [], dur_ms)
        miss = sum(l["line_src"] == "interpolated" for l in lines)
        if miss:
            warnings.append(f"{miss}/{len(lines)} lines not heard by whisper ⇒ interpolated line timings; "
                            "ear-check these lines")
        if vocals_wav and not a.no_words and a.lang == "en":
            lines = CTC.ctc_align_lines(lines, vocals_wav)
            log("CTC done")
        elif a.lang != "en":
            warnings.append("CTC has an English model only: word timings = whisper (median offset ~140 ms, R3)")
        lines, counts = CTC.settle_word_times(lines)
    else:
        warnings.append("no local whisper model: no lyric timings yet (see SKILL.md 'Environment')")

    if vocal and lines and lines[0]["start_ms"] - vocal["first_in_ms"] > 2000:
        warnings.append(f"vocals come in at {WR.mmss(vocal['first_in_ms'])} but the first lyric line at "
                        f"{WR.mmss(lines[0]['start_ms'])}: a hum/ad-lib, or is line 1 placed late? Ear-check this part")
    sections, hooks = WR.sections_from_lyrics(lines, edges, dur_ms)
    sections = BS.section_features(y, sr, WR.annotate_sections(sections, lines, vocal["activity"] if vocal else []),
                                   energy, feat)
    for l in lines:
        l["section"] = WR.section_of(l["start_ms"], sections)
    span = lambda xs: [{"start_ms": int(x), "end_ms": int(y)} for x, y in xs]  # noqa: E731  Cremi Studio format
    song = {
        "schema": "mv-song/1",
        "source": {"file": a.audio, "title": a.title or os.path.splitext(os.path.basename(a.audio))[0],
                   "sha1": hashlib.sha1(open(a.audio, "rb").read()).hexdigest(), "duration_ms": dur_ms},
        "duration_ms": dur_ms,
        "tools": {"beat": beat["engine"], "beat_note": beat.get("note"), "stem": None if a.no_stem else "torchaudio HDEMUCS_HIGH_MUSDB_PLUS",
                  "asr": os.path.basename(wm) if wm else None, "align": "wav2vec2 CTC base-960h" if counts.get("ctc") else None},
        "bpm": bpm["detected"], "bpm_felt": bpm["felt"], "bpm_candidates": bpm["felt_candidates"],
        "beat_engine": beat["engine"], "downbeat_phase_reliable": beat["downbeat_phase_reliable"],
        "beats_ms": beat["beats_ms"], "downbeats_ms": beat["downbeats_ms"],
        "energy": energy, "sections": sections,
        "vocal_in_ms": vocal["first_in_ms"] if vocal else None, "vocal_out_ms": vocal["last_out_ms"] if vocal else None,
        "vocal_activity": span(vocal["activity"]) if vocal else [], "vocal_pauses": span(vocal["pauses"]) if vocal else [],
        "hook_lines": hooks,
        "lyrics_source": "user" if lyr else "asr", "lyric_lines": lines,
        "cut_windows": WR.cut_windows(vocal, beat["downbeats_ms"]),
        "checks": {"word_src_counts": counts, "lines": len(lines), "warnings": warnings,
                   "human_checked": False, "made_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")},
    }
    json.dump(song, open(os.path.join(proj, "song.json"), "w"), ensure_ascii=False, indent=1)
    WR.write_timeline(os.path.join(proj, "music-timeline.md"), song)
    log(f"wrote {proj}/song.json + music-timeline.md · words: {counts} · {len(warnings)} warnings")


if __name__ == "__main__":
    main()
