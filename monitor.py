"""
monitor.py - RichLogic Automation
Monitors competitor TikTok accounts for new posts and viral breakouts.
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

DATA_DIR = Path("data")
STATE_FILE = DATA_DIR / "monitor_state.json"

TARGET_ACCOUNTS = [
    a.strip()
    for a in os.getenv("TARGET_ACCOUNTS", "filmxhistory,zackdfilms92,dr_jj10022").split(",")
    if a.strip()
]

MIN_VIEWS = int(os.getenv("MIN_VIEWS", "100000"))
MIN_LIKES = int(os.getenv("MIN_LIKES", "10000"))

# How many recent videos to check per account each run
VIDEOS_PER_ACCOUNT = 10


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RichLogic Automation — MONITOR AGENT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Watching accounts: {', '.join('@' + a for a in TARGET_ACCOUNTS)}")
    print(Fore.WHITE + f"  Viral threshold  : {MIN_VIEWS:,} views / {MIN_LIKES:,} likes")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print()


def load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    # Default state: empty history per account
    return {account: {"known_ids": [], "last_checked": None, "alerts": []} for account in TARGET_ACCOUNTS}


def save_state(state):
    DATA_DIR.mkdir(exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def fetch_account_videos(account):
    """
    Use yt-dlp to list recent videos from a TikTok account.
    Returns a list of info dicts.
    """
    url = f"https://www.tiktok.com/@{account}"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json",
        "--no-download",
        "--flat-playlist",
        "--no-warnings",
        "--playlist-end", str(VIDEOS_PER_ACCOUNT),
        url,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        print(Fore.RED + f"  [!] Timed out fetching @{account}.")
        return []
    except Exception as e:
        print(Fore.RED + f"  [!] Error fetching @{account}: {e}")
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


def is_viral(info):
    views = info.get("view_count") or 0
    likes = info.get("like_count") or 0
    return views >= MIN_VIEWS or likes >= MIN_LIKES


def format_alert(info, account, reason):
    return {
        "account": account,
        "video_id": info.get("id", ""),
        "title": info.get("title", ""),
        "url": info.get("webpage_url") or info.get("url", ""),
        "view_count": info.get("view_count") or 0,
        "like_count": info.get("like_count") or 0,
        "reason": reason,
        "alerted_at": datetime.utcnow().isoformat() + "Z",
    }


def print_alert(alert):
    print(Fore.RED + Style.BRIGHT + "\n  *** VIRAL ALERT ***")
    print(Fore.YELLOW + f"  Account  : @{alert['account']}")
    print(Fore.WHITE  + f"  Title    : {alert['title'][:60]}")
    print(Fore.WHITE  + f"  URL      : {alert['url']}")
    print(Fore.GREEN  + f"  Views    : {alert['view_count']:,}")
    print(Fore.GREEN  + f"  Likes    : {alert['like_count']:,}")
    print(Fore.CYAN   + f"  Reason   : {alert['reason']}")


# ── Monitor logic ─────────────────────────────────────────────────────────────

def check_account(account, account_state):
    """
    Check a single account for new posts or newly viral posts.
    Returns list of new alert dicts.
    """
    print(Fore.MAGENTA + f"  Checking @{account} ...")

    known_ids = set(account_state.get("known_ids", []))
    videos = fetch_account_videos(account)

    if not videos:
        print(Fore.WHITE + f"    Could not retrieve videos (TikTok may have blocked the request).")
        return []

    new_alerts = []
    new_ids_found = []

    for info in videos:
        vid_id = info.get("id", "")
        if not vid_id:
            continue

        if vid_id not in known_ids:
            # Brand-new post
            new_ids_found.append(vid_id)
            views = info.get("view_count") or 0
            likes = info.get("like_count") or 0
            print(
                Fore.WHITE
                + f"    [NEW] {(info.get('title') or vid_id)[:50]}"
                + f" | {views:,} views / {likes:,} likes"
            )

            if is_viral(info):
                alert = format_alert(info, account, "New post already viral")
                new_alerts.append(alert)
                print_alert(alert)
        else:
            # Known post — check if it has crossed the viral threshold
            views = info.get("view_count") or 0
            likes = info.get("like_count") or 0
            if is_viral(info):
                # Only alert once per video (check existing alerts)
                already_alerted = any(
                    a.get("video_id") == vid_id
                    for a in account_state.get("alerts", [])
                )
                if not already_alerted:
                    alert = format_alert(info, account, "Existing post crossed viral threshold")
                    new_alerts.append(alert)
                    print_alert(alert)

    if not new_ids_found:
        print(Fore.WHITE + "    No new posts since last check.")

    # Update state
    all_known = list(known_ids | set(new_ids_found))
    # Keep list from growing unbounded — keep the 500 most recent
    account_state["known_ids"] = all_known[-500:]
    account_state["last_checked"] = datetime.utcnow().isoformat() + "Z"
    account_state.setdefault("alerts", []).extend(new_alerts)
    # Keep only the last 100 alerts per account
    account_state["alerts"] = account_state["alerts"][-100:]

    return new_alerts


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()

    state = load_state()
    # Ensure all target accounts are in state
    for account in TARGET_ACCOUNTS:
        if account not in state:
            state[account] = {"known_ids": [], "last_checked": None, "alerts": []}

    all_alerts = []

    for account in TARGET_ACCOUNTS:
        alerts = check_account(account, state[account])
        all_alerts.extend(alerts)
        print()

    save_state(state)

    # Summary
    print(Fore.CYAN + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  MONITOR COMPLETE")
    print(Fore.CYAN + "=" * 60)

    if all_alerts:
        print(Fore.RED + Style.BRIGHT + f"  !!! {len(all_alerts)} VIRAL ALERT(S) DETECTED !!!")
        for a in all_alerts:
            print(
                Fore.YELLOW
                + f"  @{a['account']} | {a['view_count']:,} views | {a['title'][:40]}"
            )
    else:
        print(Fore.GREEN + "  No new viral alerts this check.")

    print(Fore.WHITE + f"  State saved to: {STATE_FILE}")
    print(Fore.CYAN + "=" * 60)

    return all_alerts


if __name__ == "__main__":
    run()
