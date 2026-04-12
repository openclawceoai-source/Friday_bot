"""
analyzer.py - RichLogic Automation
Analyzes metadata from scouted/downloaded viral posts to extract trends.
"""

import json
import os
from collections import Counter
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Config ───────────────────────────────────────────────────────────────────

DATA_DIR = Path("data")
VIRAL_POSTS_FILE = DATA_DIR / "viral_posts.json"
DOWNLOADED_FILE = DATA_DIR / "downloaded.json"
TRENDS_FILE = DATA_DIR / "trends_report.json"

# Day-of-week labels (TikTok upload_date is YYYYMMDD)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ── Helpers ──────────────────────────────────────────────────────────────────

def banner():
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RichLogic Automation — ANALYZER AGENT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print()


def load_json(path, default):
    p = Path(path)
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def parse_upload_day(upload_date_str):
    """Convert YYYYMMDD string to weekday name."""
    try:
        dt = datetime.strptime(upload_date_str, "%Y%m%d")
        return DAYS[dt.weekday()]
    except (ValueError, TypeError):
        return None


def extract_hashtags(post):
    """Collect hashtags from both the tags list and the description."""
    tags = list(post.get("hashtags") or [])
    description = post.get("description") or ""
    for word in description.split():
        if word.startswith("#") and len(word) > 1:
            tags.append(word.lstrip("#"))
    return [t.lower().strip("#").strip() for t in tags if t]


def extract_caption_words(post):
    """Return significant words from the title/description (skip stopwords)."""
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to",
        "for", "of", "with", "is", "it", "this", "that", "i", "you",
        "me", "my", "your", "we", "our", "are", "was", "be", "been",
        "have", "has", "do", "did", "so", "not", "by", "from", "as",
        "if", "its", "will", "just", "how", "what", "when", "who",
    }
    text = f"{post.get('title', '')} {post.get('description', '')}".lower()
    words = [
        w.strip(".,!?\"'()[]")
        for w in text.split()
        if len(w) > 3 and w not in stopwords and not w.startswith("#")
    ]
    return words


# ── Analysis functions ───────────────────────────────────────────────────────

def analyze_hashtags(posts):
    counter = Counter()
    for post in posts:
        for tag in extract_hashtags(post):
            counter[tag] += 1
    return counter.most_common(30)


def analyze_sounds(posts):
    counter = Counter()
    for post in posts:
        music = post.get("music") or ""
        if music and music.strip():
            counter[music.strip()] += 1
    return counter.most_common(20)


def analyze_posting_days(posts):
    counter = Counter()
    for post in posts:
        day = parse_upload_day(post.get("upload_date", ""))
        if day:
            counter[day] += 1
    return counter.most_common()


def analyze_caption_patterns(posts):
    counter = Counter()
    for post in posts:
        for word in extract_caption_words(post):
            counter[word] += 1
    return counter.most_common(40)


def analyze_account_performance(posts):
    """Per-account: total posts, avg views, avg likes, top post."""
    accounts = {}
    for post in posts:
        uploader = post.get("uploader") or "unknown"
        if uploader not in accounts:
            accounts[uploader] = {"posts": [], "views": [], "likes": []}
        accounts[uploader]["posts"].append(post)
        accounts[uploader]["views"].append(post.get("view_count") or 0)
        accounts[uploader]["likes"].append(post.get("like_count") or 0)

    result = {}
    for uploader, data in accounts.items():
        views = data["views"]
        likes = data["likes"]
        top = max(data["posts"], key=lambda p: p.get("view_count") or 0)
        result[uploader] = {
            "total_posts": len(data["posts"]),
            "avg_views": int(sum(views) / len(views)) if views else 0,
            "avg_likes": int(sum(likes) / len(likes)) if likes else 0,
            "top_post_views": top.get("view_count") or 0,
            "top_post_url": top.get("url") or "",
            "top_post_title": top.get("title") or "",
        }
    return result


def analyze_duration_distribution(posts):
    """Bucket videos by duration and find which buckets are most viral."""
    buckets = {
        "0-15s": [],
        "15-30s": [],
        "30-60s": [],
        "60-120s": [],
        "120s+": [],
    }
    for post in posts:
        dur = post.get("duration") or 0
        views = post.get("view_count") or 0
        if dur <= 15:
            buckets["0-15s"].append(views)
        elif dur <= 30:
            buckets["15-30s"].append(views)
        elif dur <= 60:
            buckets["30-60s"].append(views)
        elif dur <= 120:
            buckets["60-120s"].append(views)
        else:
            buckets["120s+"].append(views)

    result = {}
    for bucket, view_list in buckets.items():
        if view_list:
            result[bucket] = {
                "count": len(view_list),
                "avg_views": int(sum(view_list) / len(view_list)),
            }
    return result


