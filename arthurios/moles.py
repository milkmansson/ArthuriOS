"""Moles: they pop up out of holes all over the camera picture, and a wave of the hand bonks
them. The voice counts each one; at the goal (set on the page) there's a celebration and it
starts again.

A mole first digs its hole, peeks up a little (sniffing, looking left and right for the child)
and ducks back down, maybe once or twice, then comes all the way out and looks around, blinks,
winks or grins for a few seconds before going back down. Moles never come up over a face.
"""

import math
import random

import pygame
from pygame.math import Vector2

from . import sfx
from .camera_games import CameraMode
from .ui import clamp01

AT_ONCE = 3              # defaults; settings.json "moles" {"at_once", "goal"} (the Games tab)
GOAL = 10
HIT_CELLS = 6            # moving cells (motion map 160x90) over a mole's head that bonk it
PEEK = 0.34              # how far up a peeking mole comes (of the way)

FUR = (118, 84, 62)
FUR_DARK = (70, 48, 35)
FACE = (192, 152, 120)
PINK = (236, 124, 152)
PAW = (232, 172, 160)
DIRT = (128, 90, 56)
DIRT_DARK = (96, 66, 40)
DIRT_LIGHT = (150, 108, 70)
HOLE = (36, 22, 14)
STAR = (255, 214, 40)
CONFETTI = [(255, 90, 90), (255, 200, 40), (90, 200, 90), (80, 160, 255), (200, 110, 255), (255, 150, 200)]


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_back(t):
    c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def star_points(c, r, angle=0.0):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45
        a = math.radians(angle + k * 36 - 90)
        pts.append((c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr))
    return pts


