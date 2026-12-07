"""Talsyntes med Piper. Varje fras sparas som en wav-fil i en cache.

Själva syntesen körs i en egen process (python -m arthurios.tts), så att
appen inte behöver hålla röstmodellerna (~170 MB styck) i minnet hela tiden.
"""

import hashlib
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from . import config, content
from .lang import LANGS


def cache_file(lang: str, text: str) -> Path:
    L = LANGS[lang]
    key = f"{L.voice}|{L.speed_for(text)}|{text}".encode()
    return config.TTS_CACHE / (hashlib.sha1(key).hexdigest()[:20] + ".wav")


def missing(pairs) -> list[tuple[str, str]]:
    return [p for p in dict.fromkeys(pairs) if not cache_file(*p).exists()]


def synthesize(pairs) -> int:
    """Skapa wav-filer för alla (språk, text) som saknas. Returnerar antalet nya."""
    todo = missing(pairs)
    if not todo:
        return 0
    from piper import PiperVoice, SynthesisConfig   # laddas bara här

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


def start_background(pairs) -> subprocess.Popen | None:
    """Starta en bakgrundsprocess som skapar saknade ljud."""
    if not missing(pairs):
        return None
    return subprocess.Popen([sys.executable, "-W", "ignore", "-m", "arthurios.tts"],
                            cwd=Path(__file__).resolve().parent.parent,
                            stdout=subprocess.DEVNULL)


def main():
    pictures = content.load(config.PICTURES)
    n = synthesize(content.all_phrases(pictures))
    print(f"{n} nya ljud skapade i {config.TTS_CACHE}")


if __name__ == "__main__":
    main()
