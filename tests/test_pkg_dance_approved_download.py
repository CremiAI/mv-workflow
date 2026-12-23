"""dance-to-video package — approved-download frame (single-use code, expiry, a changed source ⇒ invalid, one id at a
time, no batch flag, no approval ⇒ no download), anonymization gate (pure rules), fps / frame / length match. Standard
library only, no network.
"""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "packages", "dance-to-video", "scripts")
sys.path.insert(0, SCRIPTS)
import _approved_download as T  # noqa: E402
import _library as lib  # noqa: E402
import _video as V  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(SCRIPTS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CLI = load("library")
ANONYMITY = load("check-anonymity")


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = CLI.main(list(args))
    return rc, out.getvalue() + err.getvalue()


class ApprovalCode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.files = self.tmp.name
        self.entry = {"id": "mk-1", "duration_s": 20, "source": {"kind": "stock", "file_url": "https://e.com/a.mp4"}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_code_single_use(self):
        d = T.request_approval(self.files, self.entry, now=1000)
        self.assertRegex(d["code"], r"^[0-9a-f]{6}$")
        self.assertEqual(d["bytes"], 20_000_000)            # 20 s × 8 Mbit/s
        with self.assertRaisesRegex(ValueError, "wrong code"):
            T.use_code(self.files, self.entry, "zzzzzz", now=1001)
        T.use_code(self.files, self.entry, d["code"], now=1002)   # an earlier wrong code does NOT consume the right one
        with self.assertRaisesRegex(ValueError, "no approval requested"):
            T.use_code(self.files, self.entry, d["code"], now=1003)

    def test_expired(self):
        d = T.request_approval(self.files, self.entry, now=1000)
        with self.assertRaisesRegex(ValueError, "expired"):
            T.use_code(self.files, self.entry, d["code"], now=1000 + T.EXPIRY_S + 1)

    def test_source_changed_after_approval(self):
        d = T.request_approval(self.files, self.entry, now=1000)
        changed = {**self.entry, "source": {**self.entry["source"], "file_url": "https://e.com/other.mp4"}}
        with self.assertRaisesRegex(ValueError, "has changed"):
            T.use_code(self.files, changed, d["code"], now=1001)

    def test_code_per_id(self):
        d = T.request_approval(self.files, self.entry, now=1000)
        with self.assertRaisesRegex(ValueError, "no approval requested"):
            T.use_code(self.files, {**self.entry, "id": "mk-2"}, d["code"], now=1001)

    def test_download_method_and_destination(self):
        self.assertEqual(T.download_method({"file_url": "https://a/b.webm"}), "http")
        self.assertEqual(T.download_method({"file": "/x.mov"}), "copy")
        self.assertEqual(T.download_method({"file_url": "file:///x%20y.mp4"}), "copy")
        self.assertIsNone(T.download_method({"url": "https://mixkit.co/page/"}))
        self.assertTrue(T.dest_path("/t", {"id": "a", "source": {"file_url": "https://u/v.webm?x=1"}}).endswith("originals/a.webm"))
        self.assertTrue(T.dest_path("/t", {"id": "a", "source": {"file_url": "https://u/v"}}).endswith("originals/a.mp4"))


class DownloadCli(unittest.TestCase):
    """End to end through the CLI, the source is a local file (no network)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib_dir = os.path.join(self.tmp.name, "lib")
        self.src = os.path.join(self.tmp.name, "dance.mp4")
        with open(self.src, "wb") as f:
            f.write(b"\0" * 4096)
        rc, out = run("--library", self.lib_dir, "add", "--id", "tq-1", "--type", "self-filmed", "--platform", "self-filmed",
                       "--file", self.src, "--license", "self-filmed", "--choreo", "own-choreo", "--author", "team",
                       "--duration", "20", "--styles", "hiphop", "--energy", "3", "--difficulty", "2", "--yes")
        self.assertEqual(rc, 0, out)

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_code_no_download(self):
        rc, out = run("--library", self.lib_dir, "download", "tq-1")
        self.assertEqual(rc, 3)
        self.assertIn("WAITING FOR APPROVAL", out)
        self.assertFalse(os.path.exists(os.path.join(self.lib_dir, "files", "originals")))

    def test_code_downloads_exactly_one_video(self):
        rc, out = run("--library", self.lib_dir, "download", "tq-1")
        code = out.split("--code ")[-1].split()[0]
        rc, out = run("--library", self.lib_dir, "download", "tq-1", "--code", code)
        self.assertEqual(rc, 0, out)
        self.assertEqual(os.path.getsize(os.path.join(self.lib_dir, "files", "originals", "tq-1.mp4")), 4096)
        m = lib.read(self.lib_dir)[0]
        self.assertEqual((m["status"], m["original"]["bytes"]), ("pending-processing", 4096))
        rc, out = run("--library", self.lib_dir, "download", "tq-1", "--code", code)      # code already consumed
        self.assertEqual(rc, 1)

    def test_no_batch_mode(self):
        for args in (("download", "tq-1", "tq-2"), ("download", "--all"), ("download", "--all"), ("download",)):
            with self.subTest(args=args), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                CLI.main(["--library", self.lib_dir, *args])

    def test_set_tempo_by_ear(self):
        rc, out = run("--library", self.lib_dir, "set-tempo", "tq-1", "--bpm", "120", "--start", "0.5")
        self.assertEqual(rc, 0, out)
        m = lib.read(self.lib_dir)[0]
        self.assertEqual((m["bpm"], m["bpm_source"], m["eight_count"]["n_phrases"]), (120.0, "manual", 4))   # (20 − 0.5) // 4
        self.assertEqual(run("--library", self.lib_dir, "set-tempo", "tq-1", "--bpm", "300")[0], 1)

    def test_find_hides_unfinished_entries(self):
        rc, out = run("--library", self.lib_dir, "find")
        self.assertIn("no matching entries", out)
        rc, out = run("--library", self.lib_dir, "find", "--include-unfinished")
        self.assertIn("tq-1", out)


class AnonymityGate(unittest.TestCase):
    def test_pass(self):
        self.assertTrue(ANONYMITY.verdict("depth", [], 0, 0.98, 0.0, False)[0])

    def test_fail(self):
        for args, text in ((("depth", [], 174, 0.98, 0.0, False), "still has colour"),
                          (("depth", [], 0, 0.98, 0.2, False), "face"),
                          (("pose", [], 0, 0.9, 0.0, True), "audio"),
                          (("depth", ["frame count 10 ≠ original 12"], 0, 0.9, 0.0, False),
                           "does not match the original")):
            passed, errors, _ = ANONYMITY.verdict(*args)
            with self.subTest(text=text):
                self.assertFalse(passed)
                self.assertTrue(any(text in x for x in errors), errors)

    def test_original_without_face_warns(self):
        passed, _, warnings = ANONYMITY.verdict("pose", [], 0, 0.0, 0.0, False)
        self.assertTrue(passed)
        self.assertTrue(any("inconclusive" in c for c in warnings))


class VideoMatch(unittest.TestCase):
    from fractions import Fraction as F
    G = {"fps": F(30000, 1001), "fps_str": "30000/1001", "frames": 600, "length_s": 20.02}

    def test_match(self):
        self.assertEqual(V.compare(self.G, dict(self.G)), [])
        self.assertEqual(V.compare(self.G, {**self.G, "length_s": 20.04}), [])

    def test_mismatch(self):
        self.assertTrue(V.compare(self.G, {**self.G, "fps": self.F(30), "fps_str": "30/1"}))
        self.assertTrue(V.compare(self.G, {**self.G, "frames": 599}))
        self.assertTrue(V.compare(self.G, {**self.G, "length_s": 20.2}))

    def test_output_size(self):
        self.assertEqual(V.out_size(3840, 2160, 720), (1280, 720))
        self.assertEqual(V.out_size(1080, 1920, 720), (720, 1280))
        self.assertEqual(V.out_size(640, 360, 720), (640, 360))
        self.assertEqual(V.out_size(850, 478, 0), (850, 478))


if __name__ == "__main__":
    unittest.main()
