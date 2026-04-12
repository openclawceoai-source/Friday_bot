"""
music_library.py - RichLogic Automation
Generates royalty-free background music tracks using numpy.
Synthesizes sine wave melodies, chord progressions, and basic drum patterns.

Tracks available:
    dramatic      – minor key drone with building tension
    motivational  – uplifting major key progression
    mysterious    – ambient low-frequency with reverb simulation
    success       – bright uplifting beat

Usage:
    python music_library.py                   # generate all tracks
    python music_library.py --track dramatic  # generate one track
"""

import argparse
import sys
import wave
from pathlib import Path

import numpy as np
from colorama import init, Fore, Style

init(autoreset=True)

MUSIC_DIR = Path("videos") / "music"
SAMPLE_RATE = 44100
BPM = 90


def _ensure_dir():
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray,
                      sample_rate: int = SAMPLE_RATE):
    """Write stereo float arrays as a 16-bit PCM WAV file."""
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)))
    if peak > 0:
        left = left / peak * 0.85
        right = right / peak * 0.85
    left_pcm = (left * 32767).astype(np.int16)
    right_pcm = (right * 32767).astype(np.int16)
    stereo = np.column_stack([left_pcm, right_pcm]).flatten()

    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(stereo.tobytes())


def _fade(signal: np.ndarray, fade_in_s: float = 1.0, fade_out_s: float = 1.5) -> np.ndarray:
    """Apply linear fade in/out to a signal."""
    n = len(signal)
    fi = min(int(fade_in_s * SAMPLE_RATE), n // 3)
    fo = min(int(fade_out_s * SAMPLE_RATE), n // 3)
    result = signal.copy()
    if fi > 0:
        result[:fi] *= np.linspace(0, 1, fi)
    if fo > 0:
        result[-fo:] *= np.linspace(1, 0, fo)
    return result


def _sine(freq: float, duration: float, phase: float = 0.0, amp: float = 1.0) -> np.ndarray:
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)
    return amp * np.sin(2 * np.pi * freq * t + phase)


def _chord(freqs: list, duration: float, amp: float = 1.0) -> np.ndarray:
    """Sum of sine waves for a chord."""
    n = int(SAMPLE_RATE * duration)
    out = np.zeros(n)
    for f in freqs:
        out += _sine(f, duration, amp=amp / len(freqs))
    return out


def _kick(duration: float = 0.20) -> np.ndarray:
    """Synthesize a kick drum: frequency sweep from 150 Hz → 40 Hz."""
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = 150 * np.exp(-t * 30)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    wave = np.sin(phase)
    env = np.exp(-t * 25)
    return wave * env


def _snare(duration: float = 0.15) -> np.ndarray:
    """Synthesize a snare: noisy transient."""
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)
    noise = np.random.randn(n)
    tone = np.sin(2 * np.pi * 200 * t) * 0.3
    env = np.exp(-t * 40)
    return (noise * 0.7 + tone) * env


def _hihat(duration: float = 0.05, open_: bool = False) -> np.ndarray:
    """Synthesize a hi-hat: filtered high-freq noise."""
    n = int(SAMPLE_RATE * duration)
    noise = np.random.randn(n)
    # Simple highpass: difference
    hp = np.diff(noise, prepend=noise[0])
    decay_rate = 5 if open_ else 40
    t = np.linspace(0, duration, n, endpoint=False)
    return hp * np.exp(-t * decay_rate) * 0.4


def _build_beat_pattern(duration: float, bpm: int = BPM) -> np.ndarray:
    """
    Build a basic 4/4 drum pattern: kick on 1+3, snare on 2+4, hihat every 8th.
    Returns a mono array of `duration` seconds.
    """
    beat_sec = 60.0 / bpm
    total_samples = int(SAMPLE_RATE * duration)
    out = np.zeros(total_samples)

    kick_arr = _kick()
    snare_arr = _snare()
    hihat_arr = _hihat()

    t = 0.0
    measure_count = 0
    while t < duration:
        beat_in_measure = measure_count % 4  # 0, 1, 2, 3

        pos = int(t * SAMPLE_RATE)
        if pos >= total_samples:
            break

        # Kick: beats 1 and 3 (index 0, 2)
        if beat_in_measure in (0, 2):
            end = min(pos + len(kick_arr), total_samples)
            out[pos:end] += kick_arr[:end - pos] * 0.85

        # Snare: beats 2 and 4 (index 1, 3)
        if beat_in_measure in (1, 3):
            end = min(pos + len(snare_arr), total_samples)
            out[pos:end] += snare_arr[:end - pos] * 0.70

        # Hi-hat every 8th note (half beat)
        for half in (0, 1):
            hh_pos = pos + int(half * beat_sec * SAMPLE_RATE / 2)
            if hh_pos < total_samples:
                end = min(hh_pos + len(hihat_arr), total_samples)
                out[hh_pos:end] += hihat_arr[:end - hh_pos] * 0.35

        t += beat_sec
        measure_count += 1

    return out


