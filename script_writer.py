"""
script_writer.py - RichLogic Automation
AI-powered script generation using OpenAI GPT-4o-mini.

Usage:
    python script_writer.py                   # generate a script on a random topic
    python script_writer.py --topic "custom"  # specific topic
    python script_writer.py --dry-run         # preview without saving
"""

import argparse
import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

SCRIPT_TOPICS = [
    "A little-known historical fact that will change how you see the world",
    "The mindset habit that separates millionaires from everyone else",
    "A true success story most people have never heard",
    "The financial secret they dont teach in school",
    "A psychological fact about money and success",
]

SYSTEM_PROMPT = """You are a calm, authoritative short-form video scriptwriter for RichLogic,
a finance and motivation brand. You write engaging 60-90 second scripts that feel like
a trusted mentor sharing a powerful insight.

Style guidelines:
- Calm storyteller tone, factual, no filler words
- Hook the viewer in the first 5 seconds
- Present 3-5 clear, punchy facts or story beats
- End with a strong call to action
- Never say "um", "like", "you know", or use clickbait exaggeration
- Write conversationally — as spoken words, not written text
- Keep sentences short (under 20 words each)
"""

SCRIPT_PROMPT_TEMPLATE = """Write a 60-90 second short-form video script on this topic:
"{topic}"

Return ONLY valid JSON in this exact format:
{{
  "title": "Short catchy title for the video",
  "hook": "Opening sentence for first 5 seconds — must grab attention immediately",
  "segments": [
    {{"text": "sentence or two of the script", "duration": 8}},
    {{"text": "next part", "duration": 8}},
    {{"text": "next part", "duration": 8}},
    {{"text": "next part", "duration": 8}},
    {{"text": "next part", "duration": 8}},
    {{"text": "closing point before CTA", "duration": 8}}
  ],
  "cta": "Follow RichLogic for more",
  "hashtags": ["#richlogic", "#facts", "#motivation", "#finance", "#mindset", "#success"],
  "total_duration": 85
}}

Rules:
- segments should total 60-75 seconds of speech
- hook should be 5 seconds
- cta should be 10 seconds
- total_duration = hook + all segment durations + cta
- Make it genuinely interesting and educational
- Use real facts or plausible success story narratives
"""


def get_openai_client():
    """Initialize OpenAI client."""
    try:
        from openai import OpenAI
    except ImportError:
        print(Fore.RED + "[!] openai package not installed. Run: pip install openai")
        sys.exit(1)

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(Fore.RED + "[!] OPENAI_API_KEY not set in .env")
        sys.exit(1)

    return OpenAI(api_key=api_key)


def generate_script(topic: str = None, dry_run: bool = False) -> dict:
    """Generate a script for the given topic using GPT-4o-mini."""
    if not topic:
        topic = random.choice(SCRIPT_TOPICS)

    print(Fore.CYAN + Style.BRIGHT + "\n[SCRIPT WRITER] Generating script...")
    print(Fore.WHITE + f"  Topic: {topic}")

    client = get_openai_client()

    prompt = SCRIPT_PROMPT_TEMPLATE.format(topic=topic)

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        print(Fore.RED + f"[!] OpenAI API error: {e}")
        raise

    raw = response.choices[0].message.content
    try:
        script = json.loads(raw)
    except json.JSONDecodeError as e:
        print(Fore.RED + f"[!] Failed to parse script JSON: {e}")
        print(Fore.YELLOW + f"Raw response:\n{raw}")
        raise

    # Validate required fields
    required = ["title", "hook", "segments", "cta", "hashtags", "total_duration"]
    for field in required:
        if field not in script:
            raise ValueError(f"Script missing required field: {field}")

    # Recalculate total duration from segments
    hook_dur = 5
    cta_dur = 10
    segments_dur = sum(seg.get("duration", 8) for seg in script["segments"])
    script["total_duration"] = hook_dur + segments_dur + cta_dur
    script["topic"] = topic
    script["generated_at"] = datetime.now().isoformat()

    print(Fore.GREEN + f"  [OK] Script generated: \"{script['title']}\"")
    print(Fore.WHITE + f"  Total duration: {script['total_duration']}s | Segments: {len(script['segments'])}")

    if dry_run:
        _print_script_preview(script)
        return script

    # Save to data/scripts/
    scripts_dir = Path("data") / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = "".join(c for c in script["title"] if c.isalnum() or c in " _-")[:40]
    safe_title = safe_title.replace(" ", "_")
    out_path = scripts_dir / f"{ts}_{safe_title}.json"

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)

    print(Fore.GREEN + f"  [OK] Script saved to {out_path}")
    script["_saved_path"] = str(out_path)
    return script


def _print_script_preview(script: dict):
    """Print a nicely formatted script preview."""
    print()
    print(Fore.YELLOW + Style.BRIGHT + "╔" + "═" * 58 + "╗")
    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE + Style.BRIGHT +
          f"  {script['title'][:54]:<54}  " + Fore.YELLOW + Style.BRIGHT + "║")
    print(Fore.YELLOW + Style.BRIGHT + "╠" + "═" * 58 + "╣")

    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.CYAN + f"  HOOK (0-5s)".ljust(58) + Fore.YELLOW + Style.BRIGHT + "║")
    hook_lines = _wrap_text(script["hook"], 54)
    for line in hook_lines:
        print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE + f"    {line:<54}" + Fore.YELLOW + Style.BRIGHT + "║")

    t = 5
    for i, seg in enumerate(script["segments"]):
        dur = seg.get("duration", 8)
        print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.CYAN +
              f"  SEGMENT {i+1} ({t}s-{t+dur}s)".ljust(58) + Fore.YELLOW + Style.BRIGHT + "║")
        for line in _wrap_text(seg["text"], 54):
            print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE + f"    {line:<54}" + Fore.YELLOW + Style.BRIGHT + "║")
        t += dur

    print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.CYAN + f"  CTA ({t}s-{t+10}s)".ljust(58) + Fore.YELLOW + Style.BRIGHT + "║")
    for line in _wrap_text(script["cta"], 54):
        print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.WHITE + f"    {line:<54}" + Fore.YELLOW + Style.BRIGHT + "║")

    tags = " ".join(script.get("hashtags", []))
    print(Fore.YELLOW + Style.BRIGHT + "╠" + "═" * 58 + "╣")
    for line in _wrap_text(tags, 56):
        print(Fore.YELLOW + Style.BRIGHT + "║" + Fore.MAGENTA + f"  {line:<56}" + Fore.YELLOW + Style.BRIGHT + "║")
    print(Fore.YELLOW + Style.BRIGHT + "╚" + "═" * 58 + "╝")
    print()


def _wrap_text(text: str, width: int) -> list:
    """Simple word-wrap."""
    words = text.split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 <= width:
            current = (current + " " + word).strip()
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def run(topic: str = None, dry_run: bool = False) -> dict:
    """Entry point for use by other modules."""
    return generate_script(topic=topic, dry_run=dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic AI Script Writer")
    parser.add_argument("--topic", type=str, default=None, help="Custom topic for the script")
    parser.add_argument("--dry-run", action="store_true", help="Preview script without saving")
    args = parser.parse_args()
    generate_script(topic=args.topic, dry_run=args.dry_run)
