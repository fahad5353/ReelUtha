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


def _apply_cookie_opts(
    opts: dict,
    cookies_file: str = "",
    cookies_browser: str = "",
    platform: str = "youtube",
    tiktok_cookies_file: str = "",
) -> None:
    import os

    if cookies_browser in ("chrome", "edge", "firefox", "brave"):
        opts["cookiesfrombrowser"] = (cookies_browser,)
    elif platform == "youtube" and cookies_file and os.path.isfile(cookies_file):
        opts["cookiefile"] = cookies_file
    elif platform == "tiktok" and tiktok_cookies_file and os.path.isfile(tiktok_cookies_file):
        opts["cookiefile"] = tiktok_cookies_file


def list_youtube_source(
    source_id: int,
    source_position: int,
    handle: str,
    tab: str,
    canonical_url: str,
    limit: int = 25,
    cookies_file: str = "",
    cookies_browser: str = "",
) -> list[MediaItem]:
    import time

    expected_suffix = "/videos" if tab == "Videos" else "/shorts"
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlistend": limit,
        "ignoreerrors": True,
    }
    _apply_cookie_opts(opts, cookies_file, cookies_browser, platform="youtube")

    info = None
    last_ex: Exception | None = None
    for attempt in range(2):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(canonical_url, download=False)
            if info:
                break
        except Exception as ex:
            last_ex = ex
        if attempt == 0:
            time.sleep(2)

    if not info:
        if last_ex:
            raise SourceUnreachableError(f"Could not reach YouTube source: {last_ex}") from last_ex
        raise SourceUnreachableError("Could not load YouTube channel tab.")

    actual_url = (info.get("webpage_url") or canonical_url).lower().rstrip("/")
    if not actual_url.endswith(expected_suffix):
        raise TabMismatchError("Could not verify this tab.")

    entries = info.get("entries") or []
    items: list[MediaItem] = []
    full_fetches = 0
    max_full_fetches = 2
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
    cookies_file: str = "",
    cookies_browser: str = "",
    tiktok_cookies_file: str = "",
) -> list[MediaItem]:
    import time

    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlistend": limit,
        "ignoreerrors": True,
    }
    try:
        from yt_dlp.networking.impersonate import ImpersonateTarget
        opts["impersonate"] = ImpersonateTarget.from_str("chrome")
    except Exception:
        pass
    _apply_cookie_opts(
        opts,
        cookies_file,
        cookies_browser,
        platform="tiktok",
        tiktok_cookies_file=tiktok_cookies_file,
    )

    info = None
    last_ex: Exception | None = None
    for attempt in range(2):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(canonical_url, download=False)
            if info:
                break
        except Exception as ex:
            last_ex = ex
        if attempt == 0:
            time.sleep(2)

    if not info:
        if last_ex:
            raise SourceUnreachableError(f"Could not reach TikTok profile: {last_ex}") from last_ex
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


def list_source_items(
    source: dict,
    limit: int = 25,
    cookies_file: str = "",
    cookies_browser: str = "",
    tiktok_cookies_file: str = "",
) -> list[MediaItem]:
    platform = source["platform"]
    if platform == "youtube":
        return list_youtube_source(
            source["id"],
            source["position"],
            source["handle"],
            source["tab"],
            source["canonicalUrl"],
            limit=limit,
            cookies_file=cookies_file,
            cookies_browser=cookies_browser,
        )
    if platform == "instagram":
        return list_instagram_source(
            source["id"], source["position"], source["handle"], source["tab"], limit=limit
        )
    if platform == "tiktok":
        return list_tiktok_source(
            source["id"],
            source["position"],
            source["handle"],
            source["tab"],
            source["canonicalUrl"],
            limit=limit,
            cookies_file=cookies_file,
            cookies_browser=cookies_browser,
            tiktok_cookies_file=tiktok_cookies_file,
        )
    raise SourceUnreachableError(f"Unsupported platform: {platform}")