# ── Track generators ──────────────────────────────────────────────────────────

def gen_dramatic(duration: float = 60.0, path: Path = None) -> Path:
    """
    Dramatic track: Am – F – C – G minor-feel progression with deep drones.
    Building intensity (layers added over time).
    """
    if path is None:
        path = MUSIC_DIR / "dramatic.wav"

    n = int(SAMPLE_RATE * duration)

    # Drone: root A + fifth E
    drone = (
        _sine(55.0, duration, amp=0.30) +    # A1 sub
        _sine(110.0, duration, amp=0.20) +   # A2
        _sine(82.41, duration, amp=0.15) +   # E2 fifth
    )

    # Chord progression: Am – F – C – G (4 bars each, roughly)
    bar = duration / 8
    chords_arr = np.zeros(n)
    prog = [
        [220.0, 261.63, 329.63],  # Am (A3, C4, E4)
        [174.61, 220.0, 261.63],  # F (F3, A3, C4)
        [261.63, 329.63, 392.0],  # C (C4, E4, G4)
        [196.0, 246.94, 293.66],  # G (G3, B3, D4)
    ]
    for i in range(8):
        start = int(i * bar * SAMPLE_RATE)
        end = min(int((i + 1) * bar * SAMPLE_RATE), n)
        chord_freqs = prog[i % 4]
        seg_dur = (end - start) / SAMPLE_RATE
        seg = _chord(chord_freqs, seg_dur, amp=0.18)
        # Apply a per-chord envelope
        seg = _fade(seg, fade_in_s=0.1, fade_out_s=0.3)
        chords_arr[start:end] += seg[:end - start]

    # Drum pattern enters after first 4 bars
    drums = _build_beat_pattern(duration)
    drums_mix = np.zeros(n)
    drum_start = int(n * 0.50)  # drums start at half-way
    drums_mix[drum_start:] = drums[drum_start:] * 0.45

    mix = drone + chords_arr + drums_mix
    left = _fade(mix, fade_in_s=2.0, fade_out_s=3.0)
    right = _fade(mix * 0.97, fade_in_s=2.1, fade_out_s=3.0)

    _write_stereo_wav(path, left, right)
    return path


def gen_motivational(duration: float = 60.0, path: Path = None) -> Path:
    """
    Motivational track: bright major key (C major) progression with uplifting feel.
    C – G – Am – F (I-V-vi-IV, the 'four chord song').
    """
    if path is None:
        path = MUSIC_DIR / "motivational.wav"

    n = int(SAMPLE_RATE * duration)
    bar = duration / 8

    melody_arr = np.zeros(n)
    bass_arr = np.zeros(n)

    # C major chord progressions
    prog = [
        ([523.25, 659.26, 783.99], 130.81),  # C (C5, E5, G5) / bass C3
        ([392.0, 493.88, 587.33], 98.0),     # G (G4, B4, D5) / bass G2
        ([440.0, 523.25, 659.26], 110.0),    # Am (A4, C5, E5) / bass A2
        ([349.23, 440.0, 523.25], 87.31),    # F (F4, A4, C5) / bass F2
    ]

    for i in range(8):
        start = int(i * bar * SAMPLE_RATE)
        end = min(int((i + 1) * bar * SAMPLE_RATE), n)
        chord_freqs, bass_freq = prog[i % 4]
        seg_dur = (end - start) / SAMPLE_RATE

        chord_seg = _chord(chord_freqs, seg_dur, amp=0.15)
        chord_seg = _fade(chord_seg, fade_in_s=0.05, fade_out_s=0.2)
        melody_arr[start:end] += chord_seg[:end - start]

        bass_seg = _sine(bass_freq, seg_dur, amp=0.25)
        bass_seg += _sine(bass_freq * 2, seg_dur, amp=0.10)
        bass_seg = _fade(bass_seg, fade_in_s=0.03, fade_out_s=0.15)
        bass_arr[start:end] += bass_seg[:end - start]

    drums = _build_beat_pattern(duration) * 0.55
    mix = melody_arr + bass_arr + drums

    left = _fade(mix, fade_in_s=1.5, fade_out_s=2.5)
    right = _fade(mix * 0.98, fade_in_s=1.6, fade_out_s=2.5)
    _write_stereo_wav(path, left, right)
    return path


