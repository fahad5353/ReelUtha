from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class MediaItem:
    platform: str
    media_id: str
    canonical_url: str
    title: str
    publish_ts: int
    source_id: int
    source_position: int
    source_handle: str
    source_tab: str
    is_new: bool = False


def classify_source_items(
    items: list[MediaItem],
    last_scan_ts: Optional[int],
    last_scan_ids: set[str],
    pending_new_ids: set[str],
) -> tuple[list[MediaItem], list[MediaItem], Optional[int], list[str]]:
    """
    Sort items by publish_ts DESC, media_id DESC (ignoring pinned order).
    Classify into (new_items, older_items, new_checkpoint_ts, new_checkpoint_ids).
    """
    if not items:
        return [], [], last_scan_ts, sorted(last_scan_ids)

    sorted_items = sorted(items, key=lambda x: (x.publish_ts, x.media_id), reverse=True)
    newest_ts = sorted_items[0].publish_ts
    newest_ts_ids = [x.media_id for x in sorted_items if x.publish_ts == newest_ts]

    new_items: list[MediaItem] = []
    older_items: list[MediaItem] = []

    if last_scan_ts is None:
        # First successful scan: newest eligible video is 'new', rest are 'older'
        first = sorted_items[0]
        first.is_new = True
        new_items.append(first)
        for item in sorted_items[1:]:
            item.is_new = False
            older_items.append(item)
    else:
        for item in sorted_items:
            is_newer = item.publish_ts > last_scan_ts
            is_same_ts_unseen = item.publish_ts == last_scan_ts and item.media_id not in last_scan_ids
            is_pending = item.media_id in pending_new_ids
            if is_newer or is_same_ts_unseen or is_pending:
                item.is_new = True
                new_items.append(item)
            else:
                item.is_new = False
                older_items.append(item)

    return new_items, older_items, newest_ts, newest_ts_ids


def select_group_candidates(
    sources_items: list[tuple[int, list[MediaItem], list[MediaItem]]],
    qty: int,
    is_used_fn: Callable[[str, str], bool],
) -> list[MediaItem]:
    """
    Select up to `qty` items for a single group:
    1. New unused items in source order (main -> sub 1 -> sub 2...), newest first within each source.
    2. Older unused items across all sources in the group, globally newest first
       (tie-break: source_position ASC, media_id DESC).
    `sources_items` is ordered by source_position ASC: [(source_position, new_items, older_items), ...]
    """
    selected: list[MediaItem] = []
    seen_in_plan: set[tuple[str, str]] = set()

    def can_take(item: MediaItem) -> bool:
        key = (item.platform, item.media_id)
        if key in seen_in_plan:
            return False
        if is_used_fn(item.platform, item.media_id):
            return False
        return True

    # 1. New items: main -> sub 1 -> sub 2 ...
    for _pos, new_list, _older_list in sorted(sources_items, key=lambda t: t[0]):
        for item in sorted(new_list, key=lambda x: (x.publish_ts, x.media_id), reverse=True):
            if len(selected) >= qty:
                return selected
            if can_take(item):
                seen_in_plan.add((item.platform, item.media_id))
                selected.append(item)

    # 2. Older fallback: globally newest first across all sources in the group
    if len(selected) < qty:
        all_older: list[MediaItem] = []
        for _pos, _new_list, older_list in sources_items:
            all_older.extend(older_list)
        all_older.sort(key=lambda x: (-x.publish_ts, x.source_position, x.media_id))
        for item in all_older:
            if len(selected) >= qty:
                break
            if can_take(item):
                seen_in_plan.add((item.platform, item.media_id))
                selected.append(item)

    return selected
