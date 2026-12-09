"""The toolkit for making ArthuriOS games. See docs/making-a-game.md.

A game is a Python file that defines GAMES, a list of Game descriptions:

    from arthurios.gamekit import CameraMode, Game, Line, Option

    class Sparkles(CameraMode):
        key = "sparkles"
        def draw(self, screen, now): ...
        def icon(self, size): ...

    GAMES = [Game("sparkles", Sparkles,
                  names={"en": "Sparkles!", "sv": "Gnistor!"},
                  lines={"hello": Line("When the game starts", {"en": "Wave your hands!"})},
                  options={"stars": Option("Stars at most", 40, 10, 100)})]

Built-in games live in arthurios/games/; add-ons go in /srv/arthurios/games/ (one file or one
folder each). Everything a game needs is here; the rest of the app may change.

What a game (a Mode) can use, besides drawing with pygame on `screen`:
    self.shell.W, self.shell.H      the screen size; self.shell.area_h: above the icon row
    self.say(text)                  say a text in the current language (the voice)
    self.say_line(name) -> str      say one of the game's lines (Line), as set on the page
                                    (texts or own recordings); returns the text, to show it
    self.say_number(n)              "one", "two" ... (up to 20)
    self.effect(name)               a sound effect: "pop", "boing", "tada", "crunch", "eep"
    self.option(name)               the value of one of the game's options (set on the page)
    self.text(name) -> str          the game's line in the current language, without saying it
and in a CameraMode (the camera picture as the background):
    self.draw_camera(screen, now)   draws the picture; returns (faces, motion) or None
    self.movement()                 where something moved since the last call: a 90x160 numpy
                                    bool array (or None); call once per frame
    self.moved(rect) -> int         how many cells of that last movement are in a screen rect
    self.face_boxes() -> [Rect]     the faces on screen (set wants_faces = True)
    self.hands() -> [[Vector2]]     the hands on screen, 21 points each (set wants_hands = True;
                                    slow on an old laptop: about 10 updates a second)
    self.score = n                  shows n with the game's icon in the corner (self.draw_score)
"""

from dataclasses import dataclass, field
from typing import Callable

from . import sfx                                    # noqa: F401  (sound effects made with code)
from .camera_games import CameraMode                 # noqa: F401
from .ui import FONT, INK, WHITE, Mode, clamp01, ease_out_back, lerp, smooth   # noqa: F401


@dataclass
class Line:
    """Something the game says. The grown-ups' page lets the family give it several versions,
    or record their own; these are the standard texts, per language code ("en", "sv", ...).
    A language without one uses English. (Built-in games may keep theirs in the language files,
    "says": {"<game>_<line>": ...}, which win.)"""
    what: str                                        # what it's for, shown on the page
    texts: dict = field(default_factory=dict)


@dataclass
class Option:
    """A setting for the game, shown on the page's Games tab. A number from low to high,
    or on/off when default is True or False."""
    label: str
    default: int | bool
    low: int = 0
    high: int = 100

    def check(self, value):
        if isinstance(self.default, bool):
            return value if isinstance(value, bool) else self.default
        try:
            return min(self.high, max(self.low, int(value)))
        except (TypeError, ValueError):
            return self.default


@dataclass
class Game:
    """One game for the icon row."""
    key: str                                         # a short id: lowercase letters, digits, _
    make: Callable                                   # make(shell) -> the game (a Mode)
    names: dict = field(default_factory=dict)        # language -> what the voice says ("Moles!")
    lines: dict = field(default_factory=dict)        # line name -> Line
    options: dict = field(default_factory=dict)      # option name -> Option
    order: int = 1000                                # place in the icon row (built-ins: 0-999)
    about: str = ""                                  # one sentence, shown on the page
    age: str = ""                                    # roughly from what age, as text ("2+"), shown on the page
    speech: Callable | None = None                   # speech(pictures, colours, settings) -> [(lang, text)]:
                                                     # texts to make in the background beforehand
    source: str = ""                                 # filled in by the loader: where it came from
