"""Render the app's screens to png files without a real screen or camera (to check the layout).

Usage: SDL_VIDEODRIVER=offscreen python tools/screenshots.py <out-dir> [sv:B fi:P en:C sv:3 mask:dog colours:2 ...]
(colours:N = the colours game after N presses of space; mask:<key> = any other game;
 picture:<lang>:<path> = that picture, e.g. picture:de:vehicles/digger/1.jpg, as the child finds it)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402
import pygame  # noqa: E402

from arthurios.app import App  # noqa: E402
from arthurios.lang import NUMBERS  # noqa: E402
from arthurios.masks import OVAL  # noqa: E402


class NoSound:
    def play(self, path):
        return 0.0

    def speak(self, lang, text):
        return 0.6

    def synth(self, key, make):
        pass

    def pop(self):
        pass

    def effect(self, kind):
        return 3.0


def fake_face(cx=0.5, cy=0.45, fw=0.16, tilt=12, mouth=0.1):
    """478 points, of which only the ones the masks use make sense."""
    pts = [(cx, cy)] * 478
    a = math.radians(tilt)
    def put(i, dx, dy):    # dx, dy in face widths (dy downwards), the screen is 16:9
        x = dx * math.cos(a) - dy * math.sin(a)
        y = dx * math.sin(a) + dy * math.cos(a)
        pts[i] = (cx + x * fw, cy + y * fw * 16 / 9)
    put(10, 0, -0.62); put(152, 0, 0.62); put(234, -0.5, 0); put(454, 0.5, 0)
    put(1, 0, -0.05); put(13, 0, 0.22); put(14, 0, 0.22 + mouth)
    for k, i in enumerate(OVAL[1:], 1):
        t = 2 * math.pi * k / len(OVAL)
        put(i, 0.5 * math.sin(t), -0.62 * math.cos(t))
    return pts


class FakeCamera:
    running = False
    error = None

    def __init__(self):
        y, x = np.mgrid[0:720, 0:1280]
        self.frame = np.dstack([(x / 5) % 255, (y / 3) % 255, np.full_like(x, 140)]).astype(np.uint8)
        self.motion = np.zeros((90, 160), bool)
        self.id = 0
        self.faces = [(fake_face(), 0.6), (fake_face(0.25, 0.5, 0.11, -15, 0), 0.0)]
        self.shapes = [{"blink": 0.1}, {"blink": 0.0}]
        self.overlay = None

    def start(self, faces):
        self.running = True

    def stop(self):
        self.running = False

    def latest(self):
        self.id += 1
        frame = self.frame if self.overlay is None else self.overlay(self.frame, self.motion)
        return self.id, frame, self.faces, self.motion

    def latest_shapes(self):
        return self.shapes

    def take_motion(self, name="game", fine=True):
        return self.motion


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
pygame.init()
screen = pygame.display.set_mode((1920, 1080))
app = App(screen, sounds=NoSound(), lang="sv", camera=FakeCamera())
app.draw(0.0)
pygame.image.save(screen, out / "0-start.png")
t = 10.0
for arg in sys.argv[2:] or ["sv:B"]:
    code, _, key = arg.partition(":")
    if code == "colours":
        i = next(i for i, m in enumerate(app.modes) if m.key == "colours")
        app.select(i, t)
        app.mode.set_lang()
        app.draw(t)
        if key == "0":
            pygame.image.save(screen, out / "colours-0.png")
        for n in range(int(key)):
            t += 5
            app.mode.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, scancode=44), t)
            for k in range(70):
                app.mode.update(t + k * 0.05)
                app.draw(t + k * 0.05)
                if n == int(key) - 1 and k == 10:
                    pygame.image.save(screen, out / f"colours-{app.lang}-{n + 1}-blob.png")
            pygame.image.save(screen, out / f"colours-{app.lang}-{n + 1}.png")
        t += 30
        continue
    if code == "picture":
        lang, _, rel = key.partition(":")
        from arthurios.lang import LANGS
        app.select(0, t)
        app.switch_lang(lang, t)
        pic = next(p for p in app.pictures if p.image == app.pictures_root / rel and lang in p.words)
        app.mode.show_picture(pic, t)
        for k in range(60):
            app.mode.update(t + k * 0.25)
        app.draw(t + 20)
        pygame.image.save(screen, out / f"picture-{lang}-{rel.replace('/', '-')}.png")
        t += 30
        continue
    if code == "mask":
        i = next(i for i, m in enumerate(app.modes) if m.key == key)
        app.select(i, t)
        for k in range(30):
            if k == 5:
                app.mode.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, scancode=44), t + k * 0.05)
            app.draw(t + k * 0.05)
        pygame.image.save(screen, out / f"mask-{key}.png")
        t += 30
        continue
    app.select(0, t)
    app.lang = code
    from arthurios.lang import LANGS
    app.L = LANGS[code]
    app.mode.set_lang()
    game = app.mode
    (game.trigger_number if key in NUMBERS else game.trigger)(key, t)
    app.draw(t + 0.3)
    pygame.image.save(screen, out / f"{code}-{key}-1.png")
    game.update(t + 5)
    app.draw(t + 5 + 0.25)
    pygame.image.save(screen, out / f"{code}-{key}-2.png")
    for k in range(40):
        game.update(t + 5 + k * 0.25)
    app.draw(t + 15)
    pygame.image.save(screen, out / f"{code}-{key}-3.png")
    t += 30
print("done", out)