def draw_mole(u, look=0.0, look_y=0.0, blink=(0.0, 0.0), mood="normal", nose=0.0):
    """The mole (head and body) on its own surface, its head at the top. u = size unit.
    look: -1 (left) .. 1 (right); blink: (left, right) 0..1; mood: normal, cheeky, happy, bonk."""
    w, h = int(u * 2.0), int(u * 2.7)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, top = w / 2, u * 0.2
    lw = max(2, int(u * 0.05))
    # ears
    for sx in (-1, 1):
        pygame.draw.circle(s, FUR_DARK, (cx + sx * u * 0.56, top + u * 0.34), u * 0.18)
        pygame.draw.circle(s, PINK, (cx + sx * u * 0.56, top + u * 0.34), u * 0.09)
    # body (the part below the hole is clipped away later)
    body = pygame.Rect(0, 0, u * 1.5, u * 2.4)
    body.midtop = (cx, top)
    pygame.draw.ellipse(s, FUR, body)
    pygame.draw.ellipse(s, FUR_DARK, body, lw)
    belly = pygame.Rect(0, 0, u * 0.95, u * 1.0)
    belly.midtop = (cx, top + u * 1.35)
    pygame.draw.ellipse(s, FACE, belly)
    # a tuft of hair on top
    for k in (-1, 0, 1):
        pygame.draw.line(s, FUR_DARK, (cx + k * u * 0.08, top + u * 0.04),
                         (cx + k * u * 0.16, top - u * 0.12), lw)
    # face
    face = pygame.Rect(0, 0, u * 1.05, u * 0.82)
    face.midtop = (cx, top + u * 0.58)
    pygame.draw.ellipse(s, FACE, face)
    blush = pygame.Surface((int(u * 0.3), int(u * 0.3)), pygame.SRCALPHA)
    pygame.draw.circle(blush, (*PINK, 90), (u * 0.15, u * 0.15), u * 0.14)
    for sx in (-1, 1):
        s.blit(blush, (cx + sx * u * 0.42 - u * 0.15, top + u * 0.86))
    # eyes
    for i, sx in enumerate((-1, 1)):
        ex, ey, r = cx + sx * u * 0.28, top + u * 0.5, u * 0.19
        if mood == "bonk":                                      # dizzy: X eyes
            d = r * 0.6
            pygame.draw.line(s, FUR_DARK, (ex - d, ey - d), (ex + d, ey + d), lw + 1)
            pygame.draw.line(s, FUR_DARK, (ex - d, ey + d), (ex + d, ey - d), lw + 1)
            continue
        if mood == "happy" or blink[i] > 0.6:                   # closed: ^ (happy) or a line
            arc = pygame.Rect(ex - r * 0.8, ey - r * 0.5, r * 1.6, r * 1.2)
            if mood == "happy":
                pygame.draw.arc(s, FUR_DARK, arc, 0.2, math.pi - 0.2, lw + 1)
            else:
                pygame.draw.arc(s, FUR_DARK, arc, math.pi + 0.3, 2 * math.pi - 0.3, lw + 1)
            continue
        pygame.draw.circle(s, (255, 255, 255), (ex, ey), r)
        pygame.draw.circle(s, FUR_DARK, (ex, ey), r, max(1, lw - 1))
        px, py = ex + look * r * 0.45, ey + look_y * r * 0.35
        pygame.draw.circle(s, (25, 20, 20), (px, py), r * 0.52)
        pygame.draw.circle(s, (255, 255, 255), (px + r * 0.18, py - r * 0.2), r * 0.17)
        if blink[i] > 0.05:                                     # the eyelid coming down
            lid = pygame.Rect(ex - r - 1, ey - r - 1, 2 * r + 2, (2 * r + 2) * blink[i])
            clip = s.get_clip()
            s.set_clip(lid)
            pygame.draw.circle(s, FUR, (ex, ey), r + 1)
            s.set_clip(clip)
        if mood == "cheeky" and i == 1:                         # a raised eyebrow
            pygame.draw.line(s, FUR_DARK, (ex - r * 0.8, ey - r * 1.35), (ex + r * 0.8, ey - r * 1.65), lw)
    # nose (it twitches when sniffing)
    nz = pygame.Rect(0, 0, u * 0.38, u * 0.27)
    nz.center = (cx, top + u * 0.86 + nose * u * 0.05)
    pygame.draw.ellipse(s, PINK, nz)
    pygame.draw.ellipse(s, (180, 80, 105), nz, max(1, lw - 1))
    pygame.draw.circle(s, (255, 220, 230), (nz.centerx - u * 0.06, nz.centery - u * 0.05), u * 0.04)
    # whiskers
    for sx in (-1, 1):
        for k in (-1, 0, 1):
            pygame.draw.line(s, FUR_DARK, (cx + sx * u * 0.2, top + u * 0.97),
                             (cx + sx * u * 0.78, top + u * (0.9 + k * 0.1) + nose * u * 0.03), max(1, lw - 1))
    # mouth and teeth
    my = top + u * 1.08
    if mood in ("happy", "bonk"):
        m = pygame.Rect(0, 0, u * 0.42, u * 0.3 if mood == "happy" else u * 0.2)
        m.midtop = (cx, my - u * 0.02)
        pygame.draw.ellipse(s, (150, 40, 60), m)
        pygame.draw.rect(s, (255, 255, 255), (cx - u * 0.1, my - u * 0.02, u * 0.2, u * 0.11))
    else:
        tooth = pygame.Rect(0, 0, u * 0.2, u * 0.16)
        tooth.midtop = (cx, my)
        pygame.draw.rect(s, (255, 255, 255), tooth, border_radius=int(u * 0.03))
        pygame.draw.rect(s, FUR_DARK, tooth, max(1, lw - 2), border_radius=int(u * 0.03))
        pygame.draw.line(s, FUR_DARK, tooth.midtop, tooth.midbottom, max(1, lw - 2))
        if mood == "cheeky":                                    # a lopsided grin
            pygame.draw.arc(s, FUR_DARK, (cx - u * 0.05, my - u * 0.12, u * 0.36, u * 0.22), math.pi + 0.4, 2 * math.pi, lw)
    return s


