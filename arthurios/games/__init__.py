"""Finds the games: the built-in ones (the modules in this folder) and add-ons
(config.GAMES_DIR, /srv/arthurios/games: one .py file, or one folder with __init__.py, each).

Each module defines GAMES, a list of gamekit.Game. A game that fails to load is left out and
logged; the app never stops because of an add-on.

Add-ons are Python code run as the child's account, so they are only read from files the
child's account can't change: the grown-ups' page runs as that account and must never be a
way to add code.
"""

import importlib
import importlib.util
import os
import pkgutil
import re
import sys
import traceback
from pathlib import Path

from .. import config

KEY = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
_games: dict = {}        # key -> Game, in icon-row order
_loaded = False
problems: list = []      # (where, what went wrong), shown in the log and on the page


def _add(module, source: str):
    for g in getattr(module, "GAMES", []):
        if not KEY.match(str(getattr(g, "key", ""))):
            problems.append((source, f"bad game key {getattr(g, 'key', None)!r}"))
            continue
        if g.key in _games:
            problems.append((source, f"there's already a game called {g.key!r}"))
            continue
        g.source = source
        _games[g.key] = g


def _safe(path: Path) -> str | None:
    """Why an add-on file or folder must not be run (or None if it's fine): the account running
    the app must not be able to change it. ARTHURIOS_GAMES_UNSAFE=1 skips this (for making games
    on your own computer)."""
    if os.environ.get("ARTHURIOS_GAMES_UNSAFE") == "1":
        return None
    try:
        st = path.stat()
    except OSError as e:
        return str(e)
    if st.st_mode & 0o002:
        return "writable by everyone"
    if os.access(path, os.W_OK):
        return "writable by the account that runs the app"
    return None


def load():
    """Loads the games once (later calls do nothing)."""
    global _loaded
    if _loaded:
        return
    _loaded = True
    from . import __path__ as here
    for info in sorted(pkgutil.iter_modules(here), key=lambda m: m.name):
        try:
            _add(importlib.import_module(f"{__name__}.{info.name}"), f"built-in: {info.name}")
        except Exception:
            problems.append((info.name, traceback.format_exc(limit=3)))
    folder = config.GAMES_DIR
    if folder.is_dir() and not _safe(folder):
        for p in sorted(folder.iterdir()):
            if p.name.startswith((".", "_")):
                continue
            file = p / "__init__.py" if p.is_dir() else p
            if file.suffix != ".py" or not file.exists():
                continue
            why = _safe(file) or (p.is_dir() and _safe(p))
            if why:
                problems.append((str(file), f"not loaded: {why}"))
                continue
            name = "arthurios_addon_" + re.sub(r"\W", "_", p.stem)
            try:
                spec = importlib.util.spec_from_file_location(
                    name, file, submodule_search_locations=[str(p)] if p.is_dir() else None)
                module = importlib.util.module_from_spec(spec)
                sys.modules[name] = module
                spec.loader.exec_module(module)
                _add(module, str(file))
            except Exception:
                problems.append((str(file), traceback.format_exc(limit=3)))
    elif folder.is_dir():
        problems.append((str(folder), f"add-ons not loaded: the folder is {_safe(folder)}"))
    order = sorted(_games.values(), key=lambda g: (g.order, g.key))
    _games.clear()
    _games.update((g.key, g) for g in order)
    for where, what in problems:
        print(f"Games: {where}: {what}", file=sys.stderr)


def all_games() -> list:
    load()
    return list(_games.values())


def get(key: str):
    load()
    return _games.get(key)


def ordered(settings: dict) -> list[str]:
    """All the games, in the order set on the page (settings "game_order"); games it doesn't
    list yet (new ones) come after, in their own order."""
    load()
    rank = {k: i for i, k in enumerate(settings.get("game_order") or [])}
    return sorted(_games, key=lambda k: (rank.get(k, len(rank)), list(_games).index(k)))


def chosen(settings: dict) -> list[str]:
    """The games switched on (settings "games"; all of them if not set), in the page's order.
    The letters game is always on."""
    keys = settings.get("games")
    on = set(_games if keys is None else keys) | {"abc"}
    return [k for k in ordered(settings) if k in on]


def name(key: str, lang) -> str:
    """What the voice says for the game: the language file's "tiles", else the game's names."""
    if key in (lang.tiles or {}):
        return lang.tiles[key]
    g = get(key)
    if g is None:
        return key
    return g.names.get(lang.code) or g.names.get("en") or key.capitalize() + "!"


def option(settings: dict, key: str, opt: str):
    g = get(key)
    o = g.options.get(opt) if g else None
    if o is None:
        raise KeyError(f"{key} has no option {opt!r}")
    return o.check(((settings.get("options") or {}).get(key) or {}).get(opt, o.default))


def options(settings: dict, key: str) -> dict:
    g = get(key)
    return {n: option(settings, key, n) for n in (g.options if g else {})}
