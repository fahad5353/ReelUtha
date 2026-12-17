import argparse
import json
import sys
import threading
from typing import Any

from db import Database
from downloader import DownloadRunner


def send_json(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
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
                elif method == "set_qty":
                    qty = max(1, int(params["qty"]))
                    db.set_setting("qty", str(qty))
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
                    )
                    result = db.get_full_state(prog)
                else:
                    raise ValueError(f"Unknown method: {method}")

            send_json({"id": req_id, "result": result})
        except Exception as ex:
            send_json({"id": req_id, "error": str(ex)})


if __name__ == "__main__":
    main()
