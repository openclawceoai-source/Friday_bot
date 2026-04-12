"""
instagram_scout.py - RichLogic Automation
Scouts Instagram accounts and trending hashtags for viral finance/motivation content.
Uses yt-dlp for downloading public Instagram content.

Usage:
    python instagram_scout.py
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
OUTPUT_FILE = DATA_DIR / "instagram_viral.json"

TARGET_ACCOUNTS = [
    a.strip()
    for a in os.getenv(
        "INSTAGRAM_TARGET_ACCOUNTS",
        "wealthvisual,zackdfilms,entrepreneursarchived,founded,energise,decoded_diary",
    ).split(",")
    if a.strip()
]

TRENDING_HASHTAGS = [
    "wealthmindset",
    "financialfreedom",
    "successmindset",
    "motivation",
    "entrepreneurlife",
    "passiveincome",
    "richlife",
    "moneyhabits",
]

MIN_VIEWS = int(os.getenv("MIN_VIEWS", "50000"))
MIN_LIKES = int(os.getenv("MIN_LIKES", "1000"))

MAX_RESULTS_PER_SOURCE = 12


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  RichLogic Automation — INSTAGRAM SCOUT")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Accounts  : {', '.join('@' + a for a in TARGET_ACCOUNTS)}")
    print(Fore.WHITE + f"  Hashtags  : {len(TRENDING_HASHTAGS)} trending tags")
    print(Fore.WHITE + f"  Min views : {MIN_VIEWS:,}   Min likes: {MIN_LIKES:,}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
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


def fetch_info(url, flat=True, limit=None):
    """Run yt-dlp --dump-json and return list of info dicts."""
    args = [
        "--dump-json",
        "--no-download",
        "--no-warnings",
    ]
    if flat:
        args.append("--flat-playlist")
    if limit:
        args += ["--playlist-end", str(limit)]
    args.append(url)

    stdout, stderr = run_yt_dlp(args)

    # Instagram often requires cookies or login; surface a clear warning
    if "login" in stderr.lower() or "private" in stderr.lower():
        print(Fore.YELLOW + "  [!] Instagram requires login for this content (private/restricted).")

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
    # Instagram posts may have likes but no view_count for photos
    return (views >= MIN_VIEWS or likes >= MIN_LIKES)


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
        "thumbnail":     info.get("thumbnail", ""),
        "platform":      "instagram",
        "source_type":   source_type,
        "source_name":   source_name,
        "scouted_at":    datetime.utcnow().isoformat() + "Z",
        "downloaded":    False,
    }


# ── Scout tasks ──────────────────────────────────────────────────────────────

def scout_account(account, existing_ids):
    """Scrape recent posts from an Instagram account using yt-dlp."""
    print(Fore.YELLOW + f"  [Account] @{account} ...")
    url = f"https://www.instagram.com/{account}/"
    items = fetch_info(url, flat=True, limit=MAX_RESULTS_PER_SOURCE)

    found = []
    for stub in items:
        post_id = stub.get("id", "")
        if not post_id or post_id in existing_ids:
            continue

        # Try to get full metadata for each post
        post_url = stub.get("url") or stub.get("webpage_url") or ""
        if not post_url and post_id:
            post_url = f"https://www.instagram.com/p/{post_id}/"

        if post_url:
            details = fetch_info(post_url, flat=False)
            info = details[0] if details else stub
        else:
            info = stub

        if passes_threshold(info):
            rec = build_record(info, "account", account)
            found.append(rec)
            existing_ids.add(post_id)
            print(
                Fore.GREEN + f"    [+] {(rec['title'] or rec['description'][:40])[:55]} | "
                + Fore.WHITE + f"{rec['view_count']:,} views / {rec['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral posts from @{account}.")
    return found


def scout_hashtag(hashtag, existing_ids):
    """Scrape posts from a hashtag page via yt-dlp."""
    print(Fore.CYAN + f"  [Hashtag] #{hashtag} ...")
    url = f"https://www.instagram.com/explore/tags/{hashtag}/"
    items = fetch_info(url, flat=True, limit=MAX_RESULTS_PER_SOURCE)

    found = []
    for stub in items:
        post_id = stub.get("id", "")
        if not post_id or post_id in existing_ids:
            continue

        post_url = stub.get("url") or stub.get("webpage_url") or ""
        if not post_url and post_id:
            post_url = f"https://www.instagram.com/p/{post_id}/"

        if post_url:
            details = fetch_info(post_url, flat=False)
            info = details[0] if details else stub
        else:
            info = stub

        if passes_threshold(info):
            rec = build_record(info, "hashtag", hashtag)
            found.append(rec)
            existing_ids.add(post_id)
            print(
                Fore.GREEN + f"    [+] {(rec['title'] or rec['description'][:40])[:55]} | "
                + Fore.WHITE + f"{rec['view_count']:,} views / {rec['like_count']:,} likes"
            )

    if not found:
        print(Fore.WHITE + f"    No new viral posts for #{hashtag}.")
    return found


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()
    DATA_DIR.mkdir(exist_ok=True)

    existing = load_existing()
    existing_ids = {p["id"] for p in existing}
    print(Fore.CYAN + f"[INFO] Loaded {len(existing)} previously scouted Instagram posts.\n")

    new_posts = []

    # Phase 1 — account scan
    print(Fore.MAGENTA + Style.BRIGHT + ">>> Phase 1: Instagram Account Scan")
    print(Fore.MAGENTA + "-" * 40)
    for account in TARGET_ACCOUNTS:
        hits = scout_account(account, existing_ids)
        new_posts.extend(hits)
    print()

    # Phase 2 — hashtag scan
    print(Fore.MAGENTA + Style.BRIGHT + ">>> Phase 2: Trending Hashtag Scan")
    print(Fore.MAGENTA + "-" * 40)
    for tag in TRENDING_HASHTAGS:
        hits = scout_hashtag(tag, existing_ids)
        new_posts.extend(hits)
    print()

    all_posts = existing + new_posts
    save_results(all_posts)

    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  INSTAGRAM SCOUT COMPLETE")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.GREEN + f"  New viral posts found : {len(new_posts)}")
    print(Fore.WHITE + f"  Total on record       : {len(all_posts)}")
    print(Fore.WHITE + f"  Saved to              : {OUTPUT_FILE}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)

    return new_posts


if __name__ == "__main__":
    run()
