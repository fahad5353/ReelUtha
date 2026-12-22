import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from adapters import QUALITY_FORMATS, _detect_single_platform, _make_progress_hook, format_bytes, inspect_single_video
from db import Database
from storage import build_single_final_path


class TestSingleVideo(unittest.TestCase):
    def test_format_bytes(self):
        self.assertEqual(format_bytes(None), "Size unknown")
        self.assertEqual(format_bytes(512000), "500 KB")
        self.assertEqual(format_bytes(10 * 1024 * 1024), "10.0 MB")
        self.assertEqual(format_bytes(2 * 1024 * 1024 * 1024), "2.00 GB")

    def test_detect_platform(self):
        self.assertEqual(_detect_single_platform("https://youtu.be/abc"), "youtube")
        self.assertEqual(_detect_single_platform("https://www.instagram.com/reel/xyz/"), "instagram")
        self.assertEqual(_detect_single_platform("https://www.tiktok.com/@u/video/123"), "tiktok")
        with self.assertRaises(ValueError):
            _detect_single_platform("https://facebook.com/video/1")

    def test_single_path_and_separate_folder_setting(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "s.db"))
            db.set_setting("output_folder", "D:/ProfilesOut")
            db.set_setting("single_output_folder", td)
            st = db.get_full_state()
            self.assertEqual(st["settings"]["outputFolder"], "D:/ProfilesOut")
            self.assertEqual(st["settings"]["singleOutputFolder"], td)

            p = build_single_final_path(td, "My Single Video", "vid999", "youtube", "mp4")
            self.assertEqual(p.parent, os.path.abspath(td) and p.parent)
            self.assertEqual(p.name, "My Single Video.mp4")

            db.record_single_download("youtube", "vid999", "creator", "Single", "My Single Video", str(p), "abc123")
            st2 = db.get_full_state()
            self.assertEqual(st2["history"][0]["groupName"], "Single Video")
            db.conn.close()

    def test_quality_presets_and_fragment_progress_hook(self):
        self.assertIn("best", QUALITY_FORMATS)
        self.assertIn("fast_mp4", QUALITY_FORMATS)
        self.assertIn("720p", QUALITY_FORMATS)

        emitted = []
        hook = _make_progress_hook(lambda pct, spd: emitted.append((pct, spd)))
        hook({"status": "downloading", "fragment_index": 2, "fragment_count": 4, "speed": 2048})
        hook({"status": "finished"})
        self.assertEqual(emitted[0][0], 50)
        self.assertEqual(emitted[-1][0], 100)

    def test_live_inspect_youtube_short(self):
        info = inspect_single_video("https://www.youtube.com/shorts/mBQf3uEftcY")
        self.assertEqual(info["platform"], "youtube")
        self.assertEqual(info["mediaId"], "mBQf3uEftcY")
        self.assertGreater(len(info["options"]), 0)
        self.assertTrue(any("p" in o["label"] or o["label"] == "Best available" for o in info["options"]))


if __name__ == "__main__":
    unittest.main()
