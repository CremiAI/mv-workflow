"""Projects made before 0.15.0 (Vietnamese file names and keys) upgrade in place, once, and old command names still work.

stdlib only, 0 credits: scripts/_project_migration.py, scripts/migrate-project.py, scripts/_legacy_names.py.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import _legacy_names as LN  # noqa: E402
import _project_migration as PM  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class OldProject(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = os.path.join(self.tmp.name, "mv", "old-song")
        old = {"slug": "old-song", "khuon": "A", "mv_type": "lipsync", "tran_credit": 500,
               "tran_lich_su": [{"luc": "2026-11-25T14:05", "cu": None, "moi": 500, "ghi_chu": "approved"}],
               "tao": "2026-11-25T14:00", "workflow": {"branch": "main"},
               "workflow_log": [{"luc": "2026-11-25T14:00:00", "buoc": "tao", "branch": "main"}]}
        write(os.path.join(self.d, "du-an.json"), json.dumps(old, ensure_ascii=False))
        write(os.path.join(self.d, "so-chi.jsonl"),
              '{"id": "S01", "loai": "nop", "credit": 33, "nguon": "chi-cremi"}\n{"id": "S01", "loai": "hoan", "credit": -33}\n')
        write(os.path.join(self.d, "clips", "audio", "lat.json"),
              json.dumps({"S01": {"giong_vao_ms": 1200, "canh_ms": 1000, "giu_s": 0.2, "nguon": "giong"}}))
        write(os.path.join(self.d, "song.json"), json.dumps(
            {"sections": [{"label": "verse", "label_source": "doan-tu-dong"}], "lyrics_source": "nguoi-dua",
             "lyric_lines": [{"line_src": "noi-suy", "words": [{"src": "tai"}]}],
             "checks": {"word_src_counts": {"noi-suy": 3, "ctc": 9}}}))
        write(os.path.join(self.d, "brief.md"), "Loại MV: lipsync\nKịch bản khách: không\nThế giới: khoá\n## Yêu cầu cứng\n")
        write(os.path.join(self.d, "phong-thu.json"), json.dumps({"bai": "a.mp3", "tu": 54, "den": 84, "preset": "phong-thu"}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_files_and_keys_become_english(self):
        err = io.StringIO()
        changes = PM.migrate_if_needed(self.d, stream=err)
        self.assertTrue(changes)
        self.assertEqual(err.getvalue().count("\n"), 1, "one notice line")
        p = read_json(os.path.join(self.d, "project.json"))
        self.assertEqual((p["credit_cap"], p["template"], p["created_at"]), (500, "A", "2026-11-25T14:00"))
        self.assertEqual(p["cap_history"][0], {"at": "2026-11-25T14:05", "old": None, "new": 500, "note": "approved"})
        self.assertEqual((p["workflow_log"][0]["step"], p["workflow_log"][0]["at"]), ("create", "2026-11-25T14:00:00"))
        with open(os.path.join(self.d, "spend-log.jsonl"), encoding="utf-8") as f:
            rows = [json.loads(x) for x in f]
        self.assertEqual([r["kind"] for r in rows], ["charge", "refund"])
        self.assertEqual(rows[0]["source"], "cremi-spend")
        self.assertEqual(sum(r["credit"] for r in rows), 0)
        sl = read_json(os.path.join(self.d, "clips", "audio", "slices.json"))["S01"]
        self.assertEqual((sl["vocal_start_ms"], sl["scene_ms"], sl["hold_s"]), (1200, 1000, 0.2))
        song = read_json(os.path.join(self.d, "song.json"))
        self.assertEqual(song["sections"][0]["label_source"], "auto")
        self.assertEqual(song["lyrics_source"], "user")
        self.assertEqual(song["lyric_lines"][0]["line_src"], "interpolated")
        self.assertEqual(song["lyric_lines"][0]["words"][0]["src"], "ear")
        self.assertEqual(song["checks"]["word_src_counts"], {"interpolated": 3, "ctc": 9})
        with open(os.path.join(self.d, "brief.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "MV type: lipsync\nClient script: no\nWorld: locked\n## Hard requirements\n")
        st = read_json(os.path.join(self.d, "studio.json"))
        self.assertEqual((st["song"], st["from_s"], st["to_s"], st["preset"]), ("a.mp3", 54, 84, "studio"))
        self.assertFalse(os.path.exists(os.path.join(self.d, "du-an.json")))

    def test_edit_and_manifest_keys(self):
        write(os.path.join(self.d, "edit", "edl.json"), json.dumps(
            {"segments": [{"id": "S01", "lat": 0.2, "bu_nhep": 0.12}], "workflow": {"xuat": "x", "luc": "t"}}))
        write(os.path.join(self.d, "manifest.jsonl"),
              '{"id": "S01", "status": "mat", "lech_nhep": {"bu_ms": 120, "khung": 48, "ly_do": "ok"}, "khung": 1}\n')
        PM.migrate(self.d)
        seg = read_json(os.path.join(self.d, "edit", "edl.json"))["segments"][0]
        self.assertEqual((seg["slice"], seg["lipsync_comp_ms"]), (0.2, 120))  # seconds -> whole milliseconds
        with open(os.path.join(self.d, "manifest.jsonl"), encoding="utf-8") as f:
            row = json.loads(f.readline())
        self.assertEqual(row["status"], "lost")
        self.assertEqual(row["lipsync_offset"], {"comp_ms": 120, "frames": 48, "reason": "ok"})
        self.assertEqual(row["khung"], 1, "nested renames stay inside lipsync_offset")

    def test_paths_inside_files_follow_the_folder_renames(self):
        write(os.path.join(self.d, "frames", "noi", "S02.png"), "")
        write(os.path.join(self.d, "prompts", "video", "jobs.jsonl"),
              '{"id": "S02", "image": "frames/noi/S02.png", "prompt": "a b"}\n')
        write(os.path.join(self.d, "prompts", "upload-cache.json"),
              json.dumps({"frames/noi/S02.png": "https://example.com/1", "frames/nhan-vat.png": "https://example.com/2"}))
        PM.migrate(self.d)
        with open(os.path.join(self.d, "prompts", "video", "jobs.jsonl"), encoding="utf-8") as f:
            job = json.loads(f.read())
        self.assertEqual((job["image"], job["prompt"]), ("frames/chain/S02.png", "a b"))
        self.assertEqual(sorted(read_json(os.path.join(self.d, "prompts", "upload-cache.json"))),
                         ["frames/chain/S02.png", "frames/character.png"])
        self.assertTrue(os.path.isfile(os.path.join(self.d, "frames", "chain", "S02.png")))

    def test_old_and_new_ledger_are_merged_not_dropped(self):
        write(os.path.join(self.d, "spend-log.jsonl"), '{"id": "S02", "kind": "charge", "credit": 5}\n')
        changes = PM.migrate(self.d)
        self.assertIn("so-chi.jsonl merged into spend-log.jsonl", changes)
        with open(os.path.join(self.d, "spend-log.jsonl"), encoding="utf-8") as f:
            rows = [json.loads(x) for x in f]
        self.assertEqual([(r["id"], r["kind"], r["credit"]) for r in rows],
                         [("S01", "charge", 33), ("S01", "refund", -33), ("S02", "charge", 5)])
        self.assertFalse(os.path.exists(os.path.join(self.d, "so-chi.jsonl")))

    def test_other_clash_is_reported_and_kept(self):
        write(os.path.join(self.d, "qa", "duyet.md"), "old\n")
        write(os.path.join(self.d, "qa", "approvals.md"), "new\n")
        self.assertIn("qa/duyet.md NOT moved: qa/approvals.md exists too — merge them by hand", PM.migrate(self.d))
        self.assertTrue(os.path.isfile(os.path.join(self.d, "qa", "duyet.md")))

    def test_second_run_changes_nothing(self):
        PM.migrate(self.d)
        self.assertEqual(PM.migrate(self.d), [])

    def test_english_project_untouched(self):
        d = os.path.join(self.tmp.name, "mv", "new-song")
        text = '{"id":"S01","kind":"charge","credit":5}\n'  # compact formatting must survive
        write(os.path.join(d, "spend-log.jsonl"), text)
        write(os.path.join(d, "project.json"), json.dumps({"slug": "new-song", "credit_cap": 100}))
        err = io.StringIO()
        self.assertEqual(PM.migrate_if_needed(d, stream=err), [])
        self.assertEqual(err.getvalue(), "")
        with open(os.path.join(d, "spend-log.jsonl"), encoding="utf-8") as f:
            self.assertEqual(f.read(), text)

    def test_cli(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(REPO, "scripts", "migrate-project.py"), self.d],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("du-an.json -> project.json", r.stdout)


class OldPackageProject(unittest.TestCase):
    """dance-to-video / sketch-to-video files inside mv/<slug>/ (map: scripts/_project_migration_packages.py)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = os.path.join(self.tmp.name, "mv", "old-dance")

    def tearDown(self):
        self.tmp.cleanup()

    def test_dance_folder_files_and_keys(self):
        d = self.d
        write(os.path.join(d, "nhay", "khoi.json"), json.dumps(
            {"vu_dao": {"loai": "tu-quay", "lech_s": 0.2}, "so_nguoi": 1, "goi": "dance-to-video",
             "khoi": [{"i": 1, "loai": "nhay", "phach": 8, "vd_t0": 1.0, "nhan": ["verse"],
                       "shots": [{"co": "toan", "goc": "ngang", "may": "day-vao", "mo_ta": "x"}]}]}))
        write(os.path.join(d, "nhay", "jobs.jsonl"),
              '{"id": "j1", "khoi": 1, "bo_cuc": "canh-nhau", "audio": ["nhay/ref/khoi-01.nhac.wav"]}\n')
        write(os.path.join(d, "nhay", "ref", "khoi-01.chong-depth.mp4"), "")
        write(os.path.join(d, "nhay", "previs", "khoi-02.previs.sach.mp4"), "")
        write(os.path.join(d, "clips", "khoi-03.mp4"), "")
        write(os.path.join(d, "edit", "edl.json"), json.dumps(
            {"segments": [{"id": "khoi-03", "loai": "hat", "src_du_kien": "clips/khoi-03.mp4"}],
             "nguon": "dance-to-video/noi-khoi"}))
        PM.migrate(d)
        b = read_json(os.path.join(d, "dance", "blocks.json"))
        self.assertEqual(b["choreo"], {"kind": "self-filmed", "offset_s": 0.2})
        self.assertEqual((b["dancers"], b["package"]), (1, "dance-to-video"))
        blk = b["blocks"][0]
        self.assertEqual((blk["kind"], blk["n_beats"], blk["choreo_t0"], blk["labels"]), ("dance", 8, 1.0, ["verse"]))
        self.assertEqual(blk["shots"][0], {"size": "full", "angle": "eye-level", "camera": "push-in", "description": "x"})
        with open(os.path.join(d, "dance", "jobs.jsonl"), encoding="utf-8") as f:
            job = json.loads(f.readline())
        self.assertEqual((job["block"], job["layout"], job["audio"]), (1, "side-by-side", ["dance/ref/block-01.music.wav"]))
        for rel in ("dance/ref/block-01.overlay-depth.mp4", "dance/previs/block-02.previs.clean.mp4", "clips/block-03.mp4"):
            self.assertTrue(os.path.isfile(os.path.join(d, rel)), rel)
        edl = read_json(os.path.join(d, "edit", "edl.json"))
        self.assertEqual(edl["source"], "dance-to-video/join-blocks")
        self.assertEqual(edl["segments"][0], {"id": "block-03", "kind": "sing", "planned_src": "clips/block-03.mp4"})
        self.assertEqual(PM.migrate(d), [], "second run changes nothing")

    def test_sketch_shot_list_and_layout(self):
        d = self.d
        write(os.path.join(d, "reel", "shot-list.json"), json.dumps(
            {"y": "idea", "cua_so": {"tu_s": 12}, "setups": [{"ten": "A", "may": "50mm", "thong_so": "f/2"}],
             "shots": [{"setup": "A", "phach": 4, "giu": True}]}))
        write(os.path.join(d, "reel", "khuon.json"), json.dumps({"nhan": ["SB", "FINAL"],
                                                                 "o": [{"nhan": "SB", "o": [0, 0, 1, 1]}]}))
        write(os.path.join(d, "reel", "to", "A-khung.png"), "")
        PM.migrate(d)
        sl = read_json(os.path.join(d, "reel", "shot-list.json"))
        self.assertEqual((sl["idea"], sl["window"], sl["setups"][0]), ("idea", {"from_s": 12}, {"name": "A", "camera": "50mm", "settings": "f/2"}))
        self.assertEqual(sl["shots"][0], {"setup": "A", "n_beats": 4, "hold": True})
        lay = read_json(os.path.join(d, "reel", "layout.json"))
        self.assertEqual(lay, {"labels": ["SB", "FINAL"], "panels": [{"label": "SB", "panel": [0, 0, 1, 1]}]})
        self.assertTrue(os.path.isfile(os.path.join(d, "reel", "sheets", "A-framed.png")))


class LegacyNames(unittest.TestCase):
    def test_old_subcommand_and_flag(self):
        err = io.StringIO()
        argv = LN.translate_argv(["tao", "mv/x", "--ghi-chu=ok", "--khuon", "A"], "project.py",
                                 subcommands={"tao": "create"}, flags={"--ghi-chu": "--note", "--khuon": "--template"},
                                 stream=err)
        self.assertEqual(argv, ["create", "mv/x", "--note=ok", "--template", "A"])
        self.assertEqual(err.getvalue().count("deprecated"), 3)

    def test_new_names_pass_through_silently(self):
        err = io.StringIO()
        argv = ["create", "mv/tao", "--note", "x"]
        self.assertEqual(LN.translate_argv(argv, "p", {"tao": "create"}, {"--ghi-chu": "--note"}, stream=err), argv)
        self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
