import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from storage import (
    atomic_move_to_final,
    build_final_path,
    clean_old_videos_in_dir,
    compute_sha256,
    ensure_h264_mp4,
    sanitize_filename,
)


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
            new_mp4 = p_dir / "new_video.mp4"
            keep_txt = p_dir / "notes.txt"
            old_mp4.write_bytes(b"old")
            new_mp4.write_bytes(b"new")
            keep_txt.write_text("keep")
            clean_old_videos_in_dir(p_dir, keep_files={new_mp4})
            self.assertFalse(old_mp4.exists())
            self.assertTrue(new_mp4.exists())
            self.assertTrue(keep_txt.exists())

    def test_error_history_preserves_older_runs_newest_first(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "err_hist.db"))
            g1 = db.add_main_profile("https://www.tiktok.com/@a", "tiktok", "Posts", "a", "A")
            g2 = db.add_main_profile("https://www.tiktok.com/@b", "tiktok", "Posts", "b", "B")
            db.set_group_error(g1, "A", "a", "Posts", "Old error", "unreachable", run_id="r1", run_at="2026-12-23 08:00 AM")
            db.set_group_error(g2, "B", "b", "Posts", "New error", "unreachable", run_id="r2", run_at="2026-12-23 08:30 AM")
            st = db.get_full_state()
            self.assertEqual(len(st["errors"]), 2)
            self.assertEqual(st["errors"][0]["runAt"], "2026-12-23 08:30 AM")
            self.assertEqual(st["errors"][1]["runAt"], "2026-12-23 08:00 AM")
            db.conn.close()

    def test_apply_cookie_opts_routes_youtube_and_tiktok_separately(self):
        from worker.adapters import _apply_cookie_opts
        with tempfile.TemporaryDirectory() as td:
            yt_f = os.path.join(td, "yt.txt")
            tt_f = os.path.join(td, "tt.txt")
            open(yt_f, "w").close()
            open(tt_f, "w").close()

            yt_opts: dict = {}
            _apply_cookie_opts(yt_opts, cookies_file=yt_f, platform="youtube", tiktok_cookies_file=tt_f)
            self.assertEqual(yt_opts.get("cookiefile"), yt_f)

            tt_opts: dict = {}
            _apply_cookie_opts(tt_opts, cookies_file=yt_f, platform="tiktok", tiktok_cookies_file=tt_f)
            self.assertEqual(tt_opts.get("cookiefile"), tt_f)

    def test_ensure_h264_mp4_skips_if_already_h264_and_converts_av1(self):
        import json
        from unittest.mock import MagicMock, patch

        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "clip.mp4")
            with open(src, "wb") as f:
                f.write(b"dummy")

            # Already h264 + aac -> no ffmpeg call
            probe_ok = MagicMock(
                returncode=0,
                stdout=json.dumps({
                    "streams": [
                        {"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p"},
                        {"codec_type": "audio", "codec_name": "aac"},
                    ]
                }),
            )
            with patch("storage.subprocess.run", return_value=probe_ok) as run_mock:
                out_p, out_ext = ensure_h264_mp4(src, "mp4")
                self.assertEqual(out_p, src)
                self.assertEqual(out_ext, "mp4")
                self.assertEqual(run_mock.call_count, 1)

            # AV1 -> triggers ffmpeg libx264 conversion
            probe_av1 = MagicMock(
                returncode=0,
                stdout=json.dumps({
                    "streams": [
                        {"codec_type": "video", "codec_name": "av1", "pix_fmt": "yuv420p"},
                        {"codec_type": "audio", "codec_name": "aac"},
                    ]
                }),
            )
            out_h264 = os.path.join(td, "clip_h264.mp4")

            def fake_run(cmd, **kwargs):
                if cmd[0] == "ffprobe":
                    return probe_av1
                with open(out_h264, "wb") as f:
                    f.write(b"converted")
                return MagicMock(returncode=0)

            with patch("storage.subprocess.run", side_effect=fake_run) as run_mock2:
                out_p, out_ext = ensure_h264_mp4(src, "mp4")
                self.assertEqual(out_p, out_h264)
                self.assertEqual(out_ext, "mp4")
                self.assertEqual(run_mock2.call_count, 2)
                ffmpeg_cmd = run_mock2.call_args_list[1][0][0]
                self.assertIn("libx264", ffmpeg_cmd)
                self.assertIn("yuv420p", ffmpeg_cmd)

    def test_bulk_links_downloads_sequentially_into_bulk_folder(self):
        from unittest.mock import patch
        from downloader import DownloadRunner

        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "bulk.db"))
            bulk_dir = os.path.join(td, "bulk_out")
            os.makedirs(bulk_dir, exist_ok=True)
            db.set_setting("bulk_output_folder", bulk_dir)
            db.set_setting("download_quality", "720p")

            def fake_inspect(url, **kwargs):
                vid = "v1" if "one" in url else "v2"
                return {
                    "platform": "youtube",
                    "mediaId": vid,
                    "title": f"Bulk {vid}",
                    "handle": "creator",
                    "canonicalUrl": url,
                    "duration": 10,
                    "options": [],
                }

            seen_qualities = []

            def fake_dl(item, staging_dir, on_progress=None, quality="best", **kwargs):
                seen_qualities.append(quality)
                p = os.path.join(staging_dir, f"{item.media_id}.mp4")
                with open(p, "wb") as f:
                    f.write(item.media_id.encode("utf-8"))
                return p, "mp4"

            with patch("downloader.inspect_single_video", side_effect=fake_inspect), \
                 patch("downloader.download_media_to_staging", side_effect=fake_dl), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                runner = DownloadRunner(db, lambda *_: None)
                res = runner.run_bulk_links(["https://youtu.be/one", "https://youtu.be/two"], bulk_dir)

            self.assertEqual(res["saved"], 2)
            self.assertEqual(len(res["failed"]), 0)
            self.assertEqual(seen_qualities, ["720p", "720p"])
            self.assertTrue(os.path.exists(os.path.join(bulk_dir, "Bulk v1.mp4")))
            self.assertTrue(os.path.exists(os.path.join(bulk_dir, "Bulk v2.mp4")))
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
