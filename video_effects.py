"""
video_effects.py - RichLogic Automation
Visual effects and animation functions for MoviePy clips.
Provides cinematic grading, animated text, transitions, and captions.

All functions accept/return MoviePy clip objects.
"""

import sys
from pathlib import Path

import numpy as np
from colorama import init, Fore

init(autoreset=True)


def _get_moviepy():
    try:
        import moviepy.editor as mpy
        return mpy
    except ImportError:
        print(Fore.RED + "[!] moviepy not installed: pip install moviepy")
        sys.exit(1)


def _get_pil():
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
        return Image, ImageDraw, ImageFont, ImageFilter
    except ImportError:
        print(Fore.RED + "[!] Pillow not installed: pip install Pillow")
        sys.exit(1)


def _load_font(size: int, bold: bool = True):
    from PIL import ImageFont
    candidates = [
        "arialbd.ttf" if bold else "arial.ttf",
        "Arial_Bold.ttf" if bold else "Arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/Arial.ttf",
    ]
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def _text_size(draw, text: str, font) -> tuple:
    try:
        bb = draw.textbbox((0, 0), text, font=font)
        return bb[2] - bb[0], bb[3] - bb[1]
    except AttributeError:
        return draw.textsize(text, font=font)


# ── Text animation clips ───────────────────────────────────────────────────────

