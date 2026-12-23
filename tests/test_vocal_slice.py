"""The song slice of a singing scene opens at the vocal entry (R5 section 7, NG5-01): pick the edge, shift the shot
marks, the slices.json record for the edit.

Run: python3 -m unittest discover -s tests -v   (0 credits; the cutting part needs ffmpeg — skipped when missing)
Numbers in the test come from the song.json of the 2026-11-25 dry run (a 30 s section).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VP = os.path.join(REPO, ".claude", "skills", "mv-video-prompt", "scripts")
sys.dont_write_bytecode = True
sys.path.insert(0, VP)
spec = importlib.util.spec_from_file_location("_vocal_slice", os.path.join(VP, "_vocal_slice.py"))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

SONG = {"vocal_activity": [{"start_ms": 0, "end_ms": 2358}, {"start_ms": 3698, "end_ms": 5558},
                           {"start_ms": 7158, "end_ms": 12118}, {"start_ms": 13078, "end_ms": 18698},
                           {"start_ms": 20338, "end_ms": 23298}, {"start_ms": 24038, "end_ms": 28278}],
        "vocal_pauses": [{"start_ms": 2358, "end_ms": 3698}, {"start_ms": 5558, "end_ms": 7158},
                         {"start_ms": 12118, "end_ms": 13078}, {"start_ms": 18698, "end_ms": 20338},
                         {"start_ms": 23298, "end_ms": 24038}, {"start_ms": 28278, "end_ms": 30000}],
        "lyric_lines": [{"text": "Holding what you've let go", "start_ms": 13243, "end_ms": 18698,
                         "words": [{"text": "Holding", "start_ms": 13243, "end_ms": 14105}]}]}
S01 = {"id": "S01", "audio_start_ms": 0, "audio_end_ms": 12492, "performance": "lipsync",
       "shots": [{"start": 0, "end": 6.664}, {"start": 6.664, "end": 12.492}]}
S02 = {"id": "S02", "audio_start_ms": 12492, "audio_end_ms": 19574, "performance": "lipsync",
       "shots": [{"start": 0, "end": 7.082}]}
S03 = {"id": "S03", "audio_start_ms": 19574, "audio_end_ms": 30000, "performance": "lipsync",
       "shots": [{"start": 0, "end": 4.18}, {"start": 4.18, "end": 10.426}]}


class PickEdge(unittest.TestCase):
    def test_vocals_from_the_edge(self):  # S01: the vocal region covers the scene edge => no shift
        r = L.slice_for_scene(S01, SONG)
        self.assertEqual((r["start_ms"], r["hold_s"], r["dur_s"]), (0, 0.0, 13.0))
        self.assertEqual(r["mid_silence"], [(2358, 3698), (5558, 7158)])  # vocals return after a silence >= 0.5 s

    def test_edge_50ms_before_vocals(self):  # S02: vocal_activity (13 078) beats the CTC word (13 243)
        r = L.slice_for_scene(S02, SONG)
        self.assertEqual((r["vocal_start_ms"], r["source"], r["start_ms"]), (13078, "vocal_activity", 13028))
        self.assertEqual((r["hold_s"], r["dur_s"]), (0.536, 7.0))
        r3 = L.slice_for_scene(S03, SONG)
        self.assertEqual((r3["start_ms"], r3["hold_s"], r3["dur_s"]), (20288, 0.714, 10.0))

    def test_small_gap_left_alone(self):
        s = dict(S02, audio_start_ms=13000)  # gap 78 ms < 150 ms
        self.assertEqual(L.slice_for_scene(s, SONG)["start_ms"], 13000)

    def test_no_stem_uses_lyrics(self):
        r = L.slice_for_scene(S02, {"lyric_lines": SONG["lyric_lines"]})
        self.assertEqual((r["source"], r["start_ms"]), ("lyric_lines", 13193))

    def test_no_vocals(self):
        self.assertEqual(L.slice_for_scene(S02, {})["start_ms"], 12492)


class ShiftShotMarks(unittest.TestCase):
    def test_cut_points_keep_their_second_in_the_song(self):
        s = L.scene_from_slice(S03, 20288)
        self.assertEqual(s["audio_start_ms"], 20288)
        self.assertEqual(s["shots"], [{"start": 0.0, "end": 3.466}, {"start": 3.466, "end": 9.712}])
        self.assertAlmostEqual(20.288 + s["shots"][1]["start"], 19.574 + S03["shots"][1]["start"], places=3)
        self.assertIs(L.scene_from_slice(S01, 0), S01)

    def test_shot_inside_the_gap(self):
        s = dict(S02, shots=[{"start": 0, "end": 0.8}, {"start": 0.8, "end": 7.082}])
        with self.assertRaises(ValueError):
            L.scene_from_slice(s, 13028)


class SliceRecordForEdit(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "clips", "audio"))
        json.dump({"S02": {"scene_ms": 12492, "start_ms": 13028, "wav": "clips/audio/S02.wav"}},
                  open(os.path.join(self.d, L.SLICES_JSON), "w"))
        self.wav, self.clip = (os.path.join(self.d, "clips", "audio", "S02.wav"), os.path.join(self.d, "clips", "S02.mp4"))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_clip_after_slice(self):
        open(self.wav, "w").close()
        open(self.clip, "w").close()
        os.utime(self.clip, (time.time() + 5, time.time() + 5))
        self.assertEqual(L.clip_slice(self.d, S02), (13028, None))

    def test_old_clip_before_slice(self):  # a 2026-11-25 clip cut at the scene edge: must not shift
        open(self.clip, "w").close()
        open(self.wav, "w").close()
        os.utime(self.clip, (time.time() - 5, time.time() - 5))
        edge, w = L.clip_slice(self.d, S02)
        self.assertEqual(edge, 12492)
        self.assertIn("render again", w)

    def test_scene_edge_changed(self):
        edge, w = L.clip_slice(self.d, dict(S02, audio_start_ms=12000))
        self.assertEqual(edge, 12000)
        self.assertIn("re-cut", w)


@unittest.skipIf(shutil.which("ffmpeg") is None, "needs ffmpeg")
class CutSlices(unittest.TestCase):
    def test_cut_and_record(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "audio"))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=30", "-c:a", "pcm_s16le",
                            os.path.join(d, "audio", "song.wav")], check=True)
            json.dump(SONG, open(os.path.join(d, "song.json"), "w"))
            json.dump({"song": "song.json", "video_model": "minimax-h3", "scenes": [S01, S02, S03]},
                      open(os.path.join(d, "storyboard.json"), "w"))
            cmd = [sys.executable, "-I", os.path.join(VP, "cut-audio-slices.py"), d]
            subprocess.run(cmd, check=True, capture_output=True)
            slices = json.load(open(os.path.join(d, L.SLICES_JSON), encoding="utf-8"))
            self.assertEqual([slices[k]["start_ms"] for k in ("S01", "S02", "S03")], [0, 13028, 20288])
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                        os.path.join(d, "clips", "audio", "S02.wav")], capture_output=True,
                                       text=True).stdout)
            self.assertAlmostEqual(dur, 7.0, places=2)
            m0 = os.path.getmtime(os.path.join(d, "clips", "audio", "S02.wav"))
            out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
            self.assertIn("file unchanged", out)  # re-cutting at the same edge keeps the file time (the edit compares clip time to slice time)
            self.assertEqual(os.path.getmtime(os.path.join(d, "clips", "audio", "S02.wav")), m0)
            sb = json.load(open(os.path.join(d, "storyboard.json")))
            sb["video_model"] = "seedance-2.0"  # Seedance not measured => scene edge by default
            json.dump(sb, open(os.path.join(d, "storyboard.json"), "w"))
            out = subprocess.run(cmd + ["--dry-run"], check=True, capture_output=True, text=True).stdout
            self.assertIn("slice edge: scene edge", out)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
