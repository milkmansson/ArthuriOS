"""Settings the grown-ups' page can change, kept in config.SETTINGS (a small JSON file).

  {"languages": ["sv", "fi", "en"],      the languages offered by the globe (in this order)
   "games": ["abc", "colours", ...],     the games switched on (missing: all of them)
   "game_order": ["abc", "findit", ...], the order of the icon row, set by dragging on the page
   "max_volume": 1.0,                    the volume keys go no higher than this (0.2-1.0)
   "voices": {"de": {"voice": "de_DE-thorsten-medium", "speed": 1.3}}}
                                         a voice and speed per language, instead of the
                                         language file's (speed: higher = slower, 0.6-2.5)
   "game_lines": {"peekaboo": {"sv": {"hidden": ["Var är Arthuri?"]}}}}
                                         what the games say, several versions (game_lines.py)
   "game_lines_off": {"peekaboo": {"sv": {"found": ["text:Tittut!", "file:found-1.wav"]}}},
                                         versions switched off (kept, but not said)
   "show_motion": true,                  for testing: the camera games show where they see movement
   "browse_hidden": true,                Up / Down in the app also step through switched-off pictures
   "arrows_need_ctrl": false,            the arrow keys only work with Ctrl held (small hands press them a lot)
   "options": {"moles": {"goal": 10}},   each game's own options (the Games tab)
   "dim_minutes": 10,                    nobody playing for this long: the screen goes dark (0 = never)
   "quit_minutes": 60}                   ... and after this long the app logs out (0 = never)

Anything missing falls back to the defaults below.
"""

import json
import re
import sys

from . import config
from .lang import LANGS

GAME_KEY = re.compile(r"^[a-z][a-z0-9_]{0,30}$")     # the games themselves: games/__init__.py


def defaults() -> dict:
    # games: None = all of them (games.chosen() works out the list)
    return {"languages": list(LANGS), "games": None, "max_volume": config.VOLUME_MAX,
            "voices": {}, "game_lines": {}, "game_lines_off": {}, "show_motion": False, "browse_hidden": True, "arrows_need_ctrl": False, "options": {}, "game_order": [],
            "dim_minutes": 10, "quit_minutes": 60}


VOICE_NAME = re.compile(r"^[a-z]{2,3}_[A-Z]{2}-[A-Za-z0-9_]+-(x_low|low|medium|high)$")


def clean(data: dict) -> dict:
    """Keeps only sensible values; the letter game and at least one language are always on."""
    out = defaults()
    langs = [c for c in data.get("languages", out["languages"]) if c in LANGS]
    out["languages"] = list(dict.fromkeys(langs)) or out["languages"]
    if isinstance(data.get("games"), list):
        games = [g for g in data["games"] if isinstance(g, str) and GAME_KEY.match(g)]
        games = list(dict.fromkeys(games))
        out["games"] = games if "abc" in games else ["abc"] + games
    if isinstance(data.get("game_order"), list):
        out["game_order"] = list(dict.fromkeys(g for g in data["game_order"] if isinstance(g, str) and GAME_KEY.match(g)))
    try:
        out["max_volume"] = min(1.0, max(0.2, float(data.get("max_volume", out["max_volume"]))))
    except (TypeError, ValueError):
        pass
    out["show_motion"] = data.get("show_motion") is True
    out["browse_hidden"] = data.get("browse_hidden", True) is not False
    out["arrows_need_ctrl"] = data.get("arrows_need_ctrl") is True
    for key, top in (("dim_minutes", 120), ("quit_minutes", 600)):
        try:
            out[key] = min(top, max(0, int(data.get(key, out[key]))))
        except (TypeError, ValueError):
            pass
    # each game's options (checked against the game's own ranges when read: games.option)
    opts = data.get("options") if isinstance(data.get("options"), dict) else {}
    if isinstance(data.get("moles"), dict) and "moles" not in opts:     # before 2026-12-07
        opts = {**opts, "moles": data["moles"]}
    for game, values in opts.items():
        if GAME_KEY.match(str(game)) and isinstance(values, dict):
            good = {k: v for k, v in values.items() if GAME_KEY.match(str(k)) and isinstance(v, int)}
            if good:
                out["options"][game] = good
    from . import game_lines
    out["game_lines"] = game_lines.clean(data.get("game_lines"))
    out["game_lines_off"] = game_lines.clean(data.get("game_lines_off"), ids=True)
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
