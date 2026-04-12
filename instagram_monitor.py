"""
instagram_monitor.py - RichLogic Automation
Watches Instagram accounts for new posts and alerts when they cross the viral threshold.

Usage:
    python instagram_monitor.py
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

DATA_DIR   = Path("data")
STATE_FILE = DATA_DIR / "instagram_monitor_state.json"

TARGET_ACCOUNTS = [
    a.strip()
    for a in os.getenv(
        "INSTAGRAM_TARGET_ACCOUNTS",
        "wealthvisual,zackdfilms,entrepreneursarchived,founded,energise,decoded_diary",
    ).split(",")
    if a.strip()
]

MIN_VIEWS = int(os.getenv("MIN_VIEWS", "50000"))
MIN_LIKES = int(os.getenv("MIN_LIKES", "1000"))

POSTS_PER_ACCOUNT = 12


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  RichLogic Automation — INSTAGRAM MONITOR")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + f"  Watching  : {', '.join('@' + a for a in TARGET_ACCOUNTS)}")
    print(Fore.WHITE + f"  Alert at  : {MIN_VIEWS:,} views or {MIN_LIKES:,} likes")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print()


def load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {a: {"known_ids": [], "last_checked": None, "alerts": []} for a in TARGET_ACCOUNTS}


def save_state(state):
    DATA_DIR.mkdir(exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def fetch_account_posts(account):
    """Use yt-dlp to list recent posts from an Instagram account."""
    url = f"https://www.instagram.com/{account}/"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json",
        "--no-download",
        "--flat-playlist",
        "--no-warnings",
        "--playlist-end", str(POSTS_PER_ACCOUNT),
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


def fetch_post_detail(post_id):
    """Fetch full metadata for a single Instagram post."""
    url = f"https://www.instagram.com/p/{post_id}/"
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
    except (subprocess.TimeoutExpired, Exception):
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


def is_viral(info):
    views = info.get("view_count") or 0
    likes = info.get("like_count") or 0
    return views >= MIN_VIEWS or likes >= MIN_LIKES


def format_alert(info, account, reason):
    return {
        "platform":   "instagram",
        "account":    account,
        "post_id":    info.get("id", ""),
        "title":      (info.get("title") or info.get("description") or "")[:80],
        "url":        info.get("webpage_url") or info.get("url", ""),
        "view_count": info.get("view_count") or 0,
        "like_count": info.get("like_count") or 0,
        "reason":     reason,
        "alerted_at": datetime.utcnow().isoformat() + "Z",
    }


def print_alert(alert):
    print(Fore.MAGENTA + Style.BRIGHT + "\n  *** INSTAGRAM VIRAL ALERT ***")
    print(Fore.YELLOW + f"  Account  : @{alert['account']}")
    print(Fore.WHITE  + f"  Caption  : {alert['title'][:60]}")
    print(Fore.WHITE  + f"  URL      : {alert['url']}")
    print(Fore.GREEN  + f"  Views    : {alert['view_count']:,}")
    print(Fore.GREEN  + f"  Likes    : {alert['like_count']:,}")
    print(Fore.CYAN   + f"  Reason   : {alert['reason']}")


# ── Monitor logic ─────────────────────────────────────────────────────────────

def check_account(account, acct_state):
    print(Fore.MAGENTA + f"  Checking @{account} ...")

    stubs = fetch_account_posts(account)
    if not stubs:
        print(Fore.WHITE + "    No posts retrieved (account may be private or rate-limited).")
        return []

    known_ids   = set(acct_state.get("known_ids", []))
    alerted_ids = {a["post_id"] for a in acct_state.get("alerts", [])}
    new_alerts  = []
    new_ids     = []

    for stub in stubs:
        post_id = stub.get("id", "")
        if not post_id:
            continue

        is_new = post_id not in known_ids
        new_ids.append(post_id)

        if is_new:
            caption = (stub.get("title") or stub.get("description") or post_id)[:55]
            print(Fore.WHITE + f"    [NEW] {caption}")

            info = fetch_post_detail(post_id) or stub

            if is_viral(info) and post_id not in alerted_ids:
                alert = format_alert(info, account, "New post already viral")
                new_alerts.append(alert)
                alerted_ids.add(post_id)
                print_alert(alert)
        else:
            info = fetch_post_detail(post_id) or stub
            if is_viral(info) and post_id not in alerted_ids:
                alert = format_alert(info, account, "Existing post crossed viral threshold")
                new_alerts.append(alert)
                alerted_ids.add(post_id)
                print_alert(alert)

    if not any(s.get("id", "") not in known_ids for s in stubs):
        print(Fore.WHITE + "    No new posts since last check.")

    all_known = list(known_ids | set(new_ids))
    acct_state["known_ids"]    = all_known[-500:]
    acct_state["last_checked"] = datetime.utcnow().isoformat() + "Z"
    acct_state.setdefault("alerts", []).extend(new_alerts)
    acct_state["alerts"] = acct_state["alerts"][-100:]

    return new_alerts


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()

    state = load_state()
    for acct in TARGET_ACCOUNTS:
        if acct not in state:
            state[acct] = {"known_ids": [], "last_checked": None, "alerts": []}

    all_alerts = []
    for acct in TARGET_ACCOUNTS:
        alerts = check_account(acct, state[acct])
        all_alerts.extend(alerts)
        print()

    save_state(state)

    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)
    print(Fore.WHITE + Style.BRIGHT + "  INSTAGRAM MONITOR COMPLETE")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)

    if all_alerts:
        print(Fore.MAGENTA + Style.BRIGHT + f"  !!! {len(all_alerts)} INSTAGRAM ALERT(S) !!!")
        for a in all_alerts:
            print(Fore.YELLOW + f"  @{a['account']} | {a['view_count']:,} views | {a['title'][:40]}")
    else:
        print(Fore.GREEN + "  No new viral alerts this check.")

    print(Fore.WHITE + f"  State saved to: {STATE_FILE}")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 60)

    return all_alerts


if __name__ == "__main__":
    run()
