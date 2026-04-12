"""
clip_sourcer.py - RichLogic Automation
Downloads famous speech clips and relevant b-roll from YouTube using yt-dlp.
Maintains a local clips library for use in viral video composition.

Usage:
    python clip_sourcer.py                         # download default sources
    python clip_sourcer.py --query "kobe mindset"  # search for specific clips
    python clip_sourcer.py --list                  # list clips library
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from colorama import init, Fore, Style

init(autoreset=True)

CLIPS_DIR = Path("videos") / "clips"
LIBRARY_PATH = Path("data") / "clips_library.json"

# Famous speech / motivation sources to seed the library
DEFAULT_SOURCES = [
    {
        "query": "Jim Rohn wealth philosophy speech",
        "tags": ["motivation", "wealth", "philosophy", "mindset"],
        "max_duration": 60,
    },
    {
        "query": "Les Brown motivation speech",
        "tags": ["motivation", "success", "inspiration"],
        "max_duration": 60,
    },
    {
        "query": "Steve Jobs stay hungry stay foolish speech",
        "tags": ["success", "innovation", "mindset", "entrepreneur"],
        "max_duration": 60,
    },
    {
        "query": "Kobe Bryant mindset interview",
        "tags": ["mindset", "success", "sports", "motivation"],
        "max_duration": 60,
    },
    {
        "query": "Wolf of Wall Street money scene",
        "tags": ["wealth", "money", "motivation", "finance"],
        "max_duration": 60,
    },
    {
        "query": "Jordan Belfort motivation speech",
        "tags": ["wealth", "sales", "motivation", "success"],
        "max_duration": 60,
    },
    {
        "query": "Denzel Washington commencement speech motivation",
        "tags": ["motivation", "success", "inspiration", "mindset"],
        "max_duration": 60,
    },
    {
        "query": "Will Smith success motivation speech",
        "tags": ["success", "motivation", "inspiration"],
        "max_duration": 60,
    },
]


def _ensure_dirs():
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    LIBRARY_PATH.parent.mkdir(parents=True, exist_ok=True)


def _load_library() -> list:
    if LIBRARY_PATH.exists():
        try:
            with open(LIBRARY_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save_library(library: list):
    LIBRARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LIBRARY_PATH, "w", encoding="utf-8") as f:
        json.dump(library, f, indent=2, ensure_ascii=False)


def _check_yt_dlp() -> bool:
    try:
        result = subprocess.run(
            ["yt-dlp", "--version"],
            capture_output=True, text=True, timeout=10
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _get_video_duration(path: Path) -> float:
    """Use ffprobe to get video duration in seconds."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", str(path)
            ],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            info = json.loads(result.stdout)
            return float(info.get("format", {}).get("duration", 0))
    except Exception:
        pass
    return 0.0


