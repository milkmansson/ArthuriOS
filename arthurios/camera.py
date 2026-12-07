"""Webbkameran. Läser bilder i en egen tråd, så att skärmen inte hackar.

För masklekarna körs MediaPipes ansiktsigenkänning (~23 ms per bild på den
här datorn). För bubbelleken räknas bara ut var det rör sig i bilden.
Kameran är bara på medan en kameralek är vald.

Den inbyggda kameran ger en blek, grå bild i vanlig inomhusbelysning (svart blir
mörkgrått, vitt blir ljusgrått). Därför sträcks nivåerna ut per färgkanal (då rättas
också det gulgröna sticket från lampljus), med en uppslagstabell som tar ~6 ms.
"""

import sys
import threading
import time

MODEL = "/opt/arthurios/models/face_landmarker.task"


class Camera:
    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.running = False
        self.want_faces = False
        self.landmarker = None
        self.last_ts = 0
        self.error = None
        self.frame = None        # numpy RGB, spegelvänd
        self.faces = []          # per ansikte: (punkter [(x, y) 0..1], hur öppen käken är 0..1)
        self.motion = None       # numpy bool, 90x160: var det rör sig
        self.frame_id = 0
        self.shapes = []         # per ansikte: {"blink": 0..1 (båda ögonen stängda/skymda)}
        self.levels = None       # (lo, hi) per färgkanal, mjukt uppdaterade
        self.stats = {}
        self.overlay = None      # valfri funktion (rgb, rörelse) -> rgb, körs i kameratråden

    def start(self, faces: bool):
        self.want_faces = faces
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
            self.motion = None

    def latest(self):
        with self.lock:
            return self.frame_id, self.frame, self.faces, self.motion

    def latest_shapes(self):
        with self.lock:
            return self.shapes

    def _auto_levels(self, frame, small, n):
        """Sträck ut ljusnivåerna (per kanal) så att bilden får riktigt svart och vitt."""
        import cv2
        import numpy as np
        if self.levels is None or n % 5 == 0:
            lo = np.percentile(small.reshape(-1, 3), 1, axis=0)
            hi = np.percentile(small.reshape(-1, 3), 99.5, axis=0)
            # bara delvis per kanal: annars kan en färgad vägg bli grå
            lo = 0.5 * lo + 0.5 * lo.mean()
            hi = 0.6 * hi + 0.4 * hi.mean()
            hi = np.maximum(hi, lo + 60)       # i mörker: förstärk inte bruset för mycket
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
        cap.set(cv2.CAP_PROP_CONTRAST, 60)       # standard 50; lite mer kontrast och färg
        cap.set(cv2.CAP_PROP_SATURATION, 62)
        if not cap.isOpened():
            self.error = "Ingen kamera"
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
                        self.error = "Kameran svarar inte"
                        break
                    time.sleep(0.05)
                    continue
                fails = 0
                n += 1
                frame = cv2.flip(frame, 1)
                small_c = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
                frame = self._auto_levels(frame, small_c, n)
                if time.monotonic() - t_stats > 60:        # en rad i loggen per minut
                    fps = n / (time.monotonic() - t_stats)
                    lo, hi = self.levels
                    self.stats = {"fps": round(fps, 1), "lo": lo.round().tolist(), "hi": hi.round().tolist()}
                    print("Kamera:", self.stats, file=sys.stderr, flush=True)
                    n, t_stats = 0, time.monotonic()
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                faces, shapes = [], []
                if self.want_faces:
                    faces, shapes = self._detect(rgb)
                small = cv2.GaussianBlur(cv2.cvtColor(small_c, cv2.COLOR_BGR2GRAY), (5, 5), 0)
                motion = None if prev is None else cv2.absdiff(small, prev) > 25
                prev = small
                overlay = self.overlay
                if overlay is not None:
                    try:
                        rgb = overlay(rgb, motion)
                    except Exception as e:
                        print("Overlay-fel:", e, file=sys.stderr)
                        self.overlay = None
                with self.lock:
                    self.frame, self.faces, self.motion, self.shapes = rgb, faces, motion, shapes
                    self.frame_id += 1
        except Exception as e:     # kameran får aldrig krascha hela appen
            print("Kamerafel:", e, file=sys.stderr)
            self.error = "Kamerafel"
        finally:
            cap.release()
            self.running = False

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
