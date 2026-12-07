"""More camera games: peekaboo, painting with your body, and an air xylophone."""

import math
import random
import sys
import time
from collections import deque

import pygame
from pygame.math import Vector2

from . import sfx
from .camera_games import CameraMode
from .ui import FONT, clamp01, ease_out_back

# ---------------------------------------------------------------- peekaboo

HIDE_AFTER = 0.5        # s without a visible face (or with covered/closed eyes) = hidden
FOUND_AFTER = 0.15      # s visible again = found
ASK_AFTER = 1.2         # s hidden before the voice asks "Where are you?"
GIVE_UP = 25.0          # s hidden: probably walked off, quietly start over
BLINK_HIDDEN = 0.55     # both eyes "closed" according to MediaPipe (hands over the eyes often give this)

# Eyes and cheeks in MediaPipe's face mesh.
EYES = (33, 133, 159, 145, 362, 263, 386, 374)
BROWS = (105, 334)
CHEEKS = (50, 280)

CONFETTI = [(255, 90, 90), (255, 200, 40), (90, 200, 90), (80, 160, 255), (200, 110, 255), (255, 150, 200)]


class Particle:
    def __init__(self, pos, now, scale):
        a = random.uniform(0, 2 * math.pi)
        sp = random.uniform(0.6, 1.6) * scale
        self.pos = Vector2(pos)
        self.vel = Vector2(math.cos(a) * sp, math.sin(a) * sp - scale * 0.8)
        self.color = random.choice(CONFETTI)
        self.size = random.uniform(0.012, 0.024) * scale * 2.2
        self.star = random.random() < 0.4
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-400, 400)
        self.born = now

    def step(self, dt, g):
        self.vel.y += g * dt
        self.vel *= 1 - min(1.0, 0.8 * dt)
        self.pos += self.vel * dt
        self.angle += self.spin * dt

    def draw(self, screen, now):
        s = self.size
        if self.star:
            pts = []
            for k in range(10):
                r = s if k % 2 == 0 else s * 0.45
                a = math.radians(self.angle + k * 36)
                pts.append((self.pos.x + math.cos(a) * r, self.pos.y + math.sin(a) * r))
            pygame.draw.polygon(screen, self.color, pts)
        else:
            v = Vector2(s, 0).rotate(self.angle)
            w = Vector2(0, s * 0.5).rotate(self.angle)
            p = self.pos
            pygame.draw.polygon(screen, self.color, [p - v - w, p + v - w, p + v + w, p - v + w])


