"""
youtube_poster.py - RichLogic Automation
Uploads videos to YouTube using the YouTube Data API v3 with OAuth2.

OAuth2 flow:
  1. First run opens a browser to authorise the app (or shows a URL).
  2. Credentials are cached in data/youtube_oauth_token.json for subsequent runs.

Usage:
    python youtube_poster.py              # upload up to YOUTUBE_DAILY_LIMIT videos
    python youtube_poster.py --dry-run    # preview without uploading
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR      = Path("data")
DOWNLOADS_DIR = Path("downloads") / "youtube"

VIRAL_FILE  = DATA_DIR / "youtube_viral.json"
TRENDS_FILE = DATA_DIR / "trends_report.json"
POSTED_FILE = DATA_DIR / "youtube_posted.json"
TOKEN_FILE  = DATA_DIR / "youtube_oauth_token.json"

YOUTUBE_API_KEY   = os.getenv("YOUTUBE_API_KEY", "")
YOUTUBE_DAILY_LIMIT = int(os.getenv("YOUTUBE_DAILY_LIMIT", "2"))

# OAuth2 scopes required for video upload
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

# YouTube video category IDs (26 = How-to & Style, 22 = People & Blogs)
DEFAULT_CATEGORY_ID = "22"

# ── Helpers ───────────────────────────────────────────────────────────────────

def banner(dry_run=False):
    mode = " [DRY-RUN]" if dry_run else ""
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + f"  RichLogic — YOUTUBE POSTER{mode}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Daily limit : {YOUTUBE_DAILY_LIMIT}")
    print(Fore.WHITE + f"  Source dir  : {DOWNLOADS_DIR}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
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


# ── OAuth2 ───────────────────────────────────────────────────────────────────

def get_authenticated_service():
    """
    Build and return an authenticated YouTube API service object.
    Uses cached OAuth2 credentials or runs the full authorization flow.
    """
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print(Fore.RED + "[!] Missing OAuth2 libraries.")
        print(Fore.WHITE + "    Run: pip install google-auth-oauthlib google-api-python-client")
        sys.exit(1)

    creds = None

    # Load cached token
    if TOKEN_FILE.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        except Exception:
            creds = None

    # Refresh expired token
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            save_json(TOKEN_FILE, json.loads(creds.to_json()))
            print(Fore.GREEN + "[OAuth2] Credentials refreshed.")
        except Exception as e:
            print(Fore.YELLOW + f"[OAuth2] Refresh failed ({e}), re-authorising...")
            creds = None

    # Full OAuth2 flow
    if not creds or not creds.valid:
        # Build a minimal client_secrets dict from environment variables.
        # For production, store your OAuth2 client_secret.json from Google Cloud Console.
        client_secrets_file = Path("client_secret.json")

        if not client_secrets_file.exists():
            print(Fore.RED + "[!] client_secret.json not found.")
            print(Fore.WHITE + "    Download it from Google Cloud Console → APIs & Services → Credentials")
            print(Fore.WHITE + "    Save it as client_secret.json in this directory, then re-run.")
            sys.exit(1)

        flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets_file), SCOPES)

        print(Fore.YELLOW + "\n[OAuth2] Opening browser for YouTube authorisation...")
        print(Fore.WHITE + "  If no browser opens, copy the URL shown and paste it in a browser.\n")

        try:
            creds = flow.run_local_server(port=0, open_browser=True)
        except Exception:
            creds = flow.run_console()

        save_json(TOKEN_FILE, json.loads(creds.to_json()))
        print(Fore.GREEN + f"[OAuth2] Credentials saved to {TOKEN_FILE}")

    return build("youtube", "v3", credentials=creds)


# ── Caption / metadata generation ─────────────────────────────────────────────

def build_title_and_description(meta, trends):
    """Generate a YouTube title and description from viral post metadata."""
    raw_title = (meta.get("title") or "").strip()

    # Truncate to YouTube's 100-char title limit
    title = raw_title[:97] + "..." if len(raw_title) > 100 else raw_title
    if not title:
        title = "Finance & Motivation — Must Watch"

    # Description: original description + trending hashtags
    orig_desc = (meta.get("description") or "").strip()[:800]

    top_tags = [
        item["tag"]
        for item in (trends.get("top_hashtags") or [])[:8]
        if item.get("tag")
    ]
    # Supplement with finance-niche defaults
    default_tags = ["financialfreedom", "motivation", "wealthmindset", "success", "passiveincome"]
    all_tags = list(dict.fromkeys(top_tags + default_tags))[:10]
    hashtag_str = " ".join(f"#{t}" for t in all_tags)

    description = f"{orig_desc}\n\n{hashtag_str}".strip()[:4900]

    return title, description


def build_tags(meta, trends):
    """Return a list of keyword tags for the YouTube video."""
    raw_tags = meta.get("hashtags") or []
    trend_tags = [item["tag"] for item in (trends.get("top_hashtags") or [])[:10] if item.get("tag")]
    default_tags = [
        "financial freedom", "motivation", "wealth mindset", "success",
        "passive income", "money", "entrepreneur", "rich life",
    ]
    combined = list(dict.fromkeys(raw_tags + trend_tags + default_tags))
    return combined[:500]  # YouTube allows up to 500 chars of tags


# ── Upload ────────────────────────────────────────────────────────────────────

def upload_video(youtube, filepath, title, description, tags, dry_run):
    """
    Upload a single video to YouTube.
    Returns the YouTube video ID on success, or None on failure.
    """
    if dry_run:
        print(Fore.YELLOW + f"    [DRY-RUN] Would upload: {filepath.name}")
        print(Fore.YELLOW + f"    [DRY-RUN] Title: {title}")
        print(Fore.YELLOW + f"    [DRY-RUN] Tags : {', '.join(tags[:5])}...")
        return "dry-run-id"

    try:
        from googleapiclient.http import MediaFileUpload
        from googleapiclient.errors import HttpError
    except ImportError:
        print(Fore.RED + "[!] google-api-python-client not installed.")
        return None

    body = {
        "snippet": {
            "title":       title,
            "description": description,
            "tags":        tags,
            "categoryId":  DEFAULT_CATEGORY_ID,
        },
        "status": {
            "privacyStatus": "public",
        },
    }

    media = MediaFileUpload(str(filepath), mimetype="video/*", resumable=True)

    print(Fore.CYAN + f"    Uploading {filepath.name} ({filepath.stat().st_size:,} bytes)...")

    try:
        request = youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                print(Fore.CYAN + f"\r    Upload progress: {pct}%   ", end="", flush=True)

        print()
        video_id = response.get("id", "")
        print(Fore.GREEN + Style.BRIGHT + f"    Uploaded! https://youtube.com/watch?v={video_id}")
        return video_id

    except Exception as e:
        print(Fore.RED + f"    Upload failed: {e}")
        return None


# ── Candidate selection ────────────────────────────────────────────────────────

def get_candidates(posted):
    """
    Return list of (filepath, meta) tuples from downloads/youtube/ not yet posted.
    Sorted by file modification time (newest first).
    """
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    viral_posts = load_json(VIRAL_FILE, [])
    meta_by_stem = {}
    for p in viral_posts:
        stem = p.get("id", "")
        if stem:
            meta_by_stem[stem] = p

    video_exts = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
    files = sorted(
        [f for f in DOWNLOADS_DIR.iterdir() if f.suffix.lower() in video_exts],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )

    candidates = []
    for f in files:
        stem = f.stem
        if stem in posted:
            continue
        meta = meta_by_stem.get(stem, {})
        candidates.append((f, meta))

    return candidates


# ── Main ─────────────────────────────────────────────────────────────────────

def run(dry_run=False):
    banner(dry_run)

    posted = load_json(POSTED_FILE, {})
    done_today = posts_today(posted)
    remaining  = YOUTUBE_DAILY_LIMIT - done_today

    print(Fore.WHITE + f"  Posted today    : {done_today}")
    print(Fore.WHITE + f"  Daily limit     : {YOUTUBE_DAILY_LIMIT}")
    print(Fore.WHITE + f"  Remaining slots : {remaining}")
    print()

    if remaining <= 0 and not dry_run:
        print(Fore.YELLOW + "[!] YouTube daily limit reached. Come back tomorrow!")
        return 0

    candidates = get_candidates(posted)
    print(Fore.CYAN + f"[INFO] {len(candidates)} video(s) available to upload.")

    if not candidates:
        print(Fore.WHITE + "  Nothing to upload. Add videos to downloads/youtube/")
        return 0

    trends = load_json(TRENDS_FILE, {})

    # Authenticate (skipped in dry-run to avoid requiring credentials)
    youtube = None
    if not dry_run:
        youtube = get_authenticated_service()

    posted_count = 0
    limit = YOUTUBE_DAILY_LIMIT if dry_run else remaining

    for filepath, meta in candidates:
        if posted_count >= limit:
            break

        title, description = build_title_and_description(meta, trends)
        tags = build_tags(meta, trends)

        views = meta.get("view_count") or 0
        print(Fore.MAGENTA + f"\n  [{posted_count + 1}/{limit}] {filepath.name}")
        print(Fore.WHITE   + f"    Title  : {title}")
        print(Fore.GREEN   + f"    Views  : {views:,}")

        video_id = upload_video(youtube, filepath, title, description, tags, dry_run)

        if video_id:
            posted[filepath.stem] = {
                "video_id":    video_id,
                "filepath":    str(filepath),
                "title":       title,
                "posted_date": datetime.now(timezone.utc).isoformat(),
                "dry_run":     dry_run,
                "platform":    "youtube",
            }
            save_json(POSTED_FILE, posted)
            posted_count += 1
        else:
            print(Fore.RED + "    Upload failed — skipping.")

    print()
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  YOUTUBE POSTER COMPLETE")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    mode_label = " (DRY-RUN)" if dry_run else ""
    print(Fore.GREEN + f"  Uploaded{mode_label}: {posted_count} video(s)")
    print(Fore.WHITE + f"  Log: {POSTED_FILE}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)

    return posted_count


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RichLogic YouTube Poster — upload videos via YouTube Data API v3"
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading")
    args = parser.parse_args()
    run(dry_run=args.dry_run)
