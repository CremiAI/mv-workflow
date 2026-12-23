"""Fake data for an end-to-end test run, 0 credits: click track + matching song.json, sample shot list, a testsrc clip
per setup.

  python3 -I make-test-data.py <project> [--bpm 100] [--seconds 20] [--no-clips]

Writes (does not overwrite existing files unless --overwrite):
  audio/click.wav       44.1 kHz mono click, the downbeat of each bar accented
  song.json             minimal mv-song/1 schema: beats_ms, downbeats_ms (exactly on the clicks), reliable downbeat phase
  reel/shot-list.json   copy of references/example-shot-list.json
  clips/<setup>.mp4     fake clip: ffmpeg testsrc2 + its own colour + the setup name, as long as the setup needs
  project.json          created with mv-make project.py if missing (keeps the cap rule: sets NO cap)
This song.json is NOT mv-song-analysis output — it only tests the cutting/editing/QA machinery. Real song: run
mv-song-analysis.
"""
import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from _paths import SKILLS  # noqa: E402
from text_overlay import text_filter  # noqa: E402  (packages/_shared, via _paths)

SR = 44100
COLORS = ["0xc0392b", "0x2471a3", "0x1e8449", "0xd4ac0d", "0x7d3c98", "0x17a589", "0xcb4335", "0x2e4053", "0xca6f1e"]


def click_grid(bpm, seconds, offset_s=0.25):
    """Beat times (seconds) of the click track: first beat at offset_s, then every 60/bpm."""
    period = 60.0 / bpm
    n = int((seconds - offset_s) / period)
    return [round(offset_s + i * period, 6) for i in range(n + 1)]


def write_click(p, beats, seconds):
    frames = bytearray(b"\x00\x00" * int(SR * seconds))
    for k, b in enumerate(beats):
        f, amp = (1600.0, 0.9) if k % 4 == 0 else (1000.0, 0.5)
        s0 = int(b * SR)
        for i in range(int(0.03 * SR)):
            if s0 + i >= len(frames) // 2:
                break
            v = int(32767 * amp * math.sin(2 * math.pi * f * i / SR) * math.exp(-i / (0.006 * SR)))
            struct.pack_into("<h", frames, 2 * (s0 + i), v)
    with wave.open(p, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(frames))


def song_json(beats, bpm, seconds):
    return {"schema": "mv-song/1", "source": {"file": "audio/click.wav", "title": "test click track",
                                              "duration_ms": int(seconds * 1000)},
            "duration_ms": int(seconds * 1000), "bpm": bpm, "bpm_felt": bpm, "beat_engine": "fake-click",
            "downbeat_phase_reliable": True, "beats_ms": [round(b * 1000) for b in beats],
            "downbeats_ms": [round(b * 1000) for b in beats[::4]],
            "note": "fake data from sketch-to-video make-test-data.py — not an analysis of a real song"}


def fake_clip(p, name, color, seconds):
    """Its own colour background + a small testsrc2 panel moving sideways (motion inside the shot) + the setup name."""
    base = f"color=c={color}:s=1280x720:r=24:d={seconds}"
    moving = f"testsrc2=s=320x180:r=24:d={seconds}"
    tmp = os.path.join(os.path.dirname(p), ".labels", name)
    os.makedirs(tmp, exist_ok=True)
    extra_inputs, fc, cur = text_filter("b", [{"txt": name, "size": 200, "color": "white", "box": (0, 0, 1280, 720)}], tmp, 2)
    fil = ";".join(["[0:v][1:v]overlay=x='mod(t*240,960)':y=500[b]"] + fc)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", base, "-f", "lavfi", "-i", moving, *extra_inputs,
           "-filter_complex", fil, "-map", f"[{cur}]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", p]
    subprocess.run(cmd, check=True, capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--bpm", type=float, default=100.0)
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--no-clips", action="store_true", help="only the music + song.json + shot list")
    parser.add_argument("--overwrite", action="store_true", help="overwrite existing fake files")
    o = parser.parse_args()
    D = o.project
    os.makedirs(os.path.join(D, "audio"), exist_ok=True)
    if not os.path.exists(os.path.join(D, "project.json")):
        subprocess.run([sys.executable, "-I", os.path.join(SKILLS, "mv-make", "scripts", "project.py"), "create", D],
                       check=True, capture_output=True)
    beats = click_grid(o.bpm, o.seconds)
    wav = os.path.join(D, "audio", "click.wav")
    if o.overwrite or not os.path.exists(wav):
        write_click(wav, beats, o.seconds)
    song_path = os.path.join(D, "song.json")
    if o.overwrite or not os.path.exists(song_path):
        R.write(song_path, song_json(beats, o.bpm, o.seconds))
    sl = os.path.join(D, "reel", "shot-list.json")
    if o.overwrite or not os.path.exists(sl):
        os.makedirs(os.path.dirname(sl), exist_ok=True)
        shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references",
                                 "example-shot-list.json"), sl)
    print(f"click {o.bpm} BPM {o.seconds} s → audio/click.wav · song.json ({len(beats)} beats) · reel/shot-list.json")
    if o.no_clips:
        return
    setups = json.load(open(sl, encoding="utf-8"))["setups"]
    os.makedirs(os.path.join(D, "clips"), exist_ok=True)
    for k, st in enumerate(setups):
        p = os.path.join(D, "clips", f"{st['id']}.mp4")
        if o.overwrite or not os.path.exists(p):
            fake_clip(p, st["id"], COLORS[k % len(COLORS)], int(st.get("seconds", 4)) + 2)
    print(f"{len(setups)} fake clips → clips/*.mp4 (testsrc2, 0 credits)")


if __name__ == "__main__":
    main()
