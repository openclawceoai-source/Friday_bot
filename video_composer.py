"""
video_composer.py - RichLogic Automation
Assembles stock footage, voiceover, and text overlays into a finished MP4.
Produces viral-style TikTok/Reels content with Ken Burns effects, styled
text overlays, animated progress bar, and ambient background music.

Requires: moviepy, Pillow, numpy
"""

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from colorama import init, Fore, Style
from dotenv import load_dotenv

init(autoreset=True)
load_dotenv()

# Output dimensions
PORTRAIT_SIZE = (1080, 1920)    # TikTok / Instagram Reels / YouTube Shorts
LANDSCAPE_SIZE = (1920, 1080)   # YouTube standard

# Visual constants
TEXT_FONT_SIZE = 72
WATERMARK_FONT_SIZE = 30
FADE_DURATION = 0.4
OVERLAY_OPACITY = 0.45
KEN_BURNS_ZOOM_START = 1.0
KEN_BURNS_ZOOM_END = 1.1


def _get_moviepy():
    try:
        import moviepy.editor as mpy
        return mpy
    except ImportError:
        print(Fore.RED + "[!] moviepy not installed. Run: pip install moviepy")
        sys.exit(1)


def _get_pil():
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except ImportError:
        print(Fore.RED + "[!] Pillow not installed. Run: pip install Pillow")
        sys.exit(1)


def _get_resample():
    """Return the correct PIL resampling filter regardless of Pillow version."""
    from PIL import Image
    try:
        return Image.Resampling.LANCZOS
    except AttributeError:
        return Image.LANCZOS


def _load_bold_font(size: int):
    """Load a bold TTF font at the given size, falling back to PIL default."""
    from PIL import ImageFont
    candidates = [
        "arialbd.ttf",
        "Arial_Bold.ttf",
        "DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/Arial_Bold.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except (IOError, OSError):
            continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


def _draw_rounded_rect(draw, xy, radius: int, fill):
    """Draw a rounded rectangle using a PIL ImageDraw instance."""
    x1, y1, x2, y2 = xy
    r = min(radius, max(1, (x2 - x1) // 2), max(1, (y2 - y1) // 2))
    draw.ellipse([x1, y1, x1 + r * 2, y1 + r * 2], fill=fill)
    draw.ellipse([x2 - r * 2, y1, x2, y1 + r * 2], fill=fill)
    draw.ellipse([x1, y2 - r * 2, x1 + r * 2, y2], fill=fill)
    draw.ellipse([x2 - r * 2, y2 - r * 2, x2, y2], fill=fill)
    draw.rectangle([x1 + r, y1, x2 - r, y2], fill=fill)
    draw.rectangle([x1, y1 + r, x2, y2 - r], fill=fill)


def _wrap_text_pil(draw, text: str, font, max_width: int) -> list:
    """Word-wrap text to fit within max_width pixels."""
    words = text.split()
    lines = []
    current = ""
    for word in words:
        test = (current + " " + word).strip() if current else word
        try:
            bbox = draw.textbbox((0, 0), test, font=font)
            w = bbox[2] - bbox[0]
        except AttributeError:
            w, _ = draw.textsize(test, font=font)
        if w <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [text]


def _make_text_image(text: str, size: tuple, font_size: int = TEXT_FONT_SIZE,
                     text_type: str = "segment") -> np.ndarray:
    """
    Render a styled text overlay with semi-transparent pill background.
    - Hook segments: gold (#FFD700) first line, white remainder
    - Other segments: white text
    - Positioned in the lower third of the frame (~68% down)
    """
    Image, ImageDraw, ImageFont = _get_pil()

    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font = _load_bold_font(font_size)

    h_pad = int(size[0] * 0.08)
    max_width = size[0] - (h_pad * 2)
    lines = _wrap_text_pil(draw, text, font, max_width)

    line_height = font_size + 14
    block_h = len(lines) * line_height

    # Lower-third: ~68% down the screen
    y_top = int(size[1] * 0.68)

    # Pill background
    pill_px = 36
    pill_py = 18
    pill_x1 = max(0, h_pad - pill_px)
    pill_y1 = max(0, y_top - pill_py)
    pill_x2 = min(size[0], size[0] - h_pad + pill_px)
    pill_y2 = min(size[1], y_top + block_h + pill_py)
    _draw_rounded_rect(draw, (pill_x1, pill_y1, pill_x2, pill_y2),
                       radius=28, fill=(0, 0, 0, 170))

    y = y_top
    for i, line in enumerate(lines):
        # Gold for hook type or first line, white otherwise
        if text_type == "hook" or i == 0:
            text_fill = (255, 215, 0, 255)
        else:
            text_fill = (255, 255, 255, 255)

        try:
            bbox = draw.textbbox((0, 0), line, font=font)
            text_w = bbox[2] - bbox[0]
        except AttributeError:
            text_w, _ = draw.textsize(line, font=font)

        x = (size[0] - text_w) // 2

        # Drop shadow for depth
        draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0, 200))
        draw.text((x, y), line, font=font, fill=text_fill)
        y += line_height

    return np.array(img)


def _make_watermark_image(text: str, size: tuple) -> np.ndarray:
    """Gold @RichLogic watermark with dark pill box, bottom-right corner."""
    Image, ImageDraw, ImageFont = _get_pil()

    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font = _load_bold_font(WATERMARK_FONT_SIZE)

    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
    except AttributeError:
        text_w, text_h = draw.textsize(text, font=font)

    margin = 30
    pad = 14
    x = size[0] - text_w - margin - pad
    y = size[1] - text_h - margin - pad - 50  # lift above progress bar

    _draw_rounded_rect(draw,
                       (x - pad, y - pad, x + text_w + pad, y + text_h + pad),
                       radius=10, fill=(0, 0, 0, 150))

    # Gold with shadow
    draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 160))
    draw.text((x, y), text, font=font, fill=(255, 215, 0, 230))

    return np.array(img)


