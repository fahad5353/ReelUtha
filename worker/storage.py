import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(name: str, fallback: str = "video", max_len: int = 160) -> str:
    """
    Sanitize a filename or folder name for Windows while preserving Unicode (Urdu, emoji, spaces, hashtags).
    """
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = cleaned.rstrip(". ")
    cleaned = cleaned.replace("..", "_")
    if not cleaned:
        cleaned = fallback
    if cleaned.upper() in WINDOWS_RESERVED:
        cleaned = f"_{cleaned}"
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(". ")
        if not cleaned:
            cleaned = fallback
    return cleaned


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_media_ffprobe(file_path: str) -> tuple[bool, str]:
    """
    Verify downloaded file using ffprobe: must have a valid video stream.
    Returns (ok, reason).
    """
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "stream=codec_type,codec_name",
                "-of", "json",
                file_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            return False, f"FFprobe failed: {proc.stderr.strip()[:160]}"
        data = json.loads(proc.stdout or "{}")
        streams = data.get("streams") or []
        has_video = any(s.get("codec_type") == "video" for s in streams)
        if not has_video:
            return False, "Downloaded file has no video stream."
        return True, ""
    except FileNotFoundError:
        return False, "FFprobe is not available."
    except Exception as ex:
        return False, f"Media verification failed: {ex}"


def ensure_h264_mp4(file_path: str, cur_ext: str = "mp4") -> tuple[str, str]:
    """
    Ensure the video uses H.264 (yuv420p) + AAC inside an .mp4 container so Android
    emulators (LDPlayer) and Facebook Reels always recognize and play it.
    """
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,pix_fmt",
                "-of", "json",
                file_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            return file_path, cur_ext
        data = json.loads(proc.stdout or "{}")
        streams = data.get("streams") or []
        v_streams = [s for s in streams if s.get("codec_type") == "video"]
        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        if not v_streams:
            return file_path, cur_ext

        v_ok = v_streams[0].get("codec_name") == "h264" and v_streams[0].get("pix_fmt") in ("yuv420p", None, "")
        a_ok = (not a_streams) or (a_streams[0].get("codec_name") == "aac")
        is_mp4 = Path(file_path).suffix.lower() == ".mp4"
        if v_ok and a_ok and is_mp4:
            return file_path, "mp4"

        out_path = str(Path(file_path).with_name(f"{Path(file_path).stem}_h264.mp4"))
        cmd = [
            "ffmpeg", "-y", "-i", file_path,
            "-c:v", "copy" if v_ok else "libx264",
        ]
        if not v_ok:
            cmd.extend(["-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"])
        if a_streams:
            cmd.extend(["-c:a", "copy" if a_ok else "aac"])
            if not a_ok:
                cmd.extend(["-b:a", "128k"])
        cmd.extend(["-movflags", "+faststart", out_path])

        conv = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if conv.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            try:
                os.remove(file_path)
            except OSError:
                pass
            return out_path, "mp4"
    except Exception:
        pass
    return file_path, cur_ext


def build_final_path(
    output_folder: str,
    main_display_name: str,
    title: str,
    media_id: str,
    platform: str,
    ext: str,
    subfolder_name: str = "",
) -> Path:
    root = Path(output_folder)
    group_dir = root / sanitize_filename(main_display_name, fallback="Profile", max_len=80)
    if subfolder_name.strip():
        group_dir = group_dir / sanitize_filename(subfolder_name, fallback="Profile", max_len=80)
    group_dir.mkdir(parents=True, exist_ok=True)

    ext_clean = ext.lstrip(".").lower() or "mp4"
    stem = sanitize_filename(title, fallback=f"{platform}_{media_id}", max_len=150)
    candidate = group_dir / f"{stem}.{ext_clean}"
    if candidate.exists():
        short_id = sanitize_filename(media_id, fallback="id", max_len=12)[:8]
        candidate = group_dir / f"{stem} [{short_id}].{ext_clean}"
        counter = 2
        while candidate.exists():
            candidate = group_dir / f"{stem} [{short_id}-{counter}].{ext_clean}"
            counter += 1
    return candidate


def build_single_final_path(
    output_folder: str,
    title: str,
    media_id: str,
    platform: str,
    ext: str,
) -> Path:
    root = Path(output_folder)
    root.mkdir(parents=True, exist_ok=True)
    ext_clean = ext.lstrip(".").lower() or "mp4"
    stem = sanitize_filename(title, fallback=f"{platform}_{media_id}", max_len=150)
    candidate = root / f"{stem}.{ext_clean}"
    if candidate.exists():
        short_id = sanitize_filename(media_id, fallback="id", max_len=12)[:8]
        candidate = root / f"{stem} [{short_id}].{ext_clean}"
        counter = 2
        while candidate.exists():
            candidate = root / f"{stem} [{short_id}-{counter}].{ext_clean}"
            counter += 1
    return candidate


VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}


def clean_old_videos_in_dir(target_dir: Path, keep_files: set[Path] | None = None) -> None:
    """
    Remove previously downloaded video files in `target_dir` after new videos are saved,
    preserving any files in `keep_files`.
    """
    if not target_dir.exists() or not target_dir.is_dir():
        return
    keep_resolved = {p.resolve() for p in (keep_files or set())}
    for entry in target_dir.iterdir():
        if entry.is_file() and entry.suffix.lower() in VIDEO_EXTENSIONS:
            try:
                if entry.resolve() in keep_resolved:
                    continue
                entry.unlink()
            except OSError:
                pass


def atomic_move_to_final(staging_path: str, final_path: Path) -> None:
    final_path.parent.mkdir(parents=True, exist_ok=True)
    # If same drive, os.replace is atomic; across drives shutil.move + temp name on target dir
    try:
        os.replace(staging_path, str(final_path))
    except OSError:
        tmp_target = final_path.with_name(f".{final_path.name}.tmp")
        shutil.copy2(staging_path, str(tmp_target))
        os.replace(str(tmp_target), str(final_path))
        try:
            os.remove(staging_path)
        except OSError:
            pass