def typewriter_text(
    text: str,
    duration: float,
    size: tuple,
    font_size: int = 72,
    color: tuple = (255, 215, 0),   # gold
    bg_color: tuple = (0, 0, 0, 160),
) -> object:
    """
    Creates a text clip where letters appear one by one (typewriter effect).
    Each character reveals over the clip's duration.
    """
    mpy = _get_moviepy()
    Image, ImageDraw, ImageFont, _ = _get_pil()

    font = _load_font(font_size)
    char_interval = duration / max(len(text), 1)

    def make_frame(t):
        # How many chars to show at time t
        n_chars = min(len(text), int(t / char_interval) + 1)
        visible = text[:n_chars]

        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        w, h = _text_size(draw, text, font)   # full text width for stable bg
        x = (size[0] - w) // 2
        y = int(size[1] * 0.72)

        # Pill background
        pad = 20
        bg = Image.new("RGBA", size, (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg)
        bg_draw.rounded_rectangle(
            [x - pad, y - pad, x + w + pad, y + h + pad],
            radius=16, fill=bg_color
        )
        img = Image.alpha_composite(img, bg)
        draw = ImageDraw.Draw(img)

        if visible:
            draw.text((x + 2, y + 2), visible, font=font, fill=(0, 0, 0, 180))
            draw.text((x, y), visible, font=font, fill=(*color, 255))

        return np.array(img.convert("RGB"))

    clip = mpy.VideoClip(make_frame, duration=duration)
    clip = clip.set_opacity(0.95)
    return clip


def animated_text_clip(
    text: str,
    duration: float,
    size: tuple,
    animation: str = "fly_in",
    font_size: int = 80,
    color: tuple = (255, 255, 255),
    bg_color: tuple = (0, 0, 0, 180),
) -> object:
    """
    Text clip with an entrance animation.
    animation options: 'fly_in' (from bottom), 'drop_in' (from top), 'fade_in'
    """
    mpy = _get_moviepy()
    Image, ImageDraw, ImageFont, _ = _get_pil()

    font = _load_font(font_size)
    hold_start = 0.35   # seconds to finish animation

    def make_frame(t):
        progress = min(t / hold_start, 1.0)

        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        w, h = _text_size(draw, text, font)
        base_x = (size[0] - w) // 2
        base_y = int(size[1] * 0.70)

        # Compute animated position
        if animation == "fly_in":
            offset = int((1 - _ease_out(progress)) * size[1] * 0.15)
            y = base_y + offset
        elif animation == "drop_in":
            offset = int((1 - _ease_out(progress)) * -size[1] * 0.10)
            y = base_y + offset
        else:  # fade_in: no movement
            y = base_y

        alpha = int(255 * _ease_out(progress))

        pad = 24
        bg = Image.new("RGBA", size, (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg)
        r, g, b, a = (*bg_color[:3], int(bg_color[3] * _ease_out(progress))) if len(bg_color) == 4 else (*bg_color, int(180 * _ease_out(progress)))
        bg_draw.rounded_rectangle(
            [base_x - pad, y - pad, base_x + w + pad, y + h + pad],
            radius=20, fill=(r, g, b, a)
        )
        img = Image.alpha_composite(img, bg)
        draw = ImageDraw.Draw(img)

        draw.text((base_x + 2, y + 2), text, font=font,
                  fill=(0, 0, 0, min(alpha, 180)))
        draw.text((base_x, y), text, font=font,
                  fill=(*color, alpha))

        return np.array(img.convert("RGB"))

    clip = mpy.VideoClip(make_frame, duration=duration)
    return clip


def word_by_word_clip(
    text: str,
    duration: float,
    size: tuple,
    font_size: int = 90,
    color: tuple = (255, 255, 255),
    highlight_color: tuple = (255, 215, 0),
) -> object:
    """
    CapCut-style: each word pops in, highlighted briefly then stays normal.
    The newest word is in highlight_color; older words are in color.
    """
    mpy = _get_moviepy()
    Image, ImageDraw, ImageFont, _ = _get_pil()

    font = _load_font(font_size)
    words = text.split()
    if not words:
        words = [""]

    word_duration = duration / len(words)

    def make_frame(t):
        current_word_idx = min(int(t / word_duration), len(words) - 1)
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Layout: multi-line word wrapping
        max_w = int(size[0] * 0.85)
        lines = []
        line = []
        for w in words:
            test_line = line + [w]
            line_text = " ".join(test_line)
            tw, _ = _text_size(draw, line_text, font)
            if tw > max_w and line:
                lines.append(line)
                line = [w]
            else:
                line = test_line
        if line:
            lines.append(line)

        lh = font_size + 10
        total_h = len(lines) * lh
        y_start = int(size[1] * 0.65) - total_h // 2

        # Dark background
        pad = 20
        bg = Image.new("RGBA", size, (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg)
        bg_draw.rounded_rectangle(
            [int(size[0] * 0.05), y_start - pad,
             int(size[0] * 0.95), y_start + total_h + pad],
            radius=18, fill=(0, 0, 0, 160)
        )
        img = Image.alpha_composite(img, bg)
        draw = ImageDraw.Draw(img)

        # Track word index across lines
        word_counter = 0
        y = y_start
        for line_words in lines:
            line_text = " ".join(line_words)
            lw, _ = _text_size(draw, line_text, font)
            x = (size[0] - lw) // 2

            for wi, word in enumerate(line_words):
                ww, _ = _text_size(draw, word, font)
                space_w, _ = _text_size(draw, " ", font)

                is_current = (word_counter == current_word_idx)
                is_shown = (word_counter <= current_word_idx)

                if is_shown:
                    fill = highlight_color if is_current else color
                    draw.text((x + 2, y + 2), word, font=font, fill=(0, 0, 0, 160))
                    draw.text((x, y), word, font=font, fill=(*fill, 255))

                x += ww + space_w
                word_counter += 1

            y += lh

        return np.array(img.convert("RGB"))

    return mpy.VideoClip(make_frame, duration=duration)


def _ease_out(t: float) -> float:
    """Ease-out cubic for smooth animations."""
    return 1 - (1 - t) ** 3


# ── Visual effect functions ────────────────────────────────────────────────────

def ken_burns(clip, zoom_factor: float = 1.15):
    """
    Slow zoom-in (Ken Burns effect): starts at 1.0x, ends at zoom_factor.
    """
    duration = clip.duration

    def zoom_frame(get_frame, t):
        frame = get_frame(t)
        progress = t / duration if duration > 0 else 0
        zoom = 1.0 + (zoom_factor - 1.0) * progress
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


def color_grade(clip):
    """
    Add a cinematic color grade:
    - Increase contrast
    - Slightly lift shadows (crushed blacks → lifted)
    - Warm highlights (push reds/oranges)
    - Blue-tinted shadows
    """
    def grade_frame(frame):
        f = frame.astype(np.float32) / 255.0

        # Contrast boost: S-curve approximation
        f = np.clip((f - 0.5) * 1.25 + 0.5, 0, 1)

        # Lift blacks slightly
        f = f * 0.92 + 0.04

        # Split toning: warm highlights, cool shadows
        luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
        luma = luma[:, :, np.newaxis]

        # Warm highlights: nudge red/green up, blue down in bright areas
        highlight_mask = luma ** 2
        f[:, :, 0] = np.clip(f[:, :, 0] + 0.04 * highlight_mask[:, :, 0], 0, 1)
        f[:, :, 1] = np.clip(f[:, :, 1] + 0.02 * highlight_mask[:, :, 0], 0, 1)

        # Cool shadows: nudge blue up in dark areas
        shadow_mask = (1 - luma) ** 2
        f[:, :, 2] = np.clip(f[:, :, 2] + 0.06 * shadow_mask[:, :, 0], 0, 1)

        return (np.clip(f, 0, 1) * 255).astype(np.uint8)

    return clip.fl_image(grade_frame)


def vignette(clip, strength: float = 0.55):
    """
    Add a radial dark vignette around the edges for cinematic feel.
    strength=0.55 gives a subtle but visible effect.
    """
    def add_vignette(frame):
        h, w = frame.shape[:2]
        # Build a radial gradient mask (1 at centre, 0 at edges)
        y = np.linspace(-1, 1, h)
        x = np.linspace(-1, 1, w)
        xx, yy = np.meshgrid(x, y)
        radius = np.sqrt(xx ** 2 + yy ** 2)
        mask = 1 - np.clip(radius * strength, 0, 1)
        mask = mask[:, :, np.newaxis]
        return np.clip(frame.astype(np.float32) * mask, 0, 255).astype(np.uint8)

    return clip.fl_image(add_vignette)


def glitch_transition(clip1, clip2, duration: float = 0.3):
    """
    Glitch effect between two clips: RGB channel split + noise flicker.
    Returns a clip of length duration that bridges clip1 → clip2.
    """
    mpy = _get_moviepy()

    def make_frame(t):
        progress = t / duration
        # Alternating frames from each clip with channel offsets
        if progress < 0.5:
            try:
                frame = clip1.get_frame(max(0, clip1.duration - duration + t))
            except Exception:
                frame = np.zeros((clip1.h, clip1.w, 3), dtype=np.uint8)
        else:
            try:
                frame = clip2.get_frame(t - duration / 2)
            except Exception:
                frame = np.zeros((clip2.h, clip2.w, 3), dtype=np.uint8)

        h, w = frame.shape[:2]
        glitched = frame.copy()

        # RGB channel shift
        shift = int(w * 0.03 * np.sin(t * 60))
        if shift != 0:
            glitched[:, :, 0] = np.roll(frame[:, :, 0], shift, axis=1)
            glitched[:, :, 2] = np.roll(frame[:, :, 2], -shift, axis=1)

        # Random scanline noise
        if np.random.random() < 0.5:
            row = np.random.randint(0, h)
            height = np.random.randint(2, 8)
            glitched[row:row + height, :] = np.random.randint(0, 255, (height, w, 3), dtype=np.uint8)

        return glitched

    w = clip1.w if hasattr(clip1, "w") else 1080
    h = clip1.h if hasattr(clip1, "h") else 1920
    return mpy.VideoClip(make_frame, duration=duration).set_fps(30)


def zoom_cut(clip, timestamp: float, zoom: float = 1.3, duration: float = 0.4):
    """
    Quick punch-zoom at a specific timestamp: clips from that point forward
    are zoomed in by the given factor for `duration` seconds, then returns to normal.
    Returns the full clip with the zoom inserted.
    """
    if timestamp <= 0 or timestamp >= clip.duration:
        return clip

    mpy = _get_moviepy()
    before = clip.subclip(0, timestamp)
    zoom_segment_end = min(clip.duration, timestamp + duration)
    zoom_clip = clip.subclip(timestamp, zoom_segment_end)

    def punch_zoom(get_frame, t):
        frame = get_frame(t)
        seg_dur = zoom_clip.duration
        progress = 1 - (t / seg_dur) ** 0.5  # zoom eases out over segment
        z = 1.0 + (zoom - 1.0) * progress
        h, w = frame.shape[:2]
        new_h = max(1, int(h / z))
        new_w = max(1, int(w / z))
        y0 = (h - new_h) // 2
        x0 = (w - new_w) // 2
        cropped = frame[y0:y0 + new_h, x0:x0 + new_w]
        from PIL import Image as PILImg
        try:
            rs = PILImg.Resampling.LANCZOS
        except AttributeError:
            rs = PILImg.LANCZOS
        return np.array(PILImg.fromarray(cropped.astype(np.uint8)).resize((w, h), rs))

    zoomed = zoom_clip.fl(punch_zoom)
    after = clip.subclip(zoom_segment_end) if zoom_segment_end < clip.duration else None

    parts = [before, zoomed]
    if after is not None:
        parts.append(after)

    return mpy.concatenate_videoclips(parts, method="compose")


def add_captions(clip, timings: list, size: tuple = None, font_size: int = 60):
    """
    Add word-synced captions at the bottom of the frame.

    timings: list of dicts: {"word": str, "start": float, "end": float}
    size: (width, height) — defaults to clip size
    """
    mpy = _get_moviepy()
    if not timings:
        return clip

    if size is None:
        size = (clip.w, clip.h)

    Image, ImageDraw, ImageFont, _ = _get_pil()
    font = _load_font(font_size)

    def make_caption_frame(t):
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Find active words at time t
        active_words = [seg for seg in timings if seg["start"] <= t < seg["end"]]
        if not active_words:
            return np.zeros((size[1], size[0], 4), dtype=np.uint8)

        word = active_words[0]["word"]
        tw, th = _text_size(draw, word, font)
        x = (size[0] - tw) // 2
        y = int(size[1] * 0.82)

        pad = 16
        draw.rounded_rectangle(
            [x - pad, y - pad, x + tw + pad, y + th + pad],
            radius=12, fill=(0, 0, 0, 180)
        )
        draw.text((x + 2, y + 2), word, font=font, fill=(0, 0, 0, 180))
        draw.text((x, y), word, font=font, fill=(255, 255, 255, 255))

        return np.array(img)

    caption_clip = (
        mpy.VideoClip(lambda t: make_caption_frame(t)[:, :, :3], duration=clip.duration)
    )
    caption_clip = caption_clip.set_opacity(0.95)
    return mpy.CompositeVideoClip([clip, caption_clip], size=size)


def shake_effect(clip, intensity: float = 3.0):
    """
    Subtle camera shake: random pixel offset each frame simulating handheld motion.
    intensity: max pixels to shift in any direction.
    """
    rng = np.random.default_rng(42)
    n_frames = max(1, int(clip.duration * 30))
    offsets_x = rng.integers(-int(intensity), int(intensity) + 1, size=n_frames)
    offsets_y = rng.integers(-int(intensity), int(intensity) + 1, size=n_frames)

    def shake_frame(get_frame, t):
        frame = get_frame(t)
        fidx = min(int(t * 30), n_frames - 1)
        dx = int(offsets_x[fidx])
        dy = int(offsets_y[fidx])
        return np.roll(np.roll(frame, dy, axis=0), dx, axis=1)

    return clip.fl(shake_frame)
