"""dance-to-video package — choreography library schema: source rules (free licenses only, creator platforms banned),
dance rights, risk floor, entry lifecycle, JSONL; and the REAL library in the repo must be clean (every row valid,
originals deleted, small preview images).

Run: python3 -m unittest discover -s tests -v   (standard library, 0 credits, no network)
"""
import json
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "packages", "dance-to-video", "scripts"))
import _library as lib  # noqa: E402

STOCK = {"kind": "stock", "platform": "mixkit", "license": "Mixkit Stock Video Free License",
         "url": "https://mixkit.co/free-stock-video/x-1/", "file_url": "https://assets.mixkit.co/videos/1/1-720.mp4",
         "license_url": "https://mixkit.co/license/#videoFree", "retrieved": "2026-11-30", "choreo": "stock-released"}
WIKIMEDIA = {"kind": "wikimedia", "platform": "wikimedia", "license": "CC BY 4.0", "credit": "A / Commons, CC BY 4.0",
      "url": "https://commons.wikimedia.org/wiki/File:X.webm", "file_url": "https://upload.wikimedia.org/x.webm",
      "license_url": "https://creativecommons.org/licenses/by/4.0", "retrieved": "2026-11-30", "choreo": "folk"}


def entry(id="mk-1", source=None, **kw):
    a = dict(author="Mixkit", duration_s=20, dancers=1, styles=["hiphop"], energy=3, difficulty=2)
    a.update(kw)
    return lib.make_entry(id, source or dict(STOCK), **a)


class SourceRules(unittest.TestCase):
    def test_valid_stock_low_risk(self):
        m = entry()
        self.assertEqual(m["risk"], "low")
        self.assertEqual(m["status"], "pending-download")
        self.assertEqual(lib.check(m), [])

    def test_bans_creator_platforms(self):
        for url in ("https://www.tiktok.com/@a/video/1", "https://youtu.be/abc", "https://www.instagram.com/reel/x",
                    "https://m.youtube.com/watch?v=1", "https://x.com/a/status/1", "https://fb.watch/x"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "BANNED"):
                entry(source={**STOCK, "url": url})

    def test_bans_reuploads_into_commons(self):
        with self.assertRaisesRegex(ValueError, "youtube.com"):
            entry("wm-1", source={**WIKIMEDIA, "credit": "https://www.youtube.com/watch?v=abc — via YouTube"})

    def test_non_free_license_rejected(self):
        for kind, license in (("wikimedia", "CC BY-SA 4.0"), ("wikimedia", "CC BY-NC 4.0"), ("wikimedia", "CC BY-ND 3.0"),
                         ("stock", "Mixkit Stock Video Restricted License"), ("stock", "unknown")):
            source = {**(WIKIMEDIA if kind == "wikimedia" else STOCK), "license": license}
            with self.subTest(license=license), self.assertRaisesRegex(ValueError, "is not accepted"):
                entry(source=source)

    def test_wikimedia_accepts_folk_dance_only(self):
        with self.assertRaisesRegex(ValueError, "choreo"):
            entry("wm-1", source={**WIKIMEDIA, "choreo": "stock-released"})
        self.assertEqual(entry("wm-1", source=WIKIMEDIA)["source"]["choreo"], "folk")

    def test_cc_by_needs_credit_and_medium_risk(self):
        with self.assertRaisesRegex(ValueError, "credit"):
            entry("wm-1", source={**WIKIMEDIA, "credit": ""})
        self.assertEqual(entry("wm-1", source=WIKIMEDIA)["risk"], "medium")
        self.assertEqual(entry("wm-1", source={**WIKIMEDIA, "license": "CC0", "credit": None})["risk"], "low")

    def test_external_source_must_record_license_page_read(self):
        with self.assertRaisesRegex(ValueError, "license_url"):
            entry(source={**STOCK, "license_url": None})

    def test_self_filmed_consent_then_low_risk(self):
        self_filmed = {"kind": "self-filmed", "platform": "self-filmed", "license": "self-filmed", "choreo": "own-choreo", "file": "/x.mp4"}
        self.assertEqual(entry("sf-1", source=self_filmed)["risk"], "medium")
        self.assertEqual(entry("sf-1", source={**self_filmed, "dancer_consent": True})["risk"], "low")

    def test_risk_only_raises_never_lowers(self):
        self.assertEqual(entry(risk="high")["risk"], "high")
        with self.assertRaisesRegex(ValueError, "below the floor"):
            entry("wm-1", source=WIKIMEDIA, risk="low")


class Lifecycle(unittest.TestCase):
    def test_ready_needs_bpm_and_eight_count(self):
        m = entry(bpm=120, bpm_source="motion")
        self.assertEqual(m["status"], "ready")
        self.assertEqual(m["eight_count"]["n_phrases"], 5)            # 20 s at 120 BPM: one eight-count = 4 s
        bad = {**m, "bpm": None}
        self.assertTrue(any("bpm" in x for x in lib.check(bad)))
        self.assertTrue(any("eight_count" in x for x in lib.check({**m, "eight_count": None})))
        self.assertTrue(any("bpm" in x for x in lib.check({**m, "bpm": 400})))

    def test_jsonl_write_read_sorted_and_duplicate_id(self):
        with tempfile.TemporaryDirectory() as d:
            lib.add(d, entry("mk-2"))
            lib.add(d, entry("mk-1"))
            self.assertEqual([m["id"] for m in lib.read(d)], ["mk-1", "mk-2"])
            with self.assertRaisesRegex(ValueError, "already in the library"):
                lib.add(d, entry("mk-1"))
            m = lib.read(d)[0]
            m["note"] = "edited"
            lib.update(d, m)
            self.assertEqual(lib.read(d)[0]["note"], "edited")


class RepoLibrary(unittest.TestCase):
    """The library committed to git must be clean: every row checked, originals deleted, preview images present and
    small (the public release leaves Mixkit previews out), no machine-specific paths."""
    META = os.path.join(REPO, "packages", "dance-to-video", "library")

    def test_every_row_valid_and_processed(self):
        entries = lib.read(self.META)
        if not entries:
            self.skipTest("library is empty")
        self.assertEqual(len({m["id"] for m in entries}), len(entries))
        for m in entries:
            with self.subTest(id=m["id"]):
                self.assertEqual(lib.check(m), [])
                self.assertEqual(m["status"], "ready")
                self.assertTrue(m["original"]["deleted"])
                self.assertTrue(15 - 0.05 <= m["duration_s"] <= 30 + 0.05)
                self.assertTrue(m["anonymity"]["depth"]["passed"])
                if "preview" not in m["files"]:  # public release: Mixkit entries keep only their page link
                    self.assertEqual(m["source"]["platform"], "mixkit")
                    self.assertTrue(m["source"]["url"].startswith("https://mixkit.co/"))
                    continue
                preview = os.path.join(self.META, m["files"]["preview"])
                self.assertTrue(os.path.exists(preview), preview)
                self.assertLess(os.path.getsize(preview), 60_000)
                self.assertNotIn("/Users/", json.dumps(m, ensure_ascii=False))

    def test_no_heavy_video_in_git_folder(self):
        for root, _, files in os.walk(self.META):
            for f in files:
                self.assertFalse(f.lower().endswith((".mp4", ".webm", ".mov", ".ogv")), os.path.join(root, f))


if __name__ == "__main__":
    unittest.main()
