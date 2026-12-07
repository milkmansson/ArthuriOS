"""ArthuriOS: ramen runt lekarna.

Längst ner finns en rad med ikoner (bokstäver, kameramasker, bubblor).
Pil vänster/höger byter lek direkt, och rösten säger vad det är. Musen funkar också.
Flaggorna uppe till höger byter språk. Dörren uppe till vänster: håll inne i
3 sekunder för att logga ut.
"""

import math
import random
import sys
import time
from pathlib import Path

import pygame

from . import brightness, config, content, flags, tts, volume
from .camera import Camera
from .camera_games import BubbleGame, FallingGame, MaskGame
from .more_games import PaintGame, PeekabooGame, XylophoneGame
from .lang import LANGS
from .letter_game import LetterGame
from .ui import INK, WHITE, clamp01

BAR = 0.06            # ikonradens höjd, andel av skärmhöjden (ikonerna svävar, ingen bakgrund)
MASKS = ["hund", "katt", "lejon", "brandman", "polis", "bygg", "krona"]
SOUNDS = Path(__file__).resolve().parent / "ljud"
EFFECTS = {"roar": ["lejon1.wav", "lejon2.wav"], "siren": ["siren.wav"]}


class Sounds:
    def __init__(self):
        self.ok = True
        self._pop = None
        self._effects = {}
        try:
            pygame.mixer.init()
        except pygame.error as e:
            print("Inget ljud:", e, file=sys.stderr)
            self.ok = False

    def play(self, path) -> float:
        """Spela en ljudfil (avbryter det som låter). Returnerar längden i sek."""
        if not self.ok or path is None or not path.exists():
            return 0.0
        try:
            snd = pygame.mixer.Sound(str(path))
        except pygame.error as e:
            print("Kunde inte spela", path, e, file=sys.stderr)
            return 0.0
        pygame.mixer.stop()
        snd.play()
        return snd.get_length()

    def speak(self, lang, text) -> float:
        return self.play(tts.cache_file(lang, text))

    def effect(self, kind) -> float:
        """Spela en ljudeffekt (lejonvrål, siren) utan att stoppa rösten. Returnerar längden."""
        if not self.ok:
            return 0.0
        name = random.choice(EFFECTS[kind])
        if name not in self._effects:
            try:
                self._effects[name] = pygame.mixer.Sound(str(SOUNDS / name))
            except (pygame.error, FileNotFoundError) as e:
                print("Kunde inte läsa", name, e, file=sys.stderr)
                return 0.0
        snd = self._effects[name]
        snd.play()
        return snd.get_length()

    def synth(self, key, make):
        """Spela ett ljud som görs med kod (sfx), sparat efter första gången.
        `make(rate)` ger en numpy-array -1..1. Avbryter inte rösten."""
        if not self.ok:
            return
        snd = self._effects.get(key)
        if snd is None:
            try:
                from . import sfx
                freq, _, ch = pygame.mixer.get_init()
                snd = pygame.sndarray.make_sound(sfx.to_int16(make(freq), ch))
            except Exception as e:
                print("Kunde inte göra ljud", key, e, file=sys.stderr)
                return
            self._effects[key] = snd
        snd.play()

    def pop(self):
        """Ett kort "plopp" (görs med kod, ingen ljudfil). Avbryter inte rösten."""
        if not self.ok or self._pop is False:
            return
        if self._pop is None:
            try:
                import numpy as np
                freq, _, ch = pygame.mixer.get_init()
                t = np.arange(int(freq * 0.09)) / freq
                f = 900 - 5000 * t                     # tonen faller snabbt
                wave = np.sin(2 * np.pi * np.cumsum(f) / freq) * np.exp(-t * 45) * 0.6
                data = (wave * 32767).astype(np.int16)
                if ch == 2:
                    data = np.column_stack([data, data])
                self._pop = pygame.sndarray.make_sound(np.ascontiguousarray(data))
            except Exception as e:
                print("Inget ploppljud:", e, file=sys.stderr)
                self._pop = False
                return
        self._pop.play()


