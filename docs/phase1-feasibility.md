# Phase 1 — Source Feasibility Report

**Date:** 2026-12-17  
**Environment:** Windows, Python 3.12.10, `yt-dlp` 2026.11.23, `instaloader` (installed via pip), `ffmpeg` / `ffprobe` 9.1

## Summary Table

| Platform | Scope | Listing | Publish Time & Caption | Single Download | Notes |
|---|---|---|---|---|---|
| YouTube | `/videos` | PASS (`yt-dlp extract_flat`) | PASS (via per-item `extract_info`) | PASS (`yt-dlp` + `ffmpeg` merge + `ffprobe`) | `extract_flat` returns `id`, `title`, `url` and preserves `webpage_url` tab; `timestamp`/`upload_date` fetched on candidate inspection. |
| YouTube | `/shorts` | PASS (`yt-dlp extract_flat`) | PASS (`ts`, `upload_date`, `title`) | PASS (`mBQf3uEftcY.mp4`, 26.2 MB, `vp9` + `aac`) | Tab boundary preserved (`webpage_url` stays `/shorts`). |
| Instagram | Public Profile / Reels | PASS (`instaloader.Profile.get_posts()`) | PASS (`date_utc`, `caption`, `is_video`, `typename`) | PASS (`instaloader` `video_url` HTTP 200 & `yt-dlp` `DhBF_Q8B90c.mp4`) | `yt-dlp` profile URL listing fails (`Unsupported URL`); `instaloader` handles public listing and `yt-dlp`/`requests` handles single reel download. |
| TikTok | Public Profile | PASS (`yt-dlp extract_flat` on `@tiktok`) | PASS (`id`, `title`, `timestamp` in flat listing) | BLOCKED / PENDING (`ExtractorError: Unexpected response from webpage request`) | Flat profile listing works with `timestamp` and `title`; single video webpage request blocked by TikTok anti-bot challenge without cookies/impersonation. |

## Architecture Implications
1. **YouTube adapter:** Use `yt-dlp` `extract_flat` for `/videos` or `/shorts` tab listing, verify `webpage_url` matches the requested tab (or stop with `"Could not verify this tab."`), and fetch full metadata per candidate when `timestamp` is missing.
2. **Instagram adapter:** Use `instaloader` for public profile post/reel listing (`is_video == True`, filter by Reels/Posts scope) and `yt-dlp` (with `instaloader` `video_url` fallback) for single video download.
3. **TikTok adapter:** Use `yt-dlp` `extract_flat` for listing; for download, attempt `yt-dlp` and surface a clear retryable error if TikTok blocks the webpage request (do not mark as "No new video" or exhausted).
