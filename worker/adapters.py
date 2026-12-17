from typing import Optional
import instaloader
import requests
import yt_dlp

from selection import MediaItem


class TabMismatchError(Exception):
    pass


class SourceUnreachableError(Exception):
    pass


def _parse_yt_timestamp(entry: dict) -> Optional[int]:
    ts = entry.get("timestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return int(ts)
    ud = entry.get("upload_date")
    if isinstance(ud, str) and len(ud) == 8 and ud.isdigit():
        from datetime import datetime, timezone
        dt = datetime.strptime(ud, "%Y%m%d").replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    return None


def list_youtube_source(
    source_id: int,
    source_position: int,
    handle: str,
    tab: str,
    canonical_url: str,
    limit: int = 25,
) -> list[MediaItem]:
    expected_suffix = "/videos" if tab == "Videos" else "/shorts"
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlistend": limit,
        "ignoreerrors": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False)
    except Exception as ex:
        raise SourceUnreachableError(f"Could not reach YouTube source: {ex}") from ex

    if not info:
        raise SourceUnreachableError("Could not load YouTube channel tab.")

    actual_url = (info.get("webpage_url") or canonical_url).lower().rstrip("/")
    if not actual_url.endswith(expected_suffix):
        raise TabMismatchError("Could not verify this tab.")

    entries = info.get("entries") or []
    items: list[MediaItem] = []
    full_fetches = 0
    max_full_fetches = 5
    for idx, e in enumerate(entries):
        if not e:
            continue
        vid = e.get("id")
        if not vid:
            continue
        live_status = e.get("live_status")
        if live_status in ("is_live", "is_upcoming"):
            continue
        item_url = e.get("url") or e.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}"
        if tab == "Shorts" and "/shorts/" not in item_url:
            item_url = f"https://www.youtube.com/shorts/{vid}"
        ts = _parse_yt_timestamp(e)
        title = e.get("title") or f"youtube_{vid}"
        if ts is None and full_fetches < max_full_fetches:
            full_fetches += 1
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl_full:
                    full = ydl_full.extract_info(item_url, download=False)
                    if full:
                        if full.get("is_live") or full.get("live_status") in ("is_live", "is_upcoming"):
                            continue
                        ts = _parse_yt_timestamp(full)
                        title = full.get("title") or title
            except Exception:
                pass
        if ts is None:
            # Preserve tab's newest-first ordering below fetched timestamps without spamming requests
            ts = max(1, 1000000 - idx)

        items.append(
            MediaItem(
                platform="youtube",
                media_id=str(vid),
                canonical_url=item_url,
                title=title,
                publish_ts=ts,
                source_id=source_id,
                source_position=source_position,
                source_handle=handle,
                source_tab=tab,
            )
        )
    return items


def list_instagram_source(
    source_id: int,
    source_position: int,
    handle: str,
    tab: str,
    limit: int = 25,
) -> list[MediaItem]:
    try:
        L = instaloader.Instaloader(quiet=True)
        profile = instaloader.Profile.from_username(L.context, handle)
        posts_iter = profile.get_reels() if tab == "Reels" and hasattr(profile, "get_reels") else profile.get_posts()
        items: list[MediaItem] = []
        scanned = 0
        for post in posts_iter:
            scanned += 1
            if scanned > limit * 2:
                break
            if not getattr(post, "is_video", False):
                continue
            shortcode = post.shortcode
            ts = int(post.date_utc.timestamp())
            caption = (post.caption or "").strip()
            title = caption.splitlines()[0][:140] if caption else f"instagram_{shortcode}"
            items.append(
                MediaItem(
                    platform="instagram",
                    media_id=shortcode,
                    canonical_url=f"https://www.instagram.com/reel/{shortcode}/",
                    title=title,
                    publish_ts=ts,
                    source_id=source_id,
                    source_position=source_position,
                    source_handle=handle,
                    source_tab=tab,
                )
            )
            if len(items) >= limit:
                break
        return items
    except Exception as ex:
        raise SourceUnreachableError(f"Could not reach Instagram profile: {ex}") from ex


def list_tiktok_source(
    source_id: int,
    source_position: int,
    handle: str,
    tab: str,
    canonical_url: str,
    limit: int = 25,
) -> list[MediaItem]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlistend": limit,
        "ignoreerrors": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False)
    except Exception as ex:
        raise SourceUnreachableError(f"Could not reach TikTok profile: {ex}") from ex

    if not info:
        raise SourceUnreachableError("Could not load TikTok profile.")

    entries = info.get("entries") or []
    items: list[MediaItem] = []
    for e in entries:
        if not e:
            continue
        vid = e.get("id")
        if not vid:
            continue
        ts = _parse_yt_timestamp(e) or 0
        title = (e.get("title") or "").strip() or f"tiktok_{vid}"
        item_url = e.get("url") or e.get("webpage_url") or f"https://www.tiktok.com/@{handle}/video/{vid}"
        items.append(
            MediaItem(
                platform="tiktok",
                media_id=str(vid),
                canonical_url=item_url,
                title=title,
                publish_ts=ts,
                source_id=source_id,
                source_position=source_position,
                source_handle=handle,
                source_tab=tab,
            )
        )
    return items


def list_source_items(source: dict, limit: int = 25) -> list[MediaItem]:
    platform = source["platform"]
    if platform == "youtube":
        return list_youtube_source(
            source["id"], source["position"], source["handle"], source["tab"], source["canonicalUrl"], limit=limit
        )
    if platform == "instagram":
        return list_instagram_source(
            source["id"], source["position"], source["handle"], source["tab"], limit=limit
        )
    if platform == "tiktok":
        return list_tiktok_source(
            source["id"], source["position"], source["handle"], source["tab"], source["canonicalUrl"], limit=limit
        )
    raise SourceUnreachableError(f"Unsupported platform: {platform}")


def download_media_to_staging(item: MediaItem, staging_dir: str) -> tuple[str, str]:
    """
    Download a single MediaItem into `staging_dir`. Returns (staging_file_path, ext).
    """
    import os

    out_tmpl = os.path.join(staging_dir, f"{item.platform}_{item.media_id}.%(ext)s")
    opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": out_tmpl,
        "retries": 2,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(item.canonical_url, download=True)
            fn = ydl.prepare_filename(info)
            if not os.path.exists(fn):
                mp4_fn = os.path.splitext(fn)[0] + ".mp4"
                if os.path.exists(mp4_fn):
                    fn = mp4_fn
            if not os.path.exists(fn):
                raise RuntimeError("Downloaded file not found after yt-dlp.")
            ext = os.path.splitext(fn)[1].lstrip(".") or "mp4"
            return fn, ext
    except Exception as yt_err:
        if item.platform == "instagram":
            # Fallback to instaloader direct video_url
            L = instaloader.Instaloader(quiet=True)
            post = instaloader.Post.from_shortcode(L.context, item.media_id)
            if not post.video_url:
                raise RuntimeError(f"Instagram video URL unavailable: {yt_err}") from yt_err
            r = requests.get(post.video_url, timeout=30)
            r.raise_for_status()
            fn = os.path.join(staging_dir, f"{item.platform}_{item.media_id}.mp4")
            with open(fn, "wb") as f:
                f.write(r.content)
            return fn, "mp4"
        raise