def load_lang() -> str:
    try:
        code = (config.STATE_DIR / "sprak").read_text().strip()
        return code if code in LANGS else "sv"
    except OSError:
        return "sv"


def save_lang(code):
    try:
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        (config.STATE_DIR / "sprak").write_text(code)
    except OSError as e:
        print("Kunde inte spara språk:", e, file=sys.stderr)


class App:
    def __init__(self, screen, sounds=None, lang=None, camera=None):
        self.screen = screen
        self.W, self.H = screen.get_size()
        self.bar_h = int(self.H * BAR)
        self.area_h = self.H - self.bar_h
        self.sounds = sounds if sounds is not None else Sounds()
        self.camera = camera if camera is not None else Camera()
        self._cam_id = -1
        self._cam_surf = None
        self.pictures = content.load(config.PICTURES)
        self.pictures_root = config.PICTURES
        self.tts_proc = tts.start_background(content.all_phrases(self.pictures))
        self.lang = lang or load_lang()
        self.L = LANGS[self.lang]

        self.modes = ([LetterGame(self)] + [MaskGame(self, m) for m in MASKS]
                      + [PeekabooGame(self), BubbleGame(self), PaintGame(self), XylophoneGame(self),
                         FallingGame(self, "sno"), FallingGame(self, "lov")])
        self.current = 0
        self.mode = self.modes[0]
        self.mode.enter(0.0)

        H, m = self.H, int(self.H * 0.03)
        s = int(H * 0.045)
        self.door_rect = pygame.Rect(m, m, s, s)
        self.door_hold_start = None
        # Jordgloben uppe till höger: håll inne i 3 s för att välja språk (som dörren).
        self.globe_rect = pygame.Rect(self.W - m - s, m, s, s)
        self.globe_icon = flags.globe(s)
        self.globe_hold_start = None
        self.picker_open_at = None       # språkväljaren är öppen sedan denna tid
        self.picker_sel = 0
        self.tile = int(self.bar_h * 0.80)
        gap = int(self.tile * 0.22)
        total = len(self.modes) * self.tile + (len(self.modes) - 1) * gap
        x0 = (self.W - total) // 2
        y = self.area_h + (self.bar_h - self.tile) // 2
        self.tile_rects = [pygame.Rect(x0 + i * (self.tile + gap), y, self.tile, self.tile)
                           for i in range(len(self.modes))]
        self.icons = [md.icon(int(self.tile * 0.86)) for md in self.modes]
        self.shadows = [self.shadow_of(ic) for ic in self.icons]
        self.switched_at = -10.0
        self.vol_shown_at = -10.0
        self.vol_state = None
        volume.clamp_to_max()

    # ---------- språk och lekar ----------

    def switch_lang(self, code, now):
        if code == self.lang:
            return
        self.lang = code
        self.L = LANGS[code]
        save_lang(code)
        for md in self.modes:
            md.set_lang()
        self.sounds.speak(code, self.L.name)

    def select(self, index, now):
        index %= len(self.modes)
        if index == self.current:
            return
        new = self.modes[index]
        self.mode.leave()
        if new.uses_camera:
            self.camera.start(faces=new.wants_faces)
        elif self.camera.running:
            self.camera.stop()
            self._cam_id = -1
        self.current, self.mode = index, new
        new.enter(now)
        self.switched_at = now
        self.sounds.speak(self.lang, self.L.tiles[new.key])

    def camera_frame(self):
        """(kamerabild skalad till skärmen, ansikten, rörelse) eller None."""
        fid, frame, faces, motion = self.camera.latest()
        if frame is None:
            return None
        if fid != self._cam_id:
            h, w = frame.shape[:2]
            img = pygame.image.frombuffer(frame.tobytes(), (w, h), "RGB")
            self._cam_surf = pygame.transform.scale(img, (self.W, self.H))
            self._cam_id = fid
        return self._cam_surf, faces, motion

    # ---------- ritning ----------

    def draw(self, now):
        bg = self.mode.background()
        if bg is not None:
            self.screen.fill(bg)
        self.mode.draw(self.screen, now)
        self.draw_bar(now)
        self.draw_globe(now)
        self.draw_door(now)
        self.draw_volume(now)
        self.draw_picker(now)

    @staticmethod
    def shadow_of(icon):
        """Mjuk mörk skugga av ikonen, så att den syns även mot kamerabilden."""
        sh = icon.copy()
        sh.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
        sh.fill((255, 255, 255, 70), special_flags=pygame.BLEND_RGBA_MULT)
        w, h = sh.get_size()
        return pygame.transform.smoothscale(pygame.transform.smoothscale(sh, (max(1, w // 4), max(1, h // 4))), (w, h))

    def draw_bar(self, now):
        off = max(2, self.tile // 18)
        for i, (r, ic) in enumerate(zip(self.tile_rects, self.icons)):
            sel = i == self.current
            if sel:
                bounce = 1 + 0.08 * math.sin(clamp01((now - self.switched_at) / 0.3) * math.pi)
                hr = r.inflate(r.w * 0.16 * bounce, r.h * 0.16 * bounce)
                pygame.draw.rect(self.screen, (255, 225, 90), hr, border_radius=int(r.w * 0.22))
                pygame.draw.rect(self.screen, (235, 150, 20), hr, width=3, border_radius=int(r.w * 0.22))
            else:
                sh = self.shadows[i]
                self.screen.blit(sh, sh.get_rect(center=(r.centerx + off, r.centery + off)))
            self.screen.blit(ic, ic.get_rect(center=r.center))

    def draw_hold_ring(self, r, start, now):
        p = clamp01((now - start) / config.DOOR_HOLD_SECONDS)
        ring = r.inflate(r.w * 0.1, r.h * 0.1)
        pygame.draw.arc(self.screen, (220, 60, 60), ring, math.pi / 2,
                        math.pi / 2 + p * 2 * math.pi, max(4, r.w // 10))

    def draw_globe(self, now):
        r = self.globe_rect
        self.screen.blit(self.globe_icon, r)
        # liten flagga för språket som gäller nu, i globens hörn
        fw = int(r.w * 0.55)
        f = flags.flag(self.lang, (fw, int(fw * 0.62)))
        fr = f.get_rect(bottomright=(r.right + r.w * 0.15, r.bottom + r.h * 0.12))
        self.screen.blit(f, fr)
        pygame.draw.rect(self.screen, WHITE, fr.inflate(2, 2), 1)
        if self.globe_hold_start is not None:
            if now - self.globe_hold_start >= config.DOOR_HOLD_SECONDS:
                self.globe_hold_start = None
                self.open_picker(now)
            else:
                self.draw_hold_ring(r, self.globe_hold_start, now)

    # ---------- språkväljaren ----------

    def picker_rects(self):
        codes = list(LANGS)
        H, W = self.H, self.W
        fw, fh = int(H * 0.22), int(H * 0.14)
        gap = int(H * 0.06)
        total = len(codes) * fw + (len(codes) - 1) * gap
        x0, y = (W - total) // 2, int(H * 0.40)
        return [(c, pygame.Rect(x0 + i * (fw + gap), y, fw, fh)) for i, c in enumerate(codes)]

    def open_picker(self, now):
        self.picker_open_at = now
        self.picker_sel = list(LANGS).index(self.lang)

    def close_picker(self):
        self.picker_open_at = None

    def draw_picker(self, now):
        if self.picker_open_at is None:
            return
        if now - self.picker_open_at > 20:            # ingen valde något: stäng
            self.close_picker()
            return
        shade = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        shade.fill((20, 20, 40, 170))
        self.screen.blit(shade, (0, 0))
        rects = self.picker_rects()
        box = rects[0][1].unionall([r for _, r in rects]).inflate(self.H * 0.12, self.H * 0.14)
        pygame.draw.rect(self.screen, WHITE, box, border_radius=int(self.H * 0.03))
        for i, (code, r) in enumerate(rects):
            self.screen.blit(flags.flag(code, r.size), r)
            if i == self.picker_sel:
                pygame.draw.rect(self.screen, (235, 150, 20), r.inflate(16, 16), width=6,
                                 border_radius=8)

    def picker_handle(self, ev, now):
        """Händelser medan språkväljaren är öppen (allt annat är pausat)."""
        codes = list(LANGS)
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_LEFT, pygame.K_UP):
                self.picker_sel = (self.picker_sel - 1) % len(codes)
            elif ev.key in (pygame.K_RIGHT, pygame.K_DOWN):
                self.picker_sel = (self.picker_sel + 1) % len(codes)
            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.close_picker()
                self.switch_lang(codes[self.picker_sel], now)
            elif ev.key == pygame.K_ESCAPE:
                self.close_picker()
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for code, r in self.picker_rects():
                if r.inflate(20, 20).collidepoint(ev.pos):
                    self.close_picker()
                    self.switch_lang(code, now)
                    return
            self.close_picker()                         # klick bredvid: stäng

    def draw_door(self, now):
        r = self.door_rect
        door = r.inflate(-r.w * 0.42, -r.h * 0.16)
        pygame.draw.rect(self.screen, (150, 95, 50), door, border_radius=int(door.w * 0.18))
        pygame.draw.rect(self.screen, (110, 65, 30), door, width=max(2, r.w // 30),
                         border_radius=int(door.w * 0.18))
        pygame.draw.circle(self.screen, (240, 200, 60),
                           (door.right - door.w * 0.22, door.centery), max(3, r.w // 18))
        if self.door_hold_start is not None:
            self.draw_hold_ring(r, self.door_hold_start, now)

    def draw_volume(self, now):
        if now - self.vol_shown_at > 1.5 or self.vol_state is None:
            return
        level, muted = self.vol_state
        H, W = self.H, self.W
        panel = pygame.Rect(0, 0, int(H * 0.62), int(H * 0.14))
        panel.midtop = (W // 2, int(H * 0.04))
        pygame.draw.rect(self.screen, WHITE, panel, border_radius=panel.h // 2)
        pygame.draw.rect(self.screen, INK, panel, width=3, border_radius=panel.h // 2)
        cx, cy, u = panel.x + panel.h * 0.75, panel.centery, panel.h * 0.18
        if getattr(self, "vol_kind", "volym") == "ljus":
            self.draw_sun_panel(panel, cx, cy, u, level)
            return
        pygame.draw.rect(self.screen, INK, (cx - u * 1.6, cy - u * 0.7, u, u * 1.4))
        pygame.draw.polygon(self.screen, INK, [(cx - u * 0.7, cy - u * 0.7), (cx + u * 0.6, cy - u * 1.8),
                                               (cx + u * 0.6, cy + u * 1.8), (cx - u * 0.7, cy + u * 0.7)])
        if muted:
            pygame.draw.line(self.screen, (220, 40, 40), (cx - u * 2, cy + u * 2), (cx + u * 1.4, cy - u * 2), 6)
        bar = pygame.Rect(0, 0, panel.w - panel.h * 1.6, panel.h * 0.3)
        bar.midleft = (panel.x + panel.h * 1.3, panel.centery)
        pygame.draw.rect(self.screen, (225, 225, 225), bar, border_radius=bar.h // 2)
        frac = 0 if muted else clamp01(level / max(config.VOLUME_MAX, 0.01))
        if frac > 0:
            fill = bar.copy()
            fill.w = max(bar.h, int(bar.w * frac))
            pygame.draw.rect(self.screen, (40, 160, 70), fill, border_radius=bar.h // 2)

    def draw_sun_panel(self, panel, cx, cy, u, level):
        """Samma panel som för volymen, men med en sol (skärmens ljusstyrka)."""
        sun = (240, 170, 20)
        pygame.draw.circle(self.screen, sun, (cx, cy), u * 0.9)
        for k in range(8):
            a = k * math.pi / 4
            pygame.draw.line(self.screen, sun, (cx + math.cos(a) * u * 1.3, cy + math.sin(a) * u * 1.3),
                             (cx + math.cos(a) * u * 2.0, cy + math.sin(a) * u * 2.0), max(3, int(u * 0.3)))
        bar = pygame.Rect(0, 0, panel.w - panel.h * 1.6, panel.h * 0.3)
        bar.midleft = (panel.x + panel.h * 1.3, panel.centery)
        pygame.draw.rect(self.screen, (225, 225, 225), bar, border_radius=bar.h // 2)
        fill = bar.copy()
        fill.w = max(bar.h, int(bar.w * clamp01(level)))
        pygame.draw.rect(self.screen, sun, fill, border_radius=bar.h // 2)

    def animating(self, now):
        return (self.mode.animating(now) or self.door_hold_start is not None
                or self.globe_hold_start is not None or self.picker_open_at is not None
                or now - self.vol_shown_at < 2.0 or now - self.switched_at < 0.5)

    # ---------- händelser ----------

    def handle(self, ev, now):
        """Returnerar True om appen ska avslutas (utloggning)."""
        if ev.type == pygame.QUIT:
            # Kommer t.ex. när processen stoppas utifrån. Det ska INTE logga ut,
            # så vi avslutar med en annan kod och run-app.sh startar om appen.
            self.camera.stop()
            sys.exit(3)
        if ev.type == pygame.KEYDOWN:
            if volume.handle_scancode(ev.scancode):
                self.vol_state = volume.get()
                self.vol_kind = "volym"
                self.vol_shown_at = now
                return False
            if brightness.handle_scancode(ev.scancode):
                b = brightness.get()
                self.vol_state = None if b is None else (b, False)
                self.vol_kind = "ljus"
                self.vol_shown_at = now
                return False
            if self.picker_open_at is not None:
                self.picker_handle(ev, now)
                return False
            if ev.scancode >= 200:       # hjälper att hitta koder för nya specialtangenter (app.log)
                print("Okänd specialtangent, scancode", ev.scancode, file=sys.stderr)
            if ev.key == pygame.K_RIGHT:
                self.select(self.current + 1, now)
                return False
            if ev.key == pygame.K_LEFT:
                self.select(self.current - 1, now)
                return False
        if self.picker_open_at is not None and ev.type in (pygame.MOUSEBUTTONDOWN, pygame.TEXTINPUT):
            if ev.type == pygame.MOUSEBUTTONDOWN:
                self.picker_handle(ev, now)
            return False
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self.globe_rect.inflate(self.globe_rect.w * 0.3, self.globe_rect.h * 0.3).collidepoint(ev.pos):
                self.globe_hold_start = now
                return False
            if self.door_rect.collidepoint(ev.pos):
                self.door_hold_start = now
                return False
            for i, r in enumerate(self.tile_rects):
                if r.collidepoint(ev.pos):
                    self.select(i, now)
                    return False
            if ev.pos[1] >= self.area_h:
                return False
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.door_hold_start = None
            self.globe_hold_start = None
        elif ev.type == pygame.MOUSEMOTION:
            if self.door_hold_start is not None and not self.door_rect.inflate(
                    self.door_rect.w * 0.3, self.door_rect.h * 0.3).collidepoint(ev.pos):
                self.door_hold_start = None
            if self.globe_hold_start is not None and not self.globe_rect.inflate(
                    self.globe_rect.w * 0.5, self.globe_rect.h * 0.5).collidepoint(ev.pos):
                self.globe_hold_start = None
        self.mode.handle(ev, now)
        return False

    def door_done(self, now):
        return (self.door_hold_start is not None
                and now - self.door_hold_start >= config.DOOR_HOLD_SECONDS)


def main():
    pygame.init()
    pygame.display.set_caption("ArthuriOS")
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    pygame.key.start_text_input()
    app = App(screen)
    clock = pygame.time.Clock()
    try:
        while True:
            now = time.monotonic()
            for ev in pygame.event.get():
                if app.handle(ev, now):
                    return 0
            if app.door_done(now):
                return 0
            app.mode.update(now)
            app.draw(now)
            pygame.display.flip()
            # Full fart bara när något rör sig, annars spara på datorn.
            clock.tick(30 if app.animating(now) else 8)
    finally:
        app.camera.stop()


if __name__ == "__main__":
    sys.exit(main())
