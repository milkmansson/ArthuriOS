"""The webcam. Frames are read in a thread of their own, so the screen doesn't stutter.

The face games run MediaPipe's face landmarker (~23-55 ms per frame on an i3-5005U); a game
can ask for its hand landmarker instead (~100 ms: about 10 updates a second).
The motion games only work out where in the picture something moves.
The camera is only on while a camera game is selected.

Cheap built-in webcams give a pale, grey picture in ordinary room light (black comes
out dark grey, white light grey). So the levels are stretched per colour channel
(which also corrects the yellow-green cast of lamp light), with a lookup table (~6 ms).
"""

import sys
import threading
import time

MODEL = "/opt/arthurios/models/face_landmarker.task"
HAND_MODEL = "/opt/arthurios/models/hand_landmarker.task"
HAND_WIDTH = 640         # the picture is made this wide for the hand landmarker (faster; it shrinks it anyway)


MOTION_FINE = 15     # brightness change (0-255) that counts as movement in take_motion()

class Camera:
    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.running = False
        self.want_faces = False
        self.want_hands = False
        self.landmarker = None
        self.hand_landmarker = None
        self.hand_ts = 0
        self.hands_broken = False  # the hand model couldn't be loaded: don't try again
        self.hands = []          # per hand: 21 points [(x, y) 0..1] (MediaPipe's hand landmarks)
        self.last_ts = 0
        self.error = None
        self.frame = None        # numpy RGB, mirrored
        self.faces = []          # per face: (points [(x, y) 0..1], how open the jaw is 0..1)
        self.motion = None       # numpy bool, 90x160: where something moves
        self.motion_acc = {}     # name -> (fine?, where something moved since take_motion(name))
        self.frame_id = 0
        self.shapes = []         # per face: {"blink": 0..1 (both eyes closed/covered)}
        self.levels = None       # (lo, hi) per colour channel, smoothly updated
        self.stats = {}
        self.overlay = None      # optional function (rgb, motion) -> rgb, run in the camera thread

    def start(self, faces: bool, hands: bool = False):
        self.want_faces = faces
        self.want_hands = hands
        if self.running:
            return
        self.running = True
        self.error = None
        self.frame = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        self.thread = None
        with self.lock:
            self.frame = None
            self.faces = []
            self.hands = []
            self.motion = None
            self.motion_acc = {}

    def take_motion(self, name="game", fine=True):
        """Where something moved in any camera frame since the last call with this name (or None):
        no frame is missed when the screen is drawn more slowly than the camera delivers.
        fine: the more sensitive map (MOTION_FINE) instead of the one the older games use."""
        with self.lock:
            is_fine, m = self.motion_acc.get(name, (fine, None))
            self.motion_acc[name] = (fine, None)
        return m if is_fine == fine else None

    def latest(self):
        with self.lock:
            return self.frame_id, self.frame, self.faces, self.motion

    def latest_hands(self):
        with self.lock:
            return self.hands

    def latest_shapes(self):
        with self.lock:
            return self.shapes

    def _auto_levels(self, frame, small, n):
        """Stretch the levels (per channel) so the picture gets real black and white."""
        import cv2
        import numpy as np
        if self.levels is None or n % 5 == 0:
            lo = np.percentile(small.reshape(-1, 3), 1, axis=0)
            hi = np.percentile(small.reshape(-1, 3), 99.5, axis=0)
            # only partly per channel: otherwise a coloured wall can turn grey
            lo = 0.5 * lo + 0.5 * lo.mean()
            hi = 0.6 * hi + 0.4 * hi.mean()
            hi = np.maximum(hi, lo + 60)       # in the dark: don't amplify the noise too much
            if self.levels is None:
                self.levels = (lo, hi)
            else:
                k = 0.3
                self.levels = (self.levels[0] * (1 - k) + lo * k, self.levels[1] * (1 - k) + hi * k)
            lo, hi = self.levels
            x = np.arange(256, dtype=np.float32)[:, None]
            lut = np.clip((x - lo) / (hi - lo), 0, 1) ** 0.9 * 255
            self._lut = lut.astype(np.uint8).reshape(256, 1, 3)
        return cv2.LUT(frame, self._lut)

    def _make_landmarker(self):
        from mediapipe.tasks.python import BaseOptions, vision
        opts = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL),
            running_mode=vision.RunningMode.VIDEO, num_faces=2,
            output_face_blendshapes=True)
        return vision.FaceLandmarker.create_from_options(opts)

    def _run(self):
        try:
            import cv2
        except ImportError as e:
            self.error = str(e)
            self.running = False
            return
        cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_CONTRAST, 60)       # default 50; a little more contrast and colour
        cap.set(cv2.CAP_PROP_SATURATION, 62)
        if not cap.isOpened():
            self.error = "No camera"
            self.running = False
            return
        prev = None
        fails = 0
        n = 0
        t_stats = time.monotonic()
        self.levels = None
        try:
            while self.running:
                ok, frame = cap.read()
                if not ok:
                    fails += 1
                    if fails > 50:
                        self.error = "Camera not responding"
                        break
                    time.sleep(0.05)
                    continue
                fails = 0
                n += 1
                frame = cv2.flip(frame, 1)
                small_c = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
                frame = self._auto_levels(frame, small_c, n)
                if time.monotonic() - t_stats > 60:        # one log line a minute
                    fps = n / (time.monotonic() - t_stats)
                    lo, hi = self.levels
                    self.stats = {"fps": round(fps, 1), "lo": lo.round().tolist(), "hi": hi.round().tolist()}
                    print("Camera:", self.stats, file=sys.stderr, flush=True)
                    n, t_stats = 0, time.monotonic()
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                faces, shapes = [], []
                if self.want_faces:
                    faces, shapes = self._detect(rgb)
                hands = []
                if self.want_hands:
                    hands = self._detect_hands(rgb)
                small = cv2.GaussianBlur(cv2.cvtColor(small_c, cv2.COLOR_BGR2GRAY), (5, 5), 0)
                diff = None if prev is None else cv2.absdiff(small, prev)
                motion = None if diff is None else diff > 25
                # More sensitive, for take_motion() (the xylophone): camera noise stays below ~5
                # here, but a hand at the darker edges of the picture changes it less than 25.
                fine = None if diff is None else diff > MOTION_FINE
                prev = small
                overlay = self.overlay
                if overlay is not None:
                    try:
                        rgb = overlay(rgb, motion)
                    except Exception as e:
                        print("Overlay error:", e, file=sys.stderr)
                        self.overlay = None
                with self.lock:
                    self.frame, self.faces, self.motion, self.shapes = rgb, faces, motion, shapes
                    self.hands = hands
                    if fine is not None:
                        for name, (is_fine, acc) in list(self.motion_acc.items()):
                            m = fine if is_fine else motion
                            self.motion_acc[name] = (is_fine, m if acc is None else acc | m)
                    self.frame_id += 1
        except Exception as e:     # the camera must never crash the whole app
            print("Camera error:", e, file=sys.stderr)
            self.error = "Camera error"
        finally:
            cap.release()
            self.running = False

    def _detect_hands(self, rgb):
        import cv2
        import mediapipe as mp
        if self.hands_broken:
            return []
        if self.hand_landmarker is None:
            from mediapipe.tasks.python import BaseOptions, vision
            try:
                self.hand_landmarker = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=HAND_MODEL),
                    running_mode=vision.RunningMode.VIDEO, num_hands=2,
                    min_hand_detection_confidence=0.4, min_tracking_confidence=0.4))
            except Exception as e:            # no model: the game falls back to movement
                print("Hands:", e, file=sys.stderr, flush=True)
                self.hands_broken = True
                return []
        h, w = rgb.shape[:2]
        small = cv2.resize(rgb, (HAND_WIDTH, HAND_WIDTH * h // w), interpolation=cv2.INTER_AREA)
        ts = max(int(time.monotonic() * 1000), self.hand_ts + 1)
        self.hand_ts = ts
        res = self.hand_landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=small), ts)
        return [[(p.x, p.y) for p in hand] for hand in res.hand_landmarks or []]

    def _detect(self, rgb):
        import mediapipe as mp
        if self.landmarker is None:
            self.landmarker = self._make_landmarker()
        ts = max(int(time.monotonic() * 1000), self.last_ts + 1)
        self.last_ts = ts
        res = self.landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
        out, extra = [], []
        shapes = res.face_blendshapes or []
        for i, face in enumerate(res.face_landmarks or []):
            sc = {c.category_name: c.score for c in shapes[i]} if i < len(shapes) else {}
            out.append(([(p.x, p.y) for p in face], sc.get("jawOpen")))
            extra.append({"blink": min(sc.get("eyeBlinkLeft", 0.0), sc.get("eyeBlinkRight", 0.0))})
        return out, extra
