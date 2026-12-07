"""Settings the grown-ups' page can change, kept in config.SETTINGS (a small JSON file).

  {"languages": ["sv", "fi", "en"],      the languages offered by the globe (in this order)
   "games": ["abc", "colours", ...],     the games in the icon row (in this order)
   "max_volume": 1.0}                    the volume keys go no higher than this (0.2-1.0)

Anything missing falls back to the defaults below.
"""

import json
import sys

from . import config
from .lang import LANGS

GAMES = ["abc", "colours", "dog", "cat", "lion", "firefighter", "police", "builder", "crown",
         "peekaboo", "bubbles", "paint", "xylophone", "snow", "leaves"]


def defaults() -> dict:
    return {"languages": list(LANGS), "games": list(GAMES), "max_volume": config.VOLUME_MAX}


def clean(data: dict) -> dict:
    """Keeps only sensible values; the letter game and at least one language are always on."""
    out = defaults()
    langs = [c for c in data.get("languages", out["languages"]) if c in LANGS]
    out["languages"] = list(dict.fromkeys(langs)) or out["languages"]
    games = [g for g in data.get("games", out["games"]) if g in GAMES]
    out["games"] = ["abc"] + [g for g in dict.fromkeys(games) if g != "abc"]
    try:
        out["max_volume"] = min(1.0, max(0.2, float(data.get("max_volume", out["max_volume"]))))
    except (TypeError, ValueError):
        pass
    return out


def load() -> dict:
    try:
        return clean(json.loads(config.SETTINGS.read_text()))
    except FileNotFoundError:
        return defaults()
    except (OSError, ValueError) as e:
        print("Could not read settings:", e, file=sys.stderr)
        return defaults()


def save(data: dict) -> dict:
    data = clean(data)
    # Written in place (not via a temporary file): the child's account may write this file
    # but not create files in its folder.
    with open(config.SETTINGS, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    return data
