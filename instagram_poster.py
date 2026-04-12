"""
instagram_poster.py - RichLogic Automation
Posts Reels/videos to Instagram using the Instagram Graph API.

Instagram Graph API posting flow:
  1. Upload video to a publicly accessible URL (or use a pre-uploaded URL).
  2. POST /me/media  — create a media container (returns container_id).
  3. Poll /me/media/<container_id> until status_code == FINISHED.
  4. POST /me/media_publish — publish the container.

Requirements:
  - INSTAGRAM_ACCESS_TOKEN : long-lived user/page access token with
    instagram_content_publish, instagram_basic, pages_read_engagement scopes.
  - INSTAGRAM_APP_ID       : your Meta app ID (optional, for token info).
  - Video must be hosted at a public HTTPS URL before calling the API.
    This poster uploads to imgbb (free image/video host) first, or you can
    set INSTAGRAM_VIDEO_HOST_BASE_URL to your own CDN in .env.

Usage:
    python instagram_poster.py              # post up to INSTAGRAM_DAILY_LIMIT
    python instagram_poster.py --dry-run    # preview without posting
"""

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR      = Path("data")
DOWNLOADS_DIR = Path("downloads") / "instagram"

VIRAL_FILE  = DATA_DIR / "instagram_viral.json"
TRENDS_FILE = DATA_DIR / "trends_report.json"
POSTED_FILE = DATA_DIR / "instagram_posted.json"

INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
INSTAGRAM_APP_ID       = os.getenv("INSTAGRAM_APP_ID", "")
INSTAGRAM_DAILY_LIMIT  = int(os.getenv("INSTAGRAM_DAILY_LIMIT", "3"))

# Optional: base URL of your own CDN/hosting for videos.
# If set, files are served from here instead of being uploaded to imgbb.
INSTAGRAM_VIDEO_HOST_BASE_URL = os.getenv("INSTAGRAM_VIDEO_HOST_BASE_URL", "")

GRAPH_API_BASE = "https://graph.instagram.com/v19.0"