QUALITY_FORMATS: dict[str, str] = {
    "best": "bestvideo[vcodec^=avc][ext=mp4]+bestaudio[acodec^=mp4a]/best[vcodec^=avc][ext=mp4]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "fast_mp4": "best[vcodec^=avc][ext=mp4][height<=720]/best[vcodec^=avc][ext=mp4]/best[ext=mp4][height<=720]/best[ext=mp4]/best",
    "1080p": "bestvideo[height<=1080][vcodec^=avc][ext=mp4]+bestaudio[acodec^=mp4a]/best[height<=1080][vcodec^=avc][ext=mp4]/bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
    "720p": "bestvideo[height<=720][vcodec^=avc][ext=mp4]+bestaudio[acodec^=mp4a]/best[height<=720][vcodec^=avc][ext=mp4]/bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
    "480p": "bestvideo[height<=480][vcodec^=avc][ext=mp4]+bestaudio[acodec^=mp4a]/best[height<=480][vcodec^=avc][ext=mp4]/bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best",
    "360p": "best[height<=360][vcodec^=avc][ext=mp4]/best[height<=360][ext=mp4]/bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best",
}


def _make_progress_hook(on_progress):
    import time

    state = {"last_emit": 0.0, "last_pct": -1}

    def hook(d: dict) -> None:
        if not on_progress:
            return
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            if total > 0:
                pct = min(99, int(downloaded * 100 / total))
            else:
                frag_idx = d.get("fragment_index") or 0
                frag_cnt = d.get("fragment_count") or 0
                if frag_cnt > 0:
                    pct = min(99, int(frag_idx * 100 / frag_cnt))
                elif downloaded > 0:
                    pct = min(90, max(5, (state["last_pct"] if state["last_pct"] > 0 else 0) + 4))
                else:
                    pct = 0
            now = time.monotonic()
            if pct != state["last_pct"] or (now - state["last_emit"]) >= 0.35:
                state["last_pct"] = pct
                state["last_emit"] = now
                spd = d.get("speed")
                speed_str = f"{spd / (1024 * 1024):.1f} MB/s" if spd and spd >= 1024 * 1024 else (f"{spd / 1024:.0f} KB/s" if spd else "")
                on_progress(pct, speed_str)
        elif status == "finished":
            on_progress(100, "")

    return hook


def download_media_to_staging(
    item: MediaItem,
    staging_dir: str,
    on_progress=None,
    quality: str = "best",
    cookies_file: str = "",
    cookies_browser: str = "",
    tiktok_cookies_file: str = "",
) -> tuple[str, str]:
    """
    Download a single MediaItem into `staging_dir`. Returns (staging_file_path, ext).
    """
    import os

    fmt = QUALITY_FORMATS.get(quality, QUALITY_FORMATS["best"])
    out_tmpl = os.path.join(staging_dir, f"{item.platform}_{item.media_id}.%(ext)s")
    has_cookies = bool(cookies_browser or (cookies_file and os.path.isfile(cookies_file)))
    if item.platform == "youtube":
        if has_cookies:
            client_profiles = [
                (["web", "mweb"], fmt, True),
                (["tv_embedded"], fmt, True),
                (["android_vr"], fmt, False),
                (["ios"], fmt, False),
                (None, "bestvideo[vcodec^=avc]+bestaudio[acodec^=mp4a]/bestvideo+bestaudio/best", True),
            ]
        else:
            client_profiles = [
                (["android_vr"], fmt, False),
                (["ios"], fmt, False),
                (["tv_embedded", "web"], fmt, False),
                (None, "bestvideo[vcodec^=avc]+bestaudio[acodec^=mp4a]/bestvideo+bestaudio/best", False),
            ]
    else:
        client_profiles = [(None, fmt, True)]

    last_err: Exception | None = None
    for clients, cur_fmt, use_cookies in client_profiles:
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "format": cur_fmt,
            "merge_output_format": "mp4",
            "outtmpl": out_tmpl,
            "retries": 2,
            "sleep_interval": 1,
            "max_sleep_interval": 3,
            "progress_hooks": [_make_progress_hook(on_progress)],
        }
        if clients is not None:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        if item.platform == "tiktok":
            try:
                from yt_dlp.networking.impersonate import ImpersonateTarget
                opts["impersonate"] = ImpersonateTarget.from_str("chrome")
            except Exception:
                pass
        if use_cookies:
            _apply_cookie_opts(
                opts,
                cookies_file,
                cookies_browser,
                platform=item.platform,
                tiktok_cookies_file=tiktok_cookies_file,
            )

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
            last_err = yt_err
            err_msg = str(yt_err).lower()
            if item.platform == "youtube" and any(
                tok in err_msg for tok in ("403", "forbidden", "sign in", "requested format", "not available")
            ):
                continue
            if item.platform == "instagram":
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

    assert last_err is not None
    raise last_err


