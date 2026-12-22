import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from downloader import DownloadRunner
from selection import MediaItem


class TestGroupMode(unittest.TestCase):
    def test_merge_groups_and_download_only_enabled_sources(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "g.db"))
            out_dir = os.path.join(td, "out")
            os.makedirs(out_dir, exist_ok=True)

            g1 = db.add_main_profile("https://www.youtube.com/@c1/videos", "youtube", "Videos", "c1", "Creator 1")
            g2 = db.add_main_profile("https://www.instagram.com/c2/reels/", "instagram", "Reels", "c2", "Creator 2")
            g3 = db.add_main_profile("https://www.tiktok.com/@c3", "tiktok", "Posts", "c3", "Creator 3")

            merged_id = db.merge_groups_into_pack([g1, g2, g3])
            st = db.get_full_state()
            self.assertEqual(len(st["groups"]), 1)
            self.assertEqual(st["groups"][0]["mode"], "all_sources")
            self.assertEqual(len(st["groups"][0]["sources"]), 3)

            # Disable c2 (middle source)
            c2_id = st["groups"][0]["sources"][1]["id"]
            db.set_source_enabled(c2_id, False)

            def fake_list(src, limit=25, **kwargs):
                return [
                    MediaItem(
                        platform=src["platform"],
                        media_id=f"vid_{src['handle']}",
                        canonical_url=f"https://example.com/{src['handle']}",
                        title=f"Latest from {src['handle']}",
                        publish_ts=1700000000,
                        source_id=src["id"],
                        source_position=src["position"],
                        source_handle=src["handle"],
                        source_tab=src["tab"],
                    )
                ]

            def fake_download(item, staging_dir, on_progress=None, **kwargs):
                p = os.path.join(staging_dir, f"{item.media_id}.mp4")
                with open(p, "wb") as f:
                    f.write(item.media_id.encode("utf-8"))
                return p, "mp4"

            with patch("downloader.list_source_items", side_effect=fake_list), \
                 patch("downloader.download_media_to_staging", side_effect=fake_download), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                runner = DownloadRunner(db, lambda *_: None)
                res = runner.run_groups([merged_id], qty=1, output_folder=out_dir)

            # Only c1 and c3 were enabled -> 2 videos downloaded
            self.assertEqual(res["completed"], 2)
            st2 = db.get_full_state()
            handles = {h["sourceHandle"] for h in st2["history"]}
            self.assertEqual(handles, {"c1", "c3"})
            self.assertTrue(st2["groups"][0]["lastSummary"].startswith("Saved 2"))
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
