"""Sparkles: an example add-on game for ArthuriOS (see docs/making-a-game.md).

Stars sparkle wherever the camera sees movement, so waving your hands paints with light.
Every so often a big star twinkles somewhere; wave at it and the voice says one of the
game's lines.

To try it, copy this file to /srv/arthurios/games/ on the laptop (that folder must belong to
the owner, not to the child's account), restart the app, and switch "Sparkles" on in the
grown-ups' page (Settings → Games in the icon row).
"""

import math
import random

import pygame

from arthurios.gamekit import CameraMode, Game, Line, Option


class Sparkles(CameraMode):
    key = "sparkles"            # the same as in GAMES below

    def __init__(self, shell):
        super().__init__(shell)
        self.stars = []         # [x, y, born, size, colour]
        self.big = None         # the big star: (x, y), or None
        self.hello_at = None

    def enter(self, now):
        """Called each time the game is chosen."""
        super().enter(now)
        self.stars = []
        self.big = None
        self.movement()                       # forget movement from before
        self.hello_at = now + 1.3             # after the voice has said the game's name

    def draw(self, screen, now):
        """Called for every frame (about 30 a second): draw everything."""
        W, H = self.shell.W, self.shell.H
        self.draw_camera(screen, now)         # the camera picture as the background
        if self.hello_at and now >= self.hello_at:
            self.hello_at = None
            self.say_line("hello")            # "Wave your hands!" (or what the family set)
        motion = self.movement()              # where something moved since the last frame
        if motion is not None:
            ys, xs = motion.nonzero()         # the moving cells (in a 90 x 160 grid)
            for i in random.sample(range(len(xs)), min(len(xs), 6)):
                x = (xs[i] + 0.5) / motion.shape[1] * W
                y = (ys[i] + 0.5) / motion.shape[0] * H
                colour = random.choice([(255, 230, 90), (255, 255, 255), (150, 220, 255), (255, 160, 220)])
                self.stars.append([x, y, now, random.uniform(0.012, 0.03) * H, colour])
        self.stars = [s for s in self.stars if now - s[2] < 1.2][-self.option("stars"):]
        for x, y, born, size, colour in self.stars:
            t = (now - born) / 1.2                       # 0 .. 1 over its life
            draw_star(screen, (x, y - t * H * 0.05), size * (1 - t), colour, now * 90)
        # the big star: wave at it
        if self.big is None and random.random() < 0.01:
            self.big = (random.uniform(0.15, 0.85) * W, random.uniform(0.2, 0.7) * H)
        if self.big is not None:
            r = H * 0.07 * (1 + 0.1 * math.sin(now * 6))
            draw_star(screen, self.big, r, (255, 210, 40), 0)
            area = pygame.Rect(self.big[0] - r, self.big[1] - r, 2 * r, 2 * r)
            if self.moved(area) >= 5:                    # enough movement on it
                self.effect("tada")
                self.say_line("caught")
                self.score += 1                          # shown in the corner
                self.big = None
        self.draw_score(screen, now)

    def icon(self, size):
        """The game's icon in the row at the bottom."""
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (40, 40, 90), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.15))
        draw_star(s, (size * 0.5, size * 0.5), size * 0.32, (255, 210, 40), 0)
        draw_star(s, (size * 0.25, size * 0.28), size * 0.1, (255, 255, 255), 20)
        draw_star(s, (size * 0.76, size * 0.74), size * 0.08, (150, 220, 255), 10)
        return s


def draw_star(screen, centre, r, colour, turn):
    if r < 1:
        return
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45
        a = math.radians(turn + k * 36 - 90)
        pts.append((centre[0] + math.cos(a) * rr, centre[1] + math.sin(a) * rr))
    pygame.draw.polygon(screen, colour, pts)


# What the app looks for: the game, its name per language, what it says, and its options.
GAMES = [Game(
    "sparkles", Sparkles,
    about="Stars sparkle where you move; wave at the big star.",
    names={"en": "Sparkles!", "sv": "Gnistor!", "fi": "Tähtiä!", "de": "Funkeln!"},
    lines={
        "hello": Line("When the game starts", {
            "en": "Wave your hands!", "sv": "Vinka med händerna!", "fi": "Heiluta käsiä!",
            "de": "Wink mit den Händen!"}),
        "caught": Line("When the big star is caught", {
            "en": "You caught the star!", "sv": "Du fångade stjärnan!", "fi": "Sait tähden kiinni!",
            "de": "Du hast den Stern!"}),
    },
    options={"stars": Option("Small stars at most", 60, 10, 200)},
)]
