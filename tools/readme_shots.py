"""Pictures of every activity for the README, without a camera and without us in them.

The camera picture is a freely licensed photo (docs/games/stand-in.jpg, a crop of
"Laughing woman making both hands gesture" by Basile Morin, CC BY-SA 4.0, Wikimedia Commons).
Her face points come from the same face tracker the app uses; the "movement" the camera
games react to is made up around her raised hands. Nothing is filmed.

Usage: SDL_VIDEODRIVER=offscreen python tools/readme_shots.py [out-dir]   (default docs/games)
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

PHOTO = Path(__file__).resolve().parent.parent / "docs/games/stand-in.jpg"
CW, CH = 1280, 720
HANDS = ((350, 470), (945, 490))    # her raised hands in the photo (pixels)


def load_photo():
    """The photo as numpy RGB, and her face points found by the app's own face tracker."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    from arthurios.camera import MODEL
    rgb = cv2.cvtColor(cv2.resize(cv2.imread(str(PHOTO)), (CW, CH)), cv2.COLOR_BGR2RGB)
    finder = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=MODEL), num_faces=1))
    found = finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    points = [(p.x, p.y) for p in found.face_landmarks[0]]
    return np.ascontiguousarray(rgb), points


def hands(t):
    """Where her hands are "moving" at time t (camera pixels): a little wave."""
    return [(x + 45 * math.sin(t * 5 + k), y + 35 * math.cos(t * 5 + k)) for k, (x, y) in enumerate(HANDS)]


def motion_map(t, dt=0.05):
    """Where the hands moved (90 x 160), as the camera would see it."""
    m = np.zeros((90, 160), bool)
    for (x0, y0), (x1, y1) in zip(hands(t - dt), hands(t)):
        for k in np.linspace(0, 1, 6):
            x, y = (x0 + (x1 - x0) * k) / CW * 160, (y0 + (y1 - y0) * k) / CH * 90
            m[max(0, int(y) - 6):int(y) + 5, max(0, int(x) - 4):int(x) + 5] = True
    return m


class StandInCamera:
    running = False
    error = None

    def __init__(self):
        self.t = 0.0
        self.child = True                  # False: "gone" (peekaboo)
        self.photo, self.points = load_photo()
        self.overlay = None
        self.id = 0

    @property
    def faces(self):
        return [(self.points, 0.1)] if self.child else []

    def start(self, faces, hands=False):
        self.running = True

    def stop(self):
        self.running = False

    def latest(self):
        self.id += 1
        frame = self.photo.copy()
        m = motion_map(self.t) if self.child else np.zeros((90, 160), bool)
        if self.overlay is not None:
            frame = self.overlay(frame, m)
        return self.id, frame, self.faces, m

    def latest_hands(self):
        return []

    def latest_shapes(self):
        return [{"blink": 0.0}] if self.child else []

    def take_motion(self, name="game", fine=True):
        return motion_map(self.t) if self.child else None


class NoSound:
    def play(self, path): return 0.0
    def speak(self, lang, text): return 0.6
    def synth(self, key, make): pass
    def pop(self): pass
    def effect(self, kind): return 3.0


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/games")
    out.mkdir(parents=True, exist_ok=True)
    random.seed(4)
    pygame.init()
    screen = pygame.display.set_mode((1920, 1080))
    from arthurios.app import App
    cam = StandInCamera()
    app = App(screen, sounds=NoSound(), lang="en", camera=cam)
    app.settings["show_motion"] = False
    app.show_labels = False                      # no file names at the top
    by_key = {m.key: i for i, m in enumerate(app.modes)}
    t = 100.0

    def save(name, size=(960, 540)):
        img = pygame.transform.smoothscale(screen, size)
        pygame.image.save(img, out / f"{name}.jpg")
        print("saved", name)

    def run(key, seconds, step=1 / 20, every=None):
        nonlocal t
        if app.mode.key != key:
            app.select(by_key[key], t)
        for k in range(int(seconds / step)):
            t += step
            cam.t = t
            if every:
                every(t)
            app.run_game("update", t, t)
            app.draw(t)

    # letters: "B is for bus!" with the picture
    app.select(0, t)
    bus = next(p for p in app.pictures if p.image.parent.name == "bus" and "en" in p.words)
    app.mode.show_picture(bus, t)
    for k in range(60):
        app.mode.update(t + k * 0.25)
    app.draw(t + 15)
    save("letters")
    t += 30
    app.mode.trigger_number("3", t)
    for k in range(40):
        app.mode.update(t + k * 0.25)
    app.draw(t + 10)
    save("numbers")
    t += 30
    # colours: one press of space
    app.select(by_key["colours"], t)
    app.mode.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, scancode=44), t)
    for k in range(70):
        app.mode.update(t + k * 0.05)
        app.draw(t + k * 0.05)
    save("colours")
    t += 30
    # the masks: one strip, each cropped around the face
    strip = pygame.Surface((7 * 300, 340))
    for i, key in enumerate(["dog", "cat", "lion", "firefighter", "police", "builder", "crown"]):
        run(key, 1.5)
        crop = pygame.Rect(0, 0, 640, 725)
        xs, ys = zip(*cam.points)
        crop.center = ((min(xs) + max(xs)) / 2 * 1920, (min(ys) + max(ys)) / 2 * 1080 - 110)
        strip.blit(pygame.transform.smoothscale(screen.subsurface(crop.clip(screen.get_rect())), (300, 340)), (i * 300, 0))
    pygame.image.save(strip, out / "masks.jpg")
    print("saved masks")
    run("bubbles", 6)
    save("bubbles")
    run("snow", 30, step=1 / 8)
    save("snow-stand-in")       # docs/games/snow.jpg is a real screenshot the owner chose: not overwritten
    run("leaves", 8)
    save("leaves")
    # peekaboo: hide, then come back
    run("peekaboo", 1)
    cam.child = False
    run("peekaboo", 3)
    cam.child = True
    run("peekaboo", 0.6)
    save("peekaboo")
    run("paint", 6)
    save("painting")
    run("xylophone", 4)
    save("xylophone")
    app.settings.setdefault("options", {})["moles"] = {"at_once": 4, "goal": 20}
    run("moles", 9)
    save("moles")
    run("snake", 14)
    save("snake")
    if app.tts_proc:
        app.tts_proc.kill()


if __name__ == "__main__":
    main()
