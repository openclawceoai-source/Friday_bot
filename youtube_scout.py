"""
youtube_scout.py - RichLogic Automation
Scouts YouTube channels and keyword searches for viral finance/motivation content.

Usage:
    python youtube_scout.py
"""

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR    = Path("data")
OUTPUT_FILE = DATA_DIR / "youtube_viral.json"

TARGET_CHANNELS = [
    c.strip()
    for c in os.getenv(
        "YOUTUBE_TARGET_CHANNELS",
        "vpmotion69,ThinkingTitans,theRiseclubco,Wealthtrion,Groomforwealth",
    ).split(",")
    if c.strip()
]

NICHE_KEYWORDS = [
    "financial freedom",
    "how to make money",
    "success mindset",
    "wealth building",
    "passive income",
    "real success stories",
    "motivation 2026",
]

MIN_VIEWS = int(os.getenv("MIN_VIEWS", "100000"))
MIN_LIKES = int(os.getenv("MIN_LIKES", "1000"))

MAX_RESULTS_PER_QUERY = 15   # videos to check per keyword / channel


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  RichLogic Automation — YOUTUBE SCOUT")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Channels : {', '.join('@' + c for c in TARGET_CHANNELS)}")
    print(Fore.WHITE + f"  Keywords : {len(NICHE_KEYWORDS)} queries")
    print(Fore.WHITE + f"  Min views: {MIN_VIEWS:,}   Min likes: {MIN_LIKES:,}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print()


def load_existing():
    if OUTPUT_FILE.exists():
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return []


def save_results(posts):
    DATA_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2, ensure_ascii=False)


def run_yt_dlp(args, timeout=120):
    cmd = [sys.executable, "-m", "yt_dlp"] + args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        print(Fore.RED + "  [!] yt-dlp timed out — skipping.")
        return "", ""
    except FileNotFoundError:
        print(Fore.RED + "  [!] yt-dlp not found. Install requirements first.")
        return "", ""


def fetch_info(url_or_query, flat=True, limit=None):
    """Run yt-dlp --dump-json and return a list of info dicts."""
    args = [
        "--dump-json",
        "--no-download",
        "--flat-playlist",
        "--no-warnings",
        "--no-playlist",
    ]
    if flat:
        args.append("--flat-playlist")
    if limit:
        args += ["--playlist-end", str(limit)]
    args.append(url_or_query)

    stdout, _ = run_yt_dlp(args)
    items = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return items


def passes_threshold(info):
    views = info.get("view_count") or 0
    likes = info.get("like_count") or 0
    return views >= MIN_VIEWS and likes >= MIN_LIKES


def build_record(info, source_type, source_name):
    return {
        "id":            info.get("id", ""),
        "url":           info.get("webpage_url") or info.get("url", ""),
        "title":         info.get("title", ""),
        "description":   (info.get("description") or "")[:500],
        "uploader":      info.get("uploader") or info.get("channel", ""),
        "upload_date":   info.get("upload_date", ""),
        "view_count":    info.get("view_count") or 0,
        "like_count":    info.get("like_count") or 0,
        "comment_count": info.get("comment_count") or 0,
        "duration":      info.get("duration") or 0,
        "hashtags":      info.get("tags") or [],
        "platform":      "youtube",
        "source_type":   source_type,
        "source_name":   source_name,
        "scouted_at":    datetime.utcnow().isoformat() + "Z",
        "downloaded":    False,
    }


# ── Scout tasks ──────────────────────────────────────────────────────────────

def scout_keyword(keyword, existing_ids):
    print(Fore.YELLOW + f"  [Keyword] '{keyword}' ...")
    search_query = f"ytsearch{MAX_RESULTS_PER_QUERY}:{keyword}"
    items = fetch_info(search_query, flat=False)

    found = []
    for info in items:
        vid_id = info.get("id", "")
        if not vid_id or vid_id in existing_ids:
            continue
        if passes_threshold(info):
            rec = build_record(info, "keyword", keyword)
            found.append(rec)
            existing_ids.add(vid_id)
            print(
                Fore.GREEN + f"    [+] {rec['title'][:55]} | "
                + Fore.WHITE + f"{rec['view_count']:,} views / {rec['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral videos for '{keyword}'.")
    return found


def scout_channel(channel_handle, existing_ids):
    print(Fore.MAGENTA + f"  [Channel] @{channel_handle} ...")
    url = f"https://www.youtube.com/@{channel_handle}/videos"
    items = fetch_info(url, flat=True, limit=MAX_RESULTS_PER_QUERY)

    # flat-playlist gives stub entries; fetch full info for each
    full_items = []
    for stub in items[:MAX_RESULTS_PER_QUERY]:
        vid_url = stub.get("url") or stub.get("webpage_url") or ""
        if not vid_url:
            vid_id = stub.get("id", "")
            if vid_id:
                vid_url = f"https://www.youtube.com/watch?v={vid_id}"
        if not vid_url:
            continue
        detail = fetch_info(vid_url, flat=False)
        full_items.extend(detail)

    found = []
    for info in full_items:
        vid_id = info.get("id", "")
        if not vid_id or vid_id in existing_ids:
            continue
        if passes_threshold(info):
            rec = build_record(info, "channel", channel_handle)
            found.append(rec)
            existing_ids.add(vid_id)
            print(
                Fore.GREEN + f"    [+] {rec['title'][:55]} | "
                + Fore.WHITE + f"{rec['view_count']:,} views / {rec['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral videos from @{channel_handle}.")
    return found


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()
    DATA_DIR.mkdir(exist_ok=True)

    existing = load_existing()
    existing_ids = {p["id"] for p in existing}
    print(Fore.CYAN + f"[INFO] Loaded {len(existing)} previously scouted YouTube videos.\n")

    new_posts = []

    # Phase 1 — keyword search
    print(Fore.RED + Style.BRIGHT + ">>> Phase 1: YouTube Keyword Search")
    print(Fore.RED + "-" * 40)
    for kw in NICHE_KEYWORDS:
        hits = scout_keyword(kw, existing_ids)
        new_posts.extend(hits)
    print()

    # Phase 2 — channel scan
    print(Fore.RED + Style.BRIGHT + ">>> Phase 2: YouTube Channel Scan")
    print(Fore.RED + "-" * 40)
    for ch in TARGET_CHANNELS:
        hits = scout_channel(ch, existing_ids)
        new_posts.extend(hits)
    print()

    all_posts = existing + new_posts
    save_results(all_posts)

    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  YOUTUBE SCOUT COMPLETE")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.GREEN  + f"  New viral videos found : {len(new_posts)}")
    print(Fore.WHITE  + f"  Total on record        : {len(all_posts)}")
    print(Fore.WHITE  + f"  Saved to               : {OUTPUT_FILE}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)

    return new_posts


if __name__ == "__main__":
    run()