class Mole:
    """One mole and its hole. Goes through its states by itself; hit() bonks it."""

    def __init__(self, pos, u, now):
        self.pos = Vector2(pos)          # the middle of the hole
        self.u = u
        self.state, self.t0, self.dur = "dig", now, 0.35
        self.peeks = random.choices((0, 1, 2), (2, 5, 2))[0]
        self.look, self.look_to, self.look_at = 0.0, 0.0, now
        self.look_y = 0.0
        self.blink_at = now + random.uniform(0.8, 2.5)
        self.act, self.act_until = "look", now          # what it does when out
        self.rng = random.Random()
        self.specks = [(self.rng.uniform(-1, 1), self.rng.uniform(-1, 1), self.rng.uniform(0.04, 0.08))
                       for _ in range(14)]
        self.dirt = []                   # bits of earth flying when it pops out
        self.done = False

    # ----- states

    def go(self, state, now, dur):
        self.state, self.t0, self.dur = state, now, dur

    def step(self, now, dt):
        t = now - self.t0
        if t >= self.dur:
            nxt = {
                "dig": lambda: self.go("wait", now, random.uniform(0.3, 0.9)),
                "wait": lambda: (self.go("peek_up", now, 0.35) if self.peeks > 0 else self.go("up", now, 0.32)),
                "peek_up": lambda: self.go("peek", now, random.uniform(0.9, 1.6)),
                "peek": lambda: self.go("peek_down", now, 0.22),
                "peek_down": self.after_peek,
                "up": lambda: self.go("out", now, random.uniform(2.4, 4.0)),
                "out": lambda: self.go("down", now, 0.28),
                "down": lambda: self.go("fill", now, 0.35),
                "bonk": lambda: self.go("fill", now, 0.35),
                "cheer": lambda: self.go("down", now, 0.28),
                "fill": self.finish,
            }[self.state]
            nxt()
            if self.state == "up":
                self.throw_dirt(now)
        # where it looks
        if now >= self.look_at:
            if self.state == "peek":                   # quick glances left and right
                self.look_to = -1.0 if self.look_to > 0 else 1.0
                self.look_at = now + random.uniform(0.25, 0.5)
            else:
                self.look_to = random.choice((-1.0, -0.6, 0.0, 0.0, 0.6, 1.0))
                self.look_y = random.choice((-0.6, 0.0, 0.0, 0.4))
                self.look_at = now + random.uniform(0.4, 1.0)
        self.look += (self.look_to - self.look) * min(1.0, dt * 12)
        if self.state == "out" and now >= self.act_until:
            self.act = random.choices(("look", "wink", "grin", "wiggle"), (4, 1, 1, 1))[0]
            self.act_until = now + (random.uniform(0.6, 1.2) if self.act != "look" else random.uniform(0.8, 1.6))
        for d in self.dirt:
            d[1].y += self.u * 18 * dt
            d[0] += d[1] * dt
        self.dirt = [d for d in self.dirt if now - d[2] < 0.7]

    def after_peek(self):
        self.peeks -= 1
        self.go("wait", self.t0 + self.dur, random.uniform(0.4, 1.2))

    def finish(self):
        self.done = True

    def throw_dirt(self, now):
        for _ in range(10):
            a = random.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = random.uniform(5, 10) * self.u
            self.dirt.append([Vector2(self.pos.x + random.uniform(-0.7, 0.7) * self.u, self.pos.y),
                              Vector2(math.cos(a) * sp * 0.6, math.sin(a) * sp), now,
                              random.uniform(0.05, 0.1) * self.u])

    def rise(self, now) -> float:
        """How far out it is: 0 (in the hole) .. 1 (all the way)."""
        t = clamp01((now - self.t0) / self.dur) if self.dur else 1.0
        st = self.state
        if st == "peek_up":
            return PEEK * ease_out(t)
        if st == "peek":
            return PEEK + 0.03 * math.sin((now - self.t0) * 9)
        if st == "peek_down":
            return PEEK * (1 - t)
        if st == "up":
            return ease_back(t)
        if st == "out":
            return 1 + 0.02 * math.sin((now - self.t0) * 4)
        if st == "down":
            return 1 - ease_out(t)
        if st == "bonk":
            return 1.0 if t < 0.55 else 1 - ease_out((t - 0.55) / 0.45)
        if st == "cheer":
            return 1 + 0.18 * abs(math.sin((now - self.t0) * 7))
        return 0.0

    def hittable(self, now) -> bool:
        return self.state in ("peek_up", "peek", "peek_down", "up", "out", "down") and self.rise(now) > 0.22

    def head(self, now) -> Vector2:
        """The middle of its face, on the screen."""
        return Vector2(self.pos.x, self.pos.y - self.rise(now) * self.u * 2.1 + self.u * 0.85)

    def hit(self, now):
        self.go("bonk", now, 1.0)

    def cheer(self, now):
        if self.state in ("dig", "wait", "fill", "bonk"):
            return
        self.go("cheer", now, random.uniform(2.0, 2.6))

    # ----- drawing

    def hole_scale(self, now):
        t = clamp01((now - self.t0) / self.dur)
        if self.state == "dig":
            return ease_out(t)
        if self.state == "fill":
            return 1 - t
        return 1.0

    def draw(self, screen, now):
        u, (x, y) = self.u, self.pos
        k = self.hole_scale(now)
        if k <= 0.01:
            return
        # the mound of earth and the hole
        mound = pygame.Rect(0, 0, u * 2.5 * k, u * 0.8 * k)
        mound.center = (x, y + u * 0.1)
        pygame.draw.ellipse(screen, DIRT, mound)
        for sx, sy, r in self.specks:
            pygame.draw.circle(screen, DIRT_DARK, (x + sx * u * 1.0 * k, y + u * 0.1 + sy * u * 0.25 * k), r * u * k)
        hole = pygame.Rect(0, 0, u * 1.75 * k, u * 0.46 * k)
        hole.center = (x, y)
        pygame.draw.ellipse(screen, HOLE, hole)
        # the mole, cut off where it goes into the hole
        rise = self.rise(now)
        if rise > 0.01:
            mood, blink = "normal", (0.0, 0.0)
            if self.state == "bonk":
                mood = "bonk"
            elif self.state == "cheer":
                mood = "happy"
            else:
                bt = now - self.blink_at
                if bt > 0.18:
                    self.blink_at = now + random.uniform(1.5, 3.5)
                elif bt > 0:
                    b = math.sin(bt / 0.18 * math.pi)
                    blink = (b, b)
                if self.state == "out" and self.act == "wink":
                    blink, mood = (0.0, 1.0), "cheeky"
                elif self.state == "out" and self.act == "grin":
                    mood = "cheeky"
            look, look_y = self.look, self.look_y
            if self.state == "out" and self.act in ("wink", "grin"):
                look, look_y = 0.0, 0.2                   # looking straight at the child
            nose = math.sin(now * 22) if self.state in ("peek", "peek_up") else 0.0
            surf = draw_mole(u, look, look_y, blink, mood, nose)
            tilt = -look * 7
            if self.state == "out" and self.act == "wiggle":
                tilt = math.sin((now - self.act_until) * 14) * 10
            r = surf.get_rect(midtop=(x, y - rise * u * 2.1 - u * 0.2))
            if self.state == "bonk":                       # squashed down into the hole, wobbling
                t = now - self.t0
                sq = 1 - 0.25 * math.exp(-t * 6) * abs(math.cos(t * 18))
                bottom = r.midbottom
                surf = pygame.transform.smoothscale(surf, (int(surf.get_width() * (2 - sq)), int(surf.get_height() * sq)))
                r = surf.get_rect(midbottom=bottom)
                tilt = math.sin(t * 10) * 8 * math.exp(-t * 2)
            if abs(tilt) > 0.5:
                centre = r.center
                surf = pygame.transform.rotate(surf, tilt)
                r = surf.get_rect(center=centre)
            clip = screen.get_clip()
            screen.set_clip(pygame.Rect(0, 0, screen.get_width(), int(y + u * 0.08)))
            screen.blit(surf, r)
            screen.set_clip(clip)
        # the front edge of the hole, over the mole
        lip = hole.inflate(u * 0.18 * k, u * 0.16 * k)
        pygame.draw.arc(screen, DIRT_LIGHT, lip, math.pi * 1.05, math.pi * 1.95, max(3, int(u * 0.13 * k)))
        # paws on the edge when it's all the way out
        if rise > 0.8 and self.state not in ("bonk",):
            for sx in (-1, 1):
                p = pygame.Rect(0, 0, u * 0.42, u * 0.26)
                p.center = (x + sx * u * 0.55, y - u * 0.02)
                pygame.draw.ellipse(screen, PAW, p)
                pygame.draw.ellipse(screen, FUR_DARK, p, max(1, int(u * 0.03)))
                for c in (-1, 0, 1):
                    pygame.draw.line(screen, FUR_DARK, (p.centerx + c * u * 0.09, p.top + u * 0.02),
                                     (p.centerx + c * u * 0.09, p.top + u * 0.1), max(1, int(u * 0.03)))
        # stars around a bonked head
        if self.state == "bonk":
            t = now - self.t0
            hy = y - rise * u * 2.1 + u * 0.05 + u * 0.6 * 0.25 * math.exp(-t * 6)
            for i in range(3):
                a = (now - self.t0) * 6 + i * 2 * math.pi / 3
                c = (x + math.cos(a) * u * 0.75, hy + math.sin(a) * u * 0.18)
                pygame.draw.polygon(screen, STAR, star_points(c, u * 0.16, a * 40))
                pygame.draw.polygon(screen, (200, 140, 0), star_points(c, u * 0.16, a * 40), 2)
        for pos, _, t0, r in self.dirt:
            pygame.draw.circle(screen, DIRT_DARK, pos, r)