def format_bytes(num_bytes: Optional[int]) -> str:
    if not num_bytes or num_bytes <= 0:
        return "Size unknown"
    if num_bytes >= 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB"
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    return f"{max(1, num_bytes // 1024)} KB"


def _detect_single_platform(url: str) -> str:
    from urllib.parse import urlparse

    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only HTTP/HTTPS video links are supported.")
    host = (parsed.hostname or "").lower()
    if any(d in host for d in ("youtube.com", "youtu.be")):
        return "youtube"
    if "instagram.com" in host:
        return "instagram"
    if "tiktok.com" in host:
        return "tiktok"
    raise ValueError("Only YouTube, Instagram, and TikTok video links are supported.")


def inspect_single_video(
    url: str,
    cookies_file: str = "",
    cookies_browser: str = "",
    tiktok_cookies_file: str = "",
) -> dict:
    import os

    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    platform = _detect_single_platform(clean_url)

    has_cookies = bool(
        cookies_browser
        or (platform == "youtube" and cookies_file and os.path.isfile(cookies_file))
        or (platform == "tiktok" and tiktok_cookies_file and os.path.isfile(tiktok_cookies_file))
    )
    if platform == "youtube":
        if has_cookies:
            client_attempts = [
                (["web", "mweb"], True),
                (["tv_embedded"], True),
                (["android_vr"], False),
                (["ios"], False),
                (None, True),
            ]
        else:
            client_attempts = [
                (["android_vr"], False),
                (["ios"], False),
                (["tv_embedded", "web"], False),
                (None, False),
            ]
    else:
        client_attempts = [(None, True)]

    info = None
    last_err: Exception | None = None
    for clients, use_cookies in client_attempts:
        opts: dict = {"quiet": True, "no_warnings": True, "noplaylist": True}
        if clients is not None:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        if platform == "tiktok":
            try:
                from yt_dlp.networking.impersonate import ImpersonateTarget
                opts["impersonate"] = ImpersonateTarget.from_str("chrome")
            except Exception:
                pass
        if use_cookies:
            _apply_cookie_opts(
                opts,
                cookies_file=cookies_file,
                cookies_browser=cookies_browser,
                platform=platform,
                tiktok_cookies_file=tiktok_cookies_file,
            )
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                cand = ydl.extract_info(clean_url, download=False)
            if cand:
                fmts = cand.get("formats") or []
                has_vid = any(f.get("vcodec") not in (None, "none") for f in fmts)
                if has_vid or platform != "youtube":
                    info = cand
                    break
        except Exception as ex:
            last_err = ex
            msg = str(ex).lower()
            if platform == "youtube" and any(
                tok in msg for tok in ("403", "forbidden", "sign in", "requested format", "not available")
            ):
                continue
            raise

    if not info:
        if last_err:
            raise last_err
        raise RuntimeError("Could not read video information.")

    media_id = str(info.get("id") or "video")
    title = (info.get("title") or "").strip() or f"{platform}_{media_id}"
    handle = (info.get("uploader_id") or info.get("uploader") or platform).lstrip("@")
    duration = int(info.get("duration") or 0)
    formats = info.get("formats") or []

    # Find best audio size for merging video-only streams
    audio_sizes = [
        f.get("filesize") or f.get("filesize_approx") or 0
        for f in formats
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")
    ]
    best_audio_bytes = max(audio_sizes) if audio_sizes else 0

    by_height: dict[int, dict] = {}
    for f in formats:
        vcodec = f.get("vcodec")
        height = f.get("height")
        if not vcodec or vcodec == "none" or not height:
            continue
        has_audio = f.get("acodec") not in (None, "none")
        raw_size = f.get("filesize") or f.get("filesize_approx") or 0
        estimated = False
        if not raw_size and f.get("tbr") and duration > 0:
            raw_size = int((float(f["tbr"]) * 1000 / 8) * duration)
            estimated = True
        audio_extra = 0 if has_audio else (best_audio_bytes or (int((128 * 1000 / 8) * duration) if duration > 0 and estimated else 0))
        total_size = (raw_size + audio_extra) if raw_size else 0
        ext = f.get("ext") or "mp4"
        tbr = f.get("tbr") or 0
        score = (1 if ext == "mp4" else 0, 1 if has_audio else 0, tbr)

        existing = by_height.get(int(height))
        if existing is None or score > existing["_score"]:
            size_text = format_bytes(int(total_size))
            if estimated and total_size > 0:
                size_text = f"~{size_text}"
            by_height[int(height)] = {
                "formatId": str(f["format_id"]),
                "label": f"{int(height)}p",
                "ext": "mp4",
                "height": int(height),
                "sizeBytes": int(total_size),
                "sizeText": size_text,
                "hasAudio": has_audio,
                "_score": score,
            }

    options = [
        {k: v for k, v in opt.items() if k != "_score"}
        for opt in sorted(by_height.values(), key=lambda x: x["height"], reverse=True)
    ]

    if not options:
        raw_size = info.get("filesize") or info.get("filesize_approx") or 0
        options = [
            {
                "formatId": "best",
                "label": "Best available",
                "ext": "mp4",
                "height": 0,
                "sizeBytes": int(raw_size),
                "sizeText": format_bytes(int(raw_size)),
                "hasAudio": True,
            }
        ]

    return {
        "platform": platform,
        "mediaId": media_id,
        "title": title,
        "handle": handle,
        "canonicalUrl": info.get("webpage_url") or clean_url,
        "duration": duration,
        "options": options,
    }


