# ReelUtha

**ReelUtha** is a Windows desktop application for manually downloading reels and videos by creator profile groups (main profile + ordered sub-profile backup sources) using the **Golden Branch** UI.

## Features
- **Profile Groups & Golden Branch UI:** Organize each creator with a main profile and unlimited ordered sub-profile backup sources connected by golden branch lines.
- **Strict Platform & Tab Rules:**
  - **YouTube:** Strict `/videos` or `/shorts` tab isolation (bare channel links prompt **Choose a tab**).
  - **Instagram:** Public profile Posts and Reels via `instaloader` + `yt-dlp`.
  - **TikTok:** Public profile listing via `yt-dlp`.
- **Smart Selection Priority:**
  1. New unused videos on **Main**
  2. New unused videos on **Sub-profiles** in order (`1, 2, 3...`)
  3. Globally newest unused **Older** videos across all sources in the group
- **Global Deduplication & Safe Storage:** SQLite database (`(platform, media_id)` + SHA-256), staging -> FFmpeg merge -> FFprobe verification -> atomic move into `<Output Folder>/<Main Display Name>/<Original Title>.ext`.
- **Manual Only:** Downloads run only when you click **Download Latest Videos** (no background schedules).

## Tested Environment & Versions
- **OS:** Windows 10/11 (x64)
- **Node.js:** v26.15.0 / npm 11.21.3
- **Electron:** 35.7.5
- **React / Vite / TypeScript:** React 19.0.0, Vite 6.x, TypeScript 5.7.3
- **Python:** 3.12.10 (bundled into `reelutha-worker.exe` via PyInstaller 6.22.3)
- **yt-dlp:** 2026.11.23
- **FFmpeg / FFprobe:** 9.1

## User Guide (Packaged Windows App)
1. Launch **ReelUtha** (`ReelUtha.exe` or install via `ReelUtha Setup 1.0.0.exe`).
2. Click **Output folder** (top right) and choose a destination folder on your PC.
3. Paste a creator's profile link into **Paste main profile link** and click **+ Add profile**.
4. Expand a profile (`N subs`) and click **+ Add sub-profile** to add backup sources. Use the **⋯** menu on any row to edit nicknames, reorder sub-profiles, replace main, or delete.
5. Select the groups you want, set **Videos per profile** (default `1`), and click **Download Latest Videos**.
6. Check **Errors (n)** for any unavailable sources or partial counts, and **History** to open downloaded folders.

## Developer Setup
```bash
npm install
pip install -r requirements.txt
npm run build
npm test
npm run test:ui
```

### Build Windows Installer
```bash
python -m PyInstaller --noconfirm --onefile --name reelutha-worker --distpath worker_dist --paths worker --hidden-import=yt_dlp --hidden-import=instaloader worker/main.py
npm run build
npm run dist
```

## Known Limits
- **FFmpeg / FFprobe:** Must be available on Windows `PATH` for video+audio merging and stream verification.
- **TikTok:** Public profile listing works; single video downloads may be blocked by TikTok anti-bot webpage challenges without browser cookies.
- **YouTube Rate Limits:** Rapid consecutive metadata queries on many items can trigger YouTube bot checks; the worker limits per-source metadata inspections to avoid unnecessary requests.
- **Instagram:** Private accounts and login-gated posts are not supported.
- **Facebook / Snapchat:** Facebook is excluded; Snapchat Spotlight is deferred to optional Phase 7.
