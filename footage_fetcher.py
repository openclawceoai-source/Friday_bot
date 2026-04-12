"""
footage_fetcher.py - RichLogic Automation
Downloads stock video clips from Pexels API (free, 200 req/hour).

Requires: PEXELS_API_KEY in .env
"""

import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

PEXELS_VIDEO_SEARCH_URL = "https://api.pexels.com/videos/search"

# Topic -> search keywords mapping for better Pexels results
TOPIC_KEYWORDS = {
    "history": "ancient history civilization",
    "mindset": "success businessman motivation",
    "millionaire": "luxury lifestyle success wealth",
    "success story": "entrepreneur success achievement",
    "financial": "money finance investment",
    "psychological": "mind brain thinking meditation",
    "money": "money cash wealth finance",
    "default": "cinematic landscape nature",
}


def _get_api_key() -> str:
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key:
        print(Fore.YELLOW + "  [FOOTAGE] PEXELS_API_KEY not set — will use solid color background")
    return key


def _topic_to_query(topic: str) -> str:
    """Convert script topic to Pexels search query."""
    topic_lower = topic.lower()
    for keyword, query in TOPIC_KEYWORDS.items():
        if keyword in topic_lower:
            return query
    return TOPIC_KEYWORDS["default"]


def _download_clip(url: str, dest: Path, idx: int) -> bool:
    """Download a single video clip from URL."""
    try:
        print(Fore.WHITE + f"  [FOOTAGE] Downloading clip {idx+1}...")
        resp = requests.get(url, stream=True, timeout=60)
        resp.raise_for_status()

        total = int(resp.headers.get("content-length", 0))
        downloaded = 0

        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 64):
                f.write(chunk)
                downloaded += len(chunk)

        size_mb = dest.stat().st_size / (1024 * 1024)
        print(Fore.GREEN + f"  [FOOTAGE] Saved: {dest.name} ({size_mb:.1f}MB)")
        return True

    except Exception as e:
        print(Fore.RED + f"  [FOOTAGE] Download failed: {e}")
        if dest.exists():
            dest.unlink()
        return False


def _pick_best_video_file(video_files: list) -> str | None:
    """
    Pick the best video file for portrait (vertical) TikTok/Reels content.
    Prefers portrait (h > w) HD clips; falls back to any available resolution.
    """
    portrait_hd = []   # vertical AND high-res
    portrait_any = []  # vertical any resolution
    landscape_hd = []  # horizontal HD (last resort)
    fallback = []

    for vf in video_files:
        w = vf.get("width", 0)
        h = vf.get("height", 0)
        link = vf.get("link", "")

        if not link:
            continue

        pixels = w * h
        if h > w:  # portrait
            if h >= 1280:
                portrait_hd.append((pixels, link))
            else:
                portrait_any.append((pixels, link))
        elif w >= 1280:
            landscape_hd.append((pixels, link))
        else:
            fallback.append((pixels, link))

    for bucket in (portrait_hd, portrait_any, landscape_hd, fallback):
        if bucket:
            bucket.sort(key=lambda x: x[0], reverse=True)
            return bucket[0][1]

    return None


def fetch_footage(query: str = None, topic: str = None, count: int = 4) -> list:
    """
    Download stock video clips from Pexels.

    Args:
        query:  Direct Pexels search query
        topic:  Script topic (auto-converted to query)
        count:  Number of clips to download (3-5)

    Returns:
        List of local file paths (strings), may be empty if API fails.
    """
    api_key = _get_api_key()
    if not api_key:
        return []

    if not query:
        query = _topic_to_query(topic or "")

    count = max(2, min(count, 6))

    footage_dir = Path("videos") / "footage"
    footage_dir.mkdir(parents=True, exist_ok=True)

    print(Fore.CYAN + Style.BRIGHT + "\n[FOOTAGE FETCHER] Searching Pexels...")
    print(Fore.WHITE + f"  Query: \"{query}\" | Clips: {count}")

    headers = {"Authorization": api_key}
    params = {
        "query": query,
        "per_page": count + 4,  # fetch extras in case some fail
        "page": 1,
        "orientation": "portrait",
        "size": "medium",
    }

    try:
        resp = requests.get(PEXELS_VIDEO_SEARCH_URL, headers=headers, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.HTTPError as e:
        print(Fore.RED + f"  [FOOTAGE] Pexels API error: {e}")
        return []
    except Exception as e:
        print(Fore.RED + f"  [FOOTAGE] Request failed: {e}")
        return []

    videos = data.get("videos", [])
    if not videos:
        print(Fore.YELLOW + f"  [FOOTAGE] No results for query: {query}")
        return []

    print(Fore.WHITE + f"  [FOOTAGE] Found {len(videos)} results, downloading {count}...")

    downloaded_paths = []
    ts = int(time.time())

    for i, video in enumerate(videos):
        if len(downloaded_paths) >= count:
            break

        video_files = video.get("video_files", [])
        url = _pick_best_video_file(video_files)

        if not url:
            continue

        video_id = video.get("id", f"vid_{i}")
        dest = footage_dir / f"{ts}_{i}_{video_id}.mp4"

        if dest.exists() and dest.stat().st_size > 100_000:
            print(Fore.CYAN + f"  [FOOTAGE] Reusing cached: {dest.name}")
            downloaded_paths.append(str(dest))
            continue

        success = _download_clip(url, dest, len(downloaded_paths))
        if success:
            downloaded_paths.append(str(dest))

        # Small delay to be polite to Pexels API
        time.sleep(0.3)

    print(Fore.GREEN + f"  [OK] Downloaded {len(downloaded_paths)} clips")
    return downloaded_paths


def run(topic: str = None, count: int = 4) -> list:
    """Entry point for use by other modules."""
    return fetch_footage(topic=topic, count=count)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="RichLogic Footage Fetcher")
    parser.add_argument("--query", type=str, default=None, help="Pexels search query")
    parser.add_argument("--topic", type=str, default=None, help="Script topic (auto-converted to query)")
    parser.add_argument("--count", type=int, default=4, help="Number of clips to download")
    args = parser.parse_args()

    paths = fetch_footage(query=args.query, topic=args.topic, count=args.count)
    print(Fore.CYAN + f"\nDownloaded {len(paths)} clips:")
    for p in paths:
        print(Fore.WHITE + f"  {p}")