def eye_darkness(frame, pts):
    """How dark the eyes are compared with the cheeks (0..1, higher = lighter/covered).

    Open eyes, eyebrows and glasses have dark parts. A hand over the eyes doesn't;
    there it is about as light as the cheek.
    """
    import numpy as np
    h, w = frame.shape[:2]
    xs = [pts[i][0] * w for i in EYES]
    ys = [pts[i][1] * h for i in EYES + BROWS]
    x0, x1 = int(max(0, min(xs))), int(min(w, max(xs)))
    y0, y1 = int(max(0, min(ys))), int(min(h, max(ys)))
    if x1 - x0 < 8 or y1 - y0 < 4:
        return None
    eye = frame[y0:y1, x0:x1].mean(axis=2)
    size = max(3, (x1 - x0) // 10)
    cheek = []
    for i in CHEEKS:
        cx, cy = int(pts[i][0] * w), int(pts[i][1] * h)
        patch = frame[max(0, cy - size):cy + size, max(0, cx - size):cx + size]
        if patch.size:
            cheek.append(np.median(patch.mean(axis=2)))
    if not cheek or max(cheek) < 10:
        return None
    return float(np.percentile(eye, 10) / max(cheek))


class PeekabooGame(CameraMode):
    """Peekaboo! Hide your face (hands over your eyes, or step away) and come back."""
    key = "peekaboo"
    wants_faces = True

    def __init__(self, shell):
        super().__init__(shell)
        self.big = pygame.font.Font(FONT, int(shell.H * 0.22))
        self.reset()

    def reset(self):
        self.state = "seen"
        self.hist = deque()           # (time, number of visible faces)
        self.change_since = None
        self.expected = 0
        self.hidden_at = 0.0
        self.asked = False
        self.found_at = -10.0
        self.particles: list[Particle] = []
        self.dim = 0.0
        self.base = {}                # face number -> normal eye darkness
        self.last_log = 0.0
        self.last_faces = []

    def enter(self, now):
        super().enter(now)
        self.reset()

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.found(now, [], real=False)

    def open_faces(self, faces, now):
        """Count the faces that can be seen with open, uncovered eyes."""
        shapes = self.shell.camera.latest_shapes()
        _, frame, _, _ = self.shell.camera.latest()
        n = 0
        info = []
        for i, (pts, _) in enumerate(faces):
            blink = shapes[i]["blink"] if i < len(shapes) else 0.0
            dark = eye_darkness(frame, pts) if frame is not None else None
            base = self.base.get(i)
            covered = False
            if dark is not None:
                if base is None:
                    base = dark
                # threshold halfway between "normal" and "as light as the cheek"
                covered = dark > base + max(0.12, 0.5 * (0.95 - base))
                if not covered and blink < 0.3:
                    self.base[i] = base * 0.97 + dark * 0.03
                else:
                    self.base.setdefault(i, base)
            hidden = blink > BLINK_HIDDEN or covered
            info.append((round(blink, 2), None if dark is None else round(dark, 2),
                         None if base is None else round(base, 2), hidden))
            if not hidden:
                n += 1
        if now - self.last_log > 3.0:      # for tuning the thresholds (app.log)
            self.last_log = now
            print("Peekaboo:", self.state, "faces", info, file=sys.stderr, flush=True)
        return n

    def found(self, now, faces, real=True):
        if real:
            self.score += 1
        self.state = "seen"
        self.found_at = now
        self.hist.clear()
        self.change_since = None
        say_line = getattr(self.shell, "say_line", None)      # versions set on the page
        self.found_text = say_line("peekaboo", "found") if say_line else self.shell.L.say("peekaboo_found")
        if not say_line:
            self.shell.sounds.speak(self.shell.lang, self.found_text)
        self.shell.sounds.synth("tada", sfx.tada)
        W, H = self.shell.W, self.shell.H
        centers = []
        for pts, _ in faces:
            centers.append((pts[1][0] * W, pts[1][1] * H))
        if not centers:
            centers = [(W / 2, H * 0.45)]
        for c in centers:
            self.particles += [Particle(c, now, H * 0.9) for _ in range(70)]
        print("Peekaboo: found", file=sys.stderr, flush=True)

    def update_state(self, faces, now):
        n = self.open_faces(faces, now)
        if self.state == "seen":
            self.hist.append((now, n))
            while self.hist and now - self.hist[0][0] > 2.5:
                self.hist.popleft()
            self.expected = max(c for _, c in self.hist)
            if self.expected > 0 and n < self.expected and now - self.found_at > 1.0:
                if self.change_since is None:
                    self.change_since = now
                elif now - self.change_since > HIDE_AFTER:
                    self.state = "hidden"
                    self.hidden_at = now
                    self.asked = False
                    self.change_since = None
                    print("Peekaboo: hidden", file=sys.stderr, flush=True)
            else:
                self.change_since = None
        else:
            if n >= self.expected:
                if self.change_since is None:
                    self.change_since = now
                elif now - self.change_since > FOUND_AFTER:
                    self.found(now, faces)
            else:
                self.change_since = None
                if not self.asked and now - self.hidden_at > ASK_AFTER:
                    self.asked = True
                    if hasattr(self.shell, "say_line"):
                        self.shell.say_line("peekaboo", "hidden")
                    else:
                        self.shell.sounds.speak(self.shell.lang, self.shell.L.say("peekaboo_hidden"))
                if now - self.hidden_at > GIVE_UP:
                    self.state = "seen"
                    self.hist.clear()

    def draw(self, screen, now):
        dt = self.step_bubbles(now)
        got = self.draw_camera(screen, now)
        W, H = self.shell.W, self.shell.H
        if got is not None and now - self.entered > 1.0:
            faces, _ = got
            self.update_state(faces, now)
        target = 0.55 if self.state == "hidden" else 0.0
        self.dim += (target - self.dim) * min(1.0, (2.0 if target else 8.0) * dt)
        if self.dim > 0.01:
            shade = pygame.Surface((W, H))
            shade.fill((20, 20, 50))
            shade.set_alpha(int(255 * self.dim))
            screen.blit(shade, (0, 0))
        for p in self.particles:
            p.step(dt, H * 0.9)
            p.draw(screen, now)
        self.particles = [p for p in self.particles if now - p.born < 2.5 and p.pos.y < H + 50]
        t = now - self.found_at
        if t < 1.8:
            shown = getattr(self, "found_text", "") or self.shell.L.say("peekaboo_found")
            text = self.big.render(shown, True, (255, 255, 255))
            shadow = self.big.render(shown, True, (230, 80, 120))
            sc = ease_out_back(clamp01(t / 0.4)) * (1 + 0.04 * math.sin(t * 12))
            alpha = int(255 * clamp01((1.8 - t) / 0.4))
            for surf, off in ((shadow, H * 0.008), (text, 0)):
                s = pygame.transform.rotozoom(surf, math.sin(t * 6) * 4, max(0.01, sc))
                s.set_alpha(alpha)
                screen.blit(s, s.get_rect(center=(W / 2 + off, H * 0.2 + off)))
        self.draw_score(screen, now)

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = (size / 2, size * 0.52)
        pygame.draw.circle(s, (250, 205, 170), c, size * 0.36)
        pygame.draw.arc(s, (120, 60, 60), pygame.Rect(size * 0.36, size * 0.56, size * 0.28, size * 0.18),
                        math.pi, 2 * math.pi, max(2, size // 20))
        for sgn in (-1, 1):                       # two hands over the eyes
            hand = pygame.Rect(0, 0, size * 0.30, size * 0.24)
            hand.center = (size / 2 + sgn * size * 0.15, size * 0.42)
            pygame.draw.ellipse(s, (235, 175, 135), hand)
            pygame.draw.ellipse(s, (190, 125, 90), hand, max(1, size // 30))
        return s


# ---------------------------------------------------------------- paint

class PaintLayer:
    """Paint that lands wherever you move and slowly fades. Runs in the camera thread."""
    SIZE = (640, 360)
    FADE = 5.0        # s until the paint has almost gone

    def __init__(self):
        import numpy as np
        self.color = np.zeros((90, 160, 3), np.float32)
        self.alpha = np.zeros((90, 160), np.float32)
        self.last = time.monotonic()
        self.started = self.last
        self.clear_at = None

    def apply(self, rgb, motion):
        import cv2
        import numpy as np
        now = time.monotonic()
        dt = min(0.2, now - self.last)
        self.last = now
        if self.clear_at is not None:
            self.alpha[:] = 0
            self.clear_at = None
        self.alpha *= math.exp(-dt * 3 / self.FADE)
        if motion is not None and now - self.started > 1.0:
            m = cv2.dilate(motion.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            hue = (now * 40) % 180                     # a rainbow that shifts over time
            hsv = np.uint8([[[hue, 230, 255]]])
            c = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0].astype(np.float32)
            self.color[m] = self.color[m] * 0.3 + c * 0.7
            self.alpha[m] = np.minimum(0.9, self.alpha[m] + 0.6)
        a = cv2.resize(self.alpha, self.SIZE, interpolation=cv2.INTER_LINEAR)
        col = cv2.resize(self.color, self.SIZE, interpolation=cv2.INTER_LINEAR)
        a = cv2.merge([a, a, a])
        small = cv2.resize(rgb, self.SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
        return (small + (col - small) * a).astype(np.uint8)


class PaintGame(CameraMode):
    """Move, and rainbow colours are painted wherever you move. Space wipes it clean."""
    key = "paint"

    def __init__(self, shell):
        super().__init__(shell)
        self.layer = None

    def enter(self, now):
        super().enter(now)
        self.layer = PaintLayer()
        self.shell.camera.overlay = self.layer.apply

    def leave(self):
        self.shell.camera.overlay = None
        self.layer = None

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.layer:
                self.layer.clear_at = now

    def draw(self, screen, now):
        self.step_bubbles(now)
        self.draw_camera(screen, now)

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        for k, col in enumerate(CONFETTI):
            y = size * (0.25 + k * 0.1)
            pts = [(size * (0.12 + j * 0.076), y + math.sin(j * 0.9 + k) * size * 0.06) for j in range(11)]
            pygame.draw.lines(s, col, False, pts, max(3, size // 11))
        return s


# ---------------------------------------------------------------- xylophone

# C major, C5 to C6: eight bars in rainbow colours
NOTES = [523.25, 587.33, 659.25, 698.46, 783.99, 880.0, 987.77, 1046.5]
BAR_COLORS = [(230, 60, 60), (245, 140, 40), (245, 210, 40), (110, 200, 70),
              (50, 180, 170), (60, 130, 230), (130, 90, 220), (210, 80, 180)]


class XylophoneGame(CameraMode):
    """Eight coloured bars hang along the top. Wave a hand at a bar and it plays."""
    key = "xylophone"
    COOLDOWN = 0.3
    REACH = 0.04         # every bar's zone reaches this far (of the screen) below the longest bar
    CELLS = 4            # a bar plays when this many cells of its zone moved (motion map 160x90)

    def __init__(self, shell):
        super().__init__(shell)
        W, H = shell.W, shell.H
        n = len(NOTES)
        margin, gap = W * 0.12, W * 0.012
        bw = (W - 2 * margin - gap * (n - 1)) / n
        self.bars = []
        for i in range(n):
            h = H * (0.30 - i * 0.015)               # higher notes = shorter bars
            self.bars.append(pygame.Rect(int(margin + i * (bw + gap)), int(H * 0.03), int(bw), int(h)))
        self.hit_at = [-10.0] * n
        self.hits = [0] * n
        self.count_font = pygame.font.Font(FONT, int(H * 0.05))
        self.notes = []      # (x, y, time, colour) - notes flying away
        self.note_font = pygame.font.SysFont("dejavusans", int(H * 0.06))

    def enter(self, now):
        super().enter(now)
        if hasattr(getattr(self.shell, "camera", None), "take_motion"):
            self.shell.camera.take_motion()         # forget motion from before
        self.hit_at = [-10.0] * len(NOTES)
        self.hits = [0] * len(NOTES)
        self.notes = []
        self.ripples = []    # (x, y, time): where movement was seen (the "show_motion" setting)

    def play(self, i, now, count=True):
        if now - self.hit_at[i] < self.COOLDOWN:
            return
        self.hit_at[i] = now
        if count:
            self.hits[i] += 1
        self.shell.sounds.synth(f"note{i}", lambda rate, f=NOTES[i]: sfx.bell(rate, f))
        r = self.bars[i]
        self.notes.append((r.centerx, r.bottom, now, BAR_COLORS[i]))

    def handle(self, ev, now):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            for k in range(len(NOTES)):                 # glissando
                self.hit_at[k] = -10
            self.gliss = now
            self.gliss_step = 0
        elif ev.type == pygame.TEXTINPUT and ev.text in "12345678":
            self.play(int(ev.text) - 1, now)

    def draw(self, screen, now):
        self.step_bubbles(now)
        got = self.draw_camera(screen, now)
        W, H = self.shell.W, self.shell.H
        if getattr(self, "gliss", None) is not None:
            k = int((now - self.gliss) / 0.09)
            while self.gliss_step <= min(k, len(NOTES) - 1):
                self.play(self.gliss_step, now, count=False)
                self.gliss_step += 1
            if self.gliss_step >= len(NOTES):
                self.gliss = None
        camera = getattr(self.shell, "camera", None)
        if camera is not None and hasattr(camera, "take_motion"):
            motion = camera.take_motion()
        else:
            motion = got[1] if got is not None else None
        if motion is not None and now - self.entered > 1.0 and motion.mean() < 0.5:
            # (most of the picture changing at once = the camera adjusting its light: ignored)
            # Everything that moved since the last screen (not just the newest camera frame).
            # Each bar has a zone: its own width, from its top down to a common line below the
            # longest bar, so the short high notes are as easy to reach as the long low ones.
            # A few moving cells are enough: a hand only shows up as motion along its edges.
            import numpy as np
            mh, mw = motion.shape
            bottom = int((max(r.bottom for r in self.bars) / H + self.REACH) * mh)
            counts, tops = [], []
            for i, r in enumerate(self.bars):
                x0, x1 = int(r.left / W * mw), max(int(r.left / W * mw) + 1, int(r.right / W * mw))
                y0 = int(r.top / H * mh)
                zone = motion[y0:bottom, x0:x1]
                counts.append(int(zone.sum()))
                rows = np.flatnonzero(zone.any(axis=1))
                tops.append(y0 + rows[0] if len(rows) else mh)
            # Bars side by side moving at the same moment: only the one the movement reaches
            # highest in plays (a pointing finger, not the palm below it next door).
            hit = [i for i, n in enumerate(counts) if n >= self.CELLS]
            runs = []
            for i in hit:
                if runs and runs[-1][-1] == i - 1:
                    runs[-1].append(i)
                else:
                    runs.append([i])
            for run in runs:
                self.play(min(run, key=lambda i: (tops[i], -counts[i])), now)
            if (getattr(self.shell, "settings", None) or {}).get("show_motion"):
                self.add_ripples(motion, now)
            self.peak = [max(a, b) for a, b in zip(getattr(self, "peak", counts), counts)]
            if now - getattr(self, "logged", 0) > 3 and any(self.peak):
                print("Xylophone:", self.peak, file=sys.stderr, flush=True)    # for tuning CELLS
                self.peak, self.logged = [0] * len(counts), now
        for i, r in enumerate(self.bars):
            t = now - self.hit_at[i]
            swing = math.sin(t * 25) * math.exp(-t * 6) * 6 if t < 1.0 else 0
            lit = clamp01(1 - t / 0.4)
            col = tuple(int(c + (255 - c) * lit * 0.6) for c in BAR_COLORS[i])
            rr = r.move(0, int(swing))
            if lit > 0:
                glow = rr.inflate(rr.w * 0.35 * lit, rr.w * 0.35 * lit)
                gs = pygame.Surface(glow.size, pygame.SRCALPHA)
                pygame.draw.rect(gs, (*BAR_COLORS[i], int(140 * lit)), gs.get_rect(), border_radius=int(rr.w * 0.4))
                screen.blit(gs, glow)
            pygame.draw.rect(screen, col, rr, border_radius=int(rr.w * 0.25))
            pygame.draw.rect(screen, (255, 255, 255), rr, width=max(2, rr.w // 25), border_radius=int(rr.w * 0.25))
            for fy in (0.15, 0.85):                          # the "pins" holding the bar
                pygame.draw.circle(screen, (90, 90, 100), (rr.centerx, rr.top + rr.h * fy), max(3, rr.w // 14))
            if self.hits[i]:                                  # how many times the bar has been hit
                num = self.count_font.render(str(self.hits[i]), True, (255, 255, 255))
                sh = self.count_font.render(str(self.hits[i]), True, (40, 40, 60))
                c = (rr.centerx, rr.top + rr.h * 0.5)
                screen.blit(sh, sh.get_rect(center=(c[0] + 2, c[1] + 2)))
                screen.blit(num, num.get_rect(center=c))
        if getattr(self, "ripples", None):
            self.draw_motion(screen, now)
        alive = []
        for x, y, t0, colr in self.notes:
            t = now - t0
            if t > 1.6:
                continue
            alive.append((x, y, t0, colr))
            s = self.note_font.render("♪", True, colr)
            s.set_alpha(int(255 * clamp01((1.6 - t) / 0.5)))
            screen.blit(s, s.get_rect(center=(x + math.sin(t * 5) * H * 0.02, y + t * H * 0.25)))
        self.notes = alive

    # ---------- "show movement" (a setting on the page, for testing) ----------

    def add_ripples(self, motion, now):
        """A ripple at each patch of movement the camera saw."""
        import cv2
        import numpy as np
        n, _, stats, centres = cv2.connectedComponentsWithStats(motion.astype(np.uint8), connectivity=8)
        mh, mw = motion.shape
        blobs = sorted(range(1, n), key=lambda k: -stats[k, cv2.CC_STAT_AREA])[:12]
        for k in blobs:
            if stats[k, cv2.CC_STAT_AREA] >= 2:
                cx, cy = centres[k]
                self.ripples.append(((cx + 0.5) / mw * self.shell.W, (cy + 0.5) / mh * self.shell.H, now))
        self.ripples = self.ripples[-80:]

    def draw_motion(self, screen, now):
        W, H = self.shell.W, self.shell.H
        bottom = (max(r.bottom for r in self.bars) / H + self.REACH) * H
        for r in self.bars:                     # where each bar listens
            pygame.draw.rect(screen, (255, 255, 255), (r.left, r.top, r.w, bottom - r.top), width=1)
        alive = []
        for x, y, t0 in self.ripples:
            t = now - t0
            if t > 0.6:
                continue
            alive.append((x, y, t0))
            for k in (0, 0.2):                  # two rings, one after the other
                tt = t - k
                if tt > 0:
                    a = int(255 * (1 - tt / 0.4)) if tt < 0.4 else 0
                    if a > 0:
                        rad = int(6 + tt * H * 0.12)
                        ring = pygame.Surface((rad * 2 + 4, rad * 2 + 4), pygame.SRCALPHA)
                        pygame.draw.circle(ring, (255, 255, 255, a), (rad + 2, rad + 2), rad, width=3)
                        screen.blit(ring, (x - rad - 2, y - rad - 2))
        self.ripples = alive

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        n = 6
        bw = size * 0.12
        for i in range(n):
            h = size * (0.70 - i * 0.07)
            r = pygame.Rect(size * 0.1 + i * size * 0.135, size * 0.15, bw, h)
            pygame.draw.rect(s, BAR_COLORS[i], r, border_radius=int(bw * 0.3))
        return s
