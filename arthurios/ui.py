"""Shared colours, font and small drawing helpers."""

import pygame

FONT = "/usr/share/fonts/truetype/andika/Andika-Bold.ttf"
INK = (55, 45, 65)
IDLE_BG = (255, 248, 230)
WHITE = (255, 255, 255)


def clamp01(x):
    return max(0.0, min(1.0, x))


def ease_out_back(t):
    t = clamp01(t)
    c1 = 1.70158
    return 1 + (c1 + 1) * (t - 1) ** 3 + c1 * (t - 1) ** 2


def smooth(t):
    t = clamp01(t)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def blit_scaled(screen, surf, center, scale):
    if scale <= 0.01:
        return
    w = max(1, int(surf.get_width() * scale))
    h = max(1, int(surf.get_height() * scale))
    s = surf if (w, h) == surf.get_size() else pygame.transform.smoothscale(surf, (w, h))
    screen.blit(s, s.get_rect(center=(int(center[0]), int(center[1]))))


class Mode:
    """One activity in the icon row at the bottom. Games get `self.shell` (the app) and the
    helpers below; see gamekit.py."""
    key = ""
    uses_camera = False
    wants_faces = False
    wants_hands = False

    def __init__(self, shell=None):
        self.shell = shell

    def enter(self, now):
        pass

    def leave(self):
        pass

    def set_lang(self):
        pass

    def handle(self, ev, now):
        pass

    def update(self, now):
        pass

    def background(self):
        """Background colour, or None if the game draws the whole screen itself."""
        return IDLE_BG

    def draw(self, screen, now):
        pass

    def animating(self, now):
        return True

    def icon(self, size):
        """The game's icon in the row (size x size). Without one: its first letter on a tile."""
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (120, 160, 230), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.18))
        f = pygame.font.Font(FONT, int(size * 0.6))
        t = f.render((self.key[:1] or "?").upper(), True, WHITE)
        s.blit(t, t.get_rect(center=(size / 2, size / 2)))
        return s

    # ---------- the toolkit for games (gamekit.py) ----------

    def say(self, text: str):
        """Says the text in the current language (a new text takes a moment to make the first time)."""
        if text:
            self.shell.sounds.speak(self.shell.lang, text)

    def say_line(self, line: str) -> str:
        """Says one version of the game's line (Line), as set on the page. Returns its text."""
        return self.shell.say_line(self.key, line)

    def text(self, line: str) -> str:
        """The game's line in the current language (its first version), without saying it."""
        from . import game_lines
        t = game_lines.texts(self.shell.settings, self.key, self.shell.lang, line)
        return t[0] if t else ""

    def say_number(self, n: int):
        self.say(self.shell.L.count_text(n))

    def effect(self, name: str, *args):
        """A sound effect made with code (sfx.py): "pop", "boing", "tada", "crunch", "eep", or "bell" with a
        frequency. Plays alongside the voice."""
        from . import sfx
        make = getattr(sfx, name)
        self.shell.sounds.synth(":".join(map(str, (name, *args))), lambda rate: make(rate, *args))

    def option(self, name: str):
        """The value of one of the game's options (Option), as set on the page."""
        from . import games
        return games.option(self.shell.settings, self.key, name)
