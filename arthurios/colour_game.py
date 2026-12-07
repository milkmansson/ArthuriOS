"""The colours game: press space and the next colour comes up as a big blob of paint
("Red!"), then a picture of something that colour ("A red fire engine!").

Keys:  space/enter/click = the next colour (red, yellow, blue, green, red ...),
       up/down arrows = step through all the colour pictures in order (for checking them).
The pictures for each colour are set in pictures.csv in the picture folder (the colour column).
"""

import math
import random

import pygame

from . import content
from .lang import COLOURS
from .letter_game import LetterGame
from .ui import INK, IDLE_BG

RGB = {"red": (222, 41, 41), "yellow": (250, 200, 20), "blue": (36, 96, 220), "green": (40, 165, 60)}
BG = {"red": (253, 228, 226), "yellow": (255, 247, 210), "blue": (224, 234, 253), "green": (225, 245, 226)}


def darker(rgb, f=0.75):
    return tuple(int(c * f) for c in rgb)


def blob(size, rgb, seed):
    """A round blob of paint with a few drops around it."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    rnd = random.Random(seed)
    c = size / 2
    r = size * 0.33
    # a wobbly edge: many overlapping circles around the middle
    for i in range(14):
        a = i / 14 * math.tau
        rr = r * rnd.uniform(0.32, 0.42)
        pygame.draw.circle(s, rgb, (c + math.cos(a) * r * 0.72, c + math.sin(a) * r * 0.72), rr)
    pygame.draw.circle(s, rgb, (c, c), r * 0.85)
    for _ in range(6):
        a = rnd.uniform(0, math.tau)
        d = r * rnd.uniform(1.15, 1.4)
        pygame.draw.circle(s, rgb, (c + math.cos(a) * d, c + math.sin(a) * d), r * rnd.uniform(0.06, 0.12))
    # a shine, so it looks wet
    shine = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(shine, (255, 255, 255, 90), (c - r * 0.55, c - r * 0.6, r * 0.5, r * 0.32))
    s.blit(shine, (0, 0))
    return s


class ColourGame(LetterGame):
    key = "colours"

    def reset(self):
        super().reset()
        self.next_colour = 0

    def set_lang(self):
        lang = self.shell.lang
        colours = getattr(self.shell, "colours", {}) or {}
        self.items = {c: [content.ColourItem(p, lang, c) for p in colours.get(c, []) if lang in p.words]
                      for c in COLOURS}
        self.browse_list = [it for c in COLOURS for it in self.items[c]]
        self.browse_pos = -1
        self.queues = {}
        self.glyph_surfs = {}
        self.reset()

    def random_letter(self):
        """Space doesn't pick at random here: it goes round the colours in order."""
        colour = COLOURS[self.next_colour % len(COLOURS)]
        self.next_colour += 1
        return colour

    def trigger(self, colour, now):
        if self.locked(now):
            return
        self.letter = colour
        self.item = self.next_item(colour)
        self.state = "letter"
        self.t_letter = now
        self.show_item(self.item, None)
        dur = self.say(self.shell.L.colour_text(colour))
        self.item_at = now + max(1.3, dur + 0.4)

    def handle(self, ev, now):
        if ev.type == pygame.TEXTINPUT:
            return                     # letters and digits belong to the letter game
        super().handle(ev, now)

    # ---------- drawing ----------

    def glyph_surf(self, colour):
        """The colour blob with the colour's name under it."""
        if colour not in self.glyph_surfs:
            size = int(self.H * 0.62)
            b = blob(size, RGB[colour], COLOURS.index(colour))
            name = self.shell.L.colour_word(colour)
            text = self.font_idle.render(name[0].upper() + name[1:], True, darker(RGB[colour]))
            surf = pygame.Surface((max(size, text.get_width()), size + text.get_height()), pygame.SRCALPHA)
            surf.blit(b, ((surf.get_width() - size) // 2, 0))
            surf.blit(text, text.get_rect(midtop=(surf.get_width() / 2, size * 0.92)))
            self.glyph_surfs[colour] = surf
        return self.glyph_surfs[colour]

    def render_word(self, item):
        adj = self.shell.L.colour_word(item.colour, item.word.article)
        first = self.font_word.render(adj + " ", True, darker(RGB[item.colour], 0.9))
        rest = self.font_word.render(item.word.word, True, INK)
        surf = pygame.Surface((first.get_width() + rest.get_width(),
                               max(first.get_height(), rest.get_height())), pygame.SRCALPHA)
        surf.blit(first, (0, 0))
        surf.blit(rest, (first.get_width(), 0))
        max_w = int(self.W * 0.9)
        if surf.get_width() > max_w:
            f = max_w / surf.get_width()
            surf = pygame.transform.smoothscale(surf, (max_w, int(surf.get_height() * f)))
        return surf

    def background(self):
        return IDLE_BG if self.state == "idle" else BG[self.letter]

    def draw_idle(self, screen, now):
        W, H = self.W, self.H
        text = self.font_idle.render(self.shell.L.tiles["colours"], True, INK)
        screen.blit(text, text.get_rect(center=(W / 2, H * 0.30)))
        size = int(H * 0.2)
        for i, c in enumerate(COLOURS):
            if "idle" not in self.glyph_surfs:
                self.glyph_surfs["idle"] = [blob(size, RGB[k], j) for j, k in enumerate(COLOURS)]
            b = self.glyph_surfs["idle"][i]
            x = W / 2 + (i - 1.5) * size * 1.15
            y = H * 0.62 + math.sin(now * 2.5 + i * 0.9) * H * 0.02
            screen.blit(b, b.get_rect(center=(x, y)))

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        for i, c in enumerate(COLOURS):
            x = size * (0.32 + 0.36 * (i % 2))
            y = size * (0.32 + 0.36 * (i // 2))
            pygame.draw.circle(s, darker(RGB[c], 0.8), (x, y + size * 0.02), size * 0.2)
            pygame.draw.circle(s, RGB[c], (x, y), size * 0.2)
        return s
