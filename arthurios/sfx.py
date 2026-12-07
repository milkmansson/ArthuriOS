"""Ljudeffekter som görs med kod (inga ljudfiler): plopp, lejonvrål och siren.

Varje funktion ger en numpy-array med värden -1..1 i den givna samplingstakten.
Provlyssna:  python -m arthurios.sfx <utmapp>   (skriver wav-filer)
"""

import numpy as np


def _fade(x, rate, t_in=0.01, t_out=0.02):
    n_in, n_out = int(rate * t_in), int(rate * t_out)
    x[:n_in] *= np.linspace(0, 1, n_in)
    x[-n_out:] *= np.linspace(1, 0, n_out)
    return x


def pop(rate):
    t = np.arange(int(rate * 0.09)) / rate
    f = 900 - 5000 * t                          # tonen faller snabbt
    return np.sin(2 * np.pi * np.cumsum(f) / rate) * np.exp(-t * 45) * 0.6


def siren(rate, cycles=2, volume=0.30):
    """Tvåtonssiren "ba-bo" (som europeiska utryckningsfordon), lite mjukare än på riktigt."""
    tone = 0.45
    parts = []
    for _ in range(cycles):
        for f in (580.0, 435.0):
            t = np.arange(int(rate * tone)) / rate
            w = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
            parts.append(_fade(w, rate))
    x = np.concatenate(parts)
    return x / np.abs(x).max() * volume


def roar(rate, seconds=1.4, volume=0.7):
    """Ett tecknat lejonvrål: ett lågt morrande med brus som stiger och sjunker."""
    n = int(rate * seconds)
    t = np.arange(n) / rate
    rng = np.random.default_rng(7)
    # grundton som först stiger lite och sedan sjunker
    f0 = 95 + 40 * np.sin(np.pi * np.clip(t / seconds, 0, 1)) - 25 * (t / seconds)
    phase = 2 * np.pi * np.cumsum(f0) / rate
    buzz = sum(np.sin(k * phase) / k for k in range(1, 12))      # sågtandslikt, "rått"
    noise = rng.standard_normal(n)
    kernel = np.ones(12) / 12                                    # dämpa det vassa i bruset
    noise = np.convolve(noise, kernel, mode="same")
    growl = buzz * (0.6 + 0.4 * np.sin(2 * np.pi * 28 * t))      # morr-darr
    x = growl * 0.7 + noise * 1.2 * (0.5 + 0.5 * buzz / np.abs(buzz).max())
    for _ in range(2):                                           # lågpass: varmare ljud
        x = np.convolve(x, np.ones(6) / 6, mode="same")
    env = np.minimum(t / 0.12, 1) * np.exp(-np.maximum(t - 0.5, 0) * 2.2)
    x = x * env
    return x / np.abs(x).max() * volume


def bell(rate, freq, seconds=1.2, volume=0.45):
    """Ett xylofon-/klockspelsliknande slag: grundton och en hög övertom som dör ut fort."""
    t = np.arange(int(rate * seconds)) / rate
    x = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 4.0)
         + 0.35 * np.sin(2 * np.pi * freq * 3.93 * t) * np.exp(-t * 14.0)
         + 0.12 * np.sin(2 * np.pi * freq * 9.0 * t) * np.exp(-t * 30.0))
    return _fade(x / np.abs(x).max() * volume, rate, 0.002, 0.05)


def tada(rate, volume=0.4):
    """Glatt litet ackord som går uppåt (C-E-G-C)."""
    notes = (523.25, 659.25, 783.99, 1046.5)
    step = int(rate * 0.09)
    out = np.zeros(step * len(notes) + int(rate * 1.0))
    for i, f in enumerate(notes):
        b = bell(rate, f, seconds=1.0, volume=1.0)
        out[i * step:i * step + len(b)] += b
    return out / np.abs(out).max() * volume


def to_int16(x, channels):
    data = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    if channels == 2:
        data = np.column_stack([data, data])
    return np.ascontiguousarray(data)


if __name__ == "__main__":
    import sys
    import wave
    from pathlib import Path
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rate = 44100
    for name, fn in (("plopp", pop), ("siren", siren), ("vral", roar), ("tada", tada),
                     ("klocka", lambda r: bell(r, 523.25))):
        with wave.open(str(out / f"{name}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(to_int16(fn(rate), 1).tobytes())
        print(out / f"{name}.wav")