class Confetti:
    def __init__(self, W, now):
        self.pos = Vector2(random.uniform(0, W), random.uniform(-W * 0.1, 0))
        self.vel = Vector2(random.uniform(-60, 60), random.uniform(150, 350))
        self.color = random.choice(CONFETTI)
        self.size = random.uniform(6, 12)
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-300, 300)

    def step(self, dt):
        self.pos += self.vel * dt
        self.angle += self.spin * dt

    def draw(self, screen):
        v = Vector2(self.size, 0).rotate(self.angle)
        w = Vector2(0, self.size * 0.5).rotate(self.angle)
        p = self.pos
        pygame.draw.polygon(screen, self.color, [p - v - w, p + v - w, p + v + w, p - v + w])


class MoleGame(CameraMode):
    """Whack-a-mole with your hands, over the camera picture."""
    key = "moles"
    wants_faces = True              # so moles don't come up over the child's face
    motion_fine = True

    def __init__(self, shell):
        super().__init__(shell)
        self.u = shell.H * 0.085
        self.moles: list[Mole] = []
        self.count = 0
        self.next_spawn = 0.0
        self.party_at = None        # when the goal was reached
        self.confetti = []
        self.face_boxes = []

    def options(self):
        o = (getattr(self.shell, "settings", None) or {}).get("moles") or {}
        return o.get("at_once", AT_ONCE), o.get("goal", GOAL)

    def enter(self, now):
        super().enter(now)
        self.moles, self.count, self.confetti = [], 0, []
        self.party_at = None
        self.next_spawn = now + 1.0
        cam = getattr(self.shell, "camera", None)
        if hasattr(cam, "take_motion"):
            cam.take_motion("game")

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.spawn(now)

    def free_spot(self):
        W, H, u = self.shell.W, self.shell.H, self.u
        bottom = self.shell.area_h - u * 0.6
        for _ in range(40):
            p = Vector2(random.uniform(u * 1.6, W - u * 1.6), random.uniform(H * 0.3, bottom))
            if any(p.distance_to(m.pos) < u * 3.0 for m in self.moles):
                continue
            # the mole reaches up about 2.3u from its hole
            spot = pygame.Rect(p.x - u * 1.3, p.y - u * 2.4, u * 2.6, u * 2.8)
            if any(spot.colliderect(b) for b in self.face_boxes):
                continue
            return p
        return None

    def spawn(self, now):
        p = self.free_spot()
        if p is not None:
            self.moles.append(Mole(p, self.u, now))

    def update_faces(self, faces):
        W, H = self.shell.W, self.shell.H
        boxes = []
        for pts, _ in faces or []:
            xs = [x * W for x, _ in pts]
            ys = [y * H for _, y in pts]
            r = pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
            boxes.append(r.inflate(r.w * 0.6, r.h * 0.6))
        self.face_boxes = boxes

    def bonk(self, mole, now):
        mole.hit(now)
        self.count += 1
        self.score = self.count
        sh = self.shell
        sh.sounds.speak(sh.lang, sh.L.count_text(self.count))
        sh.sounds.synth("boing", sfx.boing)
        _, goal = self.options()
        if self.count >= goal:
            self.party_at = now

    def draw(self, screen, now):
        dt = 0.0 if self.last is None else min(0.1, now - self.last)
        self.last = now
        got = self.draw_camera(screen, now)
        if got is not None:
            self.update_faces(got[0])
        at_once, goal = self.options()
        # the celebration, then start again
        if self.party_at is not None:
            pt = now - self.party_at
            if pt > 0.9 and not self.confetti and pt < 1.5:
                self.shell.sounds.speak(self.shell.lang, self.shell.L.say("moles_done"))
                self.shell.sounds.synth("tada", sfx.tada)
                self.confetti = [Confetti(self.shell.W, now) for _ in range(140)]
                for m in self.moles:
                    m.cheer(now)
                for _ in range(3):                  # everyone comes out to cheer
                    p = self.free_spot()
                    if p is not None:
                        m = Mole(p, self.u, now)
                        m.go("cheer", now, 2.4)
                        self.moles.append(m)
            if pt > 5.0:
                self.party_at, self.count, self.score, self.confetti = None, 0, 0, []
                self.next_spawn = now + 0.8
        elif now >= self.next_spawn:
            if sum(not m.done and m.state != "fill" for m in self.moles) < at_once:
                self.spawn(now)
            self.next_spawn = now + random.uniform(0.5, 1.5)
        # bonking
        cam = getattr(self.shell, "camera", None)
        motion = cam.take_motion("game") if hasattr(cam, "take_motion") else None
        if motion is not None and self.party_at is None and now - self.entered > 1.0 and motion.mean() < 0.5:
            for m in self.moles:
                if m.hittable(now) and self.cells(motion, m, now) >= HIT_CELLS:
                    self.bonk(m, now)
                    if self.party_at is not None:
                        break
        for m in self.moles:
            m.step(now, dt)
        self.moles = [m for m in self.moles if not m.done]
        for m in sorted(self.moles, key=lambda m: m.pos.y):     # nearer (lower) ones in front
            m.draw(screen, now)
        for c in self.confetti:
            c.step(dt)
            c.draw(screen)
        self.draw_score(screen, now)

    def hit_area(self, m, now):
        c = m.head(now)
        r = self.u * 0.85
        return pygame.Rect(c.x - r, c.y - r, 2 * r, 2 * r)

    def cells(self, motion, m, now) -> int:
        mh, mw = motion.shape
        W, H = self.shell.W, self.shell.H
        a = self.hit_area(m, now)
        x0, x1 = max(0, int(a.left / W * mw)), min(mw, int(a.right / W * mw) + 1)
        y0, y1 = max(0, int(a.top / H * mh)), min(mh, int(min(a.bottom, m.pos.y) / H * mh) + 1)
        return int(motion[y0:y1, x0:x1].sum()) if x1 > x0 and y1 > y0 else 0

    def debug_zones(self, screen):
        now = self.last or 0.0
        for m in self.moles:
            if m.hittable(now):
                a = self.hit_area(m, now)
                a.height = max(1, int(m.pos.y - a.top))
                pygame.draw.rect(screen, (255, 255, 255), a, 2)
        for b in self.face_boxes:
            pygame.draw.rect(screen, (90, 255, 140), b, 2)

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (120, 200, 110), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.15))
        u = size * 0.26
        m = draw_mole(u, 0.3, 0.0, (0.0, 0.0), "normal")
        hole_y = size * 0.78
        pygame.draw.ellipse(s, DIRT, pygame.Rect(size * 0.5 - u * 1.25, hole_y - u * 0.3, u * 2.5, u * 0.8))
        pygame.draw.ellipse(s, HOLE, pygame.Rect(size * 0.5 - u * 0.9, hole_y - u * 0.23, u * 1.8, u * 0.46))
        clip = s.get_clip()
        s.set_clip(pygame.Rect(0, 0, size, int(hole_y + u * 0.05)))
        s.blit(m, m.get_rect(midtop=(size * 0.5, hole_y - u * 2.4)))
        s.set_clip(clip)
        return s
