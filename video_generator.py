"""
video_generator.py - RichLogic Automation
Main AI video creation pipeline. Ties together all components to produce
60-90 second short-form videos for TikTok, Instagram Reels, and YouTube Shorts.

Usage:
    python video_generator.py                    # generate one video
    python video_generator.py --topic "custom"   # custom topic
    python video_generator.py --batch 3          # generate 3 videos
    python video_generator.py --dry-run          # preview script only
"""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# ── Topic rotation ─────────────────────────────────────────────────────────────

SCRIPT_TOPICS = [
    "A little-known historical fact that will change how you see the world",
    "The mindset habit that separates millionaires from everyone else",
    "A true success story most people have never heard",
    "The financial secret they dont teach in school",
    "A psychological fact about money and success",
]

# ── Pexels search queries per topic (for better footage results) ───────────────

TOPIC_FOOTAGE_MAP = {
    "historical fact": "ancient history world wonder",
    "mindset habit": "entrepreneur success focus motivation",
    "success story": "success achievement business inspiration",
    "financial secret": "money wealth finance investment",
    "psychological fact": "mind brain thinking meditation focus",
}

METADATA_PATH = Path("data") / "generated_videos.json"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _pick_topic(topic: str = None) -> str:
    if topic:
        return topic
    # Try to read viral_posts.json for inspiration
    viral_path = Path("data") / "viral_posts.json"
    if viral_path.exists():
        try:
            with open(viral_path, encoding="utf-8") as f:
                posts = json.load(f)
            if posts:
                # Use viral post titles as context, pick a matching canned topic
                post = random.choice(posts[:20]) if len(posts) >= 20 else random.choice(posts)
                title = post.get("title", post.get("description", "")).lower()
                for keyword, mapped_topic in {
                    "history": SCRIPT_TOPICS[0],
                    "mindset": SCRIPT_TOPICS[1],
                    "success": SCRIPT_TOPICS[2],
                    "finance": SCRIPT_TOPICS[3],
                    "money": SCRIPT_TOPICS[3],
                    "psychology": SCRIPT_TOPICS[4],
                }.items():
                    if keyword in title:
                        return mapped_topic
        except Exception:
            pass
    return random.choice(SCRIPT_TOPICS)


def _get_footage_query(topic: str) -> str:
    t = topic.lower()
    for keyword, query in TOPIC_FOOTAGE_MAP.items():
        if keyword in t:
            return query
    return "cinematic landscape city skyline"


