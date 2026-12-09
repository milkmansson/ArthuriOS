"""ArthuriOS: the frame around the games.

Along the bottom is a row of icons (letters, camera masks, camera games).
Left/right arrows switch game straight away, and the voice says which it is. The mouse works too.
The globe at the top right: hold it for 3 seconds to choose the language.
The door at the top left: hold it for 3 seconds to log out.
"""

import subprocess
import time

STARTED = time.monotonic()      # for the "Ready" line in the log: how long the start took

import math
import random
import sys
import traceback
from pathlib import Path

import pygame

from . import admin, brightness, config, content, flags, game_lines, games, screenshots, settings, tts, volume
from .camera import Camera
from .camera_games import MotionView
from .lang import LANGS, apply_voices
from .ui import FONT, IDLE_BG, INK, WHITE, clamp01

BAR = 0.06            # icon row height, share of the screen height (the icons float, no background)
SOUNDS = Path(__file__).resolve().parent / "sounds"
EFFECTS = {"roar": ["lion1.wav", "lion2.wav"], "siren": ["siren.wav"]}


class Sounds:
    def __init__(self):
        self.ok = True
        self._pop = None
        self._effects = {}
        try:
            pygame.mixer.init()
        except pygame.error as e:
            print("No sound:", e, file=sys.stderr)
            self.ok = False

    def play(self, path) -> float:
        """Play a sound file (stops whatever is playing). Returns its length in seconds."""
        if not self.ok or path is None or not path.exists():
            return 0.0
        try:
            snd = pygame.mixer.Sound(str(path))
        except pygame.error as e:
            print("Could not play", path, e, file=sys.stderr)
            return 0.0
        pygame.mixer.stop()
        snd.play()
        return snd.get_length()

    def speak(self, lang, text) -> float:
        return self.play(tts.cache_file(lang, text))

    def effect(self, kind) -> float:
        """Play a sound effect (lion roar, siren) without stopping the voice. Returns its length."""
        if not self.ok:
            return 0.0
        name = random.choice(EFFECTS[kind])
        if name not in self._effects:
            try:
                self._effects[name] = pygame.mixer.Sound(str(SOUNDS / name))
            except (pygame.error, FileNotFoundError) as e:
                print("Could not read", name, e, file=sys.stderr)
                return 0.0
        snd = self._effects[name]
        snd.play()
        return snd.get_length()

    def synth(self, key, make):
        """Play a sound made with code (sfx), kept after the first time.
        `make(rate)` returns a numpy array -1..1. Does not stop the voice."""
        if not self.ok:
            return
        snd = self._effects.get(key)
        if snd is None:
            try:
                from . import sfx
                freq, _, ch = pygame.mixer.get_init()
                snd = pygame.sndarray.make_sound(sfx.to_int16(make(freq), ch))
            except Exception as e:
                print("Could not make sound", key, e, file=sys.stderr)
                return
            self._effects[key] = snd
        snd.play()

    def pop(self):
        """A short "pop" (made with code, no sound file). Does not stop the voice."""
        if not self.ok or self._pop is False:
            return
        if self._pop is None:
            try:
                import numpy as np
                freq, _, ch = pygame.mixer.get_init()
                t = np.arange(int(freq * 0.09)) / freq
                f = 900 - 5000 * t                     # the pitch drops quickly
                wave = np.sin(2 * np.pi * np.cumsum(f) / freq) * np.exp(-t * 45) * 0.6
                data = (wave * 32767).astype(np.int16)
                if ch == 2:
                    data = np.column_stack([data, data])
                self._pop = pygame.sndarray.make_sound(np.ascontiguousarray(data))
            except Exception as e:
                print("No pop sound:", e, file=sys.stderr)
                self._pop = False
                return
        self._pop.play()


def load_lang() -> str:
    try:
        code = (config.STATE_DIR / "language").read_text().strip()
        return code if code in LANGS else "sv"
    except OSError:
        return "sv"


def save_lang(code):
    try:
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        (config.STATE_DIR / "language").write_text(code)
    except OSError as e:
        print("Could not save language:", e, file=sys.stderr)