def _make_solid_color_clip(color: tuple, duration: float, size: tuple):
    """Solid-color fallback background when no footage is available."""
    mpy = _get_moviepy()
    frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    frame[:] = color
    return mpy.ImageClip(frame).set_duration(duration)


def _apply_ken_burns(clip, zoom_start: float = KEN_BURNS_ZOOM_START,
                     zoom_end: float = KEN_BURNS_ZOOM_END):
    """
    Apply a slow zoom-in (Ken Burns) effect over the clip's duration.
    Zooms from zoom_start (1.0x) to zoom_end (1.1x) for a cinematic feel.
    """
    duration = clip.duration

    def zoom_frame(get_frame, t):
        frame = get_frame(t)
        progress = t / duration if duration > 0 else 0
        zoom = zoom_start + (zoom_end - zoom_start) * progress
        h, w = frame.shape[:2]
        new_h = max(1, int(h / zoom))
        new_w = max(1, int(w / zoom))
        y0 = (h - new_h) // 2
        x0 = (w - new_w) // 2
        cropped = frame[y0:y0 + new_h, x0:x0 + new_w]
        from PIL import Image as PILImg
        try:
            rs = PILImg.Resampling.LANCZOS
        except AttributeError:
            rs = PILImg.LANCZOS
        resized = PILImg.fromarray(cropped.astype(np.uint8)).resize((w, h), rs)
        return np.array(resized)

    return clip.fl(zoom_frame)


def _make_progress_bar_clip(duration: float, size: tuple):
    """
    Animated gold progress bar at the very bottom of the frame.
    Includes a bright glow at the leading edge.
    """
    mpy = _get_moviepy()
    bar_h = 6
    bar_y = size[1] - 40

    def make_frame(t):
        frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        progress = min(t / duration, 1.0) if duration > 0 else 0
        bar_w = int(size[0] * progress)
        if bar_w > 0:
            frame[bar_y:bar_y + bar_h, :bar_w] = [255, 215, 0]
            glow_w = min(24, bar_w)
            frame[bar_y:bar_y + bar_h, bar_w - glow_w:bar_w] = [255, 245, 140]
        return frame

    return mpy.VideoClip(make_frame, duration=duration).set_opacity(0.85)


