"""FAKE song to try stages ③④ at 0 credits: drums + bass built with ffmpeg on a known beat grid, plus song.json
(schema mv-song/1, only the keys this package reads). Not a replacement for mv-song-analysis on a real song.

  python3 -I $S/make-test-song.py mv/test-p2 [--bpm 128] [--sections intro:2,verse:4,chorus:8,verse:4,chorus:8]

Writes mv/<slug>/audio/test-song.wav + mv/<slug>/song.json. `sections` = number of eight-counts per section. First
beat at 0.5 s.
"""
import argparse
import json
import os
import subprocess

FIRST_BEAT = 0.5
BASS_NOTES = (55.0, 49.0, 41.2, 46.25)   # A1 G1 E1 F#1 — one chord per bar


def song_expr(bpm, length):
    p = 60.0 / bpm
    phase_expr = f"mod(t-{FIRST_BEAT},{p:.6f})"                  # seconds since the nearest beat
    n = f"floor((t-{FIRST_BEAT})/{p:.6f})"               # beat index
    phase8_expr = f"mod(t-{FIRST_BEAT},{p / 2:.6f})"
    kick = f"sin(2*PI*(50+90*exp(-30*{phase_expr}))*{phase_expr})*exp(-9*{phase_expr})"
    snare = f"if(eq(mod({n},2),1),0.5*(random(0)*2-1)*exp(-22*{phase_expr}),0)"
    sing = f"0.12*(random(1)*2-1)*exp(-80*{phase8_expr})"
    o = f"floor({n}/4)"
    f = "+".join(f"if(eq(mod({o},4),{i}),{hz},0)" for i, hz in enumerate(BASS_NOTES))
    bass = f"0.35*sin(2*PI*({f})*t)*(0.6+0.4*exp(-4*{phase_expr}))"
    click = f"if(eq(mod({n},4),0),0.35,0)*sin(2*PI*1760*t)*exp(-90*{phase_expr})"
    return f"if(gte(t,{FIRST_BEAT}),0.55*{kick}+{snare}+{sing}+{bass}+{click},0)"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--bpm", type=float, default=128.0)
    parser.add_argument("--sections", default="intro:2,verse:4,chorus:8,verse:4,chorus:8")
    o = parser.parse_args(argv)
    secs = [(x.split(":")[0], int(x.split(":")[1])) for x in o.sections.split(",")]
    p = 60.0 / o.bpm
    n_beats = 8 * sum(n for _, n in secs)
    length = FIRST_BEAT + n_beats * p + 1.0
    os.makedirs(os.path.join(o.project, "audio"), exist_ok=True)
    wav = os.path.join(o.project, "audio", "test-song.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc='{song_expr(o.bpm, length)}':s=44100:d={length:.3f}", "-af", "alimiter=limit=0.9",
                    "-ac", "2", wav], check=True)
    beats = [round((FIRST_BEAT + i * p) * 1000) for i in range(n_beats + 1)]
    sections, i = [], 0
    for k, (label, n) in enumerate(secs):
        sections.append({"id": k + 1, "label": label, "label_source": "test-song", "start_ms": beats[i],
                         "end_ms": beats[i + 8 * n]})
        i += 8 * n
    sections[0]["start_ms"] = 0
    song = {"schema": "mv-song/1", "source": {"file": wav, "title": "test-song", "duration_ms": round(length * 1000)},
            "duration_ms": round(length * 1000), "bpm": o.bpm, "bpm_felt": o.bpm, "beat_engine": "fake-grid",
            "downbeat_phase_reliable": True, "beats_ms": beats, "downbeats_ms": beats[::4], "sections": sections}
    with open(os.path.join(o.project, "song.json"), "w", encoding="utf-8") as f:
        json.dump(song, f, ensure_ascii=False, indent=1)
    print(f"→ {wav} ({length:.2f} s, {o.bpm:g} BPM, {n_beats} beats) · {o.project}/song.json · "
          + " ".join(f"{s['label']}@{s['start_ms'] / 1000:.2f}" for s in sections))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
