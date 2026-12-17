# ReelUtha — Phase-by-Phase Test Report

**Date:** 2026-12-17  
**Platform:** Windows 11 x64, Node v26.15.0, Python 3.12.10, Electron 35.7.5

## Phase 1 — Source Feasibility
- **YouTube `/videos` & `/shorts`:** PASS (`yt-dlp` flat listing + tab verification + single video download `mBQf3uEftcY.mp4` + FFprobe `vp9`/`aac` verified).
- **Instagram public profile / reels:** PASS (`instaloader` public listing + `yt-dlp` / `instaloader` `video_url` HTTP 200 single reel download `DhBF_Q8B90c.mp4` verified).
- **TikTok public profile:** PASS for listing (`yt-dlp extract_flat` with `id`, `title`, `timestamp`); BLOCKED/PENDING for single video download without cookies (`ExtractorError: Unexpected response from webpage request`).
- Details: [docs/phase1-feasibility.md](file:///C:/Users/HP/Downloads/Tools/ReelUtha/docs/phase1-feasibility.md)

## Phase 2 & Phase 3 — Golden Branch Desktop UI & Profile Management
- **Command:** `npm.cmd test` (Vitest)
  - `tests/profileUrl.test.ts`: **5 / 5 passed** (YouTube `/videos` & `/shorts` strict parsing, bare URL tab choice, Instagram `/reels` & posts, TikTok, Facebook rejection, Windows nickname validation).
- **Command:** `npm.cmd run test:ui` (Playwright Electron E2E at `1366×768`)
  - `tests/e2e/golden_branch.spec.ts`: **1 / 1 passed (8.7s)**
  - Verified: Empty first launch (`No profiles saved yet`), disabled download button with 0 selection/no folder, bare YouTube URL -> `Choose a tab` (`Videos`), adding 4+ sub-profiles, anchored `⋯` popup menu + `Escape` restoring focus to `⋯`, `Move up` reordering, `Edit nickname`, SQLite persistence across Electron restart, `Cancel` delete, and `Delete entire profile`.

## Phase 4 — Selection Engine
- **Command:** `python -m unittest discover -s tests -p "test_*.py" -v`
  - `tests/test_selection.py`: **6 / 6 passed**
  - Verified: `Lahore Diary` table (`N=1, 3, 4, 6`), main new vs sub new, older pool globally newest sub wins, pinned item ignored on first scan, same-timestamp tie-break, and global `(platform, media_id)` deduplication.

## Phase 5 — Download & Storage Pipeline
- **Command:** `python -m unittest discover -s tests -p "test_*.py" -v`
  - `tests/test_storage.py`: **4 / 4 passed**
  - Verified: Urdu/Unicode/emoji filename preservation, Windows invalid chars & reserved names (`CON`), collision short-ID suffixing without overwrite, atomic move, SHA-256 tracking, and global history surviving group deletion.
- **Command:** `python tests/test_live_pipeline.py -v`
  - **1 / 1 passed (64.1s)**
  - Verified live YouTube Shorts (`https://www.youtube.com/@Google/shorts`) download into `<OutputFolder>/Google/<Title>.mp4`, FFprobe stream check, SHA-256 deduplication, and second-run selection without duplicate download.

## Phase 6 — Windows Packaging
- **PyInstaller Worker:** `worker_dist/reelutha-worker.exe` built cleanly (`PyInstaller 6.22.3`).
- **Electron Builder:** `npm.cmd run dist` (NSIS installer + unpacked Windows app in `release/`).