class App:
    def __init__(self, screen, sounds=None, lang=None, camera=None):
        self.screen = screen
        self.power_at = None             # when Restart / Shut down was asked for on the page
        self.shot_wanted = False
        self.W, self.H = screen.get_size()
        self.bar_h = int(self.H * BAR)
        self.area_h = self.H - self.bar_h
        self.settings = settings.load()
        config.VOLUME_MAX = self.settings["max_volume"]
        apply_voices(self.settings["voices"])
        self.langs = self.settings["languages"]          # the languages the globe offers
        self.sounds = sounds if sounds is not None else Sounds()
        self.camera = camera if camera is not None else Camera()
        self._cam_id = -1
        self._cam_surf = None
        self.pictures = content.load(config.PICTURES)
        self.pictures_root = config.PICTURES
        self.hidden = content.hidden_pictures(config.PICTURES)   # switched off: not shown
        self.colours = content.load_colours(config.PICTURES, self.pictures)
        self.tts_proc = tts.start_background(content.all_phrases(self.pictures, self.colours)
                                               + game_lines.all_texts(self.settings))
        self.applied = 0                 # the page's change count already loaded (see reload)
        self.lang = lang or load_lang()
        if self.lang not in self.langs and lang is None:
            self.lang = self.langs[0]
        self.L = LANGS[self.lang]

        # The games (games/: built in, and add-ons): one of each, made once.
        everything = []
        for g in games.all_games():
            try:
                everything.append(g.make(self))
            except Exception:
                print(f"Game {g.key} ({g.source}) could not start:\n{traceback.format_exc()}", file=sys.stderr)
        self.everything = everything
        self.broken = set()              # games that failed (game_failed), until the next restart
        self.motion_view = MotionView(self)
        by_key = {md.key: md for md in everything}
        self.modes = [by_key[k] for k in games.chosen(self.settings) if k in by_key]   # chosen on the page
        self.current = 0
        self.mode = self.modes[0]
        self.mode.enter(0.0)

        H, m = self.H, int(self.H * 0.03)
        s = int(H * 0.045)
        self.door_rect = pygame.Rect(m, m, s, s)
        self.door_hold_start = None
        # The globe at the top right: hold for 3 s to choose the language (like the door).
        self.globe_rect = pygame.Rect(self.W - m - s, m, s, s)
        self.globe_icon = flags.globe(s)
        self.globe_hold_start = None
        self.picker_open_at = None       # the language picker has been open since this time
        self.admin = admin.Admin(self.pictures_root)   # the grown-ups' page (Ctrl+Shift+Insert)
        self.admin.lang_now = self.lang
        self.recent_item = None          # the last picture put on the page's "Recently shown"
        self.admin_checked = 0.0
        self.qr_surf = None
        self.notice = None               # (text, time): a short message for grown-ups
        self.font_notice = pygame.font.Font(FONT, max(14, int(self.H * 0.03)))
        self.font_notice_small = pygame.font.Font(FONT, max(11, int(self.H * 0.018)))
        self.font_tiny = pygame.font.Font(FONT, max(11, int(self.H * 0.014)))   # same size as the file name
        self.picker_sel = 0
        self.tile = int(self.bar_h * 0.80)
        self.layout_bar()
        self.switched_at = -10.0
        self.vol_shown_at = -10.0
        self.vol_state = None
        volume.clamp_to_max()
        # Nobody playing (settings dim_minutes / quit_minutes): the screen fades to black, then
        # the app logs out. Against burn-in, and so it isn't left on all day.
        self.last_active = None          # the last key, touch, click (or movement in a camera game)
        self.dim_start = None            # fading to black since this time
        self.dark = False                # completely dark: camera off, backlight down
        self.bright_before = None        # the backlight to go back to
        self.woke_at = -10.0
        self._idle_fid = -1
        self._idle_checked = 0.0
        # One action per key press, and a hand on the keyboard counts as one press (key_gate).
        self.keys_down = {}              # key -> last time the keyboard said it is down
        self.mashed = False              # several keys at once: ignore keys until all are up
        self.eat_text = False            # the TEXTINPUT that follows a swallowed KEYDOWN

    # ---------- languages and games ----------

    def layout_bar(self):
        """The icon row, for the games in self.modes."""
        gap = int(self.tile * 0.22)
        n = len(self.modes)
        tile = min(self.tile, int((self.W * 0.9 - (n - 1) * gap) / max(1, n)))    # many games: smaller
        total = n * tile + (n - 1) * gap
        x0 = (self.W - total) // 2
        y = self.area_h + (self.bar_h - tile) // 2
        self.tile_rects = [pygame.Rect(x0 + i * (tile + gap), y, tile, tile) for i in range(n)]
        self.icons = []
        for md in self.modes:
            try:
                self.icons.append(md.icon(int(tile * 0.86)))
            except Exception:
                print(f"Game {md.key}: no icon:\n{traceback.format_exc()}", file=sys.stderr)
                self.icons.append(pygame.Surface((int(tile * 0.86),) * 2, pygame.SRCALPHA))
        self.shadows = [self.shadow_of(ic) for ic in self.icons]

    def game_failed(self, where, now):
        """A game raised an error: log it, take it out of the icon row (until the next restart)
        and go back to the letters. The app itself carries on."""
        md = self.mode
        print(f"Game {md.key} failed in {where}, switched off until restart:\n{traceback.format_exc()}",
              file=sys.stderr)
        if md.key == "abc" or md not in self.modes:
            raise                                    # the letter game is the app's home: don't hide it
        self.broken.add(md.key)
        self.modes = [m for m in self.modes if m is not md]
        self.layout_bar()
        self.current = -1
        self.select(0, now)

    def run_game(self, where, now, *args):
        """Calls the current game's draw/handle/update, catching its errors."""
        try:
            return getattr(self.mode, where)(*args)
        except Exception:
            self.game_failed(where, now)

    def switch_lang(self, code, now):
        if code == self.lang:
            return
        self.lang = code
        self.L = LANGS[code]
        self.admin.lang_now = code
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
            self.camera.start(faces=new.wants_faces, hands=new.wants_hands)
        elif self.camera.running:
            self.camera.stop()
            self._cam_id = -1
        self.current, self.mode = index, new
        try:
            new.enter(now)
        except Exception:
            return self.game_failed("enter", now)
        self.switched_at = now
        self.sounds.speak(self.lang, games.name(new.key, self.L))

    def camera_frame(self):
        """(camera picture scaled to the screen, faces, motion) or None."""
        # (a game's options can change what it wants while it's on screen)
        self.camera.want_faces = self.mode.wants_faces
        self.camera.want_hands = self.mode.wants_hands
        fid, frame, faces, motion = self.camera.latest()
        if frame is None:
            return None
        if fid != self._cam_id:
            h, w = frame.shape[:2]
            img = pygame.image.frombuffer(frame.tobytes(), (w, h), "RGB")
            self._cam_surf = pygame.transform.scale(img, (self.W, self.H))
            self._cam_id = fid
        return self._cam_surf, faces, motion

    # ---------- drawing ----------

    def draw(self, now):
        if self.dark:
            self.screen.fill((0, 0, 0))
            return
        bg = self.mode.background()
        if bg is not None:
            self.screen.fill(bg)
        self.run_game("draw", now, self.screen, now)
        if self.mode.uses_camera and self.settings.get("show_motion") and self.camera.running:
            try:
                self.motion_view.draw(self.screen, self.mode, now)
            except Exception:
                traceback.print_exc()
        self.draw_bar(now)
        self.draw_globe(now)
        self.draw_door(now)
        self.draw_picker(now)
        self.draw_notices(now)
        self.draw_admin(now)
        self.draw_volume(now)            # last: it only shows for a moment after a key press
        if self.dim_start is not None:
            shade = pygame.Surface(self.screen.get_size())
            shade.set_alpha(int(255 * clamp01((now - self.dim_start) / self.FADE)))
            self.screen.blit(shade, (0, 0))

    @staticmethod
    def shadow_of(icon):
        """A soft dark shadow of the icon, so it shows up against the camera picture too."""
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
        # a small flag for the current language, in the globe's corner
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

    # ---------- the language picker ----------

    def picker_rects(self):
        codes = self.langs
        H, W = self.H, self.W
        fw, fh = int(H * 0.22), int(H * 0.14)
        gap = int(H * 0.06)
        total = len(codes) * fw + (len(codes) - 1) * gap
        x0, y = (W - total) // 2, int(H * 0.40)
        return [(c, pygame.Rect(x0 + i * (fw + gap), y, fw, fh)) for i, c in enumerate(codes)]

    def open_picker(self, now):
        self.picker_open_at = now
        self.picker_sel = self.langs.index(self.lang) if self.lang in self.langs else 0

    def close_picker(self):
        self.picker_open_at = None

    def draw_picker(self, now):
        if self.picker_open_at is None:
            return
        if now - self.picker_open_at > 20:            # nobody chose anything: close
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

    def arrows_allowed(self, mods) -> bool:
        """The arrow keys switch games and step through pictures. With the setting arrows_need_ctrl
        they only do that with Ctrl held, as a small child presses them a lot."""
        return not self.settings.get("arrows_need_ctrl", False) or bool(mods & pygame.KMOD_CTRL)

    def picker_handle(self, ev, now):
        """Events while the language picker is open (everything else is paused)."""
        codes = self.langs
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
            self.close_picker()                         # click outside: close

    # ---------- hiding a picture (Ctrl+Shift+Delete) ----------

    def toggle_hidden(self, now):
        """Switches the picture on screen off (or on again). It stays on screen, so a second
        press undoes it; it just doesn't come up again. Removing for good is on the page."""
        get = getattr(self.mode, "current_picture", None)
        picture = get() if get else None
        if picture is None:
            return
        hide = picture.image not in self.hidden
        try:
            content.set_hidden(self.pictures_root, str(picture.image.relative_to(self.pictures_root)), hide)
        except (OSError, ValueError) as e:
            print("Could not hide", picture.image, e, file=sys.stderr)
            self.notice = (self.L.admin["hide_failed"], now)
            return
        if hide:
            self.hidden.add(picture.image)
        else:
            self.hidden.discard(picture.image)
        print("Hidden:" if hide else "Shown again:", picture.image, file=sys.stderr)

    def draw_notices(self, now):
        get = getattr(self.mode, "current_picture", None)
        shown = get() if get else None
        if shown is not None and shown.image in self.hidden:
            # Small red text under the file name, like the page's note: the picture stays visible.
            t = self.font_tiny.render(self.L.admin["hidden"], True, (200, 40, 40))
            self.screen.blit(t, t.get_rect(midtop=(self.W // 2, int(self.H * 0.056))))
        if self.notice and now - self.notice[1] > 4:
            self.notice = None
        if self.notice:
            lines = [(self.font_notice, self.notice[0])]
            color = INK
        else:
            return
        surfs = [f.render(t, True, color if i == 0 else INK) for i, (f, t) in enumerate(lines)]
        pad = int(self.H * 0.02)
        w = max(s.get_width() for s in surfs) + 2 * pad
        h = sum(s.get_height() for s in surfs) + 2 * pad
        box = pygame.Rect(0, 0, w, h)
        box.midtop = (self.W // 2, int(self.H * 0.05))
        pygame.draw.rect(self.screen, WHITE, box, border_radius=pad)
        pygame.draw.rect(self.screen, color, box, width=3, border_radius=pad)
        y = box.top + pad
        for s in surfs:
            self.screen.blit(s, s.get_rect(midtop=(box.centerx, y)))
            y += s.get_height()

    # ---------- the grown-ups' page (Ctrl+Shift+Insert) ----------

    def admin_on(self):
        if self.admin.start():
            import segno
            m = segno.make(self.admin.qr_url, error="m").matrix
            n, quiet = len(m), 4
            surf = pygame.Surface((n + 2 * quiet, n + 2 * quiet))
            surf.fill(WHITE)
            for y, row in enumerate(m):
                for x, v in enumerate(row):
                    if v:
                        surf.set_at((x + quiet, y + quiet), (0, 0, 0))
            size = int(self.H * 0.34)
            self.qr_surf = pygame.transform.scale(surf, (size, size))
        else:
            self.notice = (self.L.admin.get("page_failed", "Could not start the page (see app.log)"), time.monotonic())

    def admin_off(self):
        self.admin.stop()
        self.qr_surf = None
        if self.admin.generation != self.applied:
            self.reload(time.monotonic())

    def reload(self, now):
        """Loads the pictures, words and settings again after changes on the page, in place:
        no restart, and the picture on screen stays."""
        self.applied = self.admin.generation
        self.settings = settings.load()
        config.VOLUME_MAX = self.settings["max_volume"]
        volume.clamp_to_max()
        apply_voices(self.settings["voices"])
        self.langs = self.settings["languages"]
        self.pictures = content.load(self.pictures_root)
        self.hidden = content.hidden_pictures(self.pictures_root)
        self.colours = content.load_colours(self.pictures_root, self.pictures)
        if self.tts_proc is None or self.tts_proc.poll() is not None:     # speech for new words
            self.tts_proc = tts.start_background(content.all_phrases(self.pictures, self.colours)
                                               + game_lines.all_texts(self.settings))
        if self.lang not in self.langs:
            self.switch_lang(self.langs[0], now)
        for md in self.everything:
            refresh = getattr(md, "refresh", None)
            if refresh:
                refresh()
        # The icon row: the games switched on, keeping the one in use if it still is.
        by_key = {md.key: md for md in self.everything}
        modes = [by_key[k] for k in games.chosen(self.settings) if k in by_key and k not in self.broken]
        if modes != self.modes:
            current = self.mode
            self.modes = modes
            self.layout_bar()
            if current in modes:
                self.current = modes.index(current)
            else:
                self.current = -1        # select() below then always switches
                self.select(0, now)
        print(f"Reloaded after changes on the page: {len(self.pictures)} pictures", file=sys.stderr)

    # ---------- nobody playing: dark screen, then log out ----------

    INPUT = (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEWHEEL,
             pygame.FINGERDOWN, pygame.FINGERMOTION)
    FADE = 4.0                           # seconds to fade to black
    MOVING = 0.004                       # share of the camera's motion map that counts as playing

    def active(self, now):
        """Someone is playing: start counting again, and wake the screen if it is dimming."""
        self.last_active = now
        if self.dim_start is not None:
            self.wake(now)
            return True
        return False

    def wake(self, now):
        was_dark = self.dark
        self.dim_start = None
        self.dark = False
        self.woke_at = now
        self.restore_brightness()
        if was_dark and self.mode.uses_camera:
            self.camera.start(faces=self.mode.wants_faces, hands=self.mode.wants_hands)
            self._cam_id = -1
        print("Awake again", file=sys.stderr)

    def restore_brightness(self):
        if self.bright_before is not None:
            brightness.set_level(self.bright_before)
            self.bright_before = None

    def idle_tick(self, now) -> bool:
        """Dims the screen, or says it is time to log out (True), when nobody has played for a while."""
        if self.last_active is None:
            self.last_active = now
        # In the camera games, playing is moving: check the camera's movement once a second.
        if not self.dark and self.mode.uses_camera and self.camera.running and now - self._idle_checked >= 1:
            self._idle_checked = now
            fid, _, _, motion = self.camera.latest()
            if fid != self._idle_fid:
                self._idle_fid = fid
                if motion is not None and motion.mean() > self.MOVING:
                    self.active(now)
        idle = now - self.last_active
        quit_after, dim_after = self.settings["quit_minutes"] * 60, self.settings["dim_minutes"] * 60
        page = now - self.admin.last_used if self.admin.running else idle    # a grown-up on the page
        if quit_after and min(idle, page) >= quit_after:
            print(f"Nobody has played for {idle / 60:.0f} minutes: logging out", file=sys.stderr)
            self.restore_brightness()
            return True
        if dim_after and idle >= dim_after and self.dim_start is None:
            self.dim_start = now
            print(f"Nobody has played for {idle / 60:.0f} minutes: screen dark", file=sys.stderr)
        if self.dim_start is not None and not self.dark and now - self.dim_start >= self.FADE:
            self.dark = True
            self.bright_before = brightness.get()
            if self.bright_before is not None:
                brightness.set_level(0)
            if self.camera.running:
                self.camera.stop()
                self._cam_id = -1
        return False

    def take_screenshot(self, now):
        """Saves what is on the screen (called after drawing, before the notice shows)."""
        self.shot_wanted = False
        f = screenshots.save(self.screen)
        if f is not None:
            self.notice = (self.L.admin["screenshot"] + ":  " + f.name, now)

    def show_from_page(self, rel, word_id, now):
        self.active(now)
        image = self.pictures_root / rel
        found = [p for p in self.pictures if p.image == image]
        picture = next((p for p in found if p.word_id == word_id), found[0] if found else None)
        if picture is None:              # uploaded since the app started
            self.notice = (self.L.admin["not_loaded"], now)
            return
        index = next((i for i, md in enumerate(self.modes) if md.key == "abc"), None)
        if index is None:
            return
        if self.picker_open_at is not None:
            self.close_picker()
        self.select(index, now)
        if not self.mode.show_picture(picture, now):
            self.notice = (self.L.admin["no_name"], now)

    def say_line(self, game, line) -> str:
        """Says one of a game line's versions (texts or own recordings, set on the page).
        Returns a text to show with it."""
        texts = game_lines.texts(self.settings, game, self.lang, line)
        pick = game_lines.choose(self.settings, game, self.lang, line)
        if pick is None:
            return ""
        kind, what = pick
        if kind == "file":
            self.sounds.play(what)
            return texts[0] if texts else ""
        self.sounds.speak(self.lang, what)
        return what

    def admin_tick(self, now):
        """Called every frame: requests from tools/admin-on.sh, Done on the page, idle timeout."""
        while not self.admin.to_say.empty():          # ▶ pressed on the page
            self.sounds.speak(*self.admin.to_say.get())
        while not self.admin.to_play.empty():         # a voice sample from the page
            self.sounds.play(self.admin.to_play.get())
        item = getattr(self.mode, "item", None)        # a new picture on screen: "Recently shown" on the page
        if item is not None and item is not self.recent_item:
            self.recent_item = item
            try:
                rel = content.nfc(str(item.picture.image.relative_to(self.pictures_root)))
                self.admin.add_recent(rel, item.picture.word_id, item.lang, item.word.word)
            except (ValueError, KeyError):
                pass
        while not self.admin.to_lang.empty():         # a language picked on the page
            self.wake(now)
            self.switch_lang(self.admin.to_lang.get(), now)
        while not self.admin.to_show.empty():         # a picture tapped on the page
            self.show_from_page(*self.admin.to_show.get(), now)
        if self.admin.want_power and self.power_at is None:    # Restart / Shut down on the page
            self.power_at = now
            self.wake(now)
            key = "restarting" if self.admin.want_power == "reboot" else "shutting_down"
            self.notice = (self.L.admin.get(key, "…"), now)
        if self.power_at is not None and now - self.power_at > 2.5:   # time for the page's answer and the notice
            self.power(self.admin.want_power)
        if self.admin.want_screenshot.is_set():       # "Take a screenshot" on the page
            self.admin.want_screenshot.clear()
            self.shot_wanted = True
        if now - self.admin_checked < 1.0:
            return
        self.admin_checked = now
        if (self.admin.generation != self.applied
                and time.monotonic() - self.admin.changed_at > 1.5):   # a pause after the last change
            self.reload(now)
        if not self.admin.running and self.admin.requested():
            self.admin_on()
        elif self.admin.running and (self.admin.done or self.admin.idle()):
            self.admin_off()

    def power(self, action):
        """Restart or shut down through logind. Allowed for the session on the screen, no password."""
        print(f"Page asked to {action}", file=sys.stderr, flush=True)
        self.camera.stop()
        self.restore_brightness()
        method = "Reboot" if action == "reboot" else "PowerOff"
        try:
            r = subprocess.run(["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1",
                                "org.freedesktop.login1.Manager", method, "b", "false"],
                               capture_output=True, text=True, timeout=10)
            ok = r.returncode == 0
            err = r.stderr.strip()
        except (OSError, subprocess.SubprocessError) as e:
            ok, err = False, str(e)
        if not ok:                                    # stay up, say so, let them try again
            print(f"{method} failed: {err}", file=sys.stderr, flush=True)
            self.notice = (self.L.admin.get("power_failed", "{err}").format(err=err)[:80], time.monotonic())
            self.admin.want_power = None
            self.power_at = None
        else:
            self.power_at = float("inf")              # asked once; the system takes it from here

    def draw_admin(self, now):
        if not self.admin.running:
            return
        A = self.L.admin
        pad = int(self.H * 0.02)
        if self.admin.logged_in:         # small and faint, under the file name, out of the child's way
            s = self.font_tiny.render(f"{A['page_on']}  ·  {A['page_close']}", True, (200, 40, 40))
            s.set_alpha(170)
            self.screen.blit(s, s.get_rect(midtop=(self.W // 2, int(self.H * 0.036))))
            return
        lines = [self.font_notice_small.render(A["page_scan"], True, INK),
                 self.font_notice.render(f"{A['page_code']}: {self.admin.code[:3]} {self.admin.code[3:]}", True, INK),
                 self.font_notice_small.render(self.admin.url, True, INK),
                 self.font_notice_small.render(A["page_close"], True, (120, 115, 135))]
        qr = self.qr_surf
        w = max([qr.get_width()] + [s.get_width() for s in lines]) + 2 * pad
        h = qr.get_height() + sum(s.get_height() for s in lines) + 3 * pad
        box = pygame.Rect(0, 0, w, h)
        box.topright = (self.W - int(self.H * 0.03), int(self.H * 0.12))
        pygame.draw.rect(self.screen, WHITE, box, border_radius=pad)
        pygame.draw.rect(self.screen, (235, 150, 20), box, width=4, border_radius=pad)
        y = box.top + pad
        self.screen.blit(lines[0], lines[0].get_rect(midtop=(box.centerx, y)))
        y += lines[0].get_height() + pad // 2
        self.screen.blit(qr, qr.get_rect(midtop=(box.centerx, y)))
        y += qr.get_height() + pad // 2
        for s in lines[1:]:
            self.screen.blit(s, s.get_rect(midtop=(box.centerx, y)))
            y += s.get_height()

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
        top = clamp01(config.VOLUME_MAX)
        if top < 0.99:               # the part above the grown-ups' limit, which can't be reached
            locked = bar.copy()
            locked.x = bar.x + int(bar.w * top)
            locked.w = bar.right - locked.x
            pygame.draw.rect(self.screen, (220, 60, 60), locked,
                             border_top_right_radius=bar.h // 2, border_bottom_right_radius=bar.h // 2)
        frac = 0 if muted else clamp01(min(level, top))
        if frac > 0:
            fill = bar.copy()
            fill.w = max(bar.h, int(bar.w * frac))
            pygame.draw.rect(self.screen, (40, 160, 70), fill, border_radius=bar.h // 2)

    def draw_sun_panel(self, panel, cx, cy, u, level):
        """The same panel as for volume, but with a sun (screen brightness)."""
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
                or self.notice is not None or (self.dim_start is not None and not self.dark)
                or now - self.vol_shown_at < 2.0 or now - self.switched_at < 0.5)

    # ---------- events ----------

    MODIFIERS = {pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_LALT,
                 pygame.K_RALT, pygame.K_LGUI, pygame.K_RGUI, pygame.K_MODE, pygame.K_CAPSLOCK,
                 pygame.K_NUMLOCK}
    MASH_KEYS = 3                        # this many keys down at once is a hand, not a finger
    HELD_STALE = 1.5                     # a key the keyboard hasn't repeated for this long is up

    def key_gate(self, ev, now):
        """A held key does its thing once, not again and again with the keyboard's auto-repeat,
        and a hand on the keyboard is one press of Space (every game's "do something" key);
        then keys do nothing until all of them are let go. Returns the event to handle, or None."""
        if ev.type == pygame.WINDOWFOCUSLOST:
            self.keys_down.clear()
            self.mashed = False
            return ev
        if ev.type == pygame.KEYUP:
            self.keys_down.pop(ev.key or ev.scancode, None)
            if not any(k not in self.MODIFIERS for k in self.keys_down):
                self.mashed = False
            return ev
        if ev.type == pygame.TEXTINPUT:
            if self.eat_text:
                self.eat_text = False
                return None
            return ev
        if ev.type != pygame.KEYDOWN:
            return ev
        self.eat_text = False
        key = ev.key or ev.scancode
        # A key whose KEYUP got lost (it never repeats any more) shouldn't count as held forever.
        for k, t in list(self.keys_down.items()):
            if now - t > self.HELD_STALE:
                del self.keys_down[k]
        if key in self.keys_down:        # auto-repeat of a key that is held down
            self.keys_down[key] = now
            self.eat_text = True
            return None
        self.keys_down[key] = now
        if key in self.MODIFIERS:
            return ev
        if self.mashed:
            self.eat_text = True
            return None
        if sum(k not in self.MODIFIERS for k in self.keys_down) >= self.MASH_KEYS:
            self.mashed = True
            self.eat_text = True
            if self.picker_open_at is not None:
                return None              # don't pick a language by accident
            return pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, scancode=44, mod=0,
                                      unicode=" ", window=None)
        return ev

    def handle(self, ev, now):
        """Returns True if the app should end (log out)."""
        if ev.type == pygame.QUIT:
            # Comes e.g. when the process is stopped from outside. That must NOT log out,
            # so exit with another code and run-app.sh restarts the app.
            self.camera.stop()
            sys.exit(3)
        ev = self.key_gate(ev, now)
        if ev is None:
            return False
        if ev.type in self.INPUT:
            if self.active(now):
                return False             # the touch that wakes the screen does nothing else
        elif ev.type in (pygame.TEXTINPUT, pygame.KEYUP, pygame.MOUSEBUTTONUP) and now - self.woke_at < 0.5:
            return False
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
            mods = ev.mod
            if ev.key in (pygame.K_PRINTSCREEN, pygame.K_SYSREQ):
                self.shot_wanted = True       # taken after the next frame is drawn
                return False
            if ev.key == pygame.K_DELETE and mods & pygame.KMOD_CTRL and mods & pygame.KMOD_SHIFT:
                self.toggle_hidden(now)
                return False
            if ev.key == pygame.K_INSERT and mods & pygame.KMOD_CTRL and mods & pygame.KMOD_SHIFT:
                if self.admin.running:
                    self.admin_off()
                else:
                    self.admin_on()
                return False
            if ev.scancode >= 200:       # helps find the codes of new special keys (app.log)
                print("Unknown special key, scancode", ev.scancode, file=sys.stderr)
            if ev.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN) and not self.arrows_allowed(mods):
                return False             # the setting "arrows need Ctrl": a plain arrow does nothing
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
        self.run_game("handle", now, ev, now)
        return False

    def door_done(self, now):
        return (self.door_hold_start is not None
                and now - self.door_hold_start >= config.DOOR_HOLD_SECONDS)


def draw_waiting(screen):
    """Something to look at (instead of a black screen) while the app loads: the time, and three
    dots in the game colours. Shown the moment the window opens."""
    W, H = screen.get_size()
    screen.fill(IDLE_BG)
    try:
        font = pygame.font.Font(FONT, int(H * 0.16))
        clock = font.render(time.strftime("%H:%M"), True, INK)
        screen.blit(clock, clock.get_rect(center=(W / 2, H * 0.42)))
    except (OSError, pygame.error):
        pass
    for i, c in enumerate([(235, 70, 60), (245, 190, 40), (70, 140, 230)]):
        pygame.draw.circle(screen, c, (W / 2 + (i - 1) * H * 0.08, H * 0.64), H * 0.025)
    pygame.display.flip()
    pygame.event.pump()


def main():
    t_import = time.monotonic()
    pygame.init()
    pygame.display.set_caption("ArthuriOS")
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    t_window = time.monotonic()
    draw_waiting(screen)
    pygame.key.start_text_input()
    app = App(screen)
    t_app = time.monotonic()
    clock = pygame.time.Clock()
    first = True
    try:
        while True:
            now = time.monotonic()
            for ev in pygame.event.get():
                if app.handle(ev, now):
                    return 0
            if app.door_done(now):
                return 0
            if app.idle_tick(now):
                return 0                 # nobody played for a long time: log out
            app.admin_tick(now)
            if not app.dark:
                app.run_game("update", now, now)
            app.draw(now)
            if app.shot_wanted:
                app.take_screenshot(now)
            pygame.display.flip()
            if first:
                first = False
                print(f"Ready: imports {t_import - STARTED:.1f} s, window {t_window - t_import:.1f} s, "
                      f"app {t_app - t_window:.1f} s, first picture {time.monotonic() - t_app:.1f} s",
                      file=sys.stderr, flush=True)
            # Full speed only while something moves; otherwise go easy on the computer.
            clock.tick(30 if app.animating(now) else 8)
    finally:
        app.restore_brightness()
        app.camera.stop()
        app.admin.stop()


if __name__ == "__main__":
    sys.exit(main())
