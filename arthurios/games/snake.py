"""Snake: a friendly snake slithers over the camera picture looking for apples.

It's shy: wave a hand in front of its head and it gets a fright and turns away, so the child
herds it to the apple. (An option on the page makes it follow the hand instead, which is
easier.) It sees movement, or with the "hands" option real hands (MediaPipe's hand tracker),
so a hand held still in front of it works too; when no hand is found it goes by movement. Each apple makes it longer and the voice counts; at the goal it's full, there's a
celebration and it starts again. It never dies: no walls to crash into, no biting its tail.

Written only against arthurios.gamekit, like moles.py.
"""

import math
import random

import numpy as np
import pygame
from pygame.math import Vector2

from arthurios.gamekit import CameraMode, Game, Line, Option, clamp01
from arthurios.games.moles import Confetti

SCARE_CELLS = 5          # moving cells (fine motion map 160x90) in front of its head that scare it
FOLLOW_CELLS = 8         # ... anywhere, for it to follow (the "follows your hand" option)
HAND_FRESH = 0.4         # s: hands found this recently are used instead of movement
PALM = (0, 5, 9, 13, 17) # hand landmarks around the palm: their middle is "where the hand is"
START_LEN = 7            # body segments at the start; each apple adds GROW
GROW = 2
MAX_LEN = 46

GREEN = (88, 190, 70)
GREEN_DARK = (40, 120, 40)
BELLY = (200, 232, 120)
SPOT = (60, 150, 55)
RED = (225, 40, 45)
RED_DARK = (150, 20, 30)
LEAF = (70, 160, 60)
STEM = (110, 70, 40)
TONGUE = (220, 40, 70)


def angle_diff(a, b):
    """The smallest turn from angle b to angle a (radians, -pi..pi)."""
    return (a - b + math.pi) % (2 * math.pi) - math.pi


def draw_apple(screen, c, r, wobble=0.0):
    c = Vector2(c)
    pygame.draw.circle(screen, RED_DARK, c + Vector2(0, r * 0.06), r)
    pygame.draw.circle(screen, RED, c, r)
    pygame.draw.circle(screen, RED, c + Vector2(-r * 0.35, -r * 0.2), r * 0.72)
    pygame.draw.circle(screen, RED, c + Vector2(r * 0.35, -r * 0.2), r * 0.72)
    pygame.draw.ellipse(screen, (255, 160, 160), pygame.Rect(c.x - r * 0.55, c.y - r * 0.6, r * 0.36, r * 0.26))
    top = c + Vector2(0, -r * 0.82)
    pygame.draw.line(screen, STEM, top, top + Vector2(r * 0.1 + wobble * r * 0.1, -r * 0.45), max(2, int(r * 0.14)))
    leaf = [top + Vector2(r * 0.08, -r * 0.3), top + Vector2(r * 0.6, -r * 0.62 + wobble * r * 0.1),
            top + Vector2(r * 0.75, -r * 0.3), top + Vector2(r * 0.3, -r * 0.15)]
    pygame.draw.polygon(screen, LEAF, leaf)


