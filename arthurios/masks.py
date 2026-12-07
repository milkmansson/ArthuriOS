"""Masker som ritas på ansiktet: hund, katt, lejon, brandmanshjälm, bygghjälm, krona.

Allt ritas med pygame-former (inga bildfiler). Måtten är i "ansiktsbredder" (fw)
räknat från mitten av ansiktet, med positiv y uppåt. Delar som sitter fast på
huvudet (öron, hjälmar) ritas en gång rakt upp, sparas och vrids efter huvudet.
Delar som följer nosen eller ansiktskanten ritas direkt varje bild.
"""

import math
from collections import OrderedDict

import pygame
from pygame.math import Vector2

# MediaPipes punkter runt ansiktskanten
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378,
        400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54,
        103, 67, 109]


class Face:
    """Ett ansikte i skärmkoordinater."""

    @classmethod
    def from_landmarks(cls, pts, W, H, jaw=None):
        def P(i):
            return Vector2(pts[i][0] * W, pts[i][1] * H)
        f = cls()
        top, chin, left, right = P(10), P(152), P(234), P(454)
        f.fw = max(1.0, left.distance_to(right))
        f.fh = max(1.0, top.distance_to(chin))
        f.center = (top + chin) / 2
        f.right = (right - left).normalize() if f.fw > 1 else Vector2(1, 0)
        f.up = (top - chin).normalize() if f.fh > 1 else Vector2(0, -1)
        f.angle = math.degrees(math.atan2(right.y - left.y, right.x - left.x))
        f.nose = P(1)
        lip_top, lip_bottom = P(13), P(14)
        f.mouth = (lip_top + lip_bottom) / 2
        # Hur öppen munnen är, 0..1. MediaPipes "jawOpen" fungerar även när huvudet
        # är vridet; avståndet mellan läpparna är en reserv om den saknas.
        f.mouth_open = jaw if jaw is not None else min(1.0, lip_top.distance_to(lip_bottom) / f.fh * 5)
        f.oval = [P(i) for i in OVAL]
        return f

    @classmethod
    def synthetic(cls, center, fw, angle=0.0, mouth_open=0.0):
        """Påhittat ansikte (för ikonerna och för test)."""
        f = cls()
        f.fw, f.fh = fw, fw * 1.25
        f.center = Vector2(center)
        a = math.radians(angle)
        f.right = Vector2(math.cos(a), math.sin(a))
        f.up = Vector2(math.sin(a), -math.cos(a))
        f.angle = angle
        f.nose = f.at(0, 0.05)
        f.mouth = f.at(0, -0.22)
        f.mouth_open = mouth_open
        f.oval = [f.at(0.5 * math.sin(t), 0.62 * math.cos(t))
                  for t in (2 * math.pi * i / len(OVAL) for i in range(len(OVAL)))]
        return f

    def at(self, a, b):
        """Punkt a ansiktsbredder åt höger och b uppåt från ansiktets mitt."""
        return self.center + self.right * (a * self.fw) + self.up * (b * self.fw)


# ---------- hjälpare för de uppräta delarna ----------

class Canvas:
    """En yta 3x3 ansiktsbredder med ansiktets mitt i mitten."""

    def __init__(self, fw):
        self.fw = fw
        self.surf = pygame.Surface((int(3 * fw), int(3 * fw)), pygame.SRCALPHA)

    def p(self, a, b):
        return (1.5 * self.fw + a * self.fw, 1.5 * self.fw - b * self.fw)

    def r(self, a, b, w, h):
        """Rektangel med mittpunkt (a, b) och storlek (w, h) i ansiktsbredder."""
        x, y = self.p(a, b)
        return pygame.Rect(x - w * self.fw / 2, y - h * self.fw / 2, w * self.fw, h * self.fw)

    def ellipse(self, color, a, b, w, h, angle=0.0, width=0):
        if not angle:
            pygame.draw.ellipse(self.surf, color, self.r(a, b, w, h), width)
            return
        s = pygame.Surface((int(w * self.fw) + 2, int(h * self.fw) + 2), pygame.SRCALPHA)
        pygame.draw.ellipse(s, color, s.get_rect(), width)
        s = pygame.transform.rotate(s, angle)
        self.surf.blit(s, s.get_rect(center=self.p(a, b)))

    def poly(self, color, pts, width=0):
        pygame.draw.polygon(self.surf, color, [self.p(a, b) for a, b in pts], width)

    def circle(self, color, a, b, r, width=0):
        pygame.draw.circle(self.surf, color, self.p(a, b), r * self.fw, width)


