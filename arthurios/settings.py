"""Settings the grown-ups' page can change, kept in config.SETTINGS (a small JSON file).

  {"languages": ["sv", "fi", "en"],      the languages offered by the globe (in this order)
   "games": ["abc", "colours", ...],     the games in the icon row (in this order)
   "max_volume": 1.0,                    the volume keys go no higher than this (0.2-1.0)
   "voices": {"de": {"voice": "de_DE-thorsten-medium", "speed": 1.3}}}
                                         a voice and speed per language, instead of the
                                         language file's (speed: higher = slower, 0.6-2.5)
   "game_lines": {"peekaboo": {"sv": {"hidden": ["Var är Arthuri?"]}}}}
                                         what the games say, several versions (game_lines.py)
   "show_motion": true,                  for testing: the camera games show where they see movement
   "moles": {"at_once": 3, "goal": 10}}  moles up at the same time (1-6), and how many to bonk (3-20)

Anything missing falls back to the defaults below.
"""

import json
import re
import sys

from . import config
from .lang import LANGS

GAMES = ["abc", "colours", "dog", "cat", "lion", "firefighter", "police", "builder", "crown",
         "peekaboo", "bubbles", "paint", "xylophone", "moles", "snow", "leaves"]


def defaults() -> dict:
    return {"languages": list(LANGS), "games": list(GAMES), "max_volume": config.VOLUME_MAX,
            "voices": {}, "game_lines": {}, "show_motion": False,
            "moles": {"at_once": 3, "goal": 10}}


VOICE_NAME = re.compile(r"^[a-z]{2,3}_[A-Z]{2}-[A-Za-z0-9_]+-(x_low|low|medium|high)$")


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
    out["show_motion"] = data.get("show_motion") is True
    moles = data.get("moles") if isinstance(data.get("moles"), dict) else {}
    for key, lo, hi in (("at_once", 1, 6), ("goal", 3, 20)):
        try:
            out["moles"][key] = min(hi, max(lo, int(moles[key])))
        except (KeyError, TypeError, ValueError):
            pass
    from . import game_lines
    out["game_lines"] = game_lines.clean(data.get("game_lines"))
    voices = data.get("voices") if isinstance(data.get("voices"), dict) else {}
    for code, v in voices.items():
        if code not in LANGS or not isinstance(v, dict):
            continue
        entry = {}
        if VOICE_NAME.match(str(v.get("voice", ""))):
            entry["voice"] = v["voice"]
        try:
            entry["speed"] = round(min(2.5, max(0.6, float(v["speed"]))), 2)
        except (KeyError, TypeError, ValueError):
            pass
        if entry:
            out["voices"][code] = entry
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