def gen_mysterious(duration: float = 60.0, path: Path = None) -> Path:
    """
    Mysterious/ambient track: low Dm drone with simulated reverb via
    decaying echoes. No drums — pure atmosphere.
    """
    if path is None:
        path = MUSIC_DIR / "mysterious.wav"

    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Low droning D: D1 (36.7 Hz) and A1 (55 Hz) fifth
    base = (
        _sine(36.71, duration, amp=0.35) +
        _sine(55.0, duration, amp=0.20) +
        _sine(73.42, duration, amp=0.12) +
        _sine(110.0, duration, amp=0.08)
    )

    # Slow modulation (tremolo at 0.2 Hz)
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.2 * t)
    base *= lfo

    # Simulated reverb: sum of delayed+attenuated copies
    def simple_reverb(signal, n_echoes=6, delay_ms=80, decay=0.55):
        out = signal.copy()
        delay_samples = int(delay_ms * SAMPLE_RATE / 1000)
        for i in range(1, n_echoes + 1):
            offset = delay_samples * i
            if offset < len(signal):
                out[offset:] += signal[:-offset] * (decay ** i)
        return out

    wet = simple_reverb(base)

    # High shimmer: very soft overtone
    shimmer = _sine(880.0, duration, amp=0.04) * np.sin(2 * np.pi * 0.05 * t + 1.0)
    mix = wet + shimmer

    left = _fade(mix, fade_in_s=3.0, fade_out_s=4.0)
    right = _fade(np.roll(mix, int(0.02 * SAMPLE_RATE)), fade_in_s=3.1, fade_out_s=4.0)
    _write_stereo_wav(path, left, right)
    return path


def gen_success(duration: float = 60.0, path: Path = None) -> Path:
    """
    Success track: bright, upbeat G major with punchy drums at 95 BPM.
    Celebratory energy — use for reveals and wins.
    """
    if path is None:
        path = MUSIC_DIR / "success.wav"

    n = int(SAMPLE_RATE * duration)
    bar = duration / 8

    melody_arr = np.zeros(n)
    bass_arr = np.zeros(n)

    # G major progression: G – D – Em – C (I-V-vi-IV in G)
    prog = [
        ([392.0, 493.88, 587.33], 98.0),     # G / G2
        ([587.33, 740.0, 880.0], 146.83),    # D / D3
        ([659.26, 783.99, 987.77], 164.81),  # Em / E3
        ([523.25, 659.26, 783.99], 130.81),  # C / C3
    ]

    for i in range(8):
        start = int(i * bar * SAMPLE_RATE)
        end = min(int((i + 1) * bar * SAMPLE_RATE), n)
        chord_freqs, bass_freq = prog[i % 4]
        seg_dur = (end - start) / SAMPLE_RATE

        chord_seg = _chord(chord_freqs, seg_dur, amp=0.13)
        chord_seg = _fade(chord_seg, fade_in_s=0.03, fade_out_s=0.15)
        melody_arr[start:end] += chord_seg[:end - start]

        bass_seg = _sine(bass_freq, seg_dur, amp=0.30)
        bass_seg = _fade(bass_seg, fade_in_s=0.02, fade_out_s=0.10)
        bass_arr[start:end] += bass_seg[:end - start]

    # Slightly faster drums for energy
    drums = _build_beat_pattern(duration, bpm=95) * 0.60
    mix = melody_arr + bass_arr + drums

    left = _fade(mix, fade_in_s=1.0, fade_out_s=2.0)
    right = _fade(mix * 0.97, fade_in_s=1.0, fade_out_s=2.0)
    _write_stereo_wav(path, left, right)
    return path


# ── Public API ─────────────────────────────────────────────────────────────────

TRACK_GENERATORS = {
    "dramatic":     gen_dramatic,
    "motivational": gen_motivational,
    "mysterious":   gen_mysterious,
    "success":      gen_success,
}


