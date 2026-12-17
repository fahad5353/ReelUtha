import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "worker")))

from selection import MediaItem, classify_source_items, select_group_candidates


def item(platform, media_id, ts, pos, handle="user", tab="Videos", title=None, is_new=False):
    return MediaItem(
        platform=platform,
        media_id=media_id,
        canonical_url=f"https://example.com/{media_id}",
        title=title or f"Title {media_id}",
        publish_ts=ts,
        source_id=pos + 1,
        source_position=pos,
        source_handle=handle,
        source_tab=tab,
        is_new=is_new,
    )


class TestSelectionEngine(unittest.TestCase):
    def test_lahore_diary_table(self):
        # Main: 0 new, 2 old (ts 200, 100)
        # Sub 1: 2 new (ts 500, 400)
        # Sub 2: 1 new (ts 300)
        sources = [
            (0, [], [item("youtube", "m_old1", 200, 0), item("youtube", "m_old2", 100, 0)]),
            (1, [item("instagram", "s1_n1", 500, 1, is_new=True), item("instagram", "s1_n2", 400, 1, is_new=True)], []),
            (2, [item("tiktok", "s2_n1", 300, 2, is_new=True)], []),
        ]

        r1 = select_group_candidates(sources, qty=1, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r1], ["s1_n1"])

        r3 = select_group_candidates(sources, qty=3, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r3], ["s1_n1", "s1_n2", "s2_n1"])

        r4 = select_group_candidates(sources, qty=4, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r4], ["s1_n1", "s1_n2", "s2_n1", "m_old1"])

        r6 = select_group_candidates(sources, qty=6, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r6], ["s1_n1", "s1_n2", "s2_n1", "m_old1", "m_old2"])

    def test_main_new_beats_sub_new(self):
        sources = [
            (0, [item("youtube", "m_new", 100, 0, is_new=True)], []),
            (1, [item("instagram", "s1_new", 999, 1, is_new=True)], []),
        ]
        r1 = select_group_candidates(sources, qty=1, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r1], ["m_new"])

    def test_older_pool_globally_newest_sub_wins(self):
        sources = [
            (0, [], [item("youtube", "m_old", 100, 0)]),
            (1, [], [item("instagram", "s1_old", 300, 1)]),
            (2, [], [item("tiktok", "s2_old", 500, 2)]),
        ]
        r2 = select_group_candidates(sources, qty=2, is_used_fn=lambda *_: False)
        self.assertEqual([x.media_id for x in r2], ["s2_old", "s1_old"])

    def test_pinned_ignored_and_first_scan_rule(self):
        # Pinned old video at index 0 (ts=50), unpinned newer video at index 1 (ts=900)
        raw = [
            item("tiktok", "pinned_old", 50, 0),
            item("tiktok", "newest", 900, 0),
            item("tiktok", "second_old", 800, 0),
        ]
        new_items, older_items, ts, ids = classify_source_items(raw, last_scan_ts=None, last_scan_ids=set(), pending_new_ids=set())
        self.assertEqual([x.media_id for x in new_items], ["newest"])
        self.assertEqual([x.media_id for x in older_items], ["second_old", "pinned_old"])
        self.assertEqual(ts, 900)
        self.assertEqual(ids, ["newest"])

    def test_same_timestamp_unseen_id_is_new(self):
        raw = [
            item("youtube", "vid_b", 1000, 0),
            item("youtube", "vid_a", 1000, 0),
        ]
        new_items, older_items, _, _ = classify_source_items(raw, last_scan_ts=1000, last_scan_ids={"vid_a"}, pending_new_ids=set())
        self.assertEqual([x.media_id for x in new_items], ["vid_b"])
        self.assertEqual([x.media_id for x in older_items], ["vid_a"])

    def test_global_dedup_skips_used_ids(self):
        sources = [
            (0, [item("youtube", "dup1", 500, 0, is_new=True), item("youtube", "fresh1", 400, 0, is_new=True)], []),
        ]
        r1 = select_group_candidates(sources, qty=1, is_used_fn=lambda p, mid: (p, mid) == ("youtube", "dup1"))
        self.assertEqual([x.media_id for x in r1], ["fresh1"])


if __name__ == "__main__":
    unittest.main()