def download_single_video_quality(
    url: str,
    format_id: str,
    has_audio: bool,
    media_id: str,
    staging_dir: str,
    on_progress=None,
    cookies_file: str = "",
    cookies_browser: str = "",
    tiktok_cookies_file: str = "",
) -> tuple[str, str]:
    import os

    platform = _detect_single_platform(url)
    fmt = format_id if (has_audio or format_id == "best") else f"{format_id}+bestaudio[ext=m4a]/{format_id}+bestaudio/{format_id}"
    out_tmpl = os.path.join(staging_dir, f"single_{media_id}.%(ext)s")
    has_cookies = bool(
        cookies_browser
        or (platform == "youtube" and cookies_file and os.path.isfile(cookies_file))
        or (platform == "tiktok" and tiktok_cookies_file and os.path.isfile(tiktok_cookies_file))
    )
    if platform == "youtube":
        if has_cookies:
            client_profiles = [
                (["web", "mweb"], fmt, True),
                (["tv_embedded"], fmt, True),
                (["android_vr"], fmt, False),
                (["ios"], fmt, False),
                (None, "bestvideo[vcodec^=avc]+bestaudio[acodec^=mp4a]/bestvideo+bestaudio/best", True),
            ]
        else:
            client_profiles = [
                (["android_vr"], fmt, False),
                (["ios"], fmt, False),
                (["tv_embedded", "web"], fmt, False),
                (None, "bestvideo[vcodec^=avc]+bestaudio[acodec^=mp4a]/bestvideo+bestaudio/best", False),
            ]
    else:
        client_profiles = [(None, fmt, True)]

    last_err: Exception | None = None
    for clients, cur_fmt, use_cookies in client_profiles:
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "format": cur_fmt,
            "merge_output_format": "mp4",
            "outtmpl": out_tmpl,
            "retries": 2,
            "progress_hooks": [_make_progress_hook(on_progress)],
        }
        if clients is not None:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        if platform == "tiktok":
            try:
                from yt_dlp.networking.impersonate import ImpersonateTarget
                opts["impersonate"] = ImpersonateTarget.from_str("chrome")
            except Exception:
                pass
        if use_cookies:
            _apply_cookie_opts(
                opts,
                cookies_file=cookies_file,
                cookies_browser=cookies_browser,
                platform=platform,
                tiktok_cookies_file=tiktok_cookies_file,
            )
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                fn = ydl.prepare_filename(info)
                if not os.path.exists(fn):
                    mp4_fn = os.path.splitext(fn)[0] + ".mp4"
                    if os.path.exists(mp4_fn):
                        fn = mp4_fn
                if not os.path.exists(fn):
                    raise RuntimeError("Downloaded file not found.")
                ext = os.path.splitext(fn)[1].lstrip(".") or "mp4"
                return fn, ext
        except Exception as ex:
            last_err = ex
            msg = str(ex).lower()
            if platform == "youtube" and any(
                tok in msg for tok in ("403", "forbidden", "sign in", "requested format", "not available")
            ):
                continue
            raise
    assert last_err is not None
    raise last_err