def _generate_bg_music(duration: float, sample_rate: int = 44100,
                       volume: float = 0.07) -> np.ndarray:
    """
    Generate a simple ambient A-major chord as background music.
    Returns a stereo float32 array shaped (n_samples, 2).
    """
    n = int(sample_rate * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # A major chord: A2 sub-bass + A3 root + C#4 third + E4 fifth
    wave = (
        0.40 * np.sin(2 * np.pi * 110 * t) +
        0.35 * np.sin(2 * np.pi * 220 * t) +
        0.15 * np.sin(2 * np.pi * 277 * t) +
        0.10 * np.sin(2 * np.pi * 330 * t)
    )

    # Slow fade in/out (1 second each)
    fade_n = min(sample_rate, n // 4)
    wave[:fade_n] *= np.linspace(0, 1, fade_n)
    wave[-fade_n:] *= np.linspace(1, 0, fade_n)

    max_val = np.max(np.abs(wave))
    if max_val > 0:
        wave = wave / max_val * volume

    return np.column_stack([wave, wave]).astype(np.float32)


def _load_footage_clips(clip_paths: list, target_duration: float, size: tuple):
    """
    Load each clip, scale-to-fill the target size, center-crop, apply Ken Burns,
    then loop/concatenate to reach target_duration.
    """
    mpy = _get_moviepy()
    clips = []

    for path in clip_paths:
        try:
            clip = mpy.VideoFileClip(str(path))

            # Scale to fill (no letterboxing)
            scale = max(size[0] / clip.w, size[1] / clip.h)
            new_w = int(clip.w * scale)
            new_h = int(clip.h * scale)
            clip = clip.resize(newsize=(new_w, new_h))

            # Center crop to exact target dimensions
            clip = clip.crop(
                x_center=new_w / 2, y_center=new_h / 2,
                width=size[0], height=size[1]
            )

            # Ken Burns slow zoom
            clip = _apply_ken_burns(clip)

            clips.append(clip)
        except Exception as e:
            print(Fore.YELLOW + f"  [COMPOSER] Skipping clip {Path(path).name}: {e}")

    if not clips:
        return _make_solid_color_clip((15, 20, 40), target_duration, size)

    # Loop clips to fill the full duration
    total_avail = sum(c.duration for c in clips)
    if total_avail < target_duration:
        loops_needed = int(target_duration / total_avail) + 2
        clips = clips * loops_needed

    combined = mpy.concatenate_videoclips(clips, method="compose")
    combined = combined.subclip(0, target_duration)
    return combined


def compose_video(
    script: dict,
    audio_path: str,
    audio_duration: float,
    segment_timings: list,
    footage_paths: list,
    output_dir: Path = None,
    portrait: bool = True,
    landscape: bool = True,
) -> dict:
    """
    Compose the final video from all components.

    Layers (bottom to top):
      1. Background footage (with Ken Burns zoom)
      2. Dark overlay for readability
      3. Text overlays (pill background, gold/white styled text)
      4. Animated progress bar
      5. @RichLogic watermark

    Returns:
        {"portrait": str or None, "landscape": str or None}
    """
    mpy = _get_moviepy()

    if output_dir is None:
        output_dir = Path("videos") / "output"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ts = int(time.time())
    safe_title = "".join(
        c for c in script.get("title", "video") if c.isalnum() or c in " _"
    )[:30].strip().replace(" ", "_")

    print(Fore.CYAN + Style.BRIGHT + "\n[VIDEO COMPOSER] Assembling video...")
    print(Fore.WHITE + f"  Title: {script.get('title', 'Untitled')}")
    print(Fore.WHITE + f"  Duration: {audio_duration:.1f}s | Footage clips: {len(footage_paths)}")

    if portrait and landscape:
        modes = ["portrait", "landscape"]
    elif portrait:
        modes = ["portrait"]
    else:
        modes = ["landscape"]

    results = {}

    for mode in modes:
        size = PORTRAIT_SIZE if mode == "portrait" else LANDSCAPE_SIZE
        folder = output_dir if mode == "portrait" else Path("videos") / "youtube"
        folder.mkdir(parents=True, exist_ok=True)

        out_path = folder / f"{ts}_{safe_title}_{mode}.mp4"

        print(Fore.CYAN + f"\n  [COMPOSER] Building {mode} ({size[0]}x{size[1]})...")

        # ── 1. Background footage with Ken Burns zoom ──────────────────────
        bg_clip = _load_footage_clips(footage_paths, audio_duration, size)

        # ── 2. Dark overlay for text readability ───────────────────────────
        overlay_arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        dark_clip = (
            mpy.ImageClip(overlay_arr)
            .set_duration(audio_duration)
            .set_opacity(OVERLAY_OPACITY)
        )

        # ── 3. Voiceover + ambient background music ────────────────────────
        audio_clip = mpy.AudioFileClip(str(audio_path))
        if audio_clip.duration > audio_duration + 0.5:
            audio_clip = audio_clip.subclip(0, audio_duration)

        print(Fore.WHITE + "  [COMPOSER] Mixing background music...")
        try:
            bg_music_arr = _generate_bg_music(audio_duration)
            bg_music_clip = mpy.AudioArrayClip(bg_music_arr, fps=44100)
            final_audio = mpy.CompositeAudioClip([audio_clip, bg_music_clip])
        except Exception as e:
            print(Fore.YELLOW + f"  [COMPOSER] Background music skipped: {e}")
            final_audio = audio_clip

        # ── 4. Text overlay clips ──────────────────────────────────────────
        text_clips = []
        for seg in segment_timings:
            start = seg["start"]
            end = seg["end"]
            dur = end - start
            if dur <= 0:
                continue

            text_arr = _make_text_image(
                seg["text"], size,
                text_type=seg.get("type", "segment")
            )
            txt_clip = (
                mpy.ImageClip(text_arr)
                .set_start(start)
                .set_duration(dur)
                .crossfadein(0.2)
                .crossfadeout(0.2)
            )
            text_clips.append(txt_clip)

        # ── 5. Animated progress bar ───────────────────────────────────────
        progress_clip = _make_progress_bar_clip(audio_duration, size)

        # ── 6. Gold @RichLogic watermark ───────────────────────────────────
        wm_arr = _make_watermark_image("@RichLogic", size)
        wm_clip = mpy.ImageClip(wm_arr).set_duration(audio_duration)

        # ── 7. Composite all layers ────────────────────────────────────────
        all_clips = [bg_clip, dark_clip] + text_clips + [progress_clip, wm_clip]
        final = mpy.CompositeVideoClip(all_clips, size=size)
        final = final.set_audio(final_audio)
        final = final.fadein(FADE_DURATION).fadeout(FADE_DURATION)

        # ── 8. Export ──────────────────────────────────────────────────────
        print(Fore.WHITE + f"  [COMPOSER] Rendering {out_path.name}...")
        try:
            final.write_videofile(
                str(out_path),
                fps=30,
                codec="libx264",
                audio_codec="aac",
                preset="fast",
                ffmpeg_params=["-crf", "23"],
                logger=None,
                threads=4,
            )
            size_mb = out_path.stat().st_size / (1024 * 1024)
            print(Fore.GREEN + f"  [OK] {mode}: {out_path.name} ({size_mb:.1f}MB)")
            results[mode] = str(out_path)
        except Exception as e:
            print(Fore.RED + f"  [COMPOSER] Render failed ({mode}): {e}")
            results[mode] = None

        try:
            final.close()
            bg_clip.close()
            audio_clip.close()
        except Exception:
            pass

    return results


def run(script: dict, audio_info: dict, footage_paths: list) -> dict:
    """Entry point for use by other modules."""
    return compose_video(
        script=script,
        audio_path=audio_info["path"],
        audio_duration=audio_info["duration"],
        segment_timings=audio_info.get("segment_timings", []),
        footage_paths=footage_paths,
    )