def _dog(c):
    for side in (-1, 1):
        c.ellipse((110, 70, 35), side * 0.56, 0.28, 0.34, 0.70, angle=side * 18)
        c.ellipse((150, 100, 60), side * 0.56, 0.24, 0.20, 0.50, angle=side * 18)


def _cat(c):
    for side in (-1, 1):
        c.poly((235, 145, 60), [(side * 0.16, 0.58), (side * 0.60, 0.50), (side * 0.46, 1.02)])
        c.poly((250, 175, 185), [(side * 0.26, 0.62), (side * 0.50, 0.57), (side * 0.43, 0.86)])


def _lion(c):
    for side in (-1, 1):
        c.circle((190, 120, 40), side * 0.42, 0.78, 0.14)
        c.circle((235, 175, 115), side * 0.42, 0.78, 0.08)


def _helmet(c, color, dark, badge=True):
    clip = c.surf.get_clip()
    c.surf.set_clip(pygame.Rect(0, 0, c.surf.get_width(), int(c.p(0, 0.66)[1])))
    c.ellipse(color, 0, 0.70, 1.18, 0.86)
    c.ellipse(dark, 0, 0.70, 1.18, 0.86, width=max(2, int(c.fw * 0.02)))
    c.surf.set_clip(clip)
    c.ellipse(color, 0, 0.66, 1.56, 0.22)
    c.ellipse(dark, 0, 0.66, 1.56, 0.22, width=max(2, int(c.fw * 0.02)))
    c.ellipse(dark, 0, 0.98, 0.10, 0.36)                     # kammen på toppen
    if badge:
        c.poly((245, 195, 40), [(-0.15, 1.00), (0.15, 1.00), (0.15, 0.82), (0, 0.72), (-0.15, 0.82)])
        c.poly((200, 140, 20), [(-0.15, 1.00), (0.15, 1.00), (0.15, 0.82), (0, 0.72), (-0.15, 0.82)],
               width=max(2, int(c.fw * 0.015)))


def _fire(c):
    _helmet(c, (205, 30, 30), (130, 15, 15))


def _hardhat(c):
    _helmet(c, (250, 200, 20), (190, 140, 0), badge=False)


def _police(c):
    navy, dark, gold = (25, 35, 75), (10, 15, 35), (245, 195, 40)
    w = max(2, int(c.fw * 0.015))
    c.ellipse(navy, 0, 0.98, 1.30, 0.40)                           # mösskullen uppifrån
    c.ellipse(dark, 0, 0.98, 1.30, 0.40, width=w)
    band = [(-0.50, 0.64), (0.50, 0.64), (0.56, 0.94), (-0.56, 0.94)]
    c.poly(navy, band)
    c.poly(dark, band, width=w)
    c.poly((235, 235, 240), [(-0.52, 0.70), (0.52, 0.70), (0.53, 0.76), (-0.53, 0.76)])  # vit rand
    clip = c.surf.get_clip()                                        # svart skärm (bara undre halvan)
    c.surf.set_clip(pygame.Rect(0, int(c.p(0, 0.66)[1]), c.surf.get_width(), c.surf.get_height()))
    c.ellipse((15, 15, 20), 0, 0.66, 1.00, 0.30)
    c.surf.set_clip(clip)
    c.poly(gold, [(0, 0.96), (0.11, 0.86), (0.08, 0.74), (0, 0.70), (-0.08, 0.74), (-0.11, 0.86)])
    c.circle((255, 235, 150), 0, 0.83, 0.04)


def _crown(c):
    gold, dark = (245, 195, 40), (190, 135, 15)
    pts = [(-0.44, 0.70), (0.44, 0.70), (0.44, 1.14), (0.22, 0.88), (0, 1.16),
           (-0.22, 0.88), (-0.44, 1.14)]
    c.poly(gold, pts)
    c.poly(dark, pts, width=max(2, int(c.fw * 0.015)))
    for a, col in ((-0.26, (220, 30, 60)), (0, (40, 110, 230)), (0.26, (30, 170, 80))):
        c.circle(col, a, 0.79, 0.055)
    for a in (-0.44, 0, 0.44):
        c.circle((255, 240, 200), a, 1.15, 0.045)


STATIC = {"hund": _dog, "katt": _cat, "lejon": _lion, "brandman": _fire,
          "bygg": _hardhat, "krona": _crown, "polis": _police}

# Masker som är hattar och kan ramla av när man lutar huvudet.
HATS = {"brandman", "bygg", "krona", "polis"}

