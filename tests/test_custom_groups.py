import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from db import Database
from downloader import DownloadRunner
from selection import MediaItem


class TestCustomGroups(unittest.TestCase):
    def test_create_named_group_add_profiles_and_download(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "cg.db"))
            out_dir = os.path.join(td, "out")
            os.makedirs(out_dir, exist_ok=True)

            g1 = db.add_main_profile("https://www.youtube.com/@alpha/videos", "youtube", "Videos", "alpha", "Alpha")
            db.add_sub_profile(g1, "https://www.youtube.com/@alphasub/shorts", "youtube", "Shorts", "alphasub", "")
            g2 = db.add_main_profile("https://www.instagram.com/beta/reels/", "instagram", "Reels", "beta", "Beta")
            st = db.get_full_state()
            src_ids = [g["sources"][0]["id"] for g in st["groups"]]

            cid = db.create_custom_group("Daily Reels")
            db.set_custom_group_profiles(cid, [g1, g2])
            # Set alpha qty=2 and beta qty=1
            db.set_source_qty(src_ids[0], 2)
            db.set_source_qty(src_ids[1], 1)

            def fake_list(src, limit=25, **kwargs):
                return [
                    MediaItem(
                        platform=src["platform"],
                        media_id=f"cg_{src['handle']}_1",
                        canonical_url=f"https://example.com/{src['handle']}/1",
                        title=f"Clip {src['handle']} 1",
                        publish_ts=1700000002,
                        source_id=src["id"],
                        source_position=src["position"],
                        source_handle=src["handle"],
                        source_tab=src["tab"],
                    ),
                    MediaItem(
                        platform=src["platform"],
                        media_id=f"cg_{src['handle']}_2",
                        canonical_url=f"https://example.com/{src['handle']}/2",
                        title=f"Clip {src['handle']} 2",
                        publish_ts=1700000001,
                        source_id=src["id"],
                        source_position=src["position"],
                        source_handle=src["handle"],
                        source_tab=src["tab"],
                    ),
                ]

            def fake_download(item, staging_dir, on_progress=None, **kwargs):
                p = os.path.join(staging_dir, f"{item.media_id}.mp4")
                with open(p, "wb") as f:
                    f.write(item.media_id.encode("utf-8"))
                return p, "mp4"

            # Seed an error from an earlier run and verify new run preserves it while reporting success
            db.set_group_error(999, "Old Group", "old", "Videos", "Stale error", "unreachable", run_id="old_run", run_at="2026-12-22 10:00 AM")
            self.assertTrue(bool(db.get_full_state()["errors"][0]["occurredAt"]))

            with patch("downloader.list_source_items", side_effect=fake_list), \
                 patch("downloader.download_media_to_staging", side_effect=fake_download), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                runner = DownloadRunner(db, lambda *_: None)
                res = runner.run_custom_groups([cid], qty=1, output_folder=out_dir)

            self.assertEqual(res["completed"], 3)
            self.assertTrue(res["message"].startswith("All videos downloaded"))
            st2 = db.get_full_state()
            self.assertEqual(len(st2["errors"]), 1)
            self.assertEqual(st2["errors"][0]["reason"], "Stale error")
            self.assertEqual(st2["customGroups"][0]["lastSummary"], "Saved 3 videos from 2 profiles")
            self.assertTrue(os.path.exists(os.path.join(out_dir, "Daily Reels", "Alpha", "Clip alpha 1.mp4")))
            self.assertTrue(os.path.exists(os.path.join(out_dir, "Daily Reels", "Alpha", "Clip alphasub 1.mp4")))
            self.assertTrue(os.path.exists(os.path.join(out_dir, "Daily Reels", "Beta", "Clip beta 1.mp4")))

            # Verify alpha profile inside custom group still has its sub-profile intact
            cg_pgs = st2["customGroups"][0]["profileGroups"]
            self.assertEqual(len(cg_pgs), 2)
            self.assertEqual(len(cg_pgs[0]["sources"]), 2)

            # Verify customGroupNames populated on sources
            alpha_src = st2["groups"][0]["sources"][0]
            self.assertIn("Daily Reels", alpha_src["customGroupNames"])

            # Deleting custom group keeps saved profiles and history intact
            db.delete_custom_group(cid)
            st3 = db.get_full_state()
            self.assertEqual(len(st3["customGroups"]), 0)
            self.assertEqual(len(st3["groups"]), 2)
            self.assertEqual(len(st3["history"]), 3)
            self.assertEqual(st3["groups"][0]["sources"][0]["customGroupNames"], [])
            db.conn.close()

    def test_fallback_to_first_fills_remaining_slots_from_first_source(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(os.path.join(td, "fb.db"))
            out_dir = os.path.join(td, "out")
            os.makedirs(out_dir, exist_ok=True)

            g1 = db.add_main_profile("https://www.youtube.com/@first/videos", "youtube", "Videos", "first", "First")
            db.add_sub_profile(g1, "https://www.instagram.com/second/reels/", "instagram", "Reels", "second", "Second")
            db.add_sub_profile(g1, "https://www.tiktok.com/@third", "tiktok", "Posts", "third", "Third")
            db.set_group_mode(g1, "all_sources")

            cid = db.create_custom_group("Fallback Pack")
            db.set_custom_group_profiles(cid, [g1])
            db.set_custom_group_fallback(cid, True)

            def fake_list(src, limit=25, **kwargs):
                if src["handle"] == "first":
                    return [
                        MediaItem("youtube", f"f{i}", f"https://youtube.com/watch?v=f{i}", f"First {i}", 1700000010 - i, src["id"], src["position"], src["handle"], src["tab"])
                        for i in range(1, 4)
                    ]
                # Other sources have 0 videos
                return []

            def fake_download(item, staging_dir, on_progress=None, **kwargs):
                p = os.path.join(staging_dir, f"{item.media_id}.mp4")
                with open(p, "wb") as f:
                    f.write(item.media_id.encode("utf-8"))
                return p, "mp4"

            with patch("downloader.list_source_items", side_effect=fake_list), \
                 patch("downloader.download_media_to_staging", side_effect=fake_download), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                # Force classify to treat all 3 on 'first' as new by pre-seeding last_scan_ts=1700000000
                db.conn.execute("UPDATE sources SET last_scan_ts = 1700000000 WHERE handle = 'first'")
                db.conn.commit()
                runner = DownloadRunner(db, lambda *_: None)
                res = runner.run_custom_groups([cid], qty=1, output_folder=out_dir)

            self.assertEqual(res["completed"], 3)
            st2 = db.get_full_state()
            self.assertEqual(len(st2["history"]), 3)
            self.assertTrue(all(h["sourceHandle"] == "first" for h in st2["history"]))
            db.conn.close()

    def test_disabled_profile_is_skipped_and_preserves_data(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "dis.db")
            out_dir = os.path.join(td, "out")
            os.makedirs(out_dir, exist_ok=True)
            db = Database(db_path)

            g1 = db.add_main_profile("https://www.youtube.com/@keep/shorts", "youtube", "Shorts", "keep", "Keep")
            g2 = db.add_main_profile("https://www.youtube.com/@paused/shorts", "youtube", "Shorts", "paused", "Paused")
            cid = db.create_custom_group("Batch")
            db.set_custom_group_profiles(cid, [g1, g2])

            paused_src_id = db.get_full_state()["groups"][1]["sources"][0]["id"]
            db.conn.execute("UPDATE sources SET last_scan_ts = 1700001234 WHERE id = ?", (paused_src_id,))
            db.conn.commit()
            db.set_source_enabled(paused_src_id, False)

            scanned_handles = []

            def fake_list(src, limit=25, **kwargs):
                scanned_handles.append(src["handle"])
                return [
                    MediaItem(
                        platform=src["platform"],
                        media_id=f"{src['handle']}_1",
                        canonical_url=f"https://www.youtube.com/shorts/{src['handle']}_1",
                        title=f"Clip {src['handle']}",
                        publish_ts=1700005000,
                        source_id=src["id"],
                        source_position=src["position"],
                        source_handle=src["handle"],
                        source_tab=src["tab"],
                    )
                ]

            def fake_dl(item, staging_dir, on_progress=None, **kwargs):
                p = os.path.join(staging_dir, f"{item.media_id}.mp4")
                with open(p, "wb") as f:
                    f.write(item.media_id.encode("utf-8"))
                return p, "mp4"

            with patch("downloader.list_source_items", side_effect=fake_list), \
                 patch("downloader.download_media_to_staging", side_effect=fake_dl), \
                 patch("downloader.verify_media_ffprobe", return_value=(True, "")):
                runner = DownloadRunner(db, lambda *_: None)
                res_cg = runner.run_custom_groups([cid], qty=1, output_folder=out_dir)
                res_pg = runner.run_groups([g2], qty=1, output_folder=out_dir)

            self.assertEqual(res_cg["completed"], 1)
            self.assertEqual(res_pg["completed"], 0)
            self.assertEqual(scanned_handles, ["keep"])
            ts_row = db.conn.execute("SELECT last_scan_ts FROM sources WHERE id = ?", (paused_src_id,)).fetchone()
            self.assertEqual(ts_row["last_scan_ts"], 1700001234)
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