# Trending hashtags appended to every caption
DEFAULT_HASHTAGS = [
    "#wealthmindset", "#financialfreedom", "#successmindset",
    "#motivation", "#entrepreneurlife", "#passiveincome",
    "#richlife", "#moneyhabits",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def banner(dry_run=False):
    mode = " [DRY-RUN]" if dry_run else ""
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + f"  RichLogic — INSTAGRAM POSTER{mode}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Daily limit : {INSTAGRAM_DAILY_LIMIT}")
    print(Fore.WHITE + f"  Source dir  : {DOWNLOADS_DIR}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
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


def posts_today(posted):
    today = today_utc()
    return sum(
        1 for v in posted.values()
        if isinstance(v, dict) and v.get("posted_date", "")[:10] == today and not v.get("dry_run")
    )


# ── Caption builder ───────────────────────────────────────────────────────────

def build_caption(meta, trends):
    """Generate an Instagram caption with trending hashtags."""
    raw = (meta.get("title") or meta.get("description") or "").strip()
    caption_body = raw[:1800] if raw else "Finance & Motivation"

    # Pull tags from trends data
    trend_tags = [
        f"#{item['tag']}"
        for item in (trends.get("top_hashtags") or [])[:6]
        if item.get("tag")
    ]
    all_tags = list(dict.fromkeys(trend_tags + DEFAULT_HASHTAGS))[:20]
    hashtag_str = " ".join(all_tags)

    caption = f"{caption_body}\n\n{hashtag_str}".strip()
    return caption[:2200]


# ── Video hosting ─────────────────────────────────────────────────────────────

def upload_to_imgbb(filepath: Path) -> str | None:
    """
    Upload a video/image to imgbb (free host) and return the direct URL.
    Requires IMGBB_API_KEY in .env.
    Returns None on failure.
    """
    api_key = os.getenv("IMGBB_API_KEY", "")
    if not api_key:
        print(Fore.YELLOW + "  [!] IMGBB_API_KEY not set — cannot auto-host video.")
        print(Fore.WHITE  + "      Set IMGBB_API_KEY or INSTAGRAM_VIDEO_HOST_BASE_URL in .env")
        return None

    print(Fore.CYAN + f"    Uploading {filepath.name} to imgbb for hosting...")
    try:
        with open(filepath, "rb") as f:
            resp = requests.post(
                "https://api.imgbb.com/1/upload",
                params={"key": api_key},
                files={"image": (filepath.name, f)},
                timeout=120,
            )
        data = resp.json()
        if data.get("success"):
            url = data["data"]["url"]
            print(Fore.GREEN + f"    Hosted at: {url}")
            return url
        else:
            print(Fore.RED + f"    imgbb upload failed: {data.get('error', {}).get('message', 'unknown')}")
    except requests.RequestException as e:
        print(Fore.RED + f"    imgbb request error: {e}")
    return None


def resolve_video_url(filepath: Path) -> str | None:
    """
    Return a public HTTPS URL for the given video file.
    Priority:
      1. INSTAGRAM_VIDEO_HOST_BASE_URL + filename
      2. Upload to imgbb
    """
    if INSTAGRAM_VIDEO_HOST_BASE_URL:
        base = INSTAGRAM_VIDEO_HOST_BASE_URL.rstrip("/")
        return f"{base}/{filepath.name}"
    return upload_to_imgbb(filepath)


# ── Instagram Graph API ───────────────────────────────────────────────────────

def _auth_params():
    return {"access_token": INSTAGRAM_ACCESS_TOKEN}


def get_ig_user_id() -> str | None:
    """Retrieve the Instagram Business/Creator account ID linked to the token."""
    try:
        resp = requests.get(
            "https://graph.instagram.com/me",
            params={**_auth_params(), "fields": "id,username"},
            timeout=20,
        )
        data = resp.json()
        if "error" in data:
            print(Fore.RED + f"  [!] Graph API error: {data['error'].get('message')}")
            return None
        uid = data.get("id")
        name = data.get("username", "")
        print(Fore.CYAN + f"    Instagram account: @{name} (id={uid})")
        return uid
    except requests.RequestException as e:
        print(Fore.RED + f"  [!] Failed to get IG user id: {e}")
        return None


def create_media_container(ig_user_id: str, video_url: str, caption: str) -> str | None:
    """
    Step 1: Create a media container for a Reel.
    Returns container_id or None.
    """
    url = f"{GRAPH_API_BASE}/{ig_user_id}/media"
    payload = {
        "video_url":    video_url,
        "caption":      caption,
        "media_type":   "REELS",
        "share_to_feed": "true",
        **_auth_params(),
    }
    try:
        resp = requests.post(url, data=payload, timeout=60)
        data = resp.json()
    except requests.RequestException as e:
        print(Fore.RED + f"    Container creation error: {e}")
        return None

    if "error" in data:
        print(Fore.RED + f"    API error: {data['error'].get('message')}")
        return None

    container_id = data.get("id")
    if container_id:
        print(Fore.GREEN + f"    Container created: {container_id}")
    return container_id


def wait_for_container(ig_user_id: str, container_id: str, max_wait=300) -> bool:
    """
    Step 2: Poll the container status until FINISHED or ERROR.
    Returns True when ready to publish.
    """
    url = f"{GRAPH_API_BASE}/{container_id}"
    params = {**_auth_params(), "fields": "status_code,status"}
    deadline = time.time() + max_wait

    print(Fore.CYAN + "    Waiting for container to finish processing...")
    while time.time() < deadline:
        try:
            resp = requests.get(url, params=params, timeout=20)
            data = resp.json()
        except requests.RequestException:
            time.sleep(10)
            continue

        status = data.get("status_code") or data.get("status", "")
        print(Fore.WHITE + f"    Container status: {status}")

        if status == "FINISHED":
            return True
        if status in ("ERROR", "EXPIRED"):
            print(Fore.RED + f"    Container failed with status: {status}")
            return False

        time.sleep(15)

    print(Fore.YELLOW + "    Timed out waiting for container.")
    return False


def publish_container(ig_user_id: str, container_id: str) -> str | None:
    """
    Step 3: Publish the container.
    Returns the published media ID or None.
    """
    url = f"{GRAPH_API_BASE}/{ig_user_id}/media_publish"
    payload = {"creation_id": container_id, **_auth_params()}
    try:
        resp = requests.post(url, data=payload, timeout=30)
        data = resp.json()
    except requests.RequestException as e:
        print(Fore.RED + f"    Publish request error: {e}")
        return None

    if "error" in data:
        print(Fore.RED + f"    Publish error: {data['error'].get('message')}")
        return None

    media_id = data.get("id")
    if media_id:
        print(Fore.GREEN + Style.BRIGHT + f"    Published! Media ID: {media_id}")
    return media_id


def post_reel(filepath: Path, caption: str, ig_user_id: str, dry_run: bool) -> str | None:
    """Full Instagram Reel posting flow. Returns media_id or 'dry-run' on success."""
    if dry_run:
        print(Fore.YELLOW + f"    [DRY-RUN] Would post: {filepath.name}")
        print(Fore.YELLOW + f"    [DRY-RUN] Caption:\n{caption[:200]}...")
        return "dry-run"

    video_url = resolve_video_url(filepath)
    if not video_url:
        print(Fore.RED + "    Could not resolve a public URL for the video.")
        return None

    container_id = create_media_container(ig_user_id, video_url, caption)
    if not container_id:
        return None

    if not wait_for_container(ig_user_id, container_id):
        return None

    return publish_container(ig_user_id, container_id)


# ── Candidate selection ────────────────────────────────────────────────────────

def get_candidates(posted):
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    viral_posts = load_json(VIRAL_FILE, [])
    meta_by_stem = {p.get("id", ""): p for p in viral_posts if p.get("id")}

    video_exts = {".mp4", ".mkv", ".webm", ".mov"}
    files = sorted(
        [f for f in DOWNLOADS_DIR.iterdir() if f.suffix.lower() in video_exts],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )

    candidates = []
    for f in files:
        if f.stem in posted:
            continue
        meta = meta_by_stem.get(f.stem, {})
        candidates.append((f, meta))
    return candidates


# ── Main ─────────────────────────────────────────────────────────────────────

def run(dry_run=False):
    banner(dry_run)

    if not dry_run and not INSTAGRAM_ACCESS_TOKEN:
        print(Fore.RED + "[!] INSTAGRAM_ACCESS_TOKEN not set in .env — cannot post.")
        print(Fore.WHITE + "    Get a long-lived token from Meta for Developers.")
        print(Fore.YELLOW + "    Run with --dry-run to preview without posting.\n")
        return 0

    posted = load_json(POSTED_FILE, {})
    done_today = posts_today(posted)
    remaining  = INSTAGRAM_DAILY_LIMIT - done_today

    print(Fore.WHITE + f"  Posted today    : {done_today}")
    print(Fore.WHITE + f"  Daily limit     : {INSTAGRAM_DAILY_LIMIT}")
    print(Fore.WHITE + f"  Remaining slots : {remaining}")
    print()

    if remaining <= 0 and not dry_run:
        print(Fore.YELLOW + "[!] Instagram daily limit reached. Come back tomorrow!")
        return 0

    candidates = get_candidates(posted)
    print(Fore.CYAN + f"[INFO] {len(candidates)} video(s) available to post.")

    if not candidates:
        print(Fore.WHITE + "  Nothing to post. Add videos to downloads/instagram/")
        return 0

    trends = load_json(TRENDS_FILE, {})

    ig_user_id = None
    if not dry_run:
        ig_user_id = get_ig_user_id()
        if not ig_user_id:
            print(Fore.RED + "[!] Could not get Instagram user ID. Check your access token.")
            return 0

    posted_count = 0
    limit = INSTAGRAM_DAILY_LIMIT if dry_run else remaining

    for filepath, meta in candidates:
        if posted_count >= limit:
            break

        caption = build_caption(meta, trends)
        views = meta.get("view_count") or 0

        print(Fore.MAGENTA + f"\n  [{posted_count + 1}/{limit}] {filepath.name}")
        print(Fore.WHITE   + f"    Caption: {caption[:80]}...")
        print(Fore.GREEN   + f"    Views  : {views:,}")

        media_id = post_reel(filepath, caption, ig_user_id, dry_run)

        if media_id:
            posted[filepath.stem] = {
                "media_id":    media_id,
                "filepath":    str(filepath),
                "caption":     caption,
                "posted_date": datetime.now(timezone.utc).isoformat(),
                "dry_run":     dry_run,
                "platform":    "instagram",
            }
            save_json(POSTED_FILE, posted)
            posted_count += 1
        else:
            print(Fore.RED + "    Failed to post — skipping.")

    print()
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  INSTAGRAM POSTER COMPLETE")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    mode_label = " (DRY-RUN)" if dry_run else ""
    print(Fore.GREEN + f"  Posted{mode_label}: {posted_count} reel(s)")
    print(Fore.WHITE + f"  Log: {POSTED_FILE}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)

    return posted_count


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RichLogic Instagram Poster — post Reels via Graph API"
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without posting")
    args = parser.parse_args()
    run(dry_run=args.dry_run)
