"""
run.py - RichLogic Automation
Main orchestrator: runs all agents in sequence and can be scheduled.

Usage:
    python run.py                     # run full TikTok pipeline once
    python run.py --scout             # TikTok scout only
    python run.py --download          # download only
    python run.py --analyze           # analyze only
    python run.py --monitor           # TikTok monitor only
    python run.py --post              # auto-post downloaded videos to TikTok
    python run.py --post --dry-run    # preview post queue without posting
    python run.py --dashboard         # start the web dashboard at http://localhost:5000
    python run.py --schedule          # run full pipeline every 6 hours

    python run.py --youtube-scout     # scout YouTube channels & keywords
    python run.py --youtube-monitor   # monitor YouTube channels for viral breakouts
    python run.py --youtube-post      # upload videos to YouTube
    python run.py --youtube-post --dry-run

    python run.py --instagram-scout   # scout Instagram accounts & hashtags
    python run.py --instagram-monitor # monitor Instagram accounts for viral posts
    python run.py --instagram-post    # post Reels to Instagram
    python run.py --instagram-post --dry-run

    python run.py --all               # run ALL scouts + monitors for all 3 platforms

    python run.py --generate                  # generate one AI video (script + voice + footage + MP4)
    python run.py --generate --dry-run        # preview script only, no video rendered
    python run.py --generate --topic "custom" # generate video on a custom topic
    python run.py --generate-batch 3          # generate 3 AI videos in sequence
    python run.py --calendar                  # generate & display 7-day content calendar
    python run.py --calendar --days 14        # 14-day content calendar
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

try:
    import schedule
except ImportError:
    schedule = None

init(autoreset=True)
load_dotenv()

# ── ASCII art / banner ────────────────────────────────────────────────────────

LOGO = r"""
 ____  _     _     _     ___   ____ ___ ____
