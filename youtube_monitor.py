"""
youtube_monitor.py - RichLogic Automation
Watches YouTube channels for new uploads and alerts when a video
crosses 50k views within the first 48 hours.

Usage:
    python youtube_monitor.py
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR   = Path("data")
STATE_FILE = DATA_DIR / "youtube_monitor_state.json"

TARGET_CHANNELS = [
    c.strip()
    for c in os.getenv(
        "YOUTUBE_TARGET_CHANNELS",
        "vpmotion69,ThinkingTitans,theRiseclubco,Wealthtrion,Groomforwealth",
    ).split(",")
    if c.strip()
]

# Alert when a new video hits this many views within 48 hours
VIRAL_VIEWS_THRESHOLD = int(os.getenv("YOUTUBE_VIRAL_VIEWS", "50000"))
VIRAL_WINDOW_HOURS    = 48
VIDEOS_PER_CHANNEL    = 10


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  RichLogic Automation — YOUTUBE MONITOR")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Watching   : {', '.join('@' + c for c in TARGET_CHANNELS)}")
    print(Fore.WHITE + f"  Alert at   : {VIRAL_VIEWS_THRESHOLD:,} views within {VIRAL_WINDOW_HOURS}h")
    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print()


def load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {ch: {"known_ids": [], "last_checked": None, "alerts": []} for ch in TARGET_CHANNELS}


def save_state(state):
    DATA_DIR.mkdir(exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def fetch_channel_videos(channel_handle):
    """Fetch recent video stubs from a YouTube channel via yt-dlp flat playlist."""
    url = f"https://www.youtube.com/@{channel_handle}/videos"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json",
        "--no-download",
        "--flat-playlist",
        "--no-warnings",
        "--playlist-end", str(VIDEOS_PER_CHANNEL),
        url,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        print(Fore.RED + f"  [!] Timed out fetching @{channel_handle}.")
        return []
    except Exception as e:
        print(Fore.RED + f"  [!] Error fetching @{channel_handle}: {e}")
        return []

    items = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return items


def fetch_video_detail(video_id):
    """Fetch full metadata for a single YouTube video."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json",
        "--no-download",
        "--no-playlist",
        "--no-warnings",
        url,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    except Exception:
        return None

    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            pass
    return None


def parse_upload_date(info):
    """Return a UTC datetime from yt-dlp upload_date (YYYYMMDD) or None."""
    raw = info.get("upload_date") or info.get("upload_timestamp")
    if not raw:
        return None
    if isinstance(raw, (int, float)):
        return datetime.fromtimestamp(raw, tz=timezone.utc)
    try:
        return datetime.strptime(str(raw), "%Y%m%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def within_viral_window(info):
    """Return True if the video was uploaded within the last VIRAL_WINDOW_HOURS."""
    upload_dt = parse_upload_date(info)
    if upload_dt is None:
        return True  # unknown — treat as eligible
    cutoff = datetime.now(tz=timezone.utc) - timedelta(hours=VIRAL_WINDOW_HOURS)
    return upload_dt >= cutoff


def format_alert(info, channel, reason):
    return {
        "platform":   "youtube",
        "channel":    channel,
        "video_id":   info.get("id", ""),
        "title":      info.get("title", ""),
        "url":        info.get("webpage_url") or f"https://www.youtube.com/watch?v={info.get('id','')}",
        "view_count": info.get("view_count") or 0,
        "like_count": info.get("like_count") or 0,
        "upload_date": info.get("upload_date", ""),
        "reason":     reason,
        "alerted_at": datetime.utcnow().isoformat() + "Z",
    }


def print_alert(alert):
    print(Fore.RED + Style.BRIGHT + "\n  *** YOUTUBE VIRAL ALERT ***")
    print(Fore.YELLOW + f"  Channel  : @{alert['channel']}")
    print(Fore.WHITE  + f"  Title    : {alert['title'][:60]}")
    print(Fore.WHITE  + f"  URL      : {alert['url']}")
    print(Fore.GREEN  + f"  Views    : {alert['view_count']:,}")
    print(Fore.CYAN   + f"  Reason   : {alert['reason']}")


# ── Monitor logic ─────────────────────────────────────────────────────────────

def check_channel(channel, ch_state):
    print(Fore.MAGENTA + f"  Checking @{channel} ...")
    stubs = fetch_channel_videos(channel)

    if not stubs:
        print(Fore.WHITE + "    No videos retrieved.")
        return []

    known_ids   = set(ch_state.get("known_ids", []))
    alerted_ids = {a["video_id"] for a in ch_state.get("alerts", [])}
    new_alerts  = []
    new_ids     = []

    for stub in stubs:
        vid_id = stub.get("id", "")
        if not vid_id:
            continue

        is_new = vid_id not in known_ids
        new_ids.append(vid_id)

        if is_new:
            print(Fore.WHITE + f"    [NEW] {(stub.get('title') or vid_id)[:55]}")
            # Fetch full detail to get view count
            info = fetch_video_detail(vid_id) or stub
            views = info.get("view_count") or 0

            if views >= VIRAL_VIEWS_THRESHOLD and within_viral_window(info):
                if vid_id not in alerted_ids:
                    alert = format_alert(info, channel, f"New video already at {views:,} views")
                    new_alerts.append(alert)
                    alerted_ids.add(vid_id)
                    print_alert(alert)
        else:
            # Re-check known videos that are still within the window
            info = fetch_video_detail(vid_id) or stub
            views = info.get("view_count") or 0
            if views >= VIRAL_VIEWS_THRESHOLD and within_viral_window(info):
                if vid_id not in alerted_ids:
                    alert = format_alert(info, channel, f"Video hit {views:,} views within {VIRAL_WINDOW_HOURS}h")
                    new_alerts.append(alert)
                    alerted_ids.add(vid_id)
                    print_alert(alert)

    # Update state
    all_known = list(known_ids | set(new_ids))
    ch_state["known_ids"]    = all_known[-500:]
    ch_state["last_checked"] = datetime.utcnow().isoformat() + "Z"
    ch_state.setdefault("alerts", []).extend(new_alerts)
    ch_state["alerts"] = ch_state["alerts"][-100:]

    if not any(vid_id not in known_ids for vid_id in [s.get("id","") for s in stubs]):
        print(Fore.WHITE + "    No new uploads since last check.")

    return new_alerts


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()

    state = load_state()
    for ch in TARGET_CHANNELS:
        if ch not in state:
            state[ch] = {"known_ids": [], "last_checked": None, "alerts": []}

    all_alerts = []
    for ch in TARGET_CHANNELS:
        alerts = check_channel(ch, state[ch])
        all_alerts.extend(alerts)
        print()

    save_state(state)

    print(Fore.RED + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  YOUTUBE MONITOR COMPLETE")
    print(Fore.RED + Style.BRIGHT + "=" * 60)

    if all_alerts:
        print(Fore.RED + Style.BRIGHT + f"  !!! {len(all_alerts)} YOUTUBE ALERT(S) !!!")
        for a in all_alerts:
            print(Fore.YELLOW + f"  @{a['channel']} | {a['view_count']:,} views | {a['title'][:40]}")
    else:
        print(Fore.GREEN + "  No new viral alerts this check.")

    print(Fore.WHITE + f"  State saved to: {STATE_FILE}")
    print(Fore.RED + Style.BRIGHT + "=" * 60)

    return all_alerts


if __name__ == "__main__":
    run()