def generate_all_tracks(duration: float = 60.0, force: bool = False) -> dict:
    """
    Generate all background music tracks. Returns {name: path_str}.
    Skips tracks that already exist unless force=True.
    """
    _ensure_dir()
    paths = {}

    print(Fore.CYAN + Style.BRIGHT + "\n[MUSIC] Generating background music tracks...")

    for name, gen_fn in TRACK_GENERATORS.items():
        out_path = MUSIC_DIR / f"{name}.wav"
        if out_path.exists() and not force:
            size_kb = out_path.stat().st_size / 1024
            print(Fore.WHITE + f"  [SKIP] {name}.wav ({size_kb:.0f} KB, already exists)")
            paths[name] = str(out_path)
            continue

        try:
            result = gen_fn(duration=duration, path=out_path)
            size_kb = result.stat().st_size / 1024
            print(Fore.GREEN + f"  [OK]   {name}.wav ({size_kb:.0f} KB)")
            paths[name] = str(result)
        except Exception as e:
            print(Fore.RED + f"  [!]   {name}.wav failed: {e}")
            paths[name] = None

    return paths


def get_track_path(name: str, duration: float = 60.0, auto_generate: bool = True) -> str | None:
    """
    Return the file path for a named music track.
    Auto-generates if not present and auto_generate=True.
    """
    _ensure_dir()
    path = MUSIC_DIR / f"{name}.wav"
    if path.exists():
        return str(path)

    if auto_generate and name in TRACK_GENERATORS:
        try:
            result = TRACK_GENERATORS[name](duration=duration, path=path)
            return str(result)
        except Exception as e:
            print(Fore.YELLOW + f"[MUSIC] Could not generate {name}: {e}")
            return None

    print(Fore.YELLOW + f"[MUSIC] Unknown track: {name}. Options: {list(TRACK_GENERATORS)}")
    return None


def mix_music_with_voice(
    voice_path: str,
    music_track: str,
    voice_vol: float = 1.0,
    music_vol: float = 0.15,
) -> object:
    """
    Mix a voiceover clip with a background music track.
    Returns a MoviePy CompositeAudioClip.

    voice_path:  path to voiceover WAV/MP3
    music_track: track name (e.g. 'dramatic') or path to a WAV file
    voice_vol:   volume multiplier for voiceover (1.0 = unchanged)
    music_vol:   volume multiplier for music (0.15 = 15%)
    """
    try:
        import moviepy.editor as mpy
    except ImportError:
        print(Fore.RED + "[MUSIC] moviepy not installed")
        return None

    # Load voiceover
    try:
        voice_clip = mpy.AudioFileClip(str(voice_path))
        if voice_vol != 1.0:
            voice_clip = voice_clip.volumex(voice_vol)
    except Exception as e:
        print(Fore.RED + f"[MUSIC] Could not load voice: {e}")
        return None

    duration = voice_clip.duration

    # Resolve music path
    if Path(music_track).exists():
        music_path = music_track
    else:
        music_path = get_track_path(music_track, duration=max(duration + 2, 60))

    if not music_path:
        print(Fore.YELLOW + f"[MUSIC] No music found for '{music_track}', returning voice only")
        return voice_clip

    try:
        music_clip = mpy.AudioFileClip(str(music_path))
        # Loop music if shorter than voice
        if music_clip.duration < duration:
            loops = int(duration / music_clip.duration) + 2
            music_clip = mpy.concatenate_audioclips([music_clip] * loops)
        music_clip = music_clip.subclip(0, duration)
        music_clip = music_clip.volumex(music_vol)

        # Gentle fade out on music
        music_clip = music_clip.audio_fadeout(min(2.0, duration * 0.1))
    except Exception as e:
        print(Fore.YELLOW + f"[MUSIC] Music load failed, using voice only: {e}")
        return voice_clip

    return mpy.CompositeAudioClip([voice_clip, music_clip])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RichLogic Music Library Generator")
    parser.add_argument("--track", type=str, default=None,
                        help=f"Generate a specific track: {', '.join(TRACK_GENERATORS)}")
    parser.add_argument("--duration", type=float, default=60.0,
                        help="Duration in seconds (default: 60)")
    parser.add_argument("--force", action="store_true",
                        help="Regenerate even if files exist")
    args = parser.parse_args()

    if args.track:
        path = get_track_path(args.track, duration=args.duration, auto_generate=True)
        if path:
            print(Fore.GREEN + f"[OK] {args.track} → {path}")
    else:
        generate_all_tracks(duration=args.duration, force=args.force)
