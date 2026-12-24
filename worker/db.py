import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'latest_n',
                last_summary TEXT NOT NULL DEFAULT '',
                fallback_to_first INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                platform TEXT NOT NULL,
                tab TEXT NOT NULL,
                handle TEXT NOT NULL,
                canonical_url TEXT NOT NULL,
                nickname TEXT NOT NULL DEFAULT '',
                enabled INTEGER NOT NULL DEFAULT 1,
                qty INTEGER NOT NULL DEFAULT 1,
                last_title TEXT,
                last_status TEXT,
                last_scanned_at TEXT,
                last_scan_ts INTEGER,
                last_scan_ids TEXT NOT NULL DEFAULT '[]',
                last_scan_error TEXT,
                FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS pending_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL,
                platform TEXT NOT NULL,
                media_id TEXT NOT NULL,
                canonical_url TEXT NOT NULL,
                title TEXT NOT NULL,
                publish_ts INTEGER NOT NULL,
                is_new INTEGER NOT NULL DEFAULT 1,
                UNIQUE(source_id, platform, media_id),
                FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                media_id TEXT NOT NULL,
                group_name TEXT NOT NULL,
                source_handle TEXT NOT NULL,
                source_tab TEXT NOT NULL,
                title TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_sha256 TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                UNIQUE(platform, media_id)
            );

            CREATE TABLE IF NOT EXISTS reservations (
                platform TEXT NOT NULL,
                media_id TEXT NOT NULL,
                reserved_at TEXT NOT NULL,
                PRIMARY KEY(platform, media_id)
            );

            CREATE TABLE IF NOT EXISTS errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL DEFAULT '',
                run_at TEXT NOT NULL DEFAULT '',
                group_id INTEGER NOT NULL,
                group_name TEXT NOT NULL,
                source_handle TEXT NOT NULL,
                source_tab TEXT NOT NULL,
                reason TEXT NOT NULL,
                kind TEXT NOT NULL,
                occurred_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL,
                qty INTEGER NOT NULL,
                output_folder TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                last_summary TEXT NOT NULL DEFAULT '',
                fallback_to_first INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_group_members (
                custom_group_id INTEGER NOT NULL,
                source_id INTEGER NOT NULL,
                PRIMARY KEY(custom_group_id, source_id),
                FOREIGN KEY(custom_group_id) REFERENCES custom_groups(id) ON DELETE CASCADE,
                FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS custom_group_profiles (
                custom_group_id INTEGER NOT NULL,
                profile_group_id INTEGER NOT NULL,
                PRIMARY KEY(custom_group_id, profile_group_id),
                FOREIGN KEY(custom_group_id) REFERENCES custom_groups(id) ON DELETE CASCADE,
                FOREIGN KEY(profile_group_id) REFERENCES groups(id) ON DELETE CASCADE
            );
            """
        )
        self.conn.commit()
        # Safe migrations for existing databases
        for stmt in (
            "ALTER TABLE groups ADD COLUMN mode TEXT NOT NULL DEFAULT 'latest_n'",
            "ALTER TABLE groups ADD COLUMN last_summary TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE groups ADD COLUMN fallback_to_first INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE custom_groups ADD COLUMN fallback_to_first INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE sources ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE sources ADD COLUMN qty INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE errors ADD COLUMN occurred_at TEXT NOT NULL DEFAULT ''",
        ):
            try:
                self.conn.execute(stmt)
                self.conn.commit()
            except sqlite3.OperationalError:
                pass
        # Migrate legacy errors table (group_id PK) -> history-preserving errors table (id PK, run_id, run_at)
        err_cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(errors)").fetchall()]
        if "run_id" not in err_cols:
            self.conn.executescript(
                """
                CREATE TABLE errors_v2 (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL DEFAULT '',
                    run_at TEXT NOT NULL DEFAULT '',
                    group_id INTEGER NOT NULL,
                    group_name TEXT NOT NULL,
                    source_handle TEXT NOT NULL,
                    source_tab TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    occurred_at TEXT NOT NULL DEFAULT ''
                );
                INSERT INTO errors_v2(run_id, run_at, group_id, group_name, source_handle, source_tab, reason, kind, occurred_at)
                SELECT COALESCE(NULLIF(occurred_at, ''), 'legacy'),
                       COALESCE(occurred_at, ''),
                       group_id, group_name, source_handle, source_tab, reason, kind,
                       COALESCE(occurred_at, '')
                FROM errors;
                DROP TABLE errors;
                ALTER TABLE errors_v2 RENAME TO errors;
                """
            )
            self.conn.commit()
        # Migrate legacy custom_group_members -> custom_group_profiles once if empty
        cgp_count = self.conn.execute("SELECT COUNT(*) FROM custom_group_profiles").fetchone()[0]
        if cgp_count == 0:
            self.conn.execute(
                """
                INSERT OR IGNORE INTO custom_group_profiles(custom_group_id, profile_group_id)
                SELECT DISTINCT m.custom_group_id, s.group_id
                FROM custom_group_members m
                INNER JOIN sources s ON s.id = m.source_id
                """
            )
            self.conn.commit()

    def seed_fixture_if_empty(self) -> None:
        count = self.conn.execute("SELECT COUNT(*) FROM groups").fetchone()[0]
        if count > 0:
            return
        self.set_setting("output_folder", "D:/Videos")
        self.set_setting("qty", "1")
        g1 = self.add_main_profile("https://www.youtube.com/@lahorediary/videos", "youtube", "Videos", "lahorediary", "Lahore Diary")
        self.add_sub_profile(g1, "https://www.instagram.com/lahore.reels/reels/", "instagram", "Reels", "lahore.reels", "")
        self.add_sub_profile(g1, "https://www.tiktok.com/@lahoreclips", "tiktok", "Posts", "lahoreclips", "")
        g2 = self.add_main_profile("https://www.youtube.com/@northbound/shorts", "youtube", "Shorts", "northbound", "Hunza Trips")
        self.add_sub_profile(g2, "https://www.instagram.com/north.photos/reels/", "instagram", "Reels", "north.photos", "")
        self.add_main_profile("https://www.tiktok.com/@citybeats", "tiktok", "Posts", "citybeats", "")

    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    def add_main_profile(self, canonical_url: str, platform: str, tab: str, handle: str, nickname: str) -> int:
        cur = self.conn.cursor()
        cur.execute("INSERT INTO groups(created_at) VALUES(?)", (utc_now_iso(),))
        group_id = cur.lastrowid
        cur.execute(
            """
            INSERT INTO sources(group_id, position, platform, tab, handle, canonical_url, nickname)
            VALUES(?, 0, ?, ?, ?, ?, ?)
            """,
            (group_id, platform, tab, handle, canonical_url, nickname),
        )
        self.conn.commit()
        return int(group_id)

    def add_sub_profile(self, group_id: int, canonical_url: str, platform: str, tab: str, handle: str, nickname: str) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(position), 0) AS max_pos FROM sources WHERE group_id = ?", (group_id,)).fetchone()
        next_pos = int(row["max_pos"]) + 1
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO sources(group_id, position, platform, tab, handle, canonical_url, nickname)
            VALUES(?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, next_pos, platform, tab, handle, canonical_url, nickname),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def edit_nickname(self, source_id: int, nickname: str) -> None:
        self.conn.execute("UPDATE sources SET nickname = ? WHERE id = ?", (nickname, source_id))
        self.conn.commit()

    def move_sub_profile(self, group_id: int, source_id: int, direction: str) -> None:
        rows = self.conn.execute(
            "SELECT id, position FROM sources WHERE group_id = ? AND position > 0 ORDER BY position ASC",
            (group_id,),
        ).fetchall()
        ids = [r["id"] for r in rows]
        if source_id not in ids:
            return
        idx = ids.index(source_id)
        swap_idx = idx - 1 if direction == "up" else idx + 1
        if swap_idx < 0 or swap_idx >= len(ids):
            return
        ids[idx], ids[swap_idx] = ids[swap_idx], ids[idx]
        for pos, sid in enumerate(ids, start=1):
            self.conn.execute("UPDATE sources SET position = ? WHERE id = ?", (pos, sid))
        self.conn.commit()

    def replace_main_profile(self, group_id: int, canonical_url: str, platform: str, tab: str, handle: str, nickname: str) -> None:
        self.conn.execute(
            """
            UPDATE sources
            SET platform = ?, tab = ?, handle = ?, canonical_url = ?, nickname = ?,
                last_title = NULL, last_status = NULL, last_scanned_at = NULL,
                last_scan_ts = NULL, last_scan_ids = '[]', last_scan_error = NULL
            WHERE group_id = ? AND position = 0
            """,
            (platform, tab, handle, canonical_url, nickname, group_id),
        )
        self.conn.execute("DELETE FROM errors WHERE group_id = ?", (group_id,))
        self.conn.commit()

    def delete_sub_profile(self, group_id: int, source_id: int) -> None:
        self.conn.execute("DELETE FROM sources WHERE id = ? AND group_id = ? AND position > 0", (source_id, group_id))
        rows = self.conn.execute(
            "SELECT id FROM sources WHERE group_id = ? AND position > 0 ORDER BY position ASC",
            (group_id,),
        ).fetchall()
        for pos, r in enumerate(rows, start=1):
            self.conn.execute("UPDATE sources SET position = ? WHERE id = ?", (pos, r["id"]))
        self.conn.commit()

    def delete_main_profile(
        self,
        group_id: int,
        promote_source_id: Optional[int] = None,
        replacement: Optional[dict[str, str]] = None,
        delete_group: bool = False,
    ) -> None:
        if delete_group:
            self.delete_group(group_id)
            return
        if replacement:
            self.replace_main_profile(
                group_id,
                replacement["canonicalUrl"],
                replacement["platform"],
                replacement["tab"],
                replacement["handle"],
                replacement.get("nickname", ""),
            )
            return
        if promote_source_id is not None:
            self.conn.execute("DELETE FROM sources WHERE group_id = ? AND position = 0", (group_id,))
            self.conn.execute("UPDATE sources SET position = 0 WHERE id = ? AND group_id = ?", (promote_source_id, group_id))
            subs = self.conn.execute(
                "SELECT id FROM sources WHERE group_id = ? AND position > 0 ORDER BY position ASC",
                (group_id,),
            ).fetchall()
            for pos, r in enumerate(subs, start=1):
                self.conn.execute("UPDATE sources SET position = ? WHERE id = ?", (pos, r["id"]))
            self.conn.execute("DELETE FROM errors WHERE group_id = ?", (group_id,))
            self.conn.commit()

    def delete_group(self, group_id: int) -> None:
        self.conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
        self.conn.execute("DELETE FROM errors WHERE group_id = ?", (group_id,))
        self.conn.commit()

    def set_group_mode(self, group_id: int, mode: str) -> None:
        clean_mode = "all_sources" if mode == "all_sources" else "latest_n"
        self.conn.execute("UPDATE groups SET mode = ? WHERE id = ?", (clean_mode, group_id))
        self.conn.commit()

    def set_group_fallback(self, group_id: int, fallback: bool) -> None:
        self.conn.execute("UPDATE groups SET fallback_to_first = ? WHERE id = ?", (1 if fallback else 0, group_id))
        self.conn.commit()

    def set_custom_group_fallback(self, custom_group_id: int, fallback: bool) -> None:
        self.conn.execute(
            "UPDATE custom_groups SET fallback_to_first = ? WHERE id = ?",
            (1 if fallback else 0, custom_group_id),
        )
        self.conn.commit()

    def set_source_enabled(self, source_id: int, enabled: bool) -> None:
        self.conn.execute("UPDATE sources SET enabled = ? WHERE id = ?", (1 if enabled else 0, source_id))
        self.conn.commit()

    def set_source_qty(self, source_id: int, qty: int) -> None:
        clean_qty = max(1, int(qty))
        self.conn.execute("UPDATE sources SET qty = ? WHERE id = ?", (clean_qty, source_id))
        self.conn.commit()

    def merge_groups_into_pack(self, group_ids: list[int]) -> int:
        if len(group_ids) < 2:
            raise ValueError("Select at least 2 profiles to form a group.")
        target_id = int(group_ids[0])
        existing_rows = self.conn.execute(
            "SELECT id FROM sources WHERE group_id = ? ORDER BY position ASC",
            (target_id,),
        ).fetchall()
        next_pos = len(existing_rows)

        for gid in group_ids[1:]:
            gid_int = int(gid)
            if gid_int == target_id:
                continue
            other_rows = self.conn.execute(
                "SELECT id FROM sources WHERE group_id = ? ORDER BY position ASC",
                (gid_int,),
            ).fetchall()
            for r in other_rows:
                self.conn.execute(
                    "UPDATE sources SET group_id = ?, position = ?, enabled = 1 WHERE id = ?",
                    (target_id, next_pos, r["id"]),
                )
                next_pos += 1
            self.conn.execute("DELETE FROM groups WHERE id = ?", (gid_int,))
            self.conn.execute("DELETE FROM errors WHERE group_id = ?", (gid_int,))

        self.conn.execute("UPDATE groups SET mode = 'all_sources' WHERE id = ?", (target_id,))
        self.conn.commit()
        return target_id

    def create_custom_group(self, name: str) -> int:
        clean = name.strip()
        if not clean:
            raise ValueError("Enter a group name.")
        cur = self.conn.cursor()
        cur.execute("INSERT INTO custom_groups(name, created_at) VALUES(?, ?)", (clean, utc_now_iso()))
        self.conn.commit()
        return int(cur.lastrowid)

    def rename_custom_group(self, custom_group_id: int, name: str) -> None:
        clean = name.strip()
        if not clean:
            raise ValueError("Enter a group name.")
        self.conn.execute("UPDATE custom_groups SET name = ? WHERE id = ?", (clean, custom_group_id))
        self.conn.commit()

    def delete_custom_group(self, custom_group_id: int) -> None:
        self.conn.execute("DELETE FROM custom_groups WHERE id = ?", (custom_group_id,))
        self.conn.commit()

    def set_custom_group_members(self, custom_group_id: int, source_ids: list[int]) -> None:
        self.conn.execute("DELETE FROM custom_group_members WHERE custom_group_id = ?", (custom_group_id,))
        for sid in source_ids:
            self.conn.execute(
                "INSERT OR IGNORE INTO custom_group_members(custom_group_id, source_id) VALUES(?, ?)",
                (custom_group_id, int(sid)),
            )
        self.conn.commit()

    def set_custom_group_profiles(self, custom_group_id: int, profile_group_ids: list[int]) -> None:
        self.conn.execute("DELETE FROM custom_group_profiles WHERE custom_group_id = ?", (custom_group_id,))
        for pgid in profile_group_ids:
            self.conn.execute(
                "INSERT OR IGNORE INTO custom_group_profiles(custom_group_id, profile_group_id) VALUES(?, ?)",
                (custom_group_id, int(pgid)),
            )
        self.conn.commit()

    def split_group(self, group_id: int) -> list[int]:
        rows = self.conn.execute(
            "SELECT id FROM sources WHERE group_id = ? ORDER BY position ASC",
            (group_id,),
        ).fetchall()
        if len(rows) <= 1:
            self.set_group_mode(group_id, "latest_n")
            return [group_id]
        cg_rows = self.conn.execute(
            "SELECT custom_group_id FROM custom_group_profiles WHERE profile_group_id = ?",
            (group_id,),
        ).fetchall()
        cg_ids = [r["custom_group_id"] for r in cg_rows]

        new_group_ids = [group_id]
        cur = self.conn.cursor()
        for r in rows[1:]:
            cur.execute("INSERT INTO groups(created_at, mode) VALUES(?, 'latest_n')", (utc_now_iso(),))
            new_gid = int(cur.lastrowid)
            cur.execute("UPDATE sources SET group_id = ?, position = 0, enabled = 1 WHERE id = ?", (new_gid, r["id"]))
            for cgid in cg_ids:
                cur.execute(
                    "INSERT OR IGNORE INTO custom_group_profiles(custom_group_id, profile_group_id) VALUES(?, ?)",
                    (cgid, new_gid),
                )
            new_group_ids.append(new_gid)
        cur.execute("UPDATE groups SET mode = 'latest_n' WHERE id = ?", (group_id,))
        self.conn.commit()
        return new_group_ids

    def reserve_media(self, platform: str, media_id: str) -> bool:
        try:
            already = self.conn.execute(
                "SELECT 1 FROM downloads WHERE platform = ? AND media_id = ?",
                (platform, media_id),
            ).fetchone()
            if already:
                return False
            self.conn.execute(
                "INSERT INTO reservations(platform, media_id, reserved_at) VALUES(?, ?, ?)",
                (platform, media_id, utc_now_iso()),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def release_reservation(self, platform: str, media_id: str) -> None:
        self.conn.execute("DELETE FROM reservations WHERE platform = ? AND media_id = ?", (platform, media_id))
        self.conn.commit()

    def is_downloaded(self, platform: str, media_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM downloads WHERE platform = ? AND media_id = ?",
            (platform, media_id),
        ).fetchone()
        return row is not None

    def is_sha256_downloaded(self, sha256_hex: str) -> bool:
        if not sha256_hex:
            return False
        row = self.conn.execute("SELECT 1 FROM downloads WHERE file_sha256 = ?", (sha256_hex,)).fetchone()
        return row is not None

    def record_download(
        self,
        platform: str,
        media_id: str,
        group_name: str,
        source_handle: str,
        source_tab: str,
        title: str,
        file_path: str,
        file_sha256: str,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO downloads(platform, media_id, group_name, source_handle, source_tab, title, file_path, file_sha256, saved_at)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (platform, media_id, group_name, source_handle, source_tab, title, file_path, file_sha256, utc_now_iso()),
        )
        self.conn.execute("DELETE FROM reservations WHERE platform = ? AND media_id = ?", (platform, media_id))
        self.conn.commit()

    def record_single_download(
        self,
        platform: str,
        media_id: str,
        source_handle: str,
        source_tab: str,
        title: str,
        file_path: str,
        file_sha256: str,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO downloads(platform, media_id, group_name, source_handle, source_tab, title, file_path, file_sha256, saved_at)
            VALUES(?, ?, 'Single Video', ?, ?, ?, ?, ?, ?)
            ON CONFLICT(platform, media_id) DO UPDATE SET
                file_path = excluded.file_path,
                file_sha256 = excluded.file_sha256,
                saved_at = excluded.saved_at
            """,
            (platform, media_id, source_handle, source_tab, title, file_path, file_sha256, utc_now_iso()),
        )
        self.conn.commit()

    def set_group_error(
        self,
        group_id: int,
        group_name: str,
        source_handle: str,
        source_tab: str,
        reason: str,
        kind: str,
        run_id: str = "",
        run_at: str = "",
    ) -> None:
        now_local = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        eff_run_at = run_at or now_local
        eff_run_id = run_id or eff_run_at
        existing = self.conn.execute(
            "SELECT id FROM errors WHERE run_id = ? AND group_id = ?",
            (eff_run_id, group_id),
        ).fetchone()
        if existing:
            self.conn.execute(
                """
                UPDATE errors
                SET run_at = ?, group_name = ?, source_handle = ?, source_tab = ?,
                    reason = ?, kind = ?, occurred_at = ?
                WHERE id = ?
                """,
                (eff_run_at, group_name, source_handle, source_tab, reason, kind, now_local, existing["id"]),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO errors(run_id, run_at, group_id, group_name, source_handle, source_tab, reason, kind, occurred_at)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (eff_run_id, eff_run_at, group_id, group_name, source_handle, source_tab, reason, kind, now_local),
            )
        self.conn.commit()

    def clear_group_error(self, group_id: int) -> None:
        self.conn.execute("DELETE FROM errors WHERE group_id = ?", (group_id,))
        self.conn.commit()

    def clear_all_errors(self) -> None:
        self.conn.execute("DELETE FROM errors")
        self.conn.commit()

    def reset_download_cache(self) -> None:
        self.conn.executescript(
            """
            DELETE FROM downloads;
            DELETE FROM reservations;
            DELETE FROM pending_items;
            DELETE FROM errors;
            UPDATE sources
            SET last_title = NULL,
                last_status = NULL,
                last_scanned_at = NULL,
                last_scan_ts = NULL,
                last_scan_ids = '[]',
                last_scan_error = NULL;
            UPDATE groups SET last_summary = '';
            UPDATE custom_groups SET last_summary = '';
            """
        )
        self.conn.commit()

    def get_full_state(self, progress: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        qty_str = self.get_setting("qty", "1")
        try:
            qty = max(1, int(qty_str))
        except ValueError:
            qty = 1

        settings = {
            "outputFolder": self.get_setting("output_folder", ""),
            "singleOutputFolder": self.get_setting("single_output_folder", ""),
            "bulkOutputFolder": self.get_setting("bulk_output_folder", ""),
            "downloadQuality": self.get_setting("download_quality", "best"),
            "cookiesFile": self.get_setting("cookies_file", ""),
            "tiktokCookiesFile": self.get_setting("tiktok_cookies_file", ""),
            "cookiesBrowser": self.get_setting("cookies_browser", ""),
            "qty": qty,
        }

        cg_member_rows = self.conn.execute(
            """
            SELECT p.profile_group_id, cg.name
            FROM custom_group_profiles p
            INNER JOIN custom_groups cg ON cg.id = p.custom_group_id
            ORDER BY cg.id ASC
            """
        ).fetchall()
        group_custom_names: dict[int, list[str]] = {}
        for mr in cg_member_rows:
            group_custom_names.setdefault(mr["profile_group_id"], []).append(mr["name"])

        group_rows = self.conn.execute("SELECT id, mode, last_summary, fallback_to_first FROM groups ORDER BY id ASC").fetchall()
        error_rows = self.conn.execute("SELECT * FROM errors ORDER BY id DESC").fetchall()
        errors_list = [
            {
                "id": r["id"],
                "runId": r["run_id"] or r["occurred_at"] or "",
                "runAt": r["run_at"] or r["occurred_at"] or "",
                "groupId": r["group_id"],
                "groupName": r["group_name"],
                "sourceHandle": r["source_handle"],
                "sourceTab": r["source_tab"],
                "reason": r["reason"],
                "kind": r["kind"],
                "occurredAt": r["occurred_at"] or "",
            }
            for r in error_rows
        ]
        err_map: dict[int, dict[str, Any]] = {}
        for err_item in errors_list:
            if err_item["groupId"] not in err_map:
                err_map[err_item["groupId"]] = err_item

        groups = []
        for gr in group_rows:
            gid = gr["id"]
            src_rows = self.conn.execute(
                "SELECT * FROM sources WHERE group_id = ? ORDER BY position ASC",
                (gid,),
            ).fetchall()
            if not src_rows:
                continue
            sources = [
                {
                    "id": r["id"],
                    "groupId": r["group_id"],
                    "position": r["position"],
                    "platform": r["platform"],
                    "tab": r["tab"],
                    "handle": r["handle"],
                    "canonicalUrl": r["canonical_url"],
                    "nickname": r["nickname"],
                    "enabled": bool(r["enabled"]),
                    "qty": int(r["qty"]) if r["qty"] else 1,
                    "customGroupNames": group_custom_names.get(gid, []),
                    "lastTitle": r["last_title"],
                    "lastStatus": r["last_status"],
                    "lastScannedAt": r["last_scanned_at"],
                    "lastScanError": r["last_scan_error"],
                }
                for r in src_rows
            ]
            contributing = [
                s["handle"]
                for s in sources[1:]
                if s["lastStatus"] and ("New" in s["lastStatus"] or "Older" in s["lastStatus"])
            ]
            groups.append(
                {
                    "id": gid,
                    "mode": gr["mode"] or "latest_n",
                    "lastSummary": gr["last_summary"] or "",
                    "fallbackToFirst": bool(gr["fallback_to_first"]),
                    "sources": sources,
                    "error": err_map.get(gid),
                    "contributingSubs": contributing,
                }
            )

        hist_rows = self.conn.execute("SELECT * FROM downloads ORDER BY id DESC LIMIT 200").fetchall()
        history = [
            {
                "id": r["id"],
                "groupName": r["group_name"],
                "sourceHandle": r["source_handle"],
                "sourcePlatform": r["platform"],
                "sourceTab": r["source_tab"],
                "title": r["title"],
                "mediaId": r["media_id"],
                "filePath": r["file_path"],
                "fileSha256": r["file_sha256"],
                "savedAt": r["saved_at"],
            }
            for r in hist_rows
        ]

        group_by_id = {g["id"]: g for g in groups}
        cg_rows = self.conn.execute("SELECT id, name, last_summary, fallback_to_first FROM custom_groups ORDER BY id ASC").fetchall()
        custom_groups = []
        for cg in cg_rows:
            p_rows = self.conn.execute(
                """
                SELECT profile_group_id FROM custom_group_profiles
                WHERE custom_group_id = ?
                ORDER BY profile_group_id ASC
                """,
                (cg["id"],),
            ).fetchall()
            member_groups = [group_by_id[pr["profile_group_id"]] for pr in p_rows if pr["profile_group_id"] in group_by_id]
            flat_sources = [g["sources"][0] for g in member_groups if g["sources"]]
            custom_groups.append(
                {
                    "id": cg["id"],
                    "name": cg["name"],
                    "lastSummary": cg["last_summary"] or "",
                    "fallbackToFirst": bool(cg["fallback_to_first"]),
                    "profileGroups": member_groups,
                    "sources": flat_sources,
                }
            )

        return {
            "settings": settings,
            "groups": groups,
            "customGroups": custom_groups,
            "errors": errors_list,
            "history": history,
            "progress": progress or {"running": False, "completed": 0, "total": 0},
        }