_cache: OrderedDict = OrderedDict()


def _static(name, fw, angle):
    size = max(16, int(round(fw / 12)) * 12)
    ang = int(round(angle / 4)) * 4
    key = (name, size, ang)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    upright = ("up", name, size)
    if upright not in _cache:
        c = Canvas(size)
        STATIC[name](c)
        _cache[upright] = c.surf
    surf = pygame.transform.rotate(_cache[upright], -ang) if ang else _cache[upright]
    _cache[key] = surf
    while len(_cache) > 120:
        _cache.popitem(last=False)
    return surf


# ---------- delar som ritas direkt ----------

def _dog_nose(screen, f):
    r = pygame.Rect(0, 0, f.fw * 0.22, f.fw * 0.15)
    r.center = f.nose + f.up * (f.fw * 0.02)
    pygame.draw.ellipse(screen, (30, 20, 20), r)
    hi = pygame.Rect(0, 0, f.fw * 0.07, f.fw * 0.04)
    hi.center = r.center + f.up * (f.fw * 0.03) - f.right * (f.fw * 0.04)
    pygame.draw.ellipse(screen, (120, 120, 120), hi)


def _cat_face(screen, f):
    n = f.nose
    tri = [n + f.up * (f.fw * 0.04) - f.right * (f.fw * 0.07),
           n + f.up * (f.fw * 0.04) + f.right * (f.fw * 0.07),
           n - f.up * (f.fw * 0.05)]
    pygame.draw.polygon(screen, (240, 120, 150), tri)
    w = max(2, int(f.fw * 0.012))
    for side in (-1, 1):
        for dy in (0.05, 0.0, -0.05):
            a = n + f.right * (side * f.fw * 0.12) - f.up * (f.fw * 0.04)
            b = n + f.right * (side * f.fw * 0.55) + f.up * (f.fw * (dy * 2 - 0.02))
            pygame.draw.line(screen, (35, 30, 30), a, b, w)


def _lion_face(screen, f):
    colors = [(205, 125, 35), (165, 95, 25), (225, 150, 50)]
    for ring, (push, rad) in enumerate(((0.30, 0.15), (0.14, 0.15))):
        for i, p in enumerate(f.oval):
            d = p - f.center
            if d.length() < 1:
                continue
            q = p + d.normalize() * (push * f.fw)
            pygame.draw.circle(screen, colors[(i + ring) % 3], q, rad * f.fw)
    n = f.nose
    tri = [n + f.up * (f.fw * 0.03) - f.right * (f.fw * 0.08),
           n + f.up * (f.fw * 0.03) + f.right * (f.fw * 0.08),
           n - f.up * (f.fw * 0.06)]
    pygame.draw.polygon(screen, (90, 50, 30), tri)


BEFORE = {"lejon": _lion_face}                    # ritas före de uppräta delarna
AFTER = {"hund": _dog_nose, "katt": _cat_face}    # ritas efter


def static_surface(name, fw, angle):
    return _static(name, fw, angle)


def draw(screen, name, f, hat=True):
    """Rita masken. hat=False hoppar över hatten (när den har ramlat av)."""
    if name in BEFORE:
        BEFORE[name](screen, f)
    if hat or name not in HATS:
        s = _static(name, f.fw, f.angle)
        screen.blit(s, s.get_rect(center=(int(f.center.x), int(f.center.y))))
    if name in AFTER:
        AFTER[name](screen, f)


def icon(name, size):
    """Ikon för raden längst ner: ett tecknat ansikte med masken på."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    fw = size * 0.40
    f = Face.synthetic((size / 2, size * 0.60), fw)
    if name in BEFORE:
        BEFORE[name](s, f)
    pygame.draw.ellipse(s, (250, 214, 178), pygame.Rect(0, 0, fw, fw * 1.2).move(
        f.center.x - fw / 2, f.center.y - fw * 0.6))
    for side in (-1, 1):
        pygame.draw.circle(s, (40, 30, 30), f.at(side * 0.18, 0.12), max(2, fw * 0.06))
    pygame.draw.arc(s, (150, 60, 50), pygame.Rect(0, 0, fw * 0.4, fw * 0.25).move(
        f.center.x - fw * 0.2, f.center.y + fw * 0.05), math.pi * 1.1, math.pi * 1.9,
        max(2, int(fw * 0.05)))
    st = _static(name, fw, 0)
    s.blit(st, st.get_rect(center=(int(f.center.x), int(f.center.y))))
    if name in AFTER:
        AFTER[name](s, f)
    return s
