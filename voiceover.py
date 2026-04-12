"""
voiceover.py - RichLogic Automation
Text-to-speech using gTTS (Google Text-to-Speech, free, no API key).

Usage:
    python voiceover.py --text "Hello world"
    python voiceover.py --script data/scripts/my_script.json
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

MIN_VOICEOVER_DURATION = 45.0   # seconds — pad with silence if shorter


def _get_gtts():
    try:
        from gtts import gTTS
        return gTTS
    except ImportError:
        print(Fore.RED + "[!] gtts not installed. Run: pip install gtts")
        sys.exit(1)


def _get_audio_duration(mp3_path: Path) -> float:
    """Get audio duration in seconds using mutagen or fallback estimation."""
    # Try mutagen first (accurate)
    try:
        from mutagen.mp3 import MP3
        audio = MP3(str(mp3_path))
        return audio.info.length
    except ImportError:
        pass

    # Fallback: estimate from file size (~16KB/s for 128kbps mp3)
    size_bytes = mp3_path.stat().st_size
    estimated = size_bytes / 16000.0
    return estimated


def _pad_audio_to_minimum(mp3_path: Path, min_duration: float = MIN_VOICEOVER_DURATION) -> Path:
    """
    Pad an MP3 with silence to reach min_duration seconds.
    Tries pydub first, then ffmpeg (already required by moviepy), then returns
    the original path unchanged if neither is available.
    """
    current = _get_audio_duration(mp3_path)
    if current >= min_duration:
        return mp3_path

    silence_needed = min_duration - current
    print(Fore.CYAN + f"  [TTS] Padding audio: {current:.1f}s → {min_duration:.1f}s "
                      f"(+{silence_needed:.1f}s silence)")

    padded_path = mp3_path.parent / (mp3_path.stem + "_padded.mp3")

    # ── Try pydub ──────────────────────────────────────────────────────────
    try:
        from pydub import AudioSegment
        audio = AudioSegment.from_mp3(str(mp3_path))
        silence = AudioSegment.silent(duration=int(silence_needed * 1000))
        (audio + silence).export(str(padded_path), format="mp3")
        print(Fore.GREEN + f"  [TTS] Padded with pydub: {padded_path.name}")
        return padded_path
    except ImportError:
        pass
    except Exception as e:
        print(Fore.YELLOW + f"  [TTS] pydub pad failed: {e}")

    # ── Try ffmpeg (moviepy dependency) ────────────────────────────────────
    try:
        import subprocess
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(mp3_path),
                "-af", f"apad=pad_dur={silence_needed:.2f}",
                "-c:a", "libmp3lame", "-q:a", "2",
                str(padded_path),
            ],
            capture_output=True,
            timeout=60,
        )
        if result.returncode == 0:
            print(Fore.GREEN + f"  [TTS] Padded with ffmpeg: {padded_path.name}")
            return padded_path
        else:
            print(Fore.YELLOW + f"  [TTS] ffmpeg pad failed (rc={result.returncode})")
    except Exception as e:
        print(Fore.YELLOW + f"  [TTS] ffmpeg pad error: {e}")

    # ── Fallback: return original ───────────────────────────────────────────
    print(Fore.YELLOW + "  [TTS] Could not pad audio — using original duration")
    return mp3_path


def text_to_speech(text: str, output_path: Path = None, lang: str = "en", slow: bool = False) -> dict:
    """
    Convert text to speech MP3 using gTTS.

    Returns:
        {"path": str, "duration": float}
    """
    gTTS = _get_gtts()

    audio_dir = Path("videos") / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    if output_path is None:
        ts = int(time.time())
        output_path = audio_dir / f"voiceover_{ts}.mp3"

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(Fore.CYAN + f"  [TTS] Converting {len(text)} chars to speech...")

    try:
        tts = gTTS(text=text, lang=lang, slow=slow)
        tts.save(str(output_path))
    except Exception as e:
        print(Fore.RED + f"  [TTS] Error: {e}")
        raise

    # Pad to minimum duration so short scripts still produce full-length videos
    output_path = _pad_audio_to_minimum(output_path)

    duration = _get_audio_duration(output_path)
    size_kb = output_path.stat().st_size / 1024

    print(Fore.GREEN + f"  [TTS] Saved: {output_path.name} ({size_kb:.1f}KB, ~{duration:.1f}s)")

    return {
        "path": str(output_path),
        "duration": duration,
    }


def script_to_speech(script: dict, output_dir: Path = None) -> dict:
    """
    Convert a full script dict to a single combined voiceover MP3.
    Concatenates hook + all segments + cta into one audio file.

    Returns:
        {"path": str, "duration": float, "segment_timings": [...]}
    """
    audio_dir = Path("videos") / "audio"
    if output_dir:
        audio_dir = Path(output_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)

    # Build full narration text
    parts = []
    if script.get("hook"):
        parts.append(script["hook"])
    for seg in script.get("segments", []):
        parts.append(seg["text"])
    if script.get("cta"):
        parts.append(script["cta"])

    full_text = "  ".join(parts)  # double space = slight natural pause

    ts = int(time.time())
    safe_title = "".join(c for c in script.get("title", "voiceover") if c.isalnum() or c in " _")[:30]
    safe_title = safe_title.strip().replace(" ", "_")
    out_path = audio_dir / f"{ts}_{safe_title}.mp3"

    print(Fore.CYAN + Style.BRIGHT + "\n[VOICEOVER] Generating voiceover...")
    print(Fore.WHITE + f"  Script: {script.get('title', 'Untitled')}")
    print(Fore.WHITE + f"  Text length: {len(full_text)} characters")

    result = text_to_speech(full_text, output_path=out_path)

    # Estimate per-segment timings based on character ratio
    total_chars = len(full_text)
    actual_duration = result["duration"]
    timings = []
    cursor = 0.0

    if script.get("hook"):
        hook_chars = len(script["hook"])
        hook_dur = (hook_chars / total_chars) * actual_duration
        timings.append({"text": script["hook"], "start": cursor, "end": cursor + hook_dur, "type": "hook"})
        cursor += hook_dur

    for seg in script.get("segments", []):
        seg_chars = len(seg["text"])
        seg_dur = (seg_chars / total_chars) * actual_duration
        timings.append({"text": seg["text"], "start": cursor, "end": cursor + seg_dur, "type": "segment"})
        cursor += seg_dur

    if script.get("cta"):
        cta_chars = len(script["cta"])
        cta_dur = (cta_chars / total_chars) * actual_duration
        timings.append({"text": script["cta"], "start": cursor, "end": cursor + cta_dur, "type": "cta"})

    result["segment_timings"] = timings
    print(Fore.GREEN + f"  [OK] Voiceover ready: {actual_duration:.1f}s")
    return result


def run(script: dict = None, text: str = None) -> dict:
    """Entry point for use by other modules."""
    if script:
        return script_to_speech(script)
    elif text:
        return text_to_speech(text)
    else:
        raise ValueError("Provide either a script dict or text string")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic Voiceover Generator")
    parser.add_argument("--text", type=str, help="Text to convert to speech")
    parser.add_argument("--script", type=str, help="Path to script JSON file")
    parser.add_argument("--output", type=str, default=None, help="Output MP3 path")
    parser.add_argument("--lang", type=str, default="en", help="Language code (default: en)")
    args = parser.parse_args()

    if args.script:
        with open(args.script, encoding="utf-8") as f:
            script_data = json.load(f)
        result = script_to_speech(script_data)
        print(Fore.CYAN + f"\nOutput: {result['path']}")
        print(Fore.CYAN + f"Duration: {result['duration']:.1f}s")
    elif args.text:
        out = Path(args.output) if args.output else None
        result = text_to_speech(args.text, output_path=out, lang=args.lang)
        print(Fore.CYAN + f"\nOutput: {result['path']}")
        print(Fore.CYAN + f"Duration: {result['duration']:.1f}s")
    else:
        print(Fore.RED + "[!] Provide --text or --script")
        sys.exit(1)
