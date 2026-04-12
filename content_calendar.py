"""
content_calendar.py - RichLogic Automation
Generates a 7-day content calendar with optimal posting times per platform.

Usage:
    python content_calendar.py             # generate & print 7-day calendar
    python content_calendar.py --days 14   # 14-day calendar
    python content_calendar.py --json      # output raw JSON only
"""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

CALENDAR_PATH = Path("data") / "content_calendar.json"

# Optimal posting times by platform (24h format, local time)
POSTING_TIMES = {
    "tiktok":    ["19:00", "21:00"],
    "instagram": ["18:00", "20:00"],
    "youtube":   ["15:00", "19:00"],
}

PLATFORM_COLORS = {
    "tiktok":    Fore.CYAN,
    "instagram": Fore.MAGENTA,
    "youtube":   Fore.RED,
}

PLATFORM_ICONS = {
    "tiktok":    "TT",
    "instagram": "IG",
    "youtube":   "YT",
}

SCRIPT_TOPICS = [
    "A little-known historical fact that will change how you see the world",
    "The mindset habit that separates millionaires from everyone else",
    "A true success story most people have never heard",
    "The financial secret they dont teach in school",
    "A psychological fact about money and success",
]

HASHTAG_POOLS = {
    "tiktok": [
        "#richlogic", "#financetok", "#moneytok", "#motivationtok",
        "#successmindset", "#wealthmindset", "#facts", "#historytok",
        "#learnontiktok", "#fyp", "#foryou",
    ],
    "instagram": [
        "#richlogic", "#finance", "#motivation", "#success",
        "#wealthmindset", "#entrepreneurmindset", "#instagramreels",
        "#reels", "#facts", "#mindset", "#financialfreedom",
    ],
    "youtube": [
        "#richlogic", "#shorts", "#youtubeshorts", "#facts",
        "#motivation", "#finance", "#success", "#history",
        "#mindset", "#wealth",
    ],
}


def _pick_hashtags(platform: str, count: int = 8) -> list:
    pool = HASHTAG_POOLS.get(platform, HASHTAG_POOLS["tiktok"])
    tags = ["#richlogic"]
    others = [t for t in pool if t != "#richlogic"]
    random.shuffle(others)
    return tags + others[: count - 1]


def _rotate_topics(day_index: int) -> str:
    return SCRIPT_TOPICS[day_index % len(SCRIPT_TOPICS)]


def generate_calendar(days: int = 7, start_date: datetime = None) -> dict:
    """
    Build a content calendar dict.

    Structure:
    {
      "generated_at": "...",
      "days": [
        {
          "date": "2026-04-12",
          "day_name": "Sunday",
          "posts": [
            {
              "platform": "tiktok",
              "post_time": "19:00",
              "topic": "...",
              "hashtags": [...],
              "status": "scheduled",
              "video_id": null
            },
            ...
          ]
        },
        ...
      ]
    }
    """
    if start_date is None:
        start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    calendar = {
        "generated_at": datetime.now().isoformat(),
        "start_date": start_date.strftime("%Y-%m-%d"),
        "days": [],
    }

    topic_index = 0

    for day_offset in range(days):
        day_dt = start_date + timedelta(days=day_offset)
        day_entry = {
            "date": day_dt.strftime("%Y-%m-%d"),
            "day_name": day_dt.strftime("%A"),
            "posts": [],
        }

        # One post per platform per day, picking the first optimal time slot
        # Alternate between first and second time slot each day for variety
        slot = day_offset % 2

        for platform in ["tiktok", "instagram", "youtube"]:
            times = POSTING_TIMES[platform]
            post_time = times[slot % len(times)]
            topic = _rotate_topics(topic_index)

            post = {
                "platform": platform,
                "post_time": post_time,
                "scheduled_datetime": f"{day_dt.strftime('%Y-%m-%d')}T{post_time}:00",
                "topic": topic,
                "hashtags": _pick_hashtags(platform),
                "status": "scheduled",
                "video_id": None,
                "video_path": None,
            }
            day_entry["posts"].append(post)
            topic_index += 1

        calendar["days"].append(day_entry)

    return calendar


def save_calendar(calendar: dict) -> Path:
    CALENDAR_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CALENDAR_PATH, "w", encoding="utf-8") as f:
        json.dump(calendar, f, indent=2, ensure_ascii=False)
    return CALENDAR_PATH


def print_calendar(calendar: dict):
    """Print a nicely formatted weekly schedule to the terminal."""
    print()
    print(Fore.YELLOW + Style.BRIGHT + "╔" + "═" * 72 + "╗")
    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE + Style.BRIGHT +
          " RICHLOGIC — CONTENT CALENDAR".center(72) + Fore.YELLOW + Style.BRIGHT + "║")
    header_sub = f" Generated: {calendar['generated_at'][:10]}  |  {len(calendar['days'])} days"
    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.CYAN +
          header_sub.center(72) + Fore.YELLOW + Style.BRIGHT + "║")
    print(Fore.YELLOW + Style.BRIGHT + "╠" + "═" * 72 + "╣")

    for day in calendar["days"]:
        # Day header
        date_str = day["date"]
        day_name = day["day_name"]
        print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.YELLOW +
              f"  {day_name.upper()}, {date_str}".ljust(72) + Fore.YELLOW + Style.BRIGHT + "║")

        for post in day["posts"]:
            platform = post["platform"]
            color = PLATFORM_COLORS.get(platform, Fore.WHITE)
            icon = PLATFORM_ICONS.get(platform, "??")
            time_str = post["post_time"]
            topic = post["topic"][:44]
            tags = " ".join(post["hashtags"][:4])

            line = f"    [{icon}] {time_str}  {topic:<44}  {tags}"
            print(Fore.YELLOW + Style.BRIGHT + "║" + color + f"{line:<72}" + Fore.YELLOW + Style.BRIGHT + "║")

        print(Fore.YELLOW + Style.BRIGHT + "╠" + "─" * 72 + "╣")

    # Footer
    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE +
          f"  Saved to: {CALENDAR_PATH}".ljust(72) + Fore.YELLOW + Style.BRIGHT + "║")
    print(Fore.YELLOW + Style.BRIGHT + "╚" + "═" * 72 + "╝")
    print()


def print_summary_table(calendar: dict):
    """Print a compact posting time summary."""
    print(Fore.CYAN + Style.BRIGHT + "\n  OPTIMAL POSTING TIMES")
    print(Fore.CYAN + "  " + "─" * 44)
    for platform, times in POSTING_TIMES.items():
        icon = PLATFORM_ICONS[platform]
        color = PLATFORM_COLORS[platform]
        times_str = "  |  ".join(times)
        print(color + f"  [{icon}] {platform.upper():<12}: {times_str}")
    print()


def run(days: int = 7) -> dict:
    """Entry point for use by run.py."""
    calendar = generate_calendar(days=days)
    save_calendar(calendar)
    print_calendar(calendar)
    return calendar


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic Content Calendar")
    parser.add_argument("--days", type=int, default=7, help="Number of days (default: 7)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON only")
    args = parser.parse_args()

    cal = generate_calendar(days=args.days)
    path = save_calendar(cal)

    if args.json:
        print(json.dumps(cal, indent=2))
    else:
        print_summary_table(cal)
        print_calendar(cal)
        print(Fore.GREEN + f"[OK] Calendar saved to {path}")