def draw_head(screen, pos, a, u, look_at=None, scared=0.0, happy=False, tongue=0.0):
    """The head at pos facing angle a. scared 0..1 (big eyes, small pupils, an "o" mouth)."""
    f = Vector2(math.cos(a), math.sin(a))            # forward
    s = Vector2(-f.y, f.x)                            # to its left
    r = u * 1.25
    pygame.draw.circle(screen, GREEN_DARK, pos, r + max(2, u * 0.08))
    pygame.draw.circle(screen, GREEN, pos, r)
    snout = pos + f * r * 0.55
    pygame.draw.circle(screen, GREEN, snout, r * 0.78)
    pygame.draw.circle(screen, SPOT, pos - f * r * 0.25, r * 0.22)
    # nostrils
    for k in (-1, 1):
        pygame.draw.circle(screen, GREEN_DARK, snout + f * r * 0.55 + s * k * r * 0.18, max(2, r * 0.05))
    # the tongue flicks out now and then
    if tongue > 0 and not happy:
        base = snout + f * r * 0.75
        tip = base + f * r * 0.7 * tongue
        w = max(2, int(u * 0.1))
        pygame.draw.line(screen, TONGUE, base, tip, w)
        for k in (-1, 1):
            pygame.draw.line(screen, TONGUE, tip, tip + (f + s * k * 0.9) * r * 0.22 * tongue, w)
    # mouth
    if happy:
        m = snout + f * r * 0.15
        rect = pygame.Rect(0, 0, r * 0.9, r * 0.9)
        rect.center = m
        ang = math.degrees(-a)
        pygame.draw.arc(screen, GREEN_DARK, rect, math.radians(ang - 60), math.radians(ang + 60), max(2, int(u * 0.12)))
    elif scared > 0.3:
        pygame.draw.circle(screen, (90, 20, 30), snout + f * r * 0.45, r * 0.18 * scared)
    # eyes on top of the head
    er = r * (0.36 + 0.12 * scared)
    for k in (-1, 1):
        e = pos + f * r * 0.15 + s * k * r * 0.55
        pygame.draw.circle(screen, GREEN_DARK, e, er + max(2, u * 0.06))
        pygame.draw.circle(screen, (255, 255, 255), e, er)
        if happy:
            arc = pygame.Rect(0, 0, er * 1.6, er * 1.4)
            arc.center = e + Vector2(0, er * 0.2)
            pygame.draw.arc(screen, (30, 30, 30), arc, 0.3, math.pi - 0.3, max(2, int(u * 0.1)))
            continue
        d = (Vector2(look_at) - e) if look_at is not None else f
        d = d.normalize() if d.length() > 0 else f
        pr = er * (0.55 - 0.25 * scared)
        p = e + d * (er - pr) * 0.8
        pygame.draw.circle(screen, (25, 25, 25), p, pr)
        pygame.draw.circle(screen, (255, 255, 255), p + Vector2(-pr * 0.35, -pr * 0.35), pr * 0.35)


