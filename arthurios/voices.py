"""Piper voices: which are installed, which can be downloaded, and downloading them.

Voices live in config.VOICES (/opt/arthurios/voices) as <name>.onnx + <name>.onnx.json,
e.g. de_DE-thorsten-medium. They come from https://huggingface.co/rhasspy/piper-voices,
and a few good ones from elsewhere (OTHERS).

    python -m arthurios.voices            downloads the voices the language files and
                                          settings.json use, if missing (install.sh runs it)
"""

import json
import os
import sys
import threading
import time
import urllib.request

from . import config, settings
from .lang import LANGS

BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
CATALOGUE_URL = BASE + "/voices.json"
CATALOGUE = config.TTS_CACHE.parent / "voices.json"       # a copy, refreshed once a week
QUALITY = {"x_low": 0, "low": 1, "medium": 2, "high": 3}

# Voices not in Piper's own list, with where to get them. Check each one's license.
OTHERS = {
    # Finnish, made by Asmo Koskinen from a synthetic dataset; clearer than fi_FI-harri.
    # CC BY-NC 4.0: fine at home, not for commercial use.
    "fi_FI-asmo-medium": {"base": "https://huggingface.co/AsmoKoskinen/Piper_Finnish_Model/resolve/main",
                          "locale": "fi_FI", "quality": "medium", "size_mb": 64, "license": "CC BY-NC 4.0"},
}


def url(name: str, ext: str) -> str:
    if name in OTHERS:
        return f"{OTHERS[name]['base']}/{name}{ext}"
    locale, speaker, quality = name.split("-", 2)
    return f"{BASE}/{locale.split('_')[0]}/{locale}/{speaker}/{quality}/{name}{ext}"


def installed(locales=None) -> list[str]:
    try:
        names = [f.name[:-5] for f in config.VOICES.glob("*.onnx") if f.with_suffix(".onnx.json").exists()]
    except OSError:
        return []
    return sorted(n for n in names if not locales or n.split("-")[0] in locales)


def catalogue(refresh=False) -> dict:
    """{voice name: {"locale", "quality", "size_mb"}} from Piper's list (cached)."""
    try:
        fresh = time.time() - CATALOGUE.stat().st_mtime < 7 * 86400
    except OSError:
        fresh = False
    if refresh or not fresh:
        try:
            with urllib.request.urlopen(CATALOGUE_URL, timeout=20) as r:
                data = r.read()
            json.loads(data)
            tmp = CATALOGUE.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(CATALOGUE)
        except (OSError, ValueError) as e:
            print("Could not fetch the voice list:", e, file=sys.stderr)
    out = {n: {k: v[k] for k in ("locale", "quality", "size_mb", "license")} for n, v in OTHERS.items()}
    try:
        raw = json.loads(CATALOGUE.read_text())
    except (OSError, ValueError):
        return out
    for name, v in raw.items():
        size = sum(f.get("size_bytes", 0) for p, f in v.get("files", {}).items() if p.endswith(".onnx"))
        out[name] = {"locale": v.get("language", {}).get("code", name.split("-")[0]),
                     "quality": v.get("quality", ""), "size_mb": round(size / 1e6)}
    return out


def available(locales) -> list[dict]:
    """Voices for these locales that could be downloaded, best quality first."""
    have = set(installed())
    out = [{"name": n, **v} for n, v in catalogue().items() if v["locale"] in locales and n not in have]
    return sorted(out, key=lambda v: (-QUALITY.get(v["quality"], 0), v["name"]))


# ---------- downloading ----------

jobs: dict[str, str] = {}          # voice name -> "12 %" / "done" / "failed: ..."
_lock = threading.Lock()


def download(name: str, progress=None):
    """Downloads a voice into config.VOICES (both files, the model last, each via a .part file)."""
    if not settings.VOICE_NAME.match(name):
        raise ValueError("not a voice name")
    config.VOICES.mkdir(parents=True, exist_ok=True)
    for ext in (".onnx.json", ".onnx"):
        dest = config.VOICES / f"{name}{ext}"
        if dest.exists():
            continue
        part = dest.with_name(dest.name + ".part")
        with urllib.request.urlopen(url(name, ext), timeout=60) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while chunk := r.read(1 << 16):
                f.write(chunk)
                done += len(chunk)
                if progress and total and ext == ".onnx":
                    progress(done / total)
        os.chmod(part, 0o664)
        part.replace(dest)


def start_download(name: str):
    """In the background; jobs[name] says how it goes (the page shows it)."""
    with _lock:
        if jobs.get(name, "").endswith("%"):
            return
        jobs[name] = "0 %"

    def run():
        try:
            download(name, lambda f: jobs.__setitem__(name, f"{int(f * 100)} %"))
            jobs[name] = "done"
        except Exception as e:                 # network, disk: shown on the page
            jobs[name] = f"failed: {e}"
            for ext in (".onnx.json.part", ".onnx.part"):
                (config.VOICES / f"{name}{ext}").unlink(missing_ok=True)
    threading.Thread(target=run, daemon=True).start()


def main():
    wanted = {L.default_voice for L in LANGS.values()}
    wanted |= {v["voice"] for v in settings.load()["voices"].values() if v.get("voice")}
    for name in sorted(wanted - set(installed())):
        print("Downloading voice", name)
        download(name)


if __name__ == "__main__":
    main()