|  _ \(_) __| |__ | |   / _ \ / ___|_ _/ ___|
| |_) | |/ __| '_ \| |  | | | | |  | || |
|  _ <| | (__| | | | |__| |_| | |___ | || |___
|_| \_\_|\___|_| |_|_____\___/ \____|___\____|

     A U T O M A T I O N   S Y S T E M
       Finance & Motivation Niche
"""


def print_logo():
    print(Fore.YELLOW + Style.BRIGHT + LOGO)


def print_dashboard(start_time, results):
    elapsed = time.time() - start_time
    mins, secs = divmod(int(elapsed), 60)

    print()
    print(Fore.CYAN + Style.BRIGHT + "╔" + "═" * 58 + "╗")
    print(Fore.CYAN + Style.BRIGHT + "║" + Fore.YELLOW + Style.BRIGHT +
          "        RICHLOGIC AUTOMATION — RUN COMPLETE".center(58) + Fore.CYAN + Style.BRIGHT + "║")
    print(Fore.CYAN + Style.BRIGHT + "╠" + "═" * 58 + "╣")

    rows = [
        ("Finished at",       datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("Time elapsed",      f"{mins}m {secs}s"),
        ("Scout",             results.get("scout", "skipped")),
        ("Download",          results.get("download", "skipped")),
        ("Analyze",           results.get("analyze", "skipped")),
        ("Monitor",           results.get("monitor", "skipped")),
        ("Post",              results.get("post", "skipped")),
        ("YouTube Scout",     results.get("youtube_scout", "skipped")),
        ("YouTube Monitor",   results.get("youtube_monitor", "skipped")),
        ("YouTube Post",      results.get("youtube_post", "skipped")),
        ("Instagram Scout",   results.get("instagram_scout", "skipped")),
        ("Instagram Monitor", results.get("instagram_monitor", "skipped")),
        ("Instagram Post",    results.get("instagram_post", "skipped")),
        ("Generate Video",    results.get("generate", "skipped")),
        ("Generate Batch",    results.get("generate_batch", "skipped")),
        ("Calendar",          results.get("calendar", "skipped")),
    ]
    for label, value in rows:
        line = f"  {label:<16}: {str(value):<38}"
        print(Fore.CYAN + Style.BRIGHT + "║" + Fore.WHITE + line + Fore.CYAN + Style.BRIGHT + "║")

    print(Fore.CYAN + Style.BRIGHT + "╚" + "═" * 58 + "╝")
    print()


def run_agent(name, func):
    """Run an agent function, catch exceptions, return status string."""
    print(Fore.CYAN + Style.BRIGHT + f"\n{'='*60}")
    print(Fore.YELLOW + Style.BRIGHT + f"  STARTING AGENT: {name.upper()}")
    print(Fore.CYAN + Style.BRIGHT + f"{'='*60}\n")

    try:
        result = func()
        status = "OK"
        if isinstance(result, list):
            status = f"OK ({len(result)} items)"
        elif isinstance(result, dict):
            status = "OK (report generated)"
        print(Fore.GREEN + f"\n  [{name.upper()}] Completed successfully.")
        return status
    except KeyboardInterrupt:
        raise
    except Exception as e:
        print(Fore.RED + f"\n  [{name.upper()}] ERROR: {e}")
        import traceback
        traceback.print_exc()
        return f"ERROR: {e}"


def full_pipeline():
    """Run all four agents in order."""
    import scout
    import downloader
    import analyzer
    import monitor

    start = time.time()
    results = {}

    results["scout"]    = run_agent("scout",    scout.run)
    results["download"] = run_agent("download", downloader.run)
    results["analyze"]  = run_agent("analyze",  analyzer.run)
    results["monitor"]  = run_agent("monitor",  monitor.run)

    print_dashboard(start, results)


def schedule_pipeline(interval_hours=6):
    """Schedule the full pipeline to run every N hours."""
    if schedule is None:
        print(Fore.RED + "[!] 'schedule' package not installed. Run setup.bat first.")
        sys.exit(1)

    print(Fore.GREEN + Style.BRIGHT + f"\n[SCHEDULER] RichLogic Automation will run every {interval_hours} hours.")
    print(Fore.WHITE + "  Press Ctrl+C to stop.\n")

    # Run immediately on start
    full_pipeline()

    schedule.every(interval_hours).hours.do(full_pipeline)

    while True:
        schedule.run_pending()
        next_run = schedule.next_run()
        countdown = (next_run - datetime.now()).seconds // 60 if next_run else 0
        print(
            Fore.CYAN
            + f"\r  Next run in ~{countdown} minutes. Press Ctrl+C to stop.   ",
            end="",
            flush=True,
        )
        time.sleep(30)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    print_logo()

    parser = argparse.ArgumentParser(
        description="RichLogic Automation — Finance/Motivation TikTok System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--scout",    action="store_true", help="Run TikTok scout agent only")
    parser.add_argument("--download", action="store_true", help="Run downloader agent only")
    parser.add_argument("--analyze",  action="store_true", help="Run analyzer agent only")
    parser.add_argument("--monitor",  action="store_true", help="Run TikTok monitor agent only")
    parser.add_argument("--post",     action="store_true", help="Auto-post downloaded videos to TikTok")
    parser.add_argument("--dry-run",  action="store_true", help="Use with --post/--youtube-post/--instagram-post: preview without posting")
    parser.add_argument("--dashboard", action="store_true", help="Start the web dashboard at http://localhost:5000")
    parser.add_argument("--port",     type=int, default=5000, metavar="PORT", help="Dashboard port (default: 5000)")
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Schedule full pipeline every 6 hours (runs immediately then repeats)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=6,
        metavar="HOURS",
        help="Hours between scheduled runs (default: 6)",
    )
    # ── YouTube ───────────────────────────────────────────────────────────────
    parser.add_argument("--youtube-scout",   action="store_true", help="Scout YouTube channels and keywords")
    parser.add_argument("--youtube-monitor", action="store_true", help="Monitor YouTube channels for viral breakouts")
    parser.add_argument("--youtube-post",    action="store_true", help="Upload videos to YouTube channel")
    # ── Instagram ─────────────────────────────────────────────────────────────
    parser.add_argument("--instagram-scout",   action="store_true", help="Scout Instagram accounts and hashtags")
    parser.add_argument("--instagram-monitor", action="store_true", help="Monitor Instagram accounts for viral posts")
    parser.add_argument("--instagram-post",    action="store_true", help="Post Reels to Instagram")
    # ── All platforms ─────────────────────────────────────────────────────────
    parser.add_argument("--all", action="store_true", help="Run ALL scouts and monitors for TikTok + YouTube + Instagram")
    # ── AI Video Generation ───────────────────────────────────────────────────
    parser.add_argument("--generate",        action="store_true", help="Generate one AI video (script + voiceover + footage + MP4)")
    parser.add_argument("--generate-batch",  type=int, default=0, metavar="N", help="Generate N AI videos in sequence")
    parser.add_argument("--topic",           type=str, default=None, help="Custom topic for --generate (random if omitted)")
    parser.add_argument("--calendar",        action="store_true", help="Generate and display 7-day content calendar")
    parser.add_argument("--days",            type=int, default=7, metavar="N", help="Number of days for --calendar (default: 7)")

    args = parser.parse_args()

    # Ensure data/downloads/videos folders exist
    Path("data").mkdir(exist_ok=True)
    Path("downloads").mkdir(exist_ok=True)
    Path("downloads/youtube").mkdir(parents=True, exist_ok=True)
    Path("downloads/instagram").mkdir(parents=True, exist_ok=True)
    Path("videos").mkdir(exist_ok=True)
    Path("videos/output").mkdir(parents=True, exist_ok=True)
    Path("videos/audio").mkdir(parents=True, exist_ok=True)
    Path("videos/footage").mkdir(parents=True, exist_ok=True)
    Path("videos/youtube").mkdir(parents=True, exist_ok=True)

    try:
        if args.schedule:
            schedule_pipeline(args.interval)

        elif args.all:
            # Run all scouts and monitors across all 3 platforms
            import scout, monitor, youtube_scout, youtube_monitor, instagram_scout, instagram_monitor
            start = time.time()
            results = {}
            results["scout"]            = run_agent("scout",            scout.run)
            results["monitor"]          = run_agent("monitor",          monitor.run)
            results["youtube_scout"]    = run_agent("youtube-scout",    youtube_scout.run)
            results["youtube_monitor"]  = run_agent("youtube-monitor",  youtube_monitor.run)
            results["instagram_scout"]  = run_agent("instagram-scout",  instagram_scout.run)
            results["instagram_monitor"]= run_agent("instagram-monitor",instagram_monitor.run)
            print_dashboard(start, results)

        elif args.scout:
            import scout
            start = time.time()
            results = {"scout": run_agent("scout", scout.run)}
            print_dashboard(start, results)

        elif args.download:
            import downloader
            start = time.time()
            results = {"download": run_agent("download", downloader.run)}
            print_dashboard(start, results)

        elif args.analyze:
            import analyzer
            start = time.time()
            results = {"analyze": run_agent("analyze", analyzer.run)}
            print_dashboard(start, results)

        elif args.monitor:
            import monitor
            start = time.time()
            results = {"monitor": run_agent("monitor", monitor.run)}
            print_dashboard(start, results)

        elif args.post:
            import autoposter
            dry_run = args.dry_run
            start = time.time()
            results = {"post": run_agent("post", lambda: autoposter.run(dry_run=dry_run))}
            print_dashboard(start, results)

        elif args.youtube_scout:
            import youtube_scout
            start = time.time()
            results = {"youtube_scout": run_agent("youtube-scout", youtube_scout.run)}
            print_dashboard(start, results)

        elif args.youtube_monitor:
            import youtube_monitor
            start = time.time()
            results = {"youtube_monitor": run_agent("youtube-monitor", youtube_monitor.run)}
            print_dashboard(start, results)

        elif args.youtube_post:
            import youtube_poster
            dry_run = args.dry_run
            start = time.time()
            results = {"youtube_post": run_agent("youtube-post", lambda: youtube_poster.run(dry_run=dry_run))}
            print_dashboard(start, results)

        elif args.instagram_scout:
            import instagram_scout
            start = time.time()
            results = {"instagram_scout": run_agent("instagram-scout", instagram_scout.run)}
            print_dashboard(start, results)

        elif args.instagram_monitor:
            import instagram_monitor
            start = time.time()
            results = {"instagram_monitor": run_agent("instagram-monitor", instagram_monitor.run)}
            print_dashboard(start, results)

        elif args.instagram_post:
            import instagram_poster
            dry_run = args.dry_run
            start = time.time()
            results = {"instagram_post": run_agent("instagram-post", lambda: instagram_poster.run(dry_run=dry_run))}
            print_dashboard(start, results)

        elif args.generate:
            import video_generator
            dry_run = args.dry_run
            topic = args.topic
            start = time.time()
            results = {"generate": run_agent(
                "video-generator",
                lambda: video_generator.run(topic=topic, dry_run=dry_run)
            )}
            print_dashboard(start, results)

        elif args.generate_batch:
            import video_generator
            n = args.generate_batch
            dry_run = args.dry_run
            start = time.time()
            results = {"generate_batch": run_agent(
                "video-generator-batch",
                lambda: video_generator.run(batch=n, dry_run=dry_run)
            )}
            print_dashboard(start, results)

        elif args.calendar:
            import content_calendar
            start = time.time()
            results = {"calendar": run_agent(
                "content-calendar",
                lambda: content_calendar.run(days=args.days)
            )}
            print_dashboard(start, results)

        elif args.dashboard:
            import dashboard
            dashboard.run(port=args.port)

        else:
            # Default: run full TikTok pipeline once
            full_pipeline()

    except KeyboardInterrupt:
        print(Fore.YELLOW + "\n\n  [!] Stopped by user. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
