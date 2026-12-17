import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from downloader import DownloadRunner


class TestLivePipeline(unittest.TestCase):
    def test_live_youtube_shorts_download_and_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "live.db")
            out_dir = os.path.join(td, "downloads")
            os.makedirs(out_dir, exist_ok=True)

            db = Database(db_path)
            gid = db.add_main_profile(
                "https://www.youtube.com/@Google/shorts",
                "youtube",
                "Shorts",
                "Google",
                "Google",
            )

            events = []
            runner = DownloadRunner(db, lambda p: events.append(p))
            res1 = runner.run_groups([gid], qty=1, output_folder=out_dir)
            self.assertFalse(res1["running"])
            self.assertEqual(res1["completed"], 1)

            state = db.get_full_state()
            self.assertEqual(len(state["history"]), 1)
            saved_path = state["history"][0]["filePath"]
            self.assertTrue(os.path.exists(saved_path))
            self.assertIn(os.path.join(out_dir, "Google"), saved_path)

            # Second run with qty=1: first scan consumed the 1 'new' item, so older fallback picks 1 older item (different media_id)
            res2 = runner.run_groups([gid], qty=1, output_folder=out_dir)
            self.assertEqual(res2["completed"], 1)
            state2 = db.get_full_state()
            self.assertEqual(len(state2["history"]), 2)
            self.assertNotEqual(state2["history"][0]["mediaId"], state2["history"][1]["mediaId"])

            db.conn.close()


if __name__ == "__main__":
    unittest.main()
