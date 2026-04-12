"""
sound_effects.py - RichLogic Automation
Generates and manages sound effects for video composition using numpy + scipy.
All SFX are synthesized programmatically — no external assets required.

Available effects:
    whoosh          – rising frequency sweep (0.3s)
    impact          – short thud/bass hit (0.2s)
    ding            – bright bell tone (0.5s)
    typewriter      – short click (0.05s)
    dramatic_hit    – deep boom (0.5s)
"""

import sys
import wave
import struct
from pathlib import Path

import numpy as np
from colorama import init, Fore, Style

init(autoreset=True)

SFX_DIR = Path("videos") / "sfx"
SAMPLE_RATE = 44100


def _ensure_dir():
    SFX_DIR.mkdir(parents=True, exist_ok=True)


def _write_wav(path: Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE):
    """Write a mono float array to a WAV file (16-bit PCM)."""
    # Normalise to [-1, 1] then convert to int16
    peak = np.max(np.abs(audio))
    if peak > 0:
        audio = audio / peak
    pcm = (audio * 32767).astype(np.int16)

    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _apply_envelope(signal: np.ndarray, attack: float, decay: float,
                    sustain_level: float, release: float,
                    sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Apply a simple ADSR-style envelope."""
    n = len(signal)
    env = np.ones(n)

    atk_n = min(int(attack * sample_rate), n)
    dec_n = min(int(decay * sample_rate), n - atk_n)
    rel_n = min(int(release * sample_rate), n)
    sus_n = max(0, n - atk_n - dec_n - rel_n)

    if atk_n > 0:
        env[:atk_n] = np.linspace(0, 1, atk_n)
    if dec_n > 0:
        env[atk_n:atk_n + dec_n] = np.linspace(1, sustain_level, dec_n)
    if sus_n > 0:
        env[atk_n + dec_n:atk_n + dec_n + sus_n] = sustain_level
    if rel_n > 0:
        env[-rel_n:] = np.linspace(sustain_level, 0, rel_n)

    return signal * env


# ── Individual SFX generators ─────────────────────────────────────────────────

def gen_whoosh(path: Path = None) -> Path:
    """
    Rising frequency sweep: starts around 200 Hz, sweeps to 2000 Hz over 0.3s.
    Simulates the 'fly in' sensation for text animations.
    """
    if path is None:
        path = SFX_DIR / "whoosh.wav"

    duration = 0.30
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Frequency sweep: exponential from 200 → 2000 Hz
    f_start, f_end = 200.0, 2000.0
    freq = f_start * (f_end / f_start) ** (t / duration)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    wave = np.sin(phase)

    # Fade out strongly at end
    env = np.linspace(1, 0, n) ** 0.5
    wave *= env * 0.7

    _write_wav(path, wave)
    return path


def gen_impact(path: Path = None) -> Path:
    """
    Short thud/bass hit: low-frequency sine burst with quick decay (0.2s).
    Good for punctuating key facts or data reveals.
    """
    if path is None:
        path = SFX_DIR / "impact.wav"

    duration = 0.20
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Low thud: 60 Hz + some noise for texture
    thud = np.sin(2 * np.pi * 60 * t) * 0.8
    noise = np.random.randn(n) * 0.15
    wave = thud + noise

    # Sharp attack, quick exponential decay
    decay = np.exp(-t * 20)
    wave *= decay

    _write_wav(path, wave)
    return path


def gen_ding(path: Path = None) -> Path:
    """
    Bright bell tone: two sine harmonics (880 Hz + 1760 Hz) with natural decay (0.5s).
    Used for CTA moments and success beats.
    """
    if path is None:
        path = SFX_DIR / "ding.wav"

    duration = 0.50
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Bell: fundamental + octave
    wave = (
        0.65 * np.sin(2 * np.pi * 880 * t) +
        0.35 * np.sin(2 * np.pi * 1760 * t)
    )

    # Bell-like decay (fast attack, slow exponential release)
    env = np.exp(-t * 5)
    wave = _apply_envelope(wave * env, attack=0.002, decay=0.05,
                           sustain_level=0.3, release=0.3)

    _write_wav(path, wave)
    return path


def gen_typewriter(path: Path = None) -> Path:
    """
    Short mechanical click (0.05s) — simulates a typewriter key strike.
    Used for typewriter text animation effects.
    """
    if path is None:
        path = SFX_DIR / "typewriter.wav"

    duration = 0.05
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Click: band-limited noise burst in 1-5 kHz range
    noise = np.random.randn(n)
    # Simple bandpass approximation via difference filter
    click = np.diff(noise, prepend=noise[0])

    # Very sharp decay
    env = np.exp(-t * 80)
    click *= env * 0.9

    _write_wav(path, click)
    return path


def gen_dramatic_hit(path: Path = None) -> Path:
    """
    Deep cinematic boom (0.5s): very low sub-bass with harmonic content.
    Used for dramatic reveals and high-impact moments.
    """
    if path is None:
        path = SFX_DIR / "dramatic_hit.wav"

    duration = 0.50
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Sub-bass boom: 40 Hz fundamental, 80 Hz second harmonic
    boom = (
        0.70 * np.sin(2 * np.pi * 40 * t) +
        0.20 * np.sin(2 * np.pi * 80 * t) +
        0.10 * np.sin(2 * np.pi * 120 * t)
    )

    # Rumble noise layer
    noise = np.random.randn(n) * 0.08
    wave = boom + noise

    # Punch: fast attack, slow decay
    attack_n = int(0.01 * SAMPLE_RATE)
    env = np.ones(n)
    env[:attack_n] = np.linspace(0, 1, attack_n)
    env[attack_n:] = np.exp(-t[attack_n:] * 6)
    wave *= env

    _write_wav(path, wave)
    return path


# ── Public API ────────────────────────────────────────────────────────────────

SFX_GENERATORS = {
    "whoosh":       gen_whoosh,
    "impact":       gen_impact,
    "ding":         gen_ding,
    "typewriter":   gen_typewriter,
    "dramatic_hit": gen_dramatic_hit,
}


def generate_all_sfx(force: bool = False) -> dict:
    """
    Generate all SFX files and return a dict: {name: path_str}.
    Skips files that already exist unless force=True.
    """
    _ensure_dir()
    paths = {}

    print(Fore.CYAN + Style.BRIGHT + "\n[SFX] Generating sound effects...")

    for name, gen_fn in SFX_GENERATORS.items():
        out_path = SFX_DIR / f"{name}.wav"
        if out_path.exists() and not force:
            print(Fore.WHITE + f"  [SKIP] {name}.wav (already exists)")
            paths[name] = str(out_path)
            continue

        try:
            result = gen_fn(out_path)
            size_kb = result.stat().st_size / 1024
            print(Fore.GREEN + f"  [OK]   {name}.wav ({size_kb:.1f} KB)")
            paths[name] = str(result)
        except Exception as e:
            print(Fore.RED + f"  [!]   {name}.wav failed: {e}")
            paths[name] = None

    return paths


def get_sfx_path(name: str, auto_generate: bool = True) -> str | None:
    """
    Return the file path for a named SFX.
    If the file doesn't exist and auto_generate=True, generates it first.
    """
    _ensure_dir()
    path = SFX_DIR / f"{name}.wav"

    if path.exists():
        return str(path)

    if auto_generate and name in SFX_GENERATORS:
        try:
            result = SFX_GENERATORS[name](path)
            return str(result)
        except Exception as e:
            print(Fore.YELLOW + f"[SFX] Could not generate {name}: {e}")
            return None

    print(Fore.YELLOW + f"[SFX] Unknown effect: {name}")
    return None


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="RichLogic Sound Effects Generator")
    parser.add_argument("--force", action="store_true", help="Regenerate all SFX")
    parser.add_argument("--name", type=str, default=None,
                        help=f"Generate specific SFX: {', '.join(SFX_GENERATORS)}")
    args = parser.parse_args()

    if args.name:
        path = get_sfx_path(args.name, auto_generate=True)
        if path:
            print(Fore.GREEN + f"[OK] {args.name} → {path}")
    else:
        generate_all_sfx(force=args.force)
