"""Flags for the language picker, drawn with code (no image files)."""

import pygame

# language code -> flag
FLAG_FOR = {"sv": "se", "fi": "fi", "en": "gb", "de": "de"}


def _nordic(surf, bg, cross, inner=None):
    w, h = surf.get_size()
    surf.fill(bg)
    cx, t = int(w * 5 / 16), max(3, int(h * 0.2))
    pygame.draw.rect(surf, cross, (cx, 0, t, h))
    pygame.draw.rect(surf, cross, (0, h // 2 - t // 2, w, t))


def _union_jack(surf):
    w, h = surf.get_size()
    blue, red, white = (1, 33, 105), (200, 16, 46), (255, 255, 255)
    surf.fill(blue)
    t = max(2, h // 5)
    pygame.draw.line(surf, white, (0, 0), (w, h), t)
    pygame.draw.line(surf, white, (0, h), (w, 0), t)
    pygame.draw.line(surf, red, (0, 0), (w, h), max(1, t // 3))
    pygame.draw.line(surf, red, (0, h), (w, 0), max(1, t // 3))
    pygame.draw.rect(surf, white, (w // 2 - t * 5 // 6, 0, t * 5 // 3, h))
    pygame.draw.rect(surf, white, (0, h // 2 - t * 5 // 6, w, t * 5 // 3))
    pygame.draw.rect(surf, red, (w // 2 - t // 2, 0, t, h))
    pygame.draw.rect(surf, red, (0, h // 2 - t // 2, w, t))


def flag(code, size):
    """The flag for a language code, as a surface of the given (width, height)."""
    s = pygame.Surface(size)
    kind = FLAG_FOR.get(code, code)
    if kind == "se":
        _nordic(s, (0, 106, 167), (254, 204, 0))
    elif kind == "fi":
        _nordic(s, (255, 255, 255), (0, 47, 108))
    elif kind == "gb":
        _union_jack(s)
    elif kind == "de":
        w, h = size
        for i, c in enumerate([(0, 0, 0), (221, 0, 0), (255, 206, 0)]):
            pygame.draw.rect(s, c, (0, i * h // 3, w, h - i * h // 3))
    else:
        s.fill((200, 200, 200))
    return s


def globe(size):
    """A small globe (the language picker button)."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    r = size // 2 - 1
    c = (size // 2, size // 2)
    pygame.draw.circle(s, (70, 140, 220), c, r)
    land = (90, 180, 90)
    for x, y, w, h in ((0.18, 0.22, 0.30, 0.22), (0.30, 0.40, 0.18, 0.34),
                       (0.55, 0.18, 0.28, 0.20), (0.60, 0.42, 0.20, 0.28)):
        pygame.draw.ellipse(s, land, (x * size, y * size, w * size, h * size))
    line = (255, 255, 255, 140)
    lw = max(1, size // 28)
    pygame.draw.ellipse(s, line, (size * 0.30, 1, size * 0.40, size - 2), lw)
    pygame.draw.line(s, line, (1, size // 2), (size - 1, size // 2), lw)
    pygame.draw.circle(s, (40, 80, 150), c, r, max(1, size // 18))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)        # clip to the circle
    pygame.draw.circle(mask, (255, 255, 255, 255), c, r)
    s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return s