def download_clip(
    query: str,
    tags: list,
    max_duration: int = 60,
    output_dir: Path = None,
) -> dict | None:
    """
    Search YouTube for `query` and download the first result under max_duration.
    Returns a clip dict or None on failure.
    """
    if output_dir is None:
        output_dir = CLIPS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    if not _check_yt_dlp():
        print(Fore.RED + "[CLIP] yt-dlp not found. Install with: pip install yt-dlp")
        return None

    # Create a safe filename from the query
    safe_name = "".join(c if c.isalnum() or c in " _" else "_" for c in query)[:40]
    safe_name = safe_name.strip().replace(" ", "_").lower()
    out_template = str(output_dir / f"{safe_name}.%(ext)s")

    print(Fore.CYAN + f"  [CLIP] Searching: {query}")

    cmd = [
        "yt-dlp",
        f"ytsearch1:{query}",          # grab the first result
        "--match-filter", f"duration <= {max_duration}",
        "--format", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
        "--merge-output-format", "mp4",
        "--output", out_template,
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        "--socket-timeout", "30",
        "--retries", "3",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            # Try simpler format fallback
            cmd_fallback = [
                "yt-dlp",
                f"ytsearch1:{query}",
                "--match-filter", f"duration <= {max_duration}",
                "--format", "best[height<=480]/best",
                "--output", out_template,
                "--no-playlist",
                "--quiet",
                "--no-warnings",
                "--socket-timeout", "30",
                "--retries", "2",
            ]
            result = subprocess.run(cmd_fallback, capture_output=True, text=True, timeout=120)

        # Find the downloaded file
        matches = list(output_dir.glob(f"{safe_name}.*"))
        if not matches:
            print(Fore.YELLOW + f"  [CLIP] No file found for: {query}")
            return None

        clip_path = max(matches, key=lambda p: p.stat().st_size)
        duration = _get_video_duration(clip_path)

        clip_entry = {
            "path": str(clip_path),
            "query": query,
            "tags": tags,
            "duration": round(duration, 1),
            "source": "youtube",
            "downloaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        print(Fore.GREEN + f"  [OK] Downloaded: {clip_path.name} ({duration:.0f}s)")
        return clip_entry

    except subprocess.TimeoutExpired:
        print(Fore.YELLOW + f"  [CLIP] Download timed out: {query}")
        return None
    except Exception as e:
        print(Fore.YELLOW + f"  [CLIP] Download error for '{query}': {e}")
        return None


def trim_clip(clip_path: str, start: float, end: float, output_path: str = None) -> str | None:
    """
    Trim a video clip to [start, end] seconds using ffmpeg.
    Returns path to trimmed file or None on failure.
    """
    input_path = Path(clip_path)
    if not input_path.exists():
        print(Fore.RED + f"[CLIP] File not found: {clip_path}")
        return None

    if output_path is None:
        stem = input_path.stem
        output_path = str(input_path.parent / f"{stem}_trim_{int(start)}_{int(end)}.mp4")

    duration = end - start
    if duration <= 0:
        print(Fore.RED + f"[CLIP] Invalid trim range: {start}-{end}")
        return None

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-i", str(input_path),
        "-t", str(duration),
        "-c", "copy",
        "-avoid_negative_ts", "make_zero",
        output_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0 and Path(output_path).exists():
            print(Fore.GREEN + f"  [OK] Trimmed: {Path(output_path).name}")
            return output_path
        else:
            print(Fore.YELLOW + f"  [CLIP] Trim failed: {result.stderr[:200]}")
            return None
    except Exception as e:
        print(Fore.YELLOW + f"  [CLIP] Trim error: {e}")
        return None


def search_clips(tags: list, library: list = None) -> list:
    """
    Find clips from the library that match any of the given tags.
    Returns list of clip dicts sorted by tag match count, best first.
    """
    if library is None:
        library = _load_library()

    tags_lower = [t.lower() for t in tags]
    scored = []

    for clip in library:
        # Only include clips whose files still exist
        if not Path(clip.get("path", "")).exists():
            continue

        clip_tags = [t.lower() for t in clip.get("tags", [])]
        score = sum(1 for t in tags_lower if t in clip_tags)
        if score > 0:
            scored.append((score, clip))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [clip for _, clip in scored]


def download_all_sources(force: bool = False) -> list:
    """
    Download all DEFAULT_SOURCES that aren't already in the library.
    Returns updated library.
    """
    _ensure_dirs()
    library = _load_library()

    print(Fore.YELLOW + Style.BRIGHT + "\n" + "═" * 50)
    print(Fore.YELLOW + Style.BRIGHT + "  CLIP SOURCER  –  Downloading famous clips")
    print(Fore.YELLOW + Style.BRIGHT + "═" * 50)

    existing_queries = {c.get("query") for c in library}
    new_clips = []

    for source in DEFAULT_SOURCES:
        query = source["query"]

        if not force and query in existing_queries:
            print(Fore.WHITE + f"  [SKIP] Already have: {query[:50]}")
            continue

        # Remove stale entry if forcing
        if force:
            library = [c for c in library if c.get("query") != query]

        clip = download_clip(
            query=query,
            tags=source["tags"],
            max_duration=source["max_duration"],
        )

        if clip:
            library.append(clip)
            new_clips.append(clip)
            _save_library(library)

        # Brief pause to avoid rate limiting
        time.sleep(2)

    print(Fore.GREEN + Style.BRIGHT + f"\n[OK] Library: {len(library)} clips total ({len(new_clips)} new)")
    return library


def add_clip(query: str, tags: list, max_duration: int = 60) -> dict | None:
    """Download a single clip and add it to the library."""
    _ensure_dirs()
    library = _load_library()

    clip = download_clip(query=query, tags=tags, max_duration=max_duration)
    if clip:
        # Replace existing entry with same query
        library = [c for c in library if c.get("query") != query]
        library.append(clip)
        _save_library(library)
        print(Fore.GREEN + f"[OK] Added clip to library: {clip['path']}")
    return clip


def list_library():
    """Print all clips in the library."""
    library = _load_library()
    if not library:
        print(Fore.YELLOW + "[CLIP] Library is empty. Run: python clip_sourcer.py")
        return

    print(Fore.YELLOW + Style.BRIGHT + f"\n{'─'*60}")
    print(Fore.YELLOW + Style.BRIGHT + f"  CLIPS LIBRARY  ({len(library)} clips)")
    print(Fore.YELLOW + Style.BRIGHT + f"{'─'*60}")

    for i, clip in enumerate(library, 1):
        exists = Path(clip.get("path", "")).exists()
        status = Fore.GREEN + "[OK]" if exists else Fore.RED + "[MISSING]"
        tags_str = ", ".join(clip.get("tags", []))
        print(f"  {i:2}. {status}{Fore.WHITE} {clip.get('query', '')[:45]:<45} "
              f"{clip.get('duration', 0):5.0f}s  [{tags_str}]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic Clip Sourcer")
    parser.add_argument("--query", type=str, default=None,
                        help="Search and download a specific clip")
    parser.add_argument("--tags", type=str, default="motivation",
                        help="Comma-separated tags for the clip (used with --query)")
    parser.add_argument("--list", action="store_true",
                        help="List the clips library")
    parser.add_argument("--force", action="store_true",
                        help="Re-download clips even if already in library")
    args = parser.parse_args()

    if args.list:
        list_library()
    elif args.query:
        tags = [t.strip() for t in args.tags.split(",")]
        add_clip(query=args.query, tags=tags)
    else:
        download_all_sources(force=args.force)
