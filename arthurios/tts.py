"""Text-to-speech with Piper. Every phrase is saved as a wav file in a cache.

The synthesis runs in its own process (python -m arthurios.tts), so the app
doesn't have to keep the voice models (~60-170 MB each) in memory all the time.
"""

import hashlib
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from . import config, content
from .lang import LANGS, apply_voices


def cache_file(lang: str, text: str) -> Path:
    L = LANGS[lang]
    key = f"{L.voice}|{L.speed_for(text)}|{text}".encode()
    return config.TTS_CACHE / (hashlib.sha1(key).hexdigest()[:20] + ".wav")


def missing(pairs) -> list[tuple[str, str]]:
    return [p for p in dict.fromkeys(pairs) if not cache_file(*p).exists()]


def synthesize(pairs) -> int:
    """Make wav files for every (language, text) that is missing. Returns how many were made."""
    todo = missing(pairs)
    if not todo:
        return 0
    try:  # only loaded here
        from piper_tts import PiperVoice, SynthesisConfig     # piper1-gpl, 1.9 and later
    except ImportError:
        from piper import PiperVoice, SynthesisConfig         # older piper-tts

    config.TTS_CACHE.mkdir(parents=True, exist_ok=True)
    for code in LANGS:
        texts = [t for c, t in todo if c == code]
        if not texts:
            continue
        L = LANGS[code]
        voice = PiperVoice.load(str(config.VOICES / f"{L.voice}.onnx"))
        for text in texts:
            syn = SynthesisConfig(length_scale=L.speed_for(text))
            with tempfile.NamedTemporaryFile(dir=config.TTS_CACHE, suffix=".tmp",
                                             delete=False) as tmp:
                with wave.open(tmp, "wb") as w:
                    voice.synthesize_wav(text, w, syn_config=syn)
            Path(tmp.name).chmod(0o644)
            Path(tmp.name).replace(cache_file(code, text))
        del voice
    return len(todo)


def everything(pictures, colours, settings: dict) -> list[tuple[str, str]]:
    """All the speech to make beforehand: the pictures' phrases, the games' lines, and what
    the games switched on will say (Game.speech)."""
    from . import game_lines, games
    out = content.all_phrases(pictures, colours) + game_lines.all_texts(settings)
    for key in games.chosen(settings):
        g = games.get(key)
        if g is not None and g.speech:
            try:
                out += g.speech(pictures, colours, settings)
            except Exception as e:
                print(f"Speech for {key} failed: {e}", file=sys.stderr)
    return out


def start_background(pairs) -> subprocess.Popen | None:
    """Start a background process that makes any missing speech."""
    if not missing(pairs):
        return None
    return subprocess.Popen([sys.executable, "-W", "ignore", "-m", "arthurios.tts"],
                            cwd=Path(__file__).resolve().parent.parent,
                            stdout=subprocess.DEVNULL)


def main():
    from . import settings
    apply_voices(settings.load().get("voices"))      # the voices chosen on the grown-ups' page
    pictures = content.load(config.PICTURES)
    colours = content.load_colours(config.PICTURES, pictures)
    n = synthesize(everything(pictures, colours, settings.load()))
    print(f"{n} new speech files made in {config.TTS_CACHE}")


if __name__ == "__main__":
    main()
