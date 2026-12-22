import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from downloader import DownloadRunner
from selection import MediaItem


class TestPartialReport(unittest.TestCase):
    def test_qty_2_picks_1_available_and_reports_partial(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "p.db"))
            out_dir = os.path.join(td, "out")
            os.makedirs(out_dir, exist_ok=True)

            gid = db.add_main_profile("https://www.youtube.com/@main/videos", "youtube", "Videos", "main", "Lahore Diary")
            db.add_sub_profile(gid, "https://www.instagram.com/sub1/reels/", "instagram", "Reels", "sub1", "")

            fake_stage = os.path.join(td, "stage.mp4")
            with open(fake_stage, "wb") as f:
                f.write(b"dummy-mp4")

            def fake_list(src, limit=25, **kwargs):
                if src["position"] == 0:
                    return []
                return [
                    MediaItem(
                        platform="instagram",
                        media_id="only1",
                        canonical_url="https://www.instagram.com/reel/only1/",
                        title="Only One Video",
                        publish_ts=1700000000,
                        source_id=src["id"],
                        source_position=src["position"],
                        source_handle=src["handle"],
                        source_tab=src["tab"],
                    )
                ]

            def fake_download(item, staging_dir, on_progress=None, **kwargs):
                p = os.path.join(staging_dir, "only1.mp4")
                with open(p, "wb") as f:
                    f.write(b"video-content-bytes")
                return p, "mp4"

            with patch("downloader.list_source_items", side_effect=fake_list), \
                 patch("downloader.download_media_to_staging", side_effect=fake_download), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                runner = DownloadRunner(db, lambda *_: None)
                res = runner.run_groups([gid], qty=2, output_folder=out_dir)

            self.assertEqual(res["completed"], 1)
            self.assertIn("Lahore Diary (1 of 2)", res["message"])
            st = db.get_full_state()
            self.assertEqual(len(st["errors"]), 1)
            self.assertEqual(st["errors"][0]["kind"], "partial")
            self.assertIn("Only 1 of 2 videos available", st["errors"][0]["reason"])
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
