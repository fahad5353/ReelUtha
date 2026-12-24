import argparse
import json
import os
import sys
import tempfile
import threading
from typing import Any

from adapters import download_single_video_quality, inspect_single_video
from db import Database
from downloader import DownloadRunner
from storage import (
    atomic_move_to_final,
    build_single_final_path,
    compute_sha256,
    ensure_h264_mp4,
    verify_media_ffprobe,
)


def send_json(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()

    db = Database(args.db)
    if args.fixture:
        db.seed_fixture_if_empty()

    latest_progress: dict[str, Any] = {"running": False, "completed": 0, "total": 0}

    def emit_progress(prog: dict[str, Any]) -> None:
        nonlocal latest_progress
        latest_progress = prog
        send_json({"event": "progress", "data": prog})

    runner = DownloadRunner(db, emit_progress)
    lock = threading.Lock()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req_id = None
        try:
            req = json.loads(line)
            req_id = req.get("id")
            method = req.get("method")
            params = req.get("params") or {}

            with lock:
                if method == "get_state":
                    result = db.get_full_state(latest_progress)
                elif method == "set_output_folder":
                    db.set_setting("output_folder", params["outputFolder"])
                    result = db.get_full_state(latest_progress)
                elif method == "set_single_output_folder":
                    db.set_setting("single_output_folder", params["outputFolder"])
                    result = db.get_full_state(latest_progress)
                elif method == "set_bulk_output_folder":
                    db.set_setting("bulk_output_folder", params["outputFolder"])
                    result = db.get_full_state(latest_progress)
                elif method == "download_bulk_reels":
                    bulk_res = runner.run_bulk_links(
                        list(params.get("urls") or []),
                        params["outputFolder"],
                    )
                    result = {
                        "state": db.get_full_state(bulk_res["progress"]),
                        "saved": bulk_res["saved"],
                        "failed": bulk_res["failed"],
                    }
                elif method == "inspect_single_video":
                    result = inspect_single_video(
                        params["url"],
                        cookies_file=db.get_setting("cookies_file", ""),
                        cookies_browser=db.get_setting("cookies_browser", ""),
                        tiktok_cookies_file=db.get_setting("tiktok_cookies_file", ""),
                    )
                elif method == "download_single_video":
                    out_folder = params["outputFolder"]
                    if not out_folder or not os.path.isdir(out_folder):
                        raise RuntimeError("Choose a valid output folder for single video downloads.")
                    with tempfile.TemporaryDirectory(prefix="reelutha_single_") as staging_dir:
                        emit_progress({
                            "running": True,
                            "currentGroup": "Single Video",
                            "currentItem": params["title"][:60],
                            "completed": 0,
                            "total": 1,
                            "percent": 0,
                        })

                        def on_single_progress(pct: int, spd: str) -> None:
                            emit_progress({
                                "running": True,
                                "currentGroup": "Single Video",
                                "currentItem": params["title"][:60],
                                "completed": 0,
                                "total": 1,
                                "percent": pct,
                                "speed": spd,
                            })

                        staging_file, ext = download_single_video_quality(
                            params["url"],
                            params["formatId"],
                            bool(params.get("hasAudio", True)),
                            params["mediaId"],
                            staging_dir,
                            on_progress=on_single_progress,
                            cookies_file=db.get_setting("cookies_file", ""),
                            cookies_browser=db.get_setting("cookies_browser", ""),
                            tiktok_cookies_file=db.get_setting("tiktok_cookies_file", ""),
                        )
                        ok, probe_err = verify_media_ffprobe(staging_file)
                        if not ok:
                            raise RuntimeError(probe_err)
                        emit_progress({
                            "running": True,
                            "currentGroup": "Single Video",
                            "currentItem": params["title"][:60],
                            "completed": 0,
                            "total": 1,
                            "percent": 99,
                            "speed": "Checking H.264...",
                        })
                        staging_file, ext = ensure_h264_mp4(staging_file, ext)
                        sha = compute_sha256(staging_file)
                        final_path = build_single_final_path(
                            output_folder=out_folder,
                            title=params["title"],
                            media_id=params["mediaId"],
                            platform=params["platform"],
                            ext=ext,
                        )
                        atomic_move_to_final(staging_file, final_path)
                        db.record_single_download(
                            platform=params["platform"],
                            media_id=params["mediaId"],
                            source_handle=params.get("handle", params["platform"]),
                            source_tab="Single",
                            title=params["title"],
                            file_path=str(final_path),
                            file_sha256=sha,
                        )
                        done_prog = {
                            "running": False,
                            "completed": 1,
                            "total": 1,
                            "message": f"Saved to {final_path}",
                        }
                        emit_progress(done_prog)
                        result = {"state": db.get_full_state(done_prog), "filePath": str(final_path)}
                elif method == "set_qty":
                    qty = max(1, int(params["qty"]))
                    db.set_setting("qty", str(qty))
                    result = db.get_full_state(latest_progress)
                elif method == "set_download_quality":
                    db.set_setting("download_quality", str(params["quality"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_cookies_file":
                    db.set_setting("cookies_file", str(params.get("cookiesFile", "")))
                    result = db.get_full_state(latest_progress)
                elif method == "set_tiktok_cookies_file":
                    db.set_setting("tiktok_cookies_file", str(params.get("tiktokCookiesFile", "")))
                    result = db.get_full_state(latest_progress)
                elif method == "clear_all_errors":
                    db.clear_all_errors()
                    result = db.get_full_state(latest_progress)
                elif method == "set_cookies_browser":
                    db.set_setting("cookies_browser", str(params.get("cookiesBrowser", "")))
                    result = db.get_full_state(latest_progress)
                elif method == "reset_download_cache":
                    db.reset_download_cache()
                    result = db.get_full_state(latest_progress)
                elif method == "add_main_profile":
                    db.add_main_profile(
                        params["canonicalUrl"],
                        params["platform"],
                        params["tab"],
                        params["handle"],
                        params.get("nickname", ""),
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "add_sub_profile":
                    db.add_sub_profile(
                        int(params["groupId"]),
                        params["canonicalUrl"],
                        params["platform"],
                        params["tab"],
                        params["handle"],
                        params.get("nickname", ""),
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "edit_nickname":
                    db.edit_nickname(int(params["sourceId"]), params.get("nickname", ""))
                    result = db.get_full_state(latest_progress)
                elif method == "move_sub_profile":
                    db.move_sub_profile(int(params["groupId"]), int(params["sourceId"]), params["direction"])
                    result = db.get_full_state(latest_progress)
                elif method == "replace_main_profile":
                    db.replace_main_profile(
                        int(params["groupId"]),
                        params["canonicalUrl"],
                        params["platform"],
                        params["tab"],
                        params["handle"],
                        params.get("nickname", ""),
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "delete_sub_profile":
                    db.delete_sub_profile(int(params["groupId"]), int(params["sourceId"]))
                    result = db.get_full_state(latest_progress)
                elif method == "delete_main_profile":
                    db.delete_main_profile(
                        int(params["groupId"]),
                        promote_source_id=params.get("promoteSourceId"),
                        replacement=params.get("replacement"),
                        delete_group=bool(params.get("deleteGroup", False)),
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "delete_group":
                    db.delete_group(int(params["groupId"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_group_mode":
                    db.set_group_mode(int(params["groupId"]), params["mode"])
                    result = db.get_full_state(latest_progress)
                elif method == "set_group_fallback":
                    db.set_group_fallback(int(params["groupId"]), bool(params["fallbackToFirst"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_custom_group_fallback":
                    db.set_custom_group_fallback(int(params["customGroupId"]), bool(params["fallbackToFirst"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_source_enabled":
                    db.set_source_enabled(int(params["sourceId"]), bool(params["enabled"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_source_qty":
                    db.set_source_qty(int(params["sourceId"]), int(params["qty"]))
                    result = db.get_full_state(latest_progress)
                elif method == "merge_groups":
                    target_id = db.merge_groups_into_pack([int(x) for x in params["groupIds"]])
                    result = {"state": db.get_full_state(latest_progress), "groupId": target_id}
                elif method == "create_custom_group":
                    cid = db.create_custom_group(params["name"])
                    result = {"state": db.get_full_state(latest_progress), "customGroupId": cid}
                elif method == "rename_custom_group":
                    db.rename_custom_group(int(params["customGroupId"]), params["name"])
                    result = db.get_full_state(latest_progress)
                elif method == "delete_custom_group":
                    db.delete_custom_group(int(params["customGroupId"]))
                    result = db.get_full_state(latest_progress)
                elif method == "set_custom_group_members":
                    db.set_custom_group_members(
                        int(params["customGroupId"]),
                        [int(x) for x in params["sourceIds"]],
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "set_custom_group_profiles":
                    db.set_custom_group_profiles(
                        int(params["customGroupId"]),
                        [int(x) for x in params["profileGroupIds"]],
                    )
                    result = db.get_full_state(latest_progress)
                elif method == "split_group":
                    db.split_group(int(params["groupId"]))
                    result = db.get_full_state(latest_progress)
                elif method == "start_custom_group_download":
                    prog = runner.run_custom_groups(
                        [int(x) for x in params["customGroupIds"]],
                        max(1, int(params["qty"])),
                        params["outputFolder"],
                    )
                    result = db.get_full_state(prog)
                elif method == "stop_download":
                    runner.request_stop()
                    result = {"ok": True}
                elif method == "start_download":
                    prog = runner.run_groups(
                        [int(x) for x in params["groupIds"]],
                        max(1, int(params["qty"])),
                        params["outputFolder"],
                    )
                    result = db.get_full_state(prog)
                elif method == "retry_group":
                    prog = runner.run_groups(
                        [int(params["groupId"])],
                        max(1, int(params["qty"])),
                        params["outputFolder"],
                        clear_previous=False,
                    )
                    result = db.get_full_state(prog)
                elif method == "retry_groups":
                    prog = runner.run_groups(
                        [int(x) for x in params["groupIds"]],
                        max(1, int(params["qty"])),
                        params["outputFolder"],
                        clear_previous=False,
                    )
                    result = db.get_full_state(prog)
                else:
                    raise ValueError(f"Unknown method: {method}")

            send_json({"id": req_id, "result": result})
        except Exception as ex:
            send_json({"id": req_id, "error": str(ex)})


if __name__ == "__main__":
    main()
