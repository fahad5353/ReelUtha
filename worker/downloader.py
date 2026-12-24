from datetime import datetime
import json
import os
import tempfile
import threading
from typing import Any, Callable

from adapters import (
    SourceUnreachableError,
    TabMismatchError,
    download_media_to_staging,
    inspect_single_video,
    list_source_items,
)
from db import Database, utc_now_iso
from selection import MediaItem, classify_source_items, select_group_candidates
from storage import (
    atomic_move_to_final,
    build_final_path,
    build_single_final_path,
    clean_old_videos_in_dir,
    compute_sha256,
    ensure_h264_mp4,
    verify_media_ffprobe,
)


class DownloadRunner:
    def __init__(self, db: Database, emit_progress: Callable[[dict[str, Any]], None]):
        self.db = db
        self.emit_progress = emit_progress
        self.stop_event = threading.Event()
        self.active = False

    def request_stop(self) -> None:
        self.stop_event.set()

    def run_groups(self, group_ids: list[int], qty: int, output_folder: str, clear_previous: bool = True) -> dict[str, Any]:
        if self.active:
            raise RuntimeError("A download run is already in progress.")
        if not output_folder or not os.path.isdir(output_folder):
            raise RuntimeError("Choose a valid existing output folder.")

        self.active = True
        self.stop_event.clear()
        run_now = datetime.now()
        run_id = run_now.strftime("%Y-%m-%d %H:%M:%S.%f")
        run_at = run_now.strftime("%Y-%m-%d %I:%M %p")
        total_saved = 0
        total_target = len(group_ids) * qty
        quality = self.db.get_setting("download_quality", "best")
        cookies_file = self.db.get_setting("cookies_file", "")
        tiktok_cookies_file = self.db.get_setting("tiktok_cookies_file", "")
        cookies_browser = self.db.get_setting("cookies_browser", "")
        partial_notes: list[str] = []

        cur = self.db.conn.cursor()
        cur.execute(
            "INSERT INTO jobs(started_at, status, qty, output_folder) VALUES(?, 'running', ?, ?)",
            (utc_now_iso(), qty, output_folder),
        )
        job_id = cur.lastrowid
        self.db.conn.commit()

        try:
            state_snapshot = self.db.get_full_state()
            group_map = {g["id"]: g for g in state_snapshot["groups"]}

            for gid in group_ids:
                if self.stop_event.is_set():
                    break
                group = group_map.get(gid)
                if not group or not group.get("sources"):
                    continue
                main_src = group["sources"][0]
                if not main_src.get("enabled", True):
                    continue
                profile_name = main_src["nickname"].strip() or f"@{main_src['handle']}"
                custom_names = main_src.get("customGroupNames") or []
                if custom_names:
                    group_display = custom_names[0]
                    profile_subfolder = profile_name
                else:
                    group_display = profile_name
                    profile_subfolder = ""

                self.emit_progress({
                    "running": True,
                    "groupId": gid,
                    "currentGroup": group_display,
                    "currentItem": "Checking sources...",
                    "completed": total_saved,
                    "total": total_target,
                    "percent": 0,
                })

                saved_for_group = self._process_single_group(
                    group,
                    group_display,
                    qty,
                    output_folder,
                    total_saved,
                    total_target,
                    quality=quality,
                    profile_subfolder=profile_subfolder,
                    cookies_file=cookies_file,
                    tiktok_cookies_file=tiktok_cookies_file,
                    cookies_browser=cookies_browser,
                    run_id=run_id,
                    run_at=run_at,
                )
                total_saved += saved_for_group
                if 0 < saved_for_group < qty:
                    partial_notes.append(f"{group_display} ({saved_for_group} of {qty})")

            status = "stopped" if self.stop_event.is_set() else "completed"
            self.db.conn.execute(
                "UPDATE jobs SET finished_at = ?, status = ? WHERE id = ?",
                (utc_now_iso(), status, job_id),
            )
            self.db.conn.commit()

            err_count = len(self.db.conn.execute("SELECT 1 FROM errors WHERE run_id = ?", (run_id,)).fetchall())
            partial_suffix = f" Partial: {', '.join(partial_notes)}." if partial_notes else ""
            if self.stop_event.is_set():
                msg = f"Stopped. Saved {total_saved} video{'s' if total_saved != 1 else ''}.{partial_suffix}"
            elif err_count == 0 and total_saved > 0:
                msg = f"All videos downloaded ({total_saved})"
            else:
                msg = f"Done. Saved {total_saved} video{'s' if total_saved != 1 else ''}.{partial_suffix}"
            final_progress = {
                "running": False,
                "completed": total_saved,
                "total": total_target,
                "message": msg,
            }
            self.emit_progress(final_progress)
            return final_progress
        finally:
            self.active = False

    def run_custom_groups(self, custom_group_ids: list[int], qty: int, output_folder: str) -> dict[str, Any]:
        if self.active:
            raise RuntimeError("A download run is already in progress.")
        if not output_folder or not os.path.isdir(output_folder):
            raise RuntimeError("Choose a valid existing output folder.")

        self.active = True
        self.stop_event.clear()
        run_now = datetime.now()
        run_id = run_now.strftime("%Y-%m-%d %H:%M:%S.%f")
        run_at = run_now.strftime("%Y-%m-%d %I:%M %p")
        total_saved = 0
        quality = self.db.get_setting("download_quality", "best")
        cookies_file = self.db.get_setting("cookies_file", "")
        tiktok_cookies_file = self.db.get_setting("tiktok_cookies_file", "")
        cookies_browser = self.db.get_setting("cookies_browser", "")
        state_snapshot = self.db.get_full_state()
        cg_map = {cg["id"]: cg for cg in state_snapshot.get("customGroups", [])}
        total_target = sum(
            sum(
                max(1, int(pg["sources"][0].get("qty") or qty))
                for pg in cg_map[cid].get("profileGroups", [])
                if pg.get("sources") and pg["sources"][0].get("enabled", True)
            )
            for cid in custom_group_ids
            if cid in cg_map
        )

        try:
            for cid in custom_group_ids:
                if self.stop_event.is_set():
                    break
                cg = cg_map.get(cid)
                pgs = [
                    pg
                    for pg in (cg.get("profileGroups", []) if cg else [])
                    if pg.get("sources") and pg["sources"][0].get("enabled", True)
                ]
                if not cg or not pgs:
                    continue
                group_saved = 0
                for pg in pgs:
                    if self.stop_event.is_set():
                        break
                    pg_main = pg["sources"][0]
                    pg_profile_name = pg_main["nickname"].strip() or f"@{pg_main['handle']}"
                    pg_qty = max(1, int(pg_main.get("qty") or qty))
                    pg_run = {
                        **pg,
                        "fallbackToFirst": bool(cg.get("fallbackToFirst", False)) or bool(pg.get("fallbackToFirst", False)),
                    }
                    overall_pct = min(99, int((total_saved * 100) / total_target)) if total_target > 0 else 0
                    self.emit_progress({
                        "running": True,
                        "groupId": cid,
                        "currentGroup": cg["name"],
                        "currentItem": pg_profile_name,
                        "completed": total_saved,
                        "total": total_target,
                        "percent": overall_pct,
                    })
                    saved = self._process_single_group(
                        pg_run,
                        cg["name"],
                        pg_qty,
                        output_folder,
                        total_saved,
                        total_target,
                        quality=quality,
                        profile_subfolder=pg_profile_name,
                        cookies_file=cookies_file,
                        tiktok_cookies_file=tiktok_cookies_file,
                        cookies_browser=cookies_browser,
                        run_id=run_id,
                        run_at=run_at,
                    )
                    group_saved += saved
                    total_saved += saved
                summary = f"Saved {group_saved} video{'s' if group_saved != 1 else ''} from {len(pgs)} profile{'s' if len(pgs) != 1 else ''}"
                self.db.conn.execute("UPDATE custom_groups SET last_summary = ? WHERE id = ?", (summary, cid))
                self.db.conn.commit()

            err_count = len(self.db.conn.execute("SELECT 1 FROM errors WHERE run_id = ?", (run_id,)).fetchall())
            if self.stop_event.is_set():
                msg = f"Stopped. Saved {total_saved} video{'s' if total_saved != 1 else ''}."
            elif err_count == 0 and total_saved > 0:
                msg = f"All videos downloaded ({total_saved})"
            else:
                msg = f"Done. Saved {total_saved} video{'s' if total_saved != 1 else ''}."
            final_progress = {
                "running": False,
                "completed": total_saved,
                "total": total_target,
                "message": msg,
            }
            self.emit_progress(final_progress)
            return final_progress
        finally:
            self.active = False

    def _process_single_group(
        self,
        group: dict[str, Any],
        group_display: str,
        qty: int,
        output_folder: str,
        total_saved_so_far: int,
        total_target: int,
        quality: str = "best",
        profile_subfolder: str = "",
        cookies_file: str = "",
        tiktok_cookies_file: str = "",
        cookies_browser: str = "",
        run_id: str = "",
        run_at: str = "",
    ) -> int:
        gid = group["id"]
        group_mode = group.get("mode", "latest_n")
        all_sources = group["sources"]
        sources = [s for s in all_sources if s.get("enabled", True)]
        sources_items: list[tuple[int, list[MediaItem], list[MediaItem]]] = []
        scan_error: tuple[str, str, str, str] | None = None

        if not sources:
            if group_mode == "all_sources":
                self.db.set_group_error(
                    gid, group_display, all_sources[0]["handle"], all_sources[0]["tab"],
                    "No profiles selected in this group.", "empty", run_id=run_id, run_at=run_at,
                )
            return 0

        for src in sources:
            if self.stop_event.is_set():
                break
            sid = src["id"]
            row = self.db.conn.execute(
                "SELECT last_scan_ts, last_scan_ids FROM sources WHERE id = ?",
                (sid,),
            ).fetchone()
            last_scan_ts = row["last_scan_ts"] if row else None
            last_scan_ids = set(json.loads(row["last_scan_ids"] or "[]")) if row else set()
            pending_rows = self.db.conn.execute(
                "SELECT media_id FROM pending_items WHERE source_id = ? AND is_new = 1",
                (sid,),
            ).fetchall()
            pending_new_ids = {r["media_id"] for r in pending_rows}

            try:
                raw_items = list_source_items(
                    src,
                    limit=max(8, qty * 3),
                    cookies_file=cookies_file,
                    cookies_browser=cookies_browser,
                    tiktok_cookies_file=tiktok_cookies_file,
                )
                new_items, older_items, new_ts, new_ids = classify_source_items(
                    raw_items, last_scan_ts, last_scan_ids, pending_new_ids
                )
                # Update checkpoint only on successful scan
                self.db.conn.execute(
                    "UPDATE sources SET last_scanned_at = ?, last_scan_ts = ?, last_scan_ids = ?, last_scan_error = NULL WHERE id = ?",
                    (utc_now_iso(), new_ts, json.dumps(new_ids), sid),
                )
                for ni in new_items:
                    self.db.conn.execute(
                        """
                        INSERT INTO pending_items(source_id, platform, media_id, canonical_url, title, publish_ts, is_new)
                        VALUES(?, ?, ?, ?, ?, ?, 1)
                        ON CONFLICT(source_id, platform, media_id) DO NOTHING
                        """,
                        (sid, ni.platform, ni.media_id, ni.canonical_url, ni.title, ni.publish_ts),
                    )
                self.db.conn.commit()
                sources_items.append((src["position"], new_items, older_items))
            except TabMismatchError as ex:
                self.db.conn.execute(
                    "UPDATE sources SET last_scan_error = ? WHERE id = ?",
                    (str(ex), sid),
                )
                self.db.conn.commit()
                if scan_error is None:
                    scan_error = (src["handle"], src["tab"], str(ex), "tab_mismatch")
            except SourceUnreachableError as ex:
                # Do NOT advance checkpoint on failure
                self.db.conn.execute(
                    "UPDATE sources SET last_scan_error = ? WHERE id = ?",
                    (str(ex), sid),
                )
                self.db.conn.commit()
                if scan_error is None:
                    scan_error = (src["handle"], src["tab"], str(ex), "unreachable")

        # Select candidates
        def is_used(platform: str, media_id: str) -> bool:
            return self.db.is_downloaded(platform, media_id)

        source_qty_map = {
            s["id"]: max(1, int(s.get("qty") or qty))
            for s in sources
        }
        fallback_to_first = bool(group.get("fallbackToFirst", False))
        if group_mode == "all_sources":
            candidates = []
            seen_cand: set[tuple[str, str]] = set()
            first_src_id = sources[0]["id"] if sources else None
            first_extra_new: list[MediaItem] = []

            for idx, s_tuple in enumerate(sources_items):
                src_pos, s_new, s_older = s_tuple
                src_obj = next((s for s in sources if s["position"] == src_pos), None)
                sid_key = src_obj["id"] if src_obj else None
                s_qty = source_qty_map.get(sid_key, qty) if sid_key else qty
                unused_new = [x for x in sorted(s_new, key=lambda i: (i.publish_ts, i.media_id), reverse=True) if not is_used(x.platform, x.media_id) and (x.platform, x.media_id) not in seen_cand]

                if fallback_to_first:
                    take_new = unused_new[:s_qty]
                    for x in take_new:
                        seen_cand.add((x.platform, x.media_id))
                    candidates.extend(take_new)
                    if idx == 0:
                        first_extra_new = unused_new[s_qty:]
                else:
                    picked = select_group_candidates([s_tuple], qty=s_qty + 2, is_used_fn=is_used)
                    for x in picked:
                        if (x.platform, x.media_id) not in seen_cand:
                            seen_cand.add((x.platform, x.media_id))
                            candidates.append(x)

            if fallback_to_first:
                # If other sources had fewer new videos than their quota, fill those slots from first source's extra new videos
                taken_per_src: dict[int, int] = {}
                for c in candidates:
                    taken_per_src[c.source_id] = taken_per_src.get(c.source_id, 0) + 1

                missing_new_slots = sum(
                    max(0, source_qty_map.get(s["id"], qty) - taken_per_src.get(s["id"], 0))
                    for s in sources[1:]
                )
                if missing_new_slots > 0 and first_extra_new and first_src_id is not None:
                    extra_take = [x for x in first_extra_new if (x.platform, x.media_id) not in seen_cand][:missing_new_slots]
                    for x in extra_take:
                        seen_cand.add((x.platform, x.media_id))
                        candidates.append(x)
                    source_qty_map[first_src_id] = source_qty_map.get(first_src_id, qty) + len(extra_take)

                # Fill any remaining slots per source from their own older videos
                for s_tuple in sources_items:
                    src_pos, _s_new, s_older = s_tuple
                    src_obj = next((s for s in sources if s["position"] == src_pos), None)
                    sid_key = src_obj["id"] if src_obj else None
                    if sid_key is None:
                        continue
                    already = sum(1 for c in candidates if c.source_id == sid_key)
                    need = max(0, source_qty_map.get(sid_key, qty) - already)
                    if need > 0:
                        for x in sorted(s_older, key=lambda i: (i.publish_ts, i.media_id), reverse=True):
                            if need <= 0:
                                break
                            if not is_used(x.platform, x.media_id) and (x.platform, x.media_id) not in seen_cand:
                                seen_cand.add((x.platform, x.media_id))
                                candidates.append(x)
                                need -= 1

            target_for_group = sum(max(1, int(s.get("qty") or qty)) for s in sources)
        else:
            # Fetch enough candidates (qty + extra in case a download fails and we fall back to next candidate)
            candidates = select_group_candidates(sources_items, qty=qty + 4, is_used_fn=is_used)
            target_for_group = qty

        saved_count = 0
        saved_per_source: dict[int, int] = {}
        saved_new_per_source: dict[int, int] = {}
        saved_older_per_source: dict[int, int] = {}
        downloaded_notes: list[str] = []
        saved_paths_by_dir: dict[Any, set[Any]] = {}
        last_dl_error = ""

        with tempfile.TemporaryDirectory(prefix="reelutha_") as staging_dir:
            for item in candidates:
                if saved_count >= target_for_group or self.stop_event.is_set():
                    break
                if group_mode == "all_sources" and saved_per_source.get(item.source_id, 0) >= source_qty_map.get(item.source_id, qty):
                    continue
                if not self.db.reserve_media(item.platform, item.media_id):
                    continue
                try:
                    done_so_far = total_saved_so_far + saved_count
                    base_pct = min(99, int((done_so_far * 100) / total_target)) if total_target > 0 else 0
                    self.emit_progress({
                        "running": True,
                        "groupId": gid,
                        "currentGroup": group_display,
                        "currentItem": item.title[:60],
                        "completed": done_so_far,
                        "total": total_target,
                        "percent": base_pct,
                    })

                    def on_dl_progress(pct: int, spd: str) -> None:
                        overall = (
                            min(99, int(((done_so_far + (pct / 100.0)) / total_target) * 100))
                            if total_target > 1
                            else pct
                        )
                        self.emit_progress({
                            "running": True,
                            "groupId": gid,
                            "currentGroup": group_display,
                            "currentItem": item.title[:60],
                            "completed": done_so_far,
                            "total": total_target,
                            "percent": overall,
                            "speed": spd,
                        })

                    staging_file, ext = self._download_with_retries(
                        item,
                        staging_dir,
                        retries=2,
                        on_progress=on_dl_progress,
                        quality=quality,
                        cookies_file=cookies_file,
                        cookies_browser=cookies_browser,
                        tiktok_cookies_file=tiktok_cookies_file,
                    )
                    ok, probe_err = verify_media_ffprobe(staging_file)
                    if not ok:
                        raise RuntimeError(probe_err)
                    staging_file, ext = ensure_h264_mp4(staging_file, ext)

                    sha = compute_sha256(staging_file)
                    if self.db.is_sha256_downloaded(sha):
                        # Identical bytes already saved globally; skip without counting toward quota
                        self.db.release_reservation(item.platform, item.media_id)
                        continue

                    final_path = build_final_path(
                        output_folder=output_folder,
                        main_display_name=group_display,
                        title=item.title,
                        media_id=item.media_id,
                        platform=item.platform,
                        ext=ext,
                        subfolder_name=profile_subfolder,
                    )
                    atomic_move_to_final(staging_file, final_path)
                    saved_paths_by_dir.setdefault(final_path.parent, set()).add(final_path)

                    self.db.record_download(
                        platform=item.platform,
                        media_id=item.media_id,
                        group_name=group_display,
                        source_handle=item.source_handle,
                        source_tab=item.source_tab,
                        title=item.title,
                        file_path=str(final_path),
                        file_sha256=sha,
                    )
                    self.db.conn.execute(
                        "DELETE FROM pending_items WHERE source_id = ? AND platform = ? AND media_id = ?",
                        (item.source_id, item.platform, item.media_id),
                    )
                    status_label = "Latest new" if item.is_new else "Recent older"
                    src_label = f"@{item.source_handle}" if item.source_position == 0 else f"Sub {item.source_position} (@{item.source_handle})"
                    downloaded_notes.append(f"{status_label} · From {src_label}")
                    self.db.conn.execute(
                        "UPDATE sources SET last_title = ?, last_status = ? WHERE id = ?",
                        (item.title[:100], status_label, item.source_id),
                    )
                    self.db.conn.commit()
                    saved_per_source[item.source_id] = saved_per_source.get(item.source_id, 0) + 1
                    if item.is_new:
                        saved_new_per_source[item.source_id] = saved_new_per_source.get(item.source_id, 0) + 1
                    else:
                        saved_older_per_source[item.source_id] = saved_older_per_source.get(item.source_id, 0) + 1
                    saved_count += 1
                except OSError as os_err:
                    self.db.release_reservation(item.platform, item.media_id)
                    last_dl_error = f"Storage error: {os_err}"
                    scan_error = (item.source_handle, item.source_tab, last_dl_error, "storage")
                    break
                except Exception as ex:
                    self.db.release_reservation(item.platform, item.media_id)
                    last_dl_error = str(ex)

        # Remove old videos only AFTER new videos have been saved into the folder
        for target_dir, keep_paths in saved_paths_by_dir.items():
            clean_old_videos_in_dir(target_dir, keep_files=keep_paths)

        # Update per-source partial/breakdown status cleanly
        for s in sources:
            sid_s = s["id"]
            s_target = source_qty_map.get(sid_s, qty)
            s_got = saved_per_source.get(sid_s, 0)
            s_new = saved_new_per_source.get(sid_s, 0)
            s_old = saved_older_per_source.get(sid_s, 0)
            if s_got > 0:
                parts = []
                if s_new:
                    parts.append(f"{s_new} new" if s_target > 1 else "Latest new")
                if s_old:
                    parts.append(f"{s_old} older" if s_target > 1 else "Recent older")
                detail = ", ".join(parts)
                if s_got < s_target:
                    badge = f"{s_got} of {s_target} ({detail} · rest unavailable)"
                elif s_target > 1:
                    badge = f"{s_got} of {s_target} ({detail})"
                else:
                    badge = detail
                self.db.conn.execute("UPDATE sources SET last_status = ? WHERE id = ?", (badge, sid_s))
        self.db.conn.commit()

        if downloaded_notes:
            summary = downloaded_notes[0] if len(downloaded_notes) == 1 else f"Saved {saved_count} ({downloaded_notes[0]} +{len(downloaded_notes) - 1})"
            self.db.conn.execute("UPDATE groups SET last_summary = ? WHERE id = ?", (summary, gid))
            self.db.conn.commit()

        # Update group errors cleanly
        if saved_count >= target_for_group:
            self.db.clear_group_error(gid)
        elif 0 < saved_count < target_for_group:
            reason = f"Only {saved_count} of {target_for_group} videos available"
            if scan_error is not None:
                reason = f"{reason} ({scan_error[2]})"
            self.db.set_group_error(
                gid,
                group_display,
                sources[0]["handle"],
                sources[0]["tab"],
                reason,
                "partial",
                run_id=run_id,
                run_at=run_at,
            )
        elif scan_error is not None:
            h, t, r, k = scan_error
            self.db.set_group_error(gid, group_display, h, t, r, k, run_id=run_id, run_at=run_at)
        else:
            reason = last_dl_error or "No unused videos. Update this profile."
            kind = "unreachable" if last_dl_error else "empty"
            self.db.set_group_error(gid, group_display, sources[0]["handle"], sources[0]["tab"], reason, kind, run_id=run_id, run_at=run_at)

        return saved_count

    def _download_with_retries(
        self,
        item: MediaItem,
        staging_dir: str,
        retries: int = 2,
        on_progress=None,
        quality: str = "best",
        cookies_file: str = "",
        cookies_browser: str = "",
        tiktok_cookies_file: str = "",
    ) -> tuple[str, str]:
        last_exc: Exception | None = None
        for _attempt in range(retries + 1):
            if self.stop_event.is_set():
                raise RuntimeError("Download stopped.")
            try:
                return download_media_to_staging(
                    item,
                    staging_dir,
                    on_progress=on_progress,
                    quality=quality,
                    cookies_file=cookies_file,
                    cookies_browser=cookies_browser,
                    tiktok_cookies_file=tiktok_cookies_file,
                )
            except Exception as ex:
                last_exc = ex
        assert last_exc is not None
        raise last_exc

    def run_bulk_links(self, urls: list[str], output_folder: str) -> dict[str, Any]:
        if self.active:
            raise RuntimeError("A download run is already in progress.")
        if not output_folder or not os.path.isdir(output_folder):
            raise RuntimeError("Choose a valid bulk output folder.")

        clean_urls: list[str] = []
        seen: set[str] = set()
        for raw in urls:
            u = (raw or "").strip()
            if u and u not in seen:
                seen.add(u)
                clean_urls.append(u)
        if not clean_urls:
            raise RuntimeError("Paste at least one video or reel link.")

        self.active = True
        self.stop_event.clear()
        total = len(clean_urls)
        saved = 0
        failed: list[dict[str, str]] = []
        quality = self.db.get_setting("download_quality", "best")
        cookies_file = self.db.get_setting("cookies_file", "")
        tiktok_cookies_file = self.db.get_setting("tiktok_cookies_file", "")
        cookies_browser = self.db.get_setting("cookies_browser", "")

        try:
            with tempfile.TemporaryDirectory(prefix="reelutha_bulk_") as staging_dir:
                for idx, raw_url in enumerate(clean_urls):
                    if self.stop_event.is_set():
                        break
                    base_pct = min(99, int((idx * 100) / total)) if total > 0 else 0
                    self.emit_progress({
                        "running": True,
                        "currentGroup": "Bulk Download Reels",
                        "currentItem": raw_url[:60],
                        "completed": saved,
                        "total": total,
                        "percent": base_pct,
                    })
                    try:
                        info = inspect_single_video(
                            raw_url,
                            cookies_file=cookies_file,
                            cookies_browser=cookies_browser,
                            tiktok_cookies_file=tiktok_cookies_file,
                        )
                        item = MediaItem(
                            platform=info["platform"],
                            media_id=info["mediaId"],
                            canonical_url=info["canonicalUrl"],
                            title=info["title"],
                            publish_ts=0,
                            source_id=0,
                            source_position=0,
                            source_handle=info["handle"],
                            source_tab="Bulk",
                            is_new=True,
                        )

                        def on_bulk_progress(pct: int, spd: str, _idx: int = idx, _title: str = item.title) -> None:
                            overall = min(99, int(((_idx + (pct / 100.0)) * 100.0) / total)) if total > 0 else pct
                            self.emit_progress({
                                "running": True,
                                "currentGroup": "Bulk Download Reels",
                                "currentItem": _title[:60],
                                "completed": saved,
                                "total": total,
                                "percent": overall,
                                "speed": spd,
                            })

                        staging_file, ext = self._download_with_retries(
                            item,
                            staging_dir,
                            retries=1,
                            on_progress=on_bulk_progress,
                            quality=quality,
                            cookies_file=cookies_file,
                            cookies_browser=cookies_browser,
                            tiktok_cookies_file=tiktok_cookies_file,
                        )
                        ok, probe_err = verify_media_ffprobe(staging_file)
                        if not ok:
                            raise RuntimeError(probe_err)
                        staging_file, ext = ensure_h264_mp4(staging_file, ext)
                        sha = compute_sha256(staging_file)
                        final_path = build_single_final_path(
                            output_folder=output_folder,
                            title=item.title,
                            media_id=item.media_id,
                            platform=item.platform,
                            ext=ext,
                        )
                        atomic_move_to_final(staging_file, final_path)
                        self.db.record_single_download(
                            platform=item.platform,
                            media_id=item.media_id,
                            source_handle=item.handle if hasattr(item, "handle") else item.source_handle,
                            source_tab="Bulk",
                            title=item.title,
                            file_path=str(final_path),
                            file_sha256=sha,
                        )
                        saved += 1
                    except Exception as ex:
                        failed.append({"url": raw_url, "reason": str(ex)})

            if self.stop_event.is_set():
                msg = f"Stopped. Saved {saved} of {total} videos."
            elif not failed and saved > 0:
                msg = f"All videos downloaded ({saved})"
            else:
                msg = f"Done. Saved {saved} of {total} videos."
            final_progress = {
                "running": False,
                "completed": saved,
                "total": total,
                "percent": 100 if saved > 0 else 0,
                "message": msg,
            }
            self.emit_progress(final_progress)
            return {"progress": final_progress, "saved": saved, "failed": failed}
        finally:
            self.active = False
