"""The camera games: masks that follow the face, bubbles to pop, and falling snow and leaves."""

import math
import time
import random

import pygame
from pygame.math import Vector2

from . import masks
from .ui import FONT, INK, Mode, clamp01

_bubble_cache = {}


def bubble_surface(r):
    r = max(6, int(r // 4) * 4)
    if r not in _bubble_cache:
        s = pygame.Surface((2 * r + 4, 2 * r + 4), pygame.SRCALPHA)
        c = (r + 2, r + 2)
        pygame.draw.circle(s, (170, 215, 255, 60), c, r)
        pygame.draw.circle(s, (255, 255, 255, 210), c, r, max(2, r // 9))
        pygame.draw.circle(s, (255, 255, 255, 235), (int(r * 0.62) + 2, int(r * 0.62) + 2), max(2, r // 5))
        pygame.draw.circle(s, (255, 190, 240, 120), c, int(r * 0.82), max(1, r // 14))
        _bubble_cache[r] = s
    return _bubble_cache[r]


class Bubble:
    def __init__(self, pos, vel, r, now, life=7.0):
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)
        self.r = r
        self.born = now
        self.life = life
        self.popped_at = None
        self.phase = random.uniform(0, 6.28)

    def step(self, dt, now):
        if self.popped_at is None:
            self.pos += self.vel * dt
            self.pos.x += math.sin(now * 2.2 + self.phase) * self.r * 0.6 * dt

    def alive(self, now, H):
        if self.popped_at is not None:
            return now - self.popped_at < 0.35
        return now - self.born < self.life and self.pos.y > -self.r * 2

    def draw(self, screen, now):
        if self.popped_at is None:
            s = bubble_surface(self.r)
            screen.blit(s, s.get_rect(center=(int(self.pos.x), int(self.pos.y))))
            return
        t = clamp01((now - self.popped_at) / 0.35)          # a small "pop" ring and droplets
        a = int(255 * (1 - t))
        ring = pygame.Surface((int(self.r * 3), int(self.r * 3)), pygame.SRCALPHA)
        c = (ring.get_width() // 2, ring.get_height() // 2)
        pygame.draw.circle(ring, (255, 255, 255, a), c, int(self.r * (1 + 0.4 * t)), max(1, int(self.r * 0.08)))
        for k in range(8):
            ang = k * math.pi / 4 + self.phase
            d = self.r * (0.9 + 0.5 * t)
            pygame.draw.circle(ring, (200, 230, 255, a), (c[0] + math.cos(ang) * d, c[1] + math.sin(ang) * d),
                               max(2, int(self.r * 0.08)))
        screen.blit(ring, ring.get_rect(center=(int(self.pos.x), int(self.pos.y))))


class MotionView:
    """The "show movement" setting (for grown-ups testing a game): rings where the camera sees
    movement (the same movement the game reacts to), dots on the faces it finds, and the game's
    own areas (debug_zones)."""

    def __init__(self, shell):
        self.shell = shell
        self.ripples = []         # (x, y, time)

    def draw(self, screen, mode, now):
        import cv2
        import numpy as np
        W, H = self.shell.W, self.shell.H
        motion = self.shell.camera.take_motion("show", fine=mode.motion_fine)
        if motion is not None and motion.mean() < 0.5:
            n, _, stats, centres = cv2.connectedComponentsWithStats(motion.astype(np.uint8), connectivity=8)
            mh, mw = motion.shape
            for k in sorted(range(1, n), key=lambda k: -stats[k, cv2.CC_STAT_AREA])[:12]:
                if stats[k, cv2.CC_STAT_AREA] >= 2:
                    cx, cy = centres[k]
                    self.ripples.append(((cx + 0.5) / mw * W, (cy + 0.5) / mh * H, now))
            self.ripples = self.ripples[-80:]
        alive = []
        for x, y, t0 in self.ripples:
            t = now - t0
            if t > 0.6:
                continue
            alive.append((x, y, t0))
            for k in (0, 0.2):                  # two rings, one after the other
                tt = t - k
                if 0 < tt < 0.4:
                    rad = int(6 + tt * H * 0.12)
                    ring = pygame.Surface((rad * 2 + 4, rad * 2 + 4), pygame.SRCALPHA)
                    pygame.draw.circle(ring, (255, 255, 255, int(255 * (1 - tt / 0.4))), (rad + 2, rad + 2), rad, width=3)
                    screen.blit(ring, (x - rad - 2, y - rad - 2))
        self.ripples = alive
        if mode.wants_faces:
            for pts, _ in self.shell.camera.latest()[2]:
                for x, y in pts[::12]:
                    pygame.draw.circle(screen, (90, 255, 140), (x * W, y * H), 3)
        if mode.wants_hands:
            for hand in self.shell.camera.latest_hands():
                for x, y in hand:
                    pygame.draw.circle(screen, (255, 120, 220), (x * W, y * H), 4)
        mode.debug_zones(screen)


class CameraMode(Mode):
    uses_camera = True
    motion_fine = False      # which motion map the game uses (see camera.take_motion)

    def __init__(self, shell):
        self.shell = shell
        self.bubbles: list[Bubble] = []
        self.last = None
        self.entered = 0.0
        self.score = 0               # score since the game was chosen (0 = not shown)
        self.score_shown = 0
        self.score_at = -10.0
        self._score_font = None
        self._score_icon = None

    def enter(self, now):
        self.bubbles = []
        self.last = now
        self.entered = now
        self.score = 0
        self.score_shown = 0

    def draw_score(self, screen, now):
        """The score in the bottom-right corner, with the game's icon. Bounces when it goes up."""
        value = int(self.score)
        if value <= 0:
            return
        H, W = self.shell.H, self.shell.W
        if value != self.score_shown:
            self.score_shown = value
            self.score_at = now
        if self._score_font is None:
            self._score_font = pygame.font.Font(FONT, int(H * 0.075))
            self._score_icon = self.icon(int(H * 0.07))
        text = self._score_font.render(str(value), True, INK)
        ic = self._score_icon
        pad = int(H * 0.015)
        w = ic.get_width() + text.get_width() + pad * 3
        h = max(ic.get_height(), text.get_height()) + pad
        badge = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(badge, (255, 255, 255, 200), badge.get_rect(), border_radius=h // 2)
        badge.blit(ic, ic.get_rect(midleft=(pad, h // 2)))
        badge.blit(text, text.get_rect(midleft=(pad * 2 + ic.get_width(), h // 2)))
        sc = 1 + 0.25 * math.sin(clamp01((now - self.score_at) / 0.3) * math.pi)
        if sc > 1.001:
            badge = pygame.transform.smoothscale(badge, (int(w * sc), int(h * sc)))
        rect = badge.get_rect(center=(W - int(H * 0.025) - w / 2, self.shell.area_h - int(H * 0.01) - h / 2))
        screen.blit(badge, rect)

    def background(self):
        return None

    def step_bubbles(self, now):
        dt = 0.0 if self.last is None else min(0.1, now - self.last)
        self.last = now
        for b in self.bubbles:
            b.step(dt, now)
        self.bubbles = [b for b in self.bubbles if b.alive(now, self.shell.H)][-60:]
        return dt

    def draw_camera(self, screen, now):
        """Draw the camera picture. Returns (faces, motion), or None if there is no picture yet."""
        got = self.shell.camera_frame()
        if got is None:
            screen.fill((40, 40, 55))
            self.draw_waiting(screen, now)
            return None
        surf, faces, motion = got
        screen.blit(surf, (0, 0))
        return faces, motion

    def draw_waiting(self, screen, now):
        W, H = self.shell.W, self.shell.H
        cx, cy, u = W / 2, H * 0.42, H * 0.08
        body = pygame.Rect(0, 0, u * 3, u * 2)
        body.center = (cx, cy)
        pygame.draw.rect(screen, (220, 220, 230), body, border_radius=int(u * 0.3))
        pygame.draw.rect(screen, (220, 220, 230), pygame.Rect(cx - u * 0.6, cy - u * 1.3, u * 1.2, u * 0.5))
        pygame.draw.circle(screen, (60, 60, 80), (cx, cy), u * 0.65)
        pygame.draw.circle(screen, (120, 160, 220), (cx, cy), u * 0.4)
        if self.shell.camera.error:
            pygame.draw.line(screen, (230, 50, 50), (cx - u * 2, cy + u * 1.5), (cx + u * 2, cy - u * 1.5), 12)
        else:
            for i in range(3):        # three "waiting" dots
                on = int(now * 3) % 3 == i
                pygame.draw.circle(screen, (255, 255, 255) if on else (110, 110, 130),
                                   (cx - u + i * u, cy + u * 1.8), u * 0.18)

    def animating(self, now):
        return True

    def debug_zones(self, screen):
        """For "show movement": draw where the game listens (if that's somewhere particular)."""

    # ---------- the toolkit for camera games (gamekit.py) ----------

    def movement(self):
        """Where something moved since the last call (a 90x160 numpy bool array), or None.
        Ignores the moments the whole picture changes (the camera adjusting its light)."""
        cam = getattr(self.shell, "camera", None)
        m = cam.take_motion("game", fine=self.motion_fine) if hasattr(cam, "take_motion") else None
        if m is not None and m.mean() > 0.5:
            m = None
        self._moved = m
        return m

    def moved(self, rect) -> int:
        """How many cells of the last movement() fall inside a rectangle on the screen."""
        m = getattr(self, "_moved", None)
        if m is None:
            return 0
        mh, mw = m.shape
        W, H = self.shell.W, self.shell.H
        x0, x1 = max(0, int(rect.left / W * mw)), min(mw, int(rect.right / W * mw) + 1)
        y0, y1 = max(0, int(rect.top / H * mh)), min(mh, int(rect.bottom / H * mh) + 1)
        return int(m[y0:y1, x0:x1].sum()) if x1 > x0 and y1 > y0 else 0

    def hands(self) -> list:
        """The hands the camera sees (wants_hands = True): per hand, its 21 points on the screen
        (MediaPipe's hand landmarks: 0 = wrist, 4 = thumb tip, 8 = index finger tip ...)."""
        cam = getattr(self.shell, "camera", None)
        if cam is None or not hasattr(cam, "latest_hands"):
            return []
        W, H = self.shell.W, self.shell.H
        return [[pygame.math.Vector2(x * W, y * H) for x, y in hand] for hand in cam.latest_hands()]

    def face_boxes(self, grow=0.6) -> list:
        """Rectangles around the faces on the screen (wants_faces = True), grown by `grow`."""
        cam = getattr(self.shell, "camera", None)
        if cam is None:
            return []
        W, H = self.shell.W, self.shell.H
        boxes = []
        for pts, _ in cam.latest()[2] or []:
            xs = [x * W for x, _ in pts]
            ys = [y * H for _, y in pts]
            r = pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
            boxes.append(r.inflate(r.w * grow, r.h * grow))
        return boxes


MOUTH_OPEN = 0.35      # a jaw this open counts as an open mouth (0..1)
MOUTH_CLOSED = 0.20    # ... and below this as closed again
TILT_FALL = 28         # degrees: tilt more than this and the hat falls off
SOUND_FOR = {"lion": "roar", "firefighter": "siren", "police": "siren"}


class FallingHat:
    def __init__(self, name, f, now):
        self.name = name
        self.surf = masks.static_surface(name, f.fw, 0)
        self.pos = Vector2(f.center)
        side = 1 if f.angle > 0 else -1
        self.vel = Vector2(side * f.fw * 1.2, -f.fw * 0.8)
        self.angle = f.angle
        self.spin = side * random.uniform(200, 320)
        self.born = now

    def step(self, dt):
        self.vel.y += 2600 * dt
        self.pos += self.vel * dt
        self.angle += self.spin * dt

    def draw(self, screen):
        s = pygame.transform.rotate(self.surf, -self.angle)
        screen.blit(s, s.get_rect(center=(int(self.pos.x), int(self.pos.y))))


class MaskGame(CameraMode):
    wants_faces = True

    def __init__(self, shell, name):
        super().__init__(shell)
        self.key = name
        self.puff_until = 0.0
        self.mouth_was_open = {}      # face number -> bool
        self.sound_until = 0.0
        self.lights_until = 0.0
        self.tilt_since = {}          # face number -> when the tilt started
        self.hat_off_until = {}       # face number -> the hat is off until then
        self.falling: list[FallingHat] = []

    def enter(self, now):
        super().enter(now)
        self.mouth_was_open, self.tilt_since, self.hat_off_until = {}, {}, {}
        self.falling = []
        self.lights_until = 0.0

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.puff_until = now + 0.6          # a puff of bubbles
            self.make_sound(now)

    def make_sound(self, now):
        kind = SOUND_FOR.get(self.key)
        if kind is None or now < self.sound_until:
            return
        dur = self.shell.sounds.effect(kind)
        self.sound_until = now + dur + 0.3
        if kind == "siren":
            self.lights_until = now + dur

    def draw(self, screen, now):
        dt = self.step_bubbles(now)
        got = self.draw_camera(screen, now)
        if got is None:
            return
        faces, _ = got
        W, H = self.shell.W, self.shell.H
        for i, (pts, jaw) in enumerate(faces):
            f = masks.Face.from_landmarks(pts, W, H, jaw)
            hat_on = now >= self.hat_off_until.get(i, 0)
            if self.key in masks.HATS and hat_on:
                if abs(f.angle) > TILT_FALL:
                    self.tilt_since.setdefault(i, now)
                    if now - self.tilt_since[i] > 0.25:
                        self.falling.append(FallingHat(self.key, f, now))
                        self.hat_off_until[i] = now + 2.5
                        hat_on = False
                else:
                    self.tilt_since.pop(i, None)
            # the hat "pops" back: only draw it while it is on
            masks.draw(screen, self.key, f, hat=hat_on)
            was = self.mouth_was_open.get(i, False)
            is_open = f.mouth_open > (MOUTH_CLOSED if was else MOUTH_OPEN)
            if is_open and not was:
                self.make_sound(now)
            self.mouth_was_open[i] = is_open
            if (is_open or now < self.puff_until) and random.random() < 14 * dt:
                v = Vector2(random.uniform(-0.6, 0.6), -random.uniform(0.6, 1.3)) * f.fw * 0.6
                self.bubbles.append(Bubble(f.mouth, v, random.uniform(0.05, 0.11) * f.fw, now))
        if not faces and now < self.puff_until and random.random() < 14 * dt:
            self.bubbles.append(Bubble((W / 2, H * 0.8), (random.uniform(-60, 60), -random.uniform(120, 220)),
                                       random.uniform(30, 60), now))
        for h in self.falling:
            h.step(dt)
            h.draw(screen)
        self.falling = [h for h in self.falling if h.pos.y < H + 400 and now - h.born < 4]
        for b in self.bubbles:
            b.draw(screen, now)
        if now < self.lights_until:
            self.draw_lights(screen, now)

    def draw_lights(self, screen, now):
        """Blue lights flashing in turn at the left and right edges."""
        W, H = self.shell.W, self.shell.H
        side = int(now * 4) % 2
        glow = pygame.Surface((int(W * 0.22), H), pygame.SRCALPHA)
        gw = glow.get_width()
        for x in range(0, gw, 4):          # soft fade from the edge inwards
            a = int(200 * (1 - x / gw) ** 1.6)
            pygame.draw.rect(glow, (30, 90, 255, a), (x, 0, 4, H))
        if side:
            glow = pygame.transform.flip(glow, True, False)
        screen.blit(glow, (0 if not side else W - glow.get_width(), 0))

    def icon(self, size):
        return masks.icon(self.key, size)


class BubbleGame(CameraMode):
    """Bubbles float up over the camera picture. Wave your hands to pop them."""
    key = "bubbles"

    def __init__(self, shell):
        super().__init__(shell)
        self.next_spawn = 0.0

    def enter(self, now):
        super().enter(now)
        self.next_spawn = now

    def spawn(self, now, n=1):
        W, H = self.shell.W, self.shell.H
        for _ in range(n):
            r = random.uniform(0.05, 0.10) * H
            self.bubbles.append(Bubble((random.uniform(r, W - r), H + r),
                                       (random.uniform(-30, 30), -random.uniform(70, 140)), r, now, life=14))

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.spawn(now, 5)

    def draw(self, screen, now):
        self.step_bubbles(now)
        got = self.draw_camera(screen, now)
        if got is not None:
            _, motion = got
            if now >= self.next_spawn and sum(b.popped_at is None for b in self.bubbles) < 12:
                self.spawn(now)
                self.next_spawn = now + random.uniform(0.5, 1.1)
            if motion is not None and now - self.entered > 1.0:
                self.pop_touched(motion, now)
        for b in self.bubbles:
            b.draw(screen, now)
        self.draw_score(screen, now)

    def pop_touched(self, motion, now):
        W, H = self.shell.W, self.shell.H
        mh, mw = motion.shape
        for b in self.bubbles:
            if b.popped_at is not None or b.pos.y > H:
                continue
            x0 = max(0, int((b.pos.x - b.r * 0.7) / W * mw))
            x1 = min(mw, int((b.pos.x + b.r * 0.7) / W * mw) + 1)
            y0 = max(0, int((b.pos.y - b.r * 0.7) / H * mh))
            y1 = min(mh, int((b.pos.y + b.r * 0.7) / H * mh) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            if motion[y0:y1, x0:x1].mean() > 0.25:
                b.popped_at = now
                self.score += 1
                self.shell.sounds.pop()

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (120, 190, 240), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.15))
        for x, y, r in ((0.35, 0.62, 0.17), (0.66, 0.40, 0.13), (0.62, 0.72, 0.09), (0.30, 0.30, 0.08)):
            b = bubble_surface(r * size)
            s.blit(b, b.get_rect(center=(x * size, y * size)))
        return s


def _snowflake(r):
    s = pygame.Surface((2 * r + 4, 2 * r + 4), pygame.SRCALPHA)
    c = Vector2(r + 2, r + 2)
    w = max(2, r // 6)
    for k in range(6):
        d = Vector2(0, -r).rotate(k * 60)
        pygame.draw.line(s, (255, 255, 255, 235), c, c + d, w)
        for t in (0.55,):                                 # small branches
            base = c + d * t
            for sgn in (-1, 1):
                pygame.draw.line(s, (255, 255, 255, 220), base, base + d.rotate(sgn * 45) * 0.3, max(1, w - 1))
    pygame.draw.circle(s, (255, 255, 255, 240), c, max(2, r // 5))
    return s


def _leaf(r, color):
    s = pygame.Surface((int(2.4 * r), int(2.4 * r)), pygame.SRCALPHA)
    c = Vector2(s.get_width() / 2, s.get_height() / 2)
    pts = [c + Vector2(math.cos(t) * r * 0.55 * math.sin(t / 2) ** 0.8 * (1 if t < math.pi else -1) * 0 +
                       r * 0.5 * math.sin(t), -r * math.cos(t)) for t in [i * math.pi / 12 for i in range(25)]]
    pygame.draw.polygon(s, color, pts)
    dark = tuple(max(0, v - 60) for v in color)
    pygame.draw.line(s, dark, c + Vector2(0, -r * 0.9), c + Vector2(0, r * 1.15), max(2, r // 8))
    for k in (-0.4, 0.0, 0.4):
        for sgn in (-1, 1):
            pygame.draw.line(s, dark, c + Vector2(0, k * r), c + Vector2(sgn * r * 0.38, (k - 0.3) * r), max(1, r // 12))
    return s


LEAF_COLORS = [(230, 120, 20), (210, 60, 30), (240, 180, 30), (180, 90, 30), (150, 170, 40)]


class Flake:
    def __init__(self, surf, pos, vel, spin):
        self.surf = surf
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)
        self.angle = random.uniform(0, 360)
        self.spin = spin
        self.phase = random.uniform(0, 6.28)
        self.kicked = False


COVER_SECONDS = 25     # roughly how long until the snow covers the whole picture


class SnowCover:
    """Frost that slowly settles over the camera picture; wherever something moves it is wiped away.

    Runs in the camera thread (OpenCV releases Python's lock), so the screen doesn't stutter.
    The picture becomes 640x360 here; it is scaled up to the full screen anyway.
    """
    SIZE = (640, 360)

    def __init__(self):
        import numpy as np
        rng = np.random.default_rng()
        self.cover = np.zeros((90, 160), np.float32)
        rows = np.linspace(0.35, 1.6, 90, dtype=np.float32)[:, None]   # fastest at the bottom, like a drift
        self.growth = rows * rng.uniform(0.7, 1.3, (90, 160)).astype(np.float32) / COVER_SECONDS
        self.started = time.monotonic()
        self.last = self.started
        self.wiped = 0.0          # how much snow has been wiped away, in "whole screens"
        import cv2
        noise = cv2.resize(rng.uniform(0, 1, (45, 80)).astype(np.float32), self.SIZE)
        snow = np.empty((self.SIZE[1], self.SIZE[0], 3), np.float32)
        for c, (base, var) in enumerate(((236, 14), (242, 10), (255, 0))):    # bluish white
            snow[:, :, c] = base + var * noise
        self.snow = snow

    def apply(self, rgb, motion):
        import cv2
        import numpy as np
        now = time.monotonic()
        dt = min(0.2, now - self.last)
        self.last = now
        self.cover = np.minimum(1.0, self.cover + self.growth * dt)
        if motion is not None and now - self.started > 1.0:
            m = cv2.dilate(motion.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            before = self.cover[m]
            after = np.maximum(0.0, before - 5.0 * dt)
            self.wiped += float((before - after).sum()) / self.cover.size
            self.cover[m] = after
        a = cv2.resize(np.power(self.cover, 0.8) * 0.94, self.SIZE, interpolation=cv2.INTER_LINEAR)
        a = cv2.merge([a, a, a])
        small = cv2.resize(rgb, self.SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
        out = small + (self.snow - small) * a
        return out.astype(np.uint8)


class FallingGame(CameraMode):
    """Snow or leaves fall over the camera picture. Move where they are and they swirl away.

    In the snow game the snow also settles as frost until you can't be seen,
    and waving your hands wipes it away.
    """

    def __init__(self, shell, key):
        super().__init__(shell)
        self.key = key
        H = shell.H
        if key == "snow":
            self.kinds = [_snowflake(int(H * f)) for f in (0.015, 0.022, 0.03, 0.04)]
            self.count, self.fall, self.sway = 70, (50, 110), 25
        else:
            self.kinds = [_leaf(int(H * f), c) for f in (0.045, 0.06) for c in LEAF_COLORS]
            self.count, self.fall, self.sway = 30, (60, 120), 60
        self.items: list[Flake] = []
        self.cover = None

    def new_item(self, top=True):
        W, H = self.shell.W, self.shell.H
        surf = random.choice(self.kinds)
        y = -surf.get_height() if top else random.uniform(0, H)
        return Flake(surf, (random.uniform(0, W), y), (random.uniform(-15, 15), random.uniform(*self.fall)),
                     random.uniform(-60, 60) if self.key == "leaves" else random.uniform(-20, 20))

    def enter(self, now):
        super().enter(now)
        self.items = [self.new_item(top=False) for _ in range(self.count)]
        if self.key == "snow":
            self.cover = SnowCover()
            self.shell.camera.overlay = self.cover.apply

    def leave(self):
        if self.cover is not None:
            self.shell.camera.overlay = None
            self.cover = None

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            for it in self.items:                  # a gust of wind to the side
                it.vel += Vector2(random.uniform(150, 350) * random.choice((-1, 1)), -random.uniform(50, 200))
                it.spin += random.uniform(-200, 200)

    def draw(self, screen, now):
        dt = self.step_bubbles(now)
        got = self.draw_camera(screen, now)
        W, H = self.shell.W, self.shell.H
        motion = got[1] if got is not None and now - self.entered > 1.0 else None
        if motion is not None:
            mh, mw = motion.shape
        flying = False
        for it in self.items:
            if motion is not None:
                x = int(it.pos.x / W * mw)
                y = int(it.pos.y / H * mh)
                if 0 <= x < mw and 0 <= y < mh:
                    x0, x1, y0, y1 = max(0, x - 2), min(mw, x + 3), max(0, y - 2), min(mh, y + 3)
                    if motion[y0:y1, x0:x1].mean() > 0.2:
                        cols = motion[y0:y1, x0:x1].mean(axis=0)
                        push = 1 if cols[: len(cols) // 2].sum() > cols[len(cols) // 2:].sum() else -1
                        it.vel = Vector2(push * random.uniform(250, 500), -random.uniform(250, 450))
                        it.kicked = True
                        it.spin = random.uniform(-400, 400)
            # back towards calm falling
            target = Vector2(math.sin(now * 1.3 + it.phase) * self.sway, sum(self.fall) / 2)
            it.vel += (target - it.vel) * min(1.0, 1.6 * dt)
            if it.kicked:
                # score: seconds that some leaf is kept up in the air (until it falls calmly again)
                if it.vel.y < sum(self.fall) / 2 * 0.8:
                    flying = True
                else:
                    it.kicked = False
            it.pos += it.vel * dt
            it.angle += it.spin * dt
            it.spin *= 1 - min(1.0, 0.8 * dt)
            if it.pos.y > H + 60 or it.pos.x < -100 or it.pos.x > W + 100:
                it.__dict__.update(self.new_item().__dict__)
            s = pygame.transform.rotate(it.surf, it.angle) if self.key == "leaves" else it.surf
            screen.blit(s, s.get_rect(center=(int(it.pos.x), int(it.pos.y))))
        if flying and self.key == "leaves":
            self.score += dt
        if self.cover is not None:
            self.score = self.cover.wiped * 100      # 100 = a whole screen of snow wiped away
        self.draw_score(screen, now)

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        bg = (90, 140, 210) if self.key == "snow" else (110, 170, 90)
        pygame.draw.rect(s, bg, s.get_rect().inflate(-size * 0.1, -size * 0.1), border_radius=int(size * 0.15))
        if self.key == "snow":
            for x, y, r in ((0.35, 0.38, 0.20), (0.68, 0.62, 0.15), (0.30, 0.72, 0.09), (0.70, 0.28, 0.08)):
                f = _snowflake(int(r * size))
                s.blit(f, f.get_rect(center=(x * size, y * size)))
        else:
            for (x, y, r), c in zip(((0.36, 0.40, 0.22), (0.66, 0.64, 0.18), (0.66, 0.30, 0.12)), LEAF_COLORS):
                f = pygame.transform.rotate(_leaf(int(r * size), c), random.Random(int(x * 100)).uniform(-40, 40))
                s.blit(f, f.get_rect(center=(x * size, y * size)))
        return s