def _load_metadata() -> list:
    if METADATA_PATH.exists():
        try:
            with open(METADATA_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save_metadata(entry: dict):
    METADATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    records = _load_metadata()
    records.insert(0, entry)
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def _ensure_folders():
    for folder in [
        Path("videos"),
        Path("videos") / "output",
        Path("videos") / "audio",
        Path("videos") / "footage",
        Path("videos") / "youtube",
        Path("data"),
        Path("data") / "scripts",
    ]:
        folder.mkdir(parents=True, exist_ok=True)


# ── Core pipeline ─────────────────────────────────────────────────────────────

def generate_video(topic: str = None, dry_run: bool = False) -> dict:
    """
    Full pipeline: script → voiceover → footage → video.

    Returns metadata dict with output paths and details.
    """
    _ensure_folders()
    start_time = time.time()

    print(Fore.YELLOW + Style.BRIGHT + "\n" + "═" * 60)
    print(Fore.YELLOW + Style.BRIGHT + "  RICHLOGIC VIDEO GENERATOR")
    print(Fore.YELLOW + Style.BRIGHT + "  " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(Fore.YELLOW + Style.BRIGHT + "═" * 60)

    # ── Step 1: Choose topic ──────────────────────────────────────────────────
    chosen_topic = _pick_topic(topic)
    print(Fore.CYAN + f"\n[1/4] Topic: {chosen_topic}")

    # ── Step 2: Generate script ───────────────────────────────────────────────
    print(Fore.CYAN + "\n[2/4] Generating AI script...")
    try:
        from script_writer import generate_script
        script = generate_script(topic=chosen_topic, dry_run=dry_run)
    except Exception as e:
        print(Fore.RED + f"[!] Script generation failed: {e}")
        raise

    if dry_run:
        print(Fore.YELLOW + "\n[DRY RUN] Script preview complete. Exiting without generating video.")
        return {"status": "dry_run", "script": script}

    # ── Step 3: Generate voiceover ────────────────────────────────────────────
    print(Fore.CYAN + "\n[3/4] Generating voiceover...")
    try:
        from voiceover import script_to_speech
        audio_info = script_to_speech(script)
    except Exception as e:
        print(Fore.RED + f"[!] Voiceover generation failed: {e}")
        raise

    audio_duration = audio_info["duration"]
    print(Fore.GREEN + f"  [OK] Audio duration: {audio_duration:.1f}s")

    # ── Step 4: Fetch stock footage ───────────────────────────────────────────
    print(Fore.CYAN + "\n[4/4] Fetching stock footage...")
    footage_query = _get_footage_query(chosen_topic)
    footage_paths = []
    try:
        from footage_fetcher import fetch_footage
        footage_paths = fetch_footage(query=footage_query, count=4)
    except Exception as e:
        print(Fore.YELLOW + f"  [!] Footage fetch failed (using solid background): {e}")

    # ── Step 5: Compose video ─────────────────────────────────────────────────
    print(Fore.CYAN + "\n[5/5] Composing final video...")
    try:
        from video_composer import compose_video
        video_paths = compose_video(
            script=script,
            audio_path=audio_info["path"],
            audio_duration=audio_duration,
            segment_timings=audio_info.get("segment_timings", []),
            footage_paths=footage_paths,
            portrait=True,
            landscape=True,
        )
    except Exception as e:
        print(Fore.RED + f"[!] Video composition failed: {e}")
        raise

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = time.time() - start_time
    mins, secs = divmod(int(elapsed), 60)

    portrait_path = video_paths.get("portrait")
    landscape_path = video_paths.get("landscape")

    entry = {
        "id": f"vid_{int(start_time)}",
        "generated_at": datetime.now().isoformat(),
        "topic": chosen_topic,
        "title": script.get("title", ""),
        "duration": round(audio_duration, 1),
        "portrait_path": portrait_path,
        "landscape_path": landscape_path,
        "audio_path": audio_info["path"],
        "footage_clips": len(footage_paths),
        "hashtags": script.get("hashtags", []),
        "script_path": script.get("_saved_path", ""),
        "render_time_s": round(elapsed, 1),
        "status": "ready",
        "posted": {
            "tiktok": False,
            "instagram": False,
            "youtube": False,
        },
    }

    _save_metadata(entry)

    print()
    print(Fore.GREEN + Style.BRIGHT + "╔" + "═" * 58 + "╗")
    print(Fore.GREEN + Style.BRIGHT + "║" + Fore.WHITE + Style.BRIGHT +
          "       VIDEO GENERATION COMPLETE".center(58) + Fore.GREEN + Style.BRIGHT + "║")
    print(Fore.GREEN + Style.BRIGHT + "╠" + "═" * 58 + "╣")
    rows = [
        ("Title",      script.get("title", "")[:46]),
        ("Duration",   f"{audio_duration:.0f}s"),
        ("Portrait",   Path(portrait_path).name if portrait_path else "FAILED"),
        ("YouTube",    Path(landscape_path).name if landscape_path else "FAILED"),
        ("Footage",    f"{len(footage_paths)} clips"),
        ("Render",     f"{mins}m {secs}s"),
    ]
    for label, value in rows:
        line = f"  {label:<12}: {str(value):<42}"
        print(Fore.GREEN + Style.BRIGHT + "║" + Fore.WHITE + line + Fore.GREEN + Style.BRIGHT + "║")
    print(Fore.GREEN + Style.BRIGHT + "╚" + "═" * 58 + "╝")

    return entry


def generate_batch(count: int, dry_run: bool = False) -> list:
    """Generate multiple videos in sequence."""
    print(Fore.YELLOW + Style.BRIGHT + f"\n[BATCH] Generating {count} videos...")
    results = []

    # Shuffle topics for variety
    topics = SCRIPT_TOPICS.copy()
    random.shuffle(topics)

    for i in range(count):
        topic = topics[i % len(topics)]
        print(Fore.CYAN + Style.BRIGHT + f"\n{'─'*60}")
        print(Fore.CYAN + Style.BRIGHT + f"  VIDEO {i+1} of {count}")
        print(Fore.CYAN + Style.BRIGHT + f"{'─'*60}")

        try:
            result = generate_video(topic=topic, dry_run=dry_run)
            results.append(result)
            print(Fore.GREEN + f"  [OK] Video {i+1} complete")
        except Exception as e:
            print(Fore.RED + f"  [!] Video {i+1} failed: {e}")
            results.append({"status": "error", "topic": topic, "error": str(e)})

        # Brief pause between videos
        if i < count - 1:
            print(Fore.WHITE + "  Waiting 3s before next video...")
            time.sleep(3)

    successful = sum(1 for r in results if r.get("status") != "error")
    print(Fore.GREEN + Style.BRIGHT + f"\n[BATCH COMPLETE] {successful}/{count} videos generated successfully")
    return results


def run(topic: str = None, batch: int = 1, dry_run: bool = False):
    """Entry point for use by run.py."""
    if batch > 1:
        return generate_batch(batch, dry_run=dry_run)
    else:
        return generate_video(topic=topic, dry_run=dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic AI Video Generator")
    parser.add_argument("--topic",   type=str, default=None, help="Custom topic (random if omitted)")
    parser.add_argument("--batch",   type=int, default=1,    help="Number of videos to generate")
    parser.add_argument("--dry-run", action="store_true",    help="Preview script only, no video")
    args = parser.parse_args()

    if args.batch > 1:
        generate_batch(args.batch, dry_run=args.dry_run)
    else:
        generate_video(topic=args.topic, dry_run=args.dry_run)