class SnakeGame(CameraMode):
    """The shy snake, over the camera picture."""
    key = "snake"
    motion_fine = True

    @property
    def wants_hands(self):
        return bool(self.option("hands"))

    @property
    def wants_faces(self):              # apples don't come up over the child's face (not with
        return not self.wants_hands     # hands: one tracker at a time, or it gets too slow)

    def __init__(self, shell):
        super().__init__(shell)
        self.u = shell.H * 0.042
        self.faces = []
        self.hand_list = []                 # [(middle of the palm, Rect around the hand)]
        self.hand_seen = -10.0
        self.reset(0.0)

    # ---------- the game

    def reset(self, now):
        W, H = self.shell.W, self.shell.area_h
        self.head = Vector2(W * 0.2, H * 0.75)
        self.a = -0.4                       # heading (radians; 0 = right)
        self.turn_to = None                 # a heading it's turning to after a fright
        self.wander = 0.0
        self.trail = [Vector2(self.head - Vector2(k, 0)) for k in range(0, int(self.u * 40), 4)]
        self.length = START_LEN
        self.count = 0
        self.apple = None
        self.apple_at = now
        self.scared_at = -10.0
        self.cooldown = 0.0
        self.party_at = None
        self.confetti = []
        self.tongue_at = now + 1.0
        self.target = None                  # where the hand is (follow mode)
        self.target_seen = -10.0
        self.eaten_at = -10.0
        self.zone = None

    def enter(self, now):
        super().enter(now)
        self.reset(now)
        self.place_apple(now)
        self.movement()                     # forget movement from before

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.place_apple(now)           # a grown-up's shortcut: the apple somewhere else

    def place_apple(self, now):
        W, H, u = self.shell.W, self.shell.area_h, self.u
        for _ in range(60):
            p = Vector2(random.uniform(u * 4, W - u * 4), random.uniform(u * 4, H - u * 3))
            if p.distance_to(self.head) < u * 9:
                continue
            if any(b.inflate(u * 3, u * 3).collidepoint(p) for b in self.faces):
                continue
            self.apple, self.apple_at = p, now
            return
        self.apple, self.apple_at = Vector2(W / 2, H * 0.8), now

    def speed(self):
        return self.u * (1.6 + 0.9 * self.option("speed"))

    def cells(self, rect):
        """The screen positions of the moving cells inside rect (from the last movement())."""
        m = getattr(self, "_moved", None)
        if m is None:
            return []
        mh, mw = m.shape
        W, H = self.shell.W, self.shell.H
        x0, x1 = max(0, int(rect.left / W * mw)), min(mw, int(rect.right / W * mw) + 1)
        y0, y1 = max(0, int(rect.top / H * mh)), min(mh, int(rect.bottom / H * mh) + 1)
        if x1 <= x0 or y1 <= y0:
            return []
        ys, xs = np.nonzero(m[y0:y1, x0:x1])
        return [Vector2((x + x0 + 0.5) / mw * W, (y + y0 + 0.5) / mh * H) for x, y in zip(xs, ys)]

    def steer(self, now, dt):
        """Where it goes: away from a waving hand (or after it), around the edges, towards the apple."""
        u, W, H = self.u, self.shell.W, self.shell.area_h
        f = Vector2(math.cos(self.a), math.sin(self.a))
        ahead = self.head + f * u * 2.6
        self.zone = pygame.Rect(0, 0, u * 4.2, u * 4.2)
        self.zone.center = ahead
        listening = self.party_at is None and now - self.entered > 1.0
        hands = self.hand_list if now - self.hand_seen < HAND_FRESH else None
        turn = 0.0
        if self.option("follow"):
            if listening and hands:
                ref = self.target if self.target is not None else self.head
                c = min(hands, key=lambda h: h[0].distance_to(ref))[0]
                self.target = c if self.target is None else self.target.lerp(c, min(1, dt * 8))
                self.target_seen = now
            elif listening and hands is None:
                area = pygame.Rect(0, 0, W, H)
                pts = [p for p in self.cells(area) if not any(b.collidepoint(p) for b in self.faces)]
                if len(pts) >= FOLLOW_CELLS:
                    c = sum(pts, Vector2()) / len(pts)
                    self.target = c if self.target is None else self.target.lerp(c, min(1, dt * 6))
                    self.target_seen = now
            if self.target is not None and now - self.target_seen < 1.5:
                want = math.atan2(self.target.y - self.head.y, self.target.x - self.head.x)
                turn = clamp(angle_diff(want, self.a) * 3.0, 2.6)
            else:
                self.target = None
        elif listening and now >= self.cooldown and hands and any(
                r.colliderect(self.zone) or r.collidepoint(self.head) for _, r in hands):
            # a hand in front of it (moving or held still): turn away from it
            c = min(hands, key=lambda h: h[0].distance_to(ahead))[0]
            side = f.cross(c - self.head)
            if abs(side) < u * u * 0.8 and self.apple is not None:   # straight ahead: towards the apple
                side = -f.cross(self.apple - self.head)
            self.fright(now, side)
        elif listening and now >= self.cooldown and hands is None and sum(
                not any(b.collidepoint(p) for b in self.faces) for p in self.cells(self.zone)) >= SCARE_CELLS:
            # (movement on a face doesn't count: talking and nodding shouldn't scare it)
            # a fright: turn a quarter round, away from the side the hand is on
            near = pygame.Rect(0, 0, u * 7, u * 7)
            near.center = self.head + f * u * 1.5
            pts = self.cells(near)
            side = 0.0
            if pts:
                c = sum(pts, Vector2()) / len(pts)
                side = f.cross(c - self.head)          # > 0: the hand is to its right (screen y down)
            if abs(side) < u * u * 0.8 and self.apple is not None:   # straight ahead: towards the apple
                side = -f.cross(self.apple - self.head)
            self.fright(now, side)
        if self.turn_to is not None:
            d = angle_diff(self.turn_to, self.a)
            turn = clamp(d * 6, 4.5)
            if abs(d) < 0.05:
                self.turn_to = None
        elif not self.option("follow") or self.target is None:
            # wandering: gentle wiggles, a little drawn to the apple
            self.wander += (random.uniform(-1, 1) * 2.5 - self.wander) * min(1, dt * 1.5)
            turn = self.wander * 0.5
            if self.apple is not None:
                want = math.atan2(self.apple.y - self.head.y, self.apple.x - self.head.x)
                turn += clamp(angle_diff(want, self.a), 1) * 0.28
        # go round faces, not over them
        for b in self.faces:
            if b.collidepoint(ahead) or b.collidepoint(self.head):
                away = math.atan2(self.head.y - b.centery, self.head.x - b.centerx)
                turn += clamp(angle_diff(away, self.a) * 3, 3)
                break
        # keep away from the edges: turn towards the middle
        margin = u * 3.5
        following = self.option("follow") and self.target is not None
        if not following and not (margin < self.head.x < W - margin and margin < self.head.y < H - margin):
            want = math.atan2(H / 2 - self.head.y, W / 2 - self.head.x)
            turn += clamp(angle_diff(want, self.a) * 3, 3)
        self.a += turn * dt
        self.head += Vector2(math.cos(self.a), math.sin(self.a)) * self.speed() * dt
        self.head.x = min(max(self.head.x, u), W - u)
        self.head.y = min(max(self.head.y, u), H - u)

    def fright(self, now, side):
        """Turn a quarter round, away from the side the hand is on (side > 0: on its right)."""
        self.turn_to = self.a + (-1 if side > 0 else 1) * math.pi * 0.55
        self.scared_at = now
        self.cooldown = now + 0.9
        self.effect("eep")

    def find_hands(self, now):
        if not self.wants_hands:
            self.hand_list = []
            return
        got = []
        for pts in self.hands():
            xs, ys = [p.x for p in pts], [p.y for p in pts]
            box = pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
            got.append((sum((pts[i] for i in PALM), Vector2()) / len(PALM), box.inflate(self.u, self.u)))
        if got:
            self.hand_list, self.hand_seen = got, now

    def eat(self, now):
        self.count += 1
        self.score = self.count
        self.length = min(MAX_LEN, self.length + GROW)
        self.eaten_at = now
        self.say_number(self.count)
        self.effect("crunch")
        if self.count >= self.option("goal"):
            self.party_at = now
            self.apple = None
        else:
            self.place_apple(now)

    # ---------- every frame

    def draw(self, screen, now):
        dt = 0.0 if self.last is None else min(0.1, now - self.last)
        self.last = now
        if self.draw_camera(screen, now) is not None:
            self.faces = self.face_boxes()
            self.find_hands(now)
        self.movement()
        if self.party_at is not None:
            pt = now - self.party_at
            if pt > 0.6 and not self.confetti and pt < 1.2:
                self.say_line("done")
                self.effect("tada")
                self.confetti = [Confetti(self.shell.W, now) for _ in range(140)]
            if pt > 5.5:
                self.reset(now)
                self.entered = now
                self.place_apple(now)
        self.steer(now, dt)
        # the body follows the path the head has taken
        if not self.trail or self.trail[0].distance_to(self.head) >= 2:
            self.trail.insert(0, Vector2(self.head))
            self.trail = self.trail[:600]
        if self.apple is not None and self.head.distance_to(self.apple) < self.u * 1.9:
            self.eat(now)
        self.draw_snake(screen, now)
        if self.apple is not None:
            k = clamp01((now - self.apple_at) / 0.35)
            pop = 1 + 0.35 * math.sin(k * math.pi)
            bob = math.sin(now * 2.5) * self.u * 0.12
            draw_apple(screen, self.apple + Vector2(0, bob), self.u * 1.15 * k * pop, math.sin(now * 3))
        for c in self.confetti:
            c.step(dt)
            c.draw(screen)
        self.draw_score(screen, now)

    def body_points(self, now):
        """The middles of the body segments, head first, spaced evenly along the trail."""
        gap = self.u * 0.85
        out, need, walked = [], 0.0, 0.0
        prev = self.head
        wiggle = 0.0
        for p in self.trail:
            seg = prev.distance_to(p)
            while walked + seg >= need and len(out) < self.length:
                t = (need - walked) / seg if seg else 0
                out.append(prev.lerp(p, t))
                need += gap
            walked += seg
            prev = p
            if len(out) >= self.length:
                break
        if self.party_at is not None:                   # a happy wiggle
            for i in range(1, len(out)):
                d = out[i - 1] - out[i]
                if d.length():
                    n = Vector2(-d.y, d.x).normalize()
                    wiggle = math.sin(now * 9 - i * 0.7) * self.u * 0.35
                    out[i] = out[i] + n * wiggle
        return out

    def draw_snake(self, screen, now):
        u = self.u
        pts = self.body_points(now)
        n = len(pts)
        swell = clamp01(1 - (now - self.eaten_at) / 0.8)  # a lump going down after an apple
        for i in range(n - 1, 0, -1):
            k = i / max(1, n - 1)
            r = u * (1.0 - 0.6 * k ** 1.5)
            lump = (now - self.eaten_at) / 0.8 * n
            if swell > 0 and abs(i - lump) < 1.5:
                r *= 1.25
            pygame.draw.circle(screen, GREEN_DARK, pts[i], r + max(2, u * 0.08))
        for i in range(n - 1, 0, -1):
            k = i / max(1, n - 1)
            r = u * (1.0 - 0.6 * k ** 1.5)
            lump = (now - self.eaten_at) / 0.8 * n
            if swell > 0 and abs(i - lump) < 1.5:
                r *= 1.25
            pygame.draw.circle(screen, GREEN, pts[i], r)
            if i % 3 == 0:
                pygame.draw.circle(screen, SPOT, pts[i], r * 0.45)
            elif i % 3 == 1:
                pygame.draw.circle(screen, BELLY, pts[i] + Vector2(0, r * 0.2), r * 0.3)
        # the head, and the tongue now and then
        tongue = 0.0
        if now >= self.tongue_at:
            t = now - self.tongue_at
            tongue = math.sin(clamp01(t / 0.35) * math.pi)
            if t > 0.35:
                self.tongue_at = now + random.uniform(1.0, 2.6)
        scared = clamp01(1 - (now - self.scared_at) / 0.8)
        look = self.apple if self.apple is not None else self.target
        draw_head(screen, self.head, self.a, u, look, scared, self.party_at is not None, tongue)

    def debug_zones(self, screen):
        if self.zone is not None and not self.option("follow"):
            pygame.draw.rect(screen, (255, 255, 255), self.zone, 2)
        if self.target is not None:
            pygame.draw.circle(screen, (255, 230, 60), self.target, self.u * 0.6, 3)
        for b in self.faces:
            pygame.draw.rect(screen, (90, 255, 140), b, 2)
        for c, r in self.hand_list:
            pygame.draw.rect(screen, (255, 120, 220), r, 2)
            pygame.draw.circle(screen, (255, 120, 220), c, self.u * 0.3)

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (250, 226, 150), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.15))
        u = size * 0.075
        pts = [Vector2(size * (0.22 + 0.075 * k), size * 0.66 + math.sin(k * 0.9) * size * 0.08) for k in range(8)]
        for i, p in enumerate(reversed(pts)):
            r = u * (0.55 + 0.45 * i / 7)
            pygame.draw.circle(s, GREEN_DARK, p, r + 2)
            pygame.draw.circle(s, GREEN, p, r)
        head = pts[-1] + Vector2(size * 0.03, -size * 0.04)
        draw_head(s, head, -0.5, u, head + Vector2(size, -size * 0.2))
        draw_apple(s, (size * 0.72, size * 0.28), size * 0.12)
        return s


def clamp(x, limit):
    return max(-limit, min(limit, x))


GAMES = [Game(
    "snake", SnakeGame, order=46, age="3+",
    about="A shy snake looks for apples; wave in front of it to make it turn and lead it there.",
    names={"sv": "Ormen!", "fi": "Käärme!", "en": "Snake!", "de": "Schlange!", "es": "¡Serpiente!"},
    lines={"done": Line("When the snake has eaten all its apples", {
        "sv": "Ormen är mätt!", "fi": "Käärme on kylläinen!", "en": "The snake is full!",
        "de": "Die Schlange ist satt!", "es": "¡La serpiente está llena!"})},
    options={"goal": Option("Apples until it's full", 10, 3, 30),
             "speed": Option("Speed (1 = slow)", 2, 1, 5),
             "follow": Option("Follows the hand (easier) instead of turning away from it", False),
             "hands": Option("Sees hands, even held still (slower; uses movement when it finds none)",
                             False)},
)]
