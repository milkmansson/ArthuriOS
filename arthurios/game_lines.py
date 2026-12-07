"""What the games say, set per language on the grown-ups' page (the Games tab).

A game "line" (peekaboo's "found" and "hidden") can have several versions, and the game picks
one at random each time:
  - texts, said by the voice: settings.json "game_lines" {"peekaboo": {"sv": {"found": [...]}}};
    without any, the standard text: the language file's "says" ("peekaboo_found": "Tittut!"),
    else the game's own (gamekit.Line), else its English one;
  - own recordings: config.GAME_SOUNDS/<game>/<lang>/<line>-<n>.wav (or .mp3, .ogg).
"""

import random
import re

from . import config, games
from .lang import LANGS


def lines(game: str) -> dict:
    """line name -> gamekit.Line, for one game."""
    g = games.get(game)
    return g.lines if g else {}


def all_lines() -> dict:
    """game -> line name -> Line, for the games that have lines."""
    return {g.key: g.lines for g in games.all_games() if g.lines}


SOUND_EXT = (".wav", ".mp3", ".ogg")
MAX_TEXTS = 10
_last: dict = {}                   # (game, lang, line) -> what was said last time


def folder(game: str, lang: str):
    return config.GAME_SOUNDS / game / lang


def default_text(game: str, lang: str, line: str) -> str:
    says = LANGS[lang].says or {}
    if f"{game}_{line}" in says:
        return says[f"{game}_{line}"]
    ln = lines(game).get(line)
    return (ln.texts.get(lang) or ln.texts.get("en") or "") if ln else ""


def texts(settings: dict, game: str, lang: str, line: str) -> list[str]:
    own = (((settings.get("game_lines") or {}).get(game) or {}).get(lang) or {}).get(line)
    return list(own) if own else [t for t in [default_text(game, lang, line)] if t]


def recordings(game: str, lang: str, line: str) -> list:
    try:
        return sorted((f for f in folder(game, lang).iterdir()
                       if f.suffix in SOUND_EXT and re.match(rf"^{line}-\d+$", f.stem)),
                      key=lambda f: int(f.stem.split("-")[1]))
    except OSError:
        return []


def choose(settings: dict, game: str, lang: str, line: str):
    """-> ("text", text) or ("file", path): one of the versions, not the same as last time."""
    options = [("text", t) for t in texts(settings, game, lang, line)]
    options += [("file", f) for f in recordings(game, lang, line)]
    if not options:
        return None
    key = (game, lang, line)
    if len(options) > 1:
        options = [o for o in options if o != _last.get(key)]
    pick = random.choice(options)
    _last[key] = pick
    return pick


def clean(data) -> dict:
    """settings.json "game_lines", checked."""
    out = {}
    for game, langs in (data or {}).items() if isinstance(data, dict) else []:
        if not lines(game) or not isinstance(langs, dict):
            continue
        for lang, lines in langs.items():
            if lang not in LANGS or not isinstance(lines, dict):
                continue
            for line, items in lines.items():
                if line not in lines(game) or not isinstance(items, list):
                    continue
                items = [re.sub(r"\s+", " ", str(t)).strip()[:100] for t in items]
                items = list(dict.fromkeys(t for t in items if t))[:MAX_TEXTS]
                if items:
                    out.setdefault(game, {}).setdefault(lang, {})[line] = items
    return out


def all_texts(settings: dict) -> list[tuple[str, str]]:
    """(language, text) for the speech cache: the games' lines, and the names of games whose
    names aren't in the language files."""
    out = [(lang, t) for game, ls in all_lines().items() for lang in LANGS
           for line in ls for t in texts(settings, game, lang, line)]
    out += [(code, games.name(g.key, L)) for g in games.all_games() for code, L in LANGS.items()
            if g.key not in (L.tiles or {})]
    return out
