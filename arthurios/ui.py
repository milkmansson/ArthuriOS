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
    """One activity in the icon row at the bottom."""
    key = ""
    uses_camera = False
    wants_faces = False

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
        return pygame.Surface((size, size), pygame.SRCALPHA)