# ── Print helpers ─────────────────────────────────────────────────────────────

def section(title):
    print()
    print(Fore.CYAN + Style.BRIGHT + f"  {'─'*4} {title} {'─'*4}")


def top_list(label_color, items, label_fn, count_fn, limit=10):
    for i, item in enumerate(items[:limit], 1):
        label = label_fn(item)
        count = count_fn(item)
        bar = "█" * min(count, 30)
        print(f"  {label_color}{i:>2}. {Fore.WHITE}{label:<30} {Fore.GREEN}{count:>6}  {Fore.YELLOW}{bar}")


# ── Main ─────────────────────────────────────────────────────────────────────

def run():
    banner()

    posts = load_json(VIRAL_POSTS_FILE, [])
    downloaded = load_json(DOWNLOADED_FILE, {})

    if not posts:
        print(Fore.RED + "[!] No viral posts data found. Run scout.py first.")
        return

    print(Fore.CYAN + f"[INFO] Analyzing {len(posts)} viral posts ...\n")

    # Run all analyses
    top_hashtags = analyze_hashtags(posts)
    top_sounds = analyze_sounds(posts)
    posting_days = analyze_posting_days(posts)
    caption_words = analyze_caption_patterns(posts)
    account_perf = analyze_account_performance(posts)
    duration_dist = analyze_duration_distribution(posts)

    # ── Terminal Report ──────────────────────────────────────────────────────
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  TRENDS REPORT")
    print(Fore.CYAN + Style.BRIGHT + "=" * 60)

    section("TOP HASHTAGS")
    if top_hashtags:
        top_list(Fore.MAGENTA, top_hashtags, lambda x: f"#{x[0]}", lambda x: x[1])
    else:
        print(Fore.WHITE + "  No hashtag data available.")

    section("TRENDING SOUNDS / MUSIC")
    if top_sounds:
        top_list(Fore.MAGENTA, top_sounds, lambda x: x[0], lambda x: x[1])
    else:
        print(Fore.WHITE + "  No sound data available.")

    section("BEST POSTING DAYS (by number of viral posts)")
    if posting_days:
        top_list(Fore.CYAN, posting_days, lambda x: x[0], lambda x: x[1], limit=7)
    else:
        print(Fore.WHITE + "  No date data available.")

    section("TOP CAPTION KEYWORDS")
    if caption_words:
        top_list(Fore.YELLOW, caption_words, lambda x: x[0], lambda x: x[1])
    else:
        print(Fore.WHITE + "  No caption data available.")

    section("VIDEO DURATION SWEET SPOTS")
    for bucket, stats in duration_dist.items():
        bar = "█" * min(stats["count"], 20)
        print(
            f"  {Fore.CYAN}{bucket:<10} "
            + Fore.WHITE + f"{stats['count']:>3} videos  "
            + Fore.GREEN + f"avg {stats['avg_views']:>9,} views  "
            + Fore.YELLOW + bar
        )

    section("ACCOUNT PERFORMANCE")
    for uploader, stats in account_perf.items():
        print(Fore.MAGENTA + f"\n  @{uploader}")
        print(Fore.WHITE + f"    Posts in data  : {stats['total_posts']}")
        print(Fore.WHITE + f"    Avg views      : {stats['avg_views']:,}")
        print(Fore.WHITE + f"    Avg likes      : {stats['avg_likes']:,}")
        print(Fore.WHITE + f"    Best post views: {stats['top_post_views']:,}")
        if stats['top_post_title']:
            print(Fore.WHITE + f"    Best post title: {stats['top_post_title'][:55]}")

    # ── Save full report ─────────────────────────────────────────────────────
    report = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "total_posts_analyzed": len(posts),
        "total_downloaded": len([v for v in downloaded.values() if v.get("success", True) and "filepath" in v]),
        "top_hashtags": [{"tag": t, "count": c} for t, c in top_hashtags],
        "trending_sounds": [{"sound": s, "count": c} for s, c in top_sounds],
        "best_posting_days": [{"day": d, "count": c} for d, c in posting_days],
        "top_caption_keywords": [{"word": w, "count": c} for w, c in caption_words],
        "duration_distribution": duration_dist,
        "account_performance": account_perf,
    }
    save_json(TRENDS_FILE, report)

    print()
    print(Fore.CYAN + "=" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  ANALYSIS COMPLETE")
    print(Fore.CYAN + "=" * 60)
    print(Fore.WHITE + f"  Full report saved to: {TRENDS_FILE}")
    print(Fore.CYAN + "=" * 60)

    return report


if __name__ == "__main__":
    run()
