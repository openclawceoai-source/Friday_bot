"""
dashboard.py - RichLogic Automation
Flask web dashboard showing live stats, viral posts, trends, and alerts.

Run with: python dashboard.py
Then open: http://localhost:5000
"""

import json
import os
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

DATA_DIR = Path("data")
VIRAL_POSTS_FILE  = DATA_DIR / "viral_posts.json"
DOWNLOADED_FILE   = DATA_DIR / "downloaded.json"
TRENDS_FILE       = DATA_DIR / "trends_report.json"
MONITOR_STATE_FILE = DATA_DIR / "monitor_state.json"
POSTED_FILE       = DATA_DIR / "posted.json"

# YouTube
YT_VIRAL_FILE   = DATA_DIR / "youtube_viral.json"
YT_POSTED_FILE  = DATA_DIR / "youtube_posted.json"
YT_STATE_FILE   = DATA_DIR / "youtube_monitor_state.json"

# Instagram
IG_VIRAL_FILE   = DATA_DIR / "instagram_viral.json"
IG_POSTED_FILE  = DATA_DIR / "instagram_posted.json"
IG_STATE_FILE   = DATA_DIR / "instagram_monitor_state.json"


# ── Data loaders ──────────────────────────────────────────────────────────────

def load_json(path, default):
    p = Path(path)
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default


def _collect_alerts(state_dict):
    """Flatten all alerts from a monitor state dict into a list."""
    alerts = []
    for acct_data in state_dict.values():
        if isinstance(acct_data, dict):
            alerts.extend(acct_data.get("alerts", []))
    return alerts


