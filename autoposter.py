"""
autoposter.py - RichLogic Automation
Reads downloaded videos and posts them to TikTok using the Content Posting API.

TikTok Content Posting API flow:
  1. POST /v2/post/publish/video/init/  → get upload_url + publish_id
  2. PUT  video file → upload_url
  3. GET  /v2/post/publish/status/fetch/ with publish_id to check status

Usage:
    python autoposter.py              # post up to DAILY_POST_LIMIT videos
    python autoposter.py --dry-run    # preview without actually posting
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────

DATA_DIR       = Path("data")
DOWNLOADS_DIR  = Path("downloads")
VIRAL_POSTS_FILE = DATA_DIR / "viral_posts.json"
DOWNLOADED_FILE  = DATA_DIR / "downloaded.json"
TRENDS_FILE      = DATA_DIR / "trends_report.json"
POSTED_FILE      = DATA_DIR / "posted.json"

TIKTOK_CLIENT_KEY    = os.getenv("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET", "")
TIKTOK_ACCESS_TOKEN  = os.getenv("TIKTOK_ACCESS_TOKEN", "")   # OAuth user token

DAILY_POST_LIMIT = int(os.getenv("DAILY_POST_LIMIT", "3"))

TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"

# ── Helpers ───────────────────────────────────────────────────────────────────

def banner():
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RichLogic Automation — AUTO-POSTER AGENT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Daily post limit : {DAILY_POST_LIMIT}")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print()


def load_json(path, default):
    p = Path(path)
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def today_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def posts_today(posted: dict) -> int:
    """Count entries in posted.json that were posted today (UTC)."""
    today = today_utc()
    return sum(
        1 for entry in posted.values()
        if isinstance(entry, dict) and entry.get("posted_date", "")[:10] == today
    )


def build_caption(post_meta: dict, trends: dict) -> str:
    """
    Generate a TikTok caption from the video title + top trending hashtags.
    TikTok captions max out at ~2200 chars; we stay well under.
    """
    title = (post_meta.get("title") or "").strip()

    # Pull top 5 hashtags from trends
    top_tags = [
        item["tag"]
        for item in (trends.get("top_hashtags") or [])[:5]
        if item.get("tag")
    ]
    hashtag_str = " ".join(f"#{tag}" for tag in top_tags)

    # Compose caption
    if title:
        caption = f"{title}\n\n{hashtag_str}" if hashtag_str else title
    else:
        caption = hashtag_str or "Check this out!"

    return caption[:2000]


# ── TikTok API ────────────────────────────────────────────────────────────────

def _auth_headers() -> dict:
    return {
        "Authorization": f"Bearer {TIKTOK_ACCESS_TOKEN}",
        "Content-Type":  "application/json; charset=UTF-8",
    }


def init_video_upload(filepath: Path, caption: str) -> dict | None:
    """
    Step 1: Initialize a TikTok video upload.
    Returns {"upload_url": ..., "publish_id": ...} or None on failure.
    """
    file_size = filepath.stat().st_size

    payload = {
        "post_info": {
            "title":           caption,
            "privacy_level":   "PUBLIC_TO_EVERYONE",
            "disable_duet":    False,
            "disable_comment": False,
            "disable_stitch":  False,
        },
        "source_info": {
            "source":          "FILE_UPLOAD",
            "video_size":      file_size,
            "chunk_size":      file_size,   # single-chunk upload
            "total_chunk_count": 1,
        },
    }

    url = f"{TIKTOK_API_BASE}/post/publish/video/init/"
    try:
        resp = requests.post(url, headers=_auth_headers(), json=payload, timeout=30)
        data = resp.json()
    except requests.RequestException as e:
        print(Fore.RED + f"    [!] Network error during init: {e}")
        return None

    if resp.status_code != 200 or data.get("error", {}).get("code") != "ok":
        err = data.get("error", {})
        print(Fore.RED + f"    [!] TikTok init error: {err.get('code')} — {err.get('message')}")
        return None

    result = data.get("data", {})
    return {
        "upload_url": result.get("upload_url"),
        "publish_id": result.get("publish_id"),
    }


def upload_video_file(upload_url: str, filepath: Path) -> bool:
    """
    Step 2: PUT the video file to the pre-signed upload URL.
    Returns True on success.
    """
    file_size = filepath.stat().st_size
    headers = {
        "Content-Type":   "video/mp4",
        "Content-Range":  f"bytes 0-{file_size - 1}/{file_size}",
        "Content-Length": str(file_size),
    }

    try:
        with open(filepath, "rb") as f:
            resp = requests.put(upload_url, headers=headers, data=f, timeout=300)
    except requests.RequestException as e:
        print(Fore.RED + f"    [!] Network error during upload: {e}")
        return False

    if resp.status_code not in (200, 201, 204):
        print(Fore.RED + f"    [!] Upload failed with HTTP {resp.status_code}")
        return False

    return True


def check_publish_status(publish_id: str) -> str:
    """
    Step 3: Poll publish status.
    Returns status string: 'PUBLISH_COMPLETE', 'FAILED', 'PROCESSING_UPLOAD', etc.
    """
    url = f"{TIKTOK_API_BASE}/post/publish/status/fetch/"
    payload = {"publish_id": publish_id}

    try:
        resp = requests.post(url, headers=_auth_headers(), json=payload, timeout=30)
        data = resp.json()
    except requests.RequestException as e:
        print(Fore.RED + f"    [!] Status check error: {e}")
        return "ERROR"

    return data.get("data", {}).get("status", "UNKNOWN")


def post_video(filepath: Path, caption: str, dry_run: bool) -> bool:
    """
    Full TikTok posting flow. Returns True on success (or dry-run).
    """
    if dry_run:
        print(Fore.YELLOW + f"    [DRY-RUN] Would upload: {filepath.name}")
        print(Fore.YELLOW + f"    [DRY-RUN] Caption:\n{caption}\n")
        return True

    print(Fore.CYAN + f"    Initializing upload for {filepath.name} ({filepath.stat().st_size:,} bytes)...")
    init_result = init_video_upload(filepath, caption)
    if not init_result:
        return False

    upload_url = init_result["upload_url"]
    publish_id = init_result["publish_id"]
    print(Fore.GREEN + f"    Upload initialized. publish_id={publish_id}")

    print(Fore.CYAN + "    Uploading video file...")
    if not upload_video_file(upload_url, filepath):
        return False

    print(Fore.GREEN + "    Upload complete. Waiting for TikTok to process...")

    # Poll for up to 60 seconds
    for attempt in range(12):
        time.sleep(5)
        status = check_publish_status(publish_id)
        print(Fore.WHITE + f"    Status: {status}")
        if status == "PUBLISH_COMPLETE":
            print(Fore.GREEN + Style.BRIGHT + "    Successfully posted to TikTok!")
            return True
        if status in ("FAILED", "ERROR"):
            print(Fore.RED + "    TikTok reported a publish failure.")
            return False

    print(Fore.YELLOW + "    Timed out waiting for publish confirmation (video may still process).")
    return True  # treat as optimistic success — TikTok often processes async


# ── Main posting logic ────────────────────────────────────────────────────────

def get_postable_videos(downloaded: dict, posted: dict, viral_posts: list) -> list:
    """
    Return list of (video_id, filepath, post_meta) tuples that are:
    - downloaded successfully
    - not yet posted
    Sorted by view_count descending.
    """
    # Build quick lookup from viral_posts list
    meta_by_id = {}
    for p in viral_posts:
        vid_id = p.get("id") or p.get("video_id") or ""
        if vid_id:
            meta_by_id[vid_id] = p

    candidates = []
    for vid_id, dl_info in downloaded.items():
        if not isinstance(dl_info, dict):
            continue
        if "filepath" not in dl_info:
            continue
        if vid_id in posted:
            continue

        filepath = Path(dl_info["filepath"])
        if not filepath.exists():
            continue

        meta = meta_by_id.get(vid_id, {})
        candidates.append((vid_id, filepath, meta))

    # Sort by view_count descending (best videos first)
    candidates.sort(key=lambda x: x[2].get("view_count") or 0, reverse=True)
    return candidates


def run(dry_run=False):
    banner()

    if not dry_run and not TIKTOK_ACCESS_TOKEN:
        print(Fore.RED + "[!] TIKTOK_ACCESS_TOKEN is not set in .env — cannot post.")
        print(Fore.WHITE + "    Set TIKTOK_ACCESS_TOKEN to a valid OAuth user token.")
        print(Fore.YELLOW + "    Run with --dry-run to preview captions without posting.\n")
        return

    viral_posts = load_json(VIRAL_POSTS_FILE, [])
    downloaded  = load_json(DOWNLOADED_FILE, {})
    trends      = load_json(TRENDS_FILE, {})
    posted      = load_json(POSTED_FILE, {})

    # Check daily limit
    done_today = posts_today(posted)
    remaining  = DAILY_POST_LIMIT - done_today

    print(Fore.WHITE + f"  Posted today    : {done_today}")
    print(Fore.WHITE + f"  Daily limit     : {DAILY_POST_LIMIT}")
    print(Fore.WHITE + f"  Remaining slots : {remaining}")
    print()

    if remaining <= 0 and not dry_run:
        print(Fore.YELLOW + "[!] Daily post limit reached. Come back tomorrow!")
        return

    candidates = get_postable_videos(downloaded, posted, viral_posts)
    print(Fore.CYAN + f"[INFO] {len(candidates)} video(s) available to post.")

    if not candidates:
        print(Fore.WHITE + "  Nothing to post. Run the downloader agent first.")
        return

    posted_count = 0
    limit = DAILY_POST_LIMIT if dry_run else remaining

    for vid_id, filepath, meta in candidates:
        if posted_count >= limit:
            break

        title = (meta.get("title") or filepath.stem)[:60]
        views = meta.get("view_count") or 0
        print(Fore.MAGENTA + f"\n  [{posted_count + 1}/{limit}] {title}")
        print(Fore.WHITE   + f"    File     : {filepath}")
        print(Fore.GREEN   + f"    Views    : {views:,}")

        caption = build_caption(meta, trends)
        print(Fore.WHITE   + f"    Caption  : {caption[:80]}{'...' if len(caption) > 80 else ''}")

        success = post_video(filepath, caption, dry_run)

        if success:
            posted[vid_id] = {
                "video_id":    vid_id,
                "title":       meta.get("title") or "",
                "filepath":    str(filepath),
                "caption":     caption,
                "posted_date": datetime.now(timezone.utc).isoformat(),
                "dry_run":     dry_run,
            }
            save_json(POSTED_FILE, posted)
            posted_count += 1
        else:
            print(Fore.RED + "    Failed to post — skipping.")

    # Summary
    print()
    print(Fore.CYAN + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  AUTO-POSTER COMPLETE")
    print(Fore.CYAN + "=" * 60)
    mode_label = " (DRY-RUN)" if dry_run else ""
    print(Fore.GREEN + f"  Posted{mode_label}: {posted_count} video(s)")
    print(Fore.WHITE + f"  Log saved to   : {POSTED_FILE}")
    print(Fore.CYAN + "=" * 60)

    return posted_count


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RichLogic Auto-Poster — posts downloaded videos to TikTok"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview captions and file selection without actually posting",
    )
    args = parser.parse_args()
    run(dry_run=args.dry_run)
