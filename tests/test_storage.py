import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from storage import atomic_move_to_final, build_final_path, clean_old_videos_in_dir, compute_sha256, sanitize_filename


class TestStorageAndDb(unittest.TestCase):
    def test_urdu_and_emoji_preserved(self):
        name = sanitize_filename("لاہور کی شام 🌙 #lahore")
        self.assertEqual(name, "لاہور کی شام 🌙 #lahore")

    def test_windows_invalid_and_reserved(self):
        self.assertEqual(sanitize_filename('bad:name*?"<>|'), "bad_name______")
        self.assertEqual(sanitize_filename("CON"), "_CON")
        self.assertEqual(sanitize_filename("hello... "), "hello")
        self.assertEqual(len(sanitize_filename("a" * 250, max_len=150)), 150)

    def test_collision_appends_short_id_without_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = build_final_path(td, "Lahore Diary", "Evening Walk", "id111111", "youtube", "mp4")
            p1.write_bytes(b"first")
            p2 = build_final_path(td, "Lahore Diary", "Evening Walk", "id222222", "youtube", "mp4")
            self.assertNotEqual(p1, p2)
            self.assertIn("id222222", p2.name)
            self.assertEqual(p1.read_bytes(), b"first")

    def test_atomic_move_and_global_history_survives_group_delete(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "test.db")
            db = Database(db_path)
            gid = db.add_main_profile("https://www.youtube.com/@test/videos", "youtube", "Videos", "test", "Test Group")

            staging = os.path.join(td, "stage.mp4")
            with open(staging, "wb") as f:
                f.write(b"video-bytes-123")
            sha = compute_sha256(staging)
            final_p = build_final_path(td, "Test Group", "My Video", "vid123", "youtube", "mp4")
            atomic_move_to_final(staging, final_p)
            self.assertTrue(final_p.exists())
            self.assertFalse(os.path.exists(staging))

            db.record_download("youtube", "vid123", "Test Group", "test", "Videos", "My Video", str(final_p), sha)
            self.assertTrue(db.is_downloaded("youtube", "vid123"))
            self.assertTrue(db.is_sha256_downloaded(sha))

            # Delete group: history and files MUST remain
            db.delete_group(gid)
            state = db.get_full_state()
            self.assertEqual(len(state["groups"]), 0)
            self.assertEqual(len(state["history"]), 1)
            self.assertTrue(final_p.exists())
            db.conn.close()

    def test_reset_download_cache_preserves_profiles(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "cache.db"))
            gid = db.add_main_profile("https://www.youtube.com/@c/videos", "youtube", "Videos", "c", "Creator")
            db.record_download("youtube", "v1", "Creator", "c", "Videos", "T1", "D:/T1.mp4", "sha1")
            db.set_group_error(gid, "Creator", "c", "Videos", "Err", "unreachable")
            db.reset_download_cache()
            st = db.get_full_state()
            self.assertEqual(len(st["groups"]), 1)
            self.assertEqual(len(st["history"]), 0)
            self.assertEqual(len(st["errors"]), 0)
            db.conn.close()

    def test_clean_old_videos_in_dir(self):
        with tempfile.TemporaryDirectory() as td:
            from pathlib import Path
            p_dir = Path(td)
            old_mp4 = p_dir / "old_video.mp4"
            keep_txt = p_dir / "notes.txt"
            old_mp4.write_bytes(b"old")
            keep_txt.write_text("keep")
            clean_old_videos_in_dir(p_dir)
            self.assertFalse(old_mp4.exists())
            self.assertTrue(keep_txt.exists())


if __name__ == "__main__":
    unittest.main()