def get_dashboard_data():
    viral_posts   = load_json(VIRAL_POSTS_FILE, [])
    downloaded    = load_json(DOWNLOADED_FILE, {})
    trends        = load_json(TRENDS_FILE, {})
    monitor_state = load_json(MONITOR_STATE_FILE, {})
    posted        = load_json(POSTED_FILE, {})

    # YouTube & Instagram data
    yt_viral   = load_json(YT_VIRAL_FILE, [])
    yt_posted  = load_json(YT_POSTED_FILE, {})
    yt_state   = load_json(YT_STATE_FILE, {})
    ig_viral   = load_json(IG_VIRAL_FILE, [])
    ig_posted  = load_json(IG_POSTED_FILE, {})
    ig_state   = load_json(IG_STATE_FILE, {})

    # ── TikTok stats ──────────────────────────────────────────────────────────
    total_found    = len(viral_posts)
    total_downloaded = len([
        v for v in downloaded.values()
        if isinstance(v, dict) and v.get("success", True) and "filepath" in v
    ])
    total_posted   = len(posted)
    total_pending  = max(0, total_downloaded - total_posted)
    tiktok_alerts  = _collect_alerts(monitor_state)

    # ── YouTube stats ─────────────────────────────────────────────────────────
    yt_channels_monitored = len(yt_state)
    yt_alerts = _collect_alerts(yt_state)

    # ── Instagram stats ───────────────────────────────────────────────────────
    ig_accounts_monitored = len(ig_state)
    ig_alerts = _collect_alerts(ig_state)

    # ── Combined stats ────────────────────────────────────────────────────────
    combined_found   = total_found + len(yt_viral) + len(ig_viral)
    combined_posted  = total_posted + len(yt_posted) + len(ig_posted)
    combined_alerts  = len(tiktok_alerts) + len(yt_alerts) + len(ig_alerts)

    # ── Top 10 TikTok viral posts ─────────────────────────────────────────────
    sorted_posts = sorted(
        viral_posts,
        key=lambda p: p.get("view_count") or 0,
        reverse=True,
    )[:10]

    top_posts = []
    for p in sorted_posts:
        vid_id = p.get("id") or p.get("video_id") or ""
        dl_info = downloaded.get(vid_id, {})
        is_downloaded = isinstance(dl_info, dict) and "filepath" in dl_info
        is_posted     = vid_id in posted
        top_posts.append({
            "id":         vid_id,
            "title":      (p.get("title") or "")[:70],
            "uploader":   p.get("uploader") or p.get("channel") or "unknown",
            "view_count": p.get("view_count") or 0,
            "like_count": p.get("like_count") or 0,
            "url":        p.get("url") or p.get("webpage_url") or "#",
            "downloaded": is_downloaded,
            "posted":     is_posted,
        })

    # ── Top 10 YouTube viral videos ───────────────────────────────────────────
    top_yt_posts = sorted(
        yt_viral,
        key=lambda p: p.get("view_count") or 0,
        reverse=True,
    )[:10]

    yt_top = []
    for p in top_yt_posts:
        vid_id = p.get("id", "")
        yt_top.append({
            "id":         vid_id,
            "title":      (p.get("title") or "")[:70],
            "uploader":   p.get("uploader") or p.get("channel") or "unknown",
            "view_count": p.get("view_count") or 0,
            "like_count": p.get("like_count") or 0,
            "url":        p.get("url") or p.get("webpage_url") or "#",
            "posted":     vid_id in yt_posted,
            "source":     p.get("source_name", ""),
        })

    # ── Top 10 Instagram viral posts ──────────────────────────────────────────
    top_ig_posts = sorted(
        ig_viral,
        key=lambda p: (p.get("view_count") or 0) + (p.get("like_count") or 0),
        reverse=True,
    )[:10]

    ig_top = []
    for p in top_ig_posts:
        post_id = p.get("id", "")
        ig_top.append({
            "id":         post_id,
            "title":      (p.get("title") or p.get("description") or "")[:70],
            "uploader":   p.get("uploader") or "unknown",
            "view_count": p.get("view_count") or 0,
            "like_count": p.get("like_count") or 0,
            "url":        p.get("url") or p.get("webpage_url") or "#",
            "posted":     post_id in ig_posted,
            "source":     p.get("source_name", ""),
        })

    # ── Trends ────────────────────────────────────────────────────────────────
    top_hashtags  = trends.get("top_hashtags", [])[:10]
    best_days     = trends.get("best_posting_days", [])
    duration_dist = trends.get("duration_distribution", {})

    # ── Recent alerts (last 30 across all platforms) ──────────────────────────
    all_platform_alerts = []
    for alert in tiktok_alerts:
        alert.setdefault("platform", "tiktok")
        alert.setdefault("account",  alert.get("account", ""))
        all_platform_alerts.append(alert)
    for alert in yt_alerts:
        alert.setdefault("platform", "youtube")
        alert.setdefault("account",  alert.get("channel", ""))
        all_platform_alerts.append(alert)
    for alert in ig_alerts:
        alert.setdefault("platform", "instagram")
        all_platform_alerts.append(alert)

    all_platform_alerts.sort(key=lambda a: a.get("alerted_at", ""), reverse=True)
    recent_alerts = all_platform_alerts[:30]

    # ── YouTube channel list with last-checked times ───────────────────────────
    yt_channels = []
    for ch, ch_data in yt_state.items():
        if isinstance(ch_data, dict):
            yt_channels.append({
                "name":         ch,
                "last_checked": (ch_data.get("last_checked") or "Never")[:19].replace("T", " "),
                "alerts":       len(ch_data.get("alerts", [])),
            })

    # ── Instagram account list ────────────────────────────────────────────────
    ig_accounts = []
    for acct, acct_data in ig_state.items():
        if isinstance(acct_data, dict):
            ig_accounts.append({
                "name":         acct,
                "last_checked": (acct_data.get("last_checked") or "Never")[:19].replace("T", " "),
                "alerts":       len(acct_data.get("alerts", [])),
            })

    # ── Last updated ─────────────────────────────────────────────────────────
    last_updated     = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    trends_generated = trends.get("generated_at", "Never")

    return {
        "stats": {
            "total_found":      total_found,
            "total_downloaded": total_downloaded,
            "total_pending":    total_pending,
            "total_alerts":     len(tiktok_alerts),
            "total_posted":     total_posted,
            # YouTube
            "yt_found":         len(yt_viral),
            "yt_posted":        len(yt_posted),
            "yt_channels":      yt_channels_monitored,
            "yt_alerts":        len(yt_alerts),
            # Instagram
            "ig_found":         len(ig_viral),
            "ig_posted":        len(ig_posted),
            "ig_accounts":      ig_accounts_monitored,
            "ig_alerts":        len(ig_alerts),
            # Combined
            "combined_found":   combined_found,
            "combined_posted":  combined_posted,
            "combined_alerts":  combined_alerts,
        },
        "top_posts":      top_posts,
        "yt_top":         yt_top,
        "ig_top":         ig_top,
        "yt_channels":    yt_channels,
        "ig_accounts":    ig_accounts,
        "top_hashtags":   top_hashtags,
        "best_days":      best_days,
        "duration_dist":  duration_dist,
        "recent_alerts":  recent_alerts,
        "last_updated":   last_updated,
        "trends_generated": trends_generated,
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    data = get_dashboard_data()
    return render_template("index.html", **data)


@app.route("/api/data")
def api_data():
    """JSON endpoint used by the auto-refresh script."""
    return jsonify(get_dashboard_data())


@app.route("/api/stats")
def api_stats():
    data = get_dashboard_data()
    return jsonify(data["stats"])


# ── Entry point ───────────────────────────────────────────────────────────────

def run(host="0.0.0.0", port=5000, debug=False):
    print(f"\n  [DASHBOARD] Starting RichLogic Dashboard at http://localhost:{port}")
    print("  Press Ctrl+C to stop.\n")
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    run(debug=True)
