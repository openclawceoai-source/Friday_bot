"""
scout.py - RichLogic Automation
Scrapes TikTok for viral finance/motivation content using yt-dlp.
"""

import os
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Back, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ──────────────────────────────────────────────────────────────────

DATA_DIR = Path("data")
OUTPUT_FILE = DATA_DIR / "viral_posts.json"

TARGET_ACCOUNTS = [
    a.strip()
    for a in os.getenv("TARGET_ACCOUNTS", "filmxhistory,zackdfilms92,dr_jj10022").split(",")
    if a.strip()
]

NICHE_KEYWORDS = [
    k.strip()
    for k in os.getenv(
        "NICHE_KEYWORDS",
        "financial quotes,ways to make money,success stories,motivation,wealth,mindset",
    ).split(",")
    if k.strip()
]

MIN_VIEWS = int(os.getenv("MIN_VIEWS", "100000"))
MIN_LIKES = int(os.getenv("MIN_LIKES", "10000"))

MAX_RESULTS_PER_QUERY = 20  # videos to check per keyword/account search


# ── Helpers ─────────────────────────────────────────────────────────────────

def banner():
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RichLogic Automation — SCOUT AGENT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Target accounts : {', '.join(TARGET_ACCOUNTS)}")
    print(Fore.WHITE + f"  Keywords        : {', '.join(NICHE_KEYWORDS)}")
    print(Fore.WHITE + f"  Min views       : {MIN_VIEWS:,}")
    print(Fore.WHITE + f"  Min likes       : {MIN_LIKES:,}")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print()


def load_existing_posts():
    """Load already-found posts so we don't add duplicates."""
    if OUTPUT_FILE.exists():
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return []


def save_posts(posts):
    DATA_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2, ensure_ascii=False)


def run_yt_dlp(args):
    """Run yt-dlp with the given args and return stdout text."""
    cmd = [sys.executable, "-m", "yt_dlp"] + args
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        print(Fore.RED + "  [!] yt-dlp timed out — skipping this query.")
        return "", ""
    except FileNotFoundError:
        print(Fore.RED + "  [!] yt-dlp not found. Run setup.bat to install requirements.")
        return "", ""


def fetch_video_info(url):
    """
    Use yt-dlp --dump-json to retrieve metadata for a single video or a
    playlist/search URL.  Returns a list of info dicts.
    """
    stdout, stderr = run_yt_dlp([
        "--dump-json",
        "--no-download",
        "--no-playlist" if "tiktok.com/@" not in url else "--yes-playlist",
        "--flat-playlist",
        "--no-warnings",
        url,
    ])

    items = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            info = json.loads(line)
            items.append(info)
        except json.JSONDecodeError:
            pass
    return items


def passes_threshold(info):
    """Return True if the video meets the viral thresholds."""
    views = info.get("view_count") or 0
    likes = info.get("like_count") or 0
    return views >= MIN_VIEWS and likes >= MIN_LIKES


def build_post_record(info, source_type, source_name):
    """Build a clean post record from raw yt-dlp info dict."""
    return {
        "id": info.get("id", ""),
        "url": info.get("webpage_url") or info.get("url", ""),
        "title": info.get("title", ""),
        "description": info.get("description", ""),
        "uploader": info.get("uploader") or info.get("channel", ""),
        "upload_date": info.get("upload_date", ""),
        "view_count": info.get("view_count") or 0,
        "like_count": info.get("like_count") or 0,
        "comment_count": info.get("comment_count") or 0,
        "duration": info.get("duration") or 0,
        "hashtags": info.get("tags") or [],
        "music": info.get("track") or info.get("music") or "",
        "source_type": source_type,   # "keyword" or "account"
        "source_name": source_name,
        "scouted_at": datetime.utcnow().isoformat() + "Z",
        "downloaded": False,
    }


# ── Scout tasks ──────────────────────────────────────────────────────────────

def scout_by_keyword(keyword, existing_ids):
    """Search TikTok for a keyword and collect viral hits."""
    print(Fore.YELLOW + f"  [Keyword] Searching: '{keyword}' ...")

    # yt-dlp supports tiktok search via ytsearch-like syntax using the
    # tiktok search URL pattern.
    search_url = f"https://www.tiktok.com/search?q={keyword.replace(' ', '%20')}"

    # Alternatively use the built-in search extractor shorthand
    search_query = f"tiktoksearch{MAX_RESULTS_PER_QUERY}:{keyword}"

    items = fetch_video_info(search_query)

    if not items:
        # Fallback: try the web search URL
        items = fetch_video_info(search_url)

    found = []
    for info in items:
        vid_id = info.get("id", "")
        if vid_id in existing_ids:
            continue
        if passes_threshold(info):
            record = build_post_record(info, "keyword", keyword)
            found.append(record)
            existing_ids.add(vid_id)
            print(
                Fore.GREEN
                + f"    [+] VIRAL: {record['title'][:60]} | "
                + Fore.WHITE
                + f"{record['view_count']:,} views / {record['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral posts found for '{keyword}'.")
    return found


def scout_account(account, existing_ids):
    """Fetch recent videos from a TikTok account and collect viral hits."""
    print(Fore.MAGENTA + f"  [Account] Scanning @{account} ...")

    url = f"https://www.tiktok.com/@{account}"
    items = fetch_video_info(url)

    found = []
    for info in items:
        vid_id = info.get("id", "")
        if vid_id in existing_ids:
            continue
        if passes_threshold(info):
            record = build_post_record(info, "account", account)
            found.append(record)
            existing_ids.add(vid_id)
            print(
                Fore.GREEN
                + f"    [+] VIRAL: {record['title'][:60]} | "
                + Fore.WHITE
                + f"{record['view_count']:,} views / {record['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral posts found for @{account}.")
    return found


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()
    DATA_DIR.mkdir(exist_ok=True)

    existing_posts = load_existing_posts()
    existing_ids = {p["id"] for p in existing_posts}

    print(Fore.CYAN + f"[INFO] Loaded {len(existing_posts)} previously scouted posts.\n")

    new_posts = []

    # 1. Scout by keyword
    print(Fore.CYAN + Style.BRIGHT + ">>> Phase 1: Keyword Search")
    print(Fore.CYAN + "-" * 40)
    for keyword in NICHE_KEYWORDS:
        hits = scout_by_keyword(keyword, existing_ids)
        new_posts.extend(hits)
    print()

    # 2. Scout target accounts
    print(Fore.CYAN + Style.BRIGHT + ">>> Phase 2: Account Monitoring")
    print(Fore.CYAN + "-" * 40)
    for account in TARGET_ACCOUNTS:
        hits = scout_account(account, existing_ids)
        new_posts.extend(hits)
    print()

    # 3. Save results
    all_posts = existing_posts + new_posts
    save_posts(all_posts)

    # 4. Summary
    print(Fore.CYAN + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  SCOUT COMPLETE")
    print(Fore.CYAN + "=" * 60)
    print(Fore.GREEN + f"  New viral posts found : {len(new_posts)}")
    print(Fore.WHITE + f"  Total posts on record : {len(all_posts)}")
    print(Fore.WHITE + f"  Results saved to      : {OUTPUT_FILE}")
    print(Fore.CYAN + "=" * 60)

    return new_posts


if __name__ == "__main__":
    run()
