"""
downloader.py - RichLogic Automation
Downloads viral TikTok videos found by scout.py using yt-dlp.
"""

import os
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv
from tqdm import tqdm

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR = Path("data")
DOWNLOADS_DIR = Path("downloads")
VIRAL_POSTS_FILE = DATA_DIR / "viral_posts.json"
DOWNLOADED_FILE = DATA_DIR / "downloaded.json"

# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RichLogic Automation — DOWNLOADER AGENT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print()


def load_json(path, default):
    if Path(path).exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def sanitize_filename(name, max_len=60):
    """Strip characters that are illegal in Windows filenames."""
    keep = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-')
    cleaned = "".join(c if c in keep else "_" for c in name)
    return cleaned[:max_len].strip("_").strip()


def download_video(post, download_dir):
    """
    Download a single TikTok video with yt-dlp.
    Returns (success: bool, filepath: str | None, error: str | None).
    """
    url = post.get("url", "")
    if not url:
        return False, None, "No URL in post record."

    vid_id = post.get("id", "unknown")
    uploader = sanitize_filename(post.get("uploader", "unknown"))
    title = sanitize_filename(post.get("title", vid_id) or vid_id)

    # Name pattern: uploader__title__id.%(ext)s
    filename_template = f"{uploader}__{title}__{vid_id}.%(ext)s"
    output_path = str(download_dir / filename_template)

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--no-warnings",
        "--quiet",
        # Try to get watermark-free version; falls back gracefully
        "--format", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        # Embed metadata for later analysis
        "--add-metadata",
        "--write-info-json",
        "--output", output_path,
        url,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if result.returncode == 0:
            # Find the actual downloaded file (yt-dlp replaces %(ext)s)
            pattern = f"{uploader}__{title}__{vid_id}.*"
            matches = list(download_dir.glob(pattern))
            # Filter out .json sidecar files — we want the video
            video_matches = [m for m in matches if not m.suffix == ".json"]
            filepath = str(video_matches[0]) if video_matches else None
            return True, filepath, None
        else:
            error = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "Unknown error"
            return False, None, error
    except subprocess.TimeoutExpired:
        return False, None, "Download timed out after 3 minutes."
    except Exception as e:
        return False, None, str(e)


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()

    # Load viral posts
    viral_posts = load_json(VIRAL_POSTS_FILE, [])
    if not viral_posts:
        print(Fore.RED + "[!] No viral posts found. Run scout.py first.")
        print(Fore.WHITE + f"    Expected file: {VIRAL_POSTS_FILE}")
        return

    # Load download history
    downloaded = load_json(DOWNLOADED_FILE, {})
    already_done = set(downloaded.keys())

    # Filter to posts not yet downloaded
    pending = [p for p in viral_posts if p.get("id") not in already_done]

    print(Fore.CYAN + f"[INFO] Total viral posts   : {len(viral_posts)}")
    print(Fore.CYAN + f"[INFO] Already downloaded  : {len(already_done)}")
    print(Fore.GREEN + f"[INFO] Pending downloads   : {len(pending)}\n")

    if not pending:
        print(Fore.YELLOW + "[!] Everything is already downloaded. Run scout.py to find new content.")
        return

    # Ensure download folder exists
    DOWNLOADS_DIR.mkdir(exist_ok=True)

    # Download with progress bar
    success_count = 0
    fail_count = 0

    for post in tqdm(pending, desc=Fore.YELLOW + "Downloading", unit="video", colour="yellow"):
        vid_id = post.get("id", "?")
        title = (post.get("title") or vid_id)[:50]

        tqdm.write(Fore.WHITE + f"\n  Downloading: {title}")
        tqdm.write(Fore.WHITE + f"  URL        : {post.get('url', 'N/A')}")

        ok, filepath, error = download_video(post, DOWNLOADS_DIR)

        if ok:
            success_count += 1
            tqdm.write(Fore.GREEN + f"  [OK] Saved to: {filepath}")

            # Record in downloaded.json
            downloaded[vid_id] = {
                "id": vid_id,
                "url": post.get("url", ""),
                "title": post.get("title", ""),
                "uploader": post.get("uploader", ""),
                "view_count": post.get("view_count", 0),
                "like_count": post.get("like_count", 0),
                "filepath": filepath,
                "downloaded_at": datetime.utcnow().isoformat() + "Z",
            }

            # Mark post as downloaded in viral_posts list
            post["downloaded"] = True
        else:
            fail_count += 1
            tqdm.write(Fore.RED + f"  [FAIL] {error}")

            downloaded[vid_id] = {
                "id": vid_id,
                "url": post.get("url", ""),
                "error": error,
                "downloaded_at": datetime.utcnow().isoformat() + "Z",
                "success": False,
            }

        # Save progress after every video so we don't lose state on crash
        save_json(DOWNLOADED_FILE, downloaded)
        save_json(VIRAL_POSTS_FILE, viral_posts)

    # Final summary
    print()
    print(Fore.CYAN + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  DOWNLOAD COMPLETE")
    print(Fore.CYAN + "=" * 60)
    print(Fore.GREEN  + f"  Successfully downloaded : {success_count}")
    print(Fore.RED    + f"  Failed                  : {fail_count}")
    print(Fore.WHITE  + f"  Videos saved to         : {DOWNLOADS_DIR.resolve()}")
    print(Fore.WHITE  + f"  History saved to        : {DOWNLOADED_FILE}")
    print(Fore.CYAN + "=" * 60)


if __name__ == "__main__":
    run()
