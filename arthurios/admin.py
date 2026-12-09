"""The grown-ups' page: a small web page for the pictures, the words and the settings.

It is off until a grown-up at the laptop presses Ctrl+Shift+Insert (or runs tools/admin-on.sh
over SSH). The screen then shows the address as a QR code with a 6-digit code; scanning the QR
code logs in straight away. The page switches off again when "Done" is pressed, at the same keys,
or after ADMIN_IDLE_MINUTES without use. When anything was changed, the app restarts on close,
so the changes show.

It runs inside the app (a thread with Python's own web server), as the child's account.
"""

import collections
import csv
import hashlib
import io
import json
import queue
import re
import secrets
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from . import commons, config, content, dictionary, game_lines, games, openverse, remove, screenshots, settings, tts, voices, weblink
from .lang import COLOURS, LANGS

PAGE_DIR = Path(__file__).resolve().parent / "admin_page"
MAX_UPLOAD = 25 * 1024 * 1024
MAX_SIDE = 1280
PRIVATE = {"family", "familj", "familjen", "perhe", "commercial"}


def local_ip() -> str:
    """The laptop's address on the home network (no packets are sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def on_white(img):
    """Any image from cv2 -> 3-channel BGR. Transparent parts become white (saved as JPEG they
    would otherwise turn black)."""
    import numpy as np
    if img.dtype != np.uint8:                       # 16-bit PNGs
        img = (img / 257).astype(np.uint8)
    if img.ndim == 2:
        return np.dstack([img] * 3)
    if img.shape[2] == 4:
        alpha = img[:, :, 3:4].astype(np.float32) / 255
        return (img[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    return img


RECORDING_TYPES = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg"}


def tidy_wav(data: bytes) -> bytes:
    """A microphone recording: silence cut from both ends (a little kept), loudness evened out."""
    import wave
    import numpy as np
    try:
        with wave.open(io.BytesIO(data)) as w:
            rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            frames = w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise ValueError(f"not a WAV file: {e}")
    if width != 2:
        return data                                   # leave other formats alone
    a = np.frombuffer(frames, np.int16).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if len(a) > rate * 30:
        raise ValueError("longer than 30 seconds")
    peak = float(np.abs(a).max()) if len(a) else 0.0
    if peak < 300:
        raise ValueError("it's silent: was the microphone allowed?")
    win = max(1, rate // 50)                          # 20 ms
    n = len(a) // win
    loud = np.abs(a[:n * win]).reshape(n, win).max(axis=1) > peak * 0.08
    idx = np.flatnonzero(loud)
    start = max(0, (idx[0] - 8) * win)                # keep ~0.15 s around the voice
    end = min(len(a), (idx[-1] + 12) * win)
    a = a[start:end] * (0.9 * 32767 / peak)
    fade = min(len(a) // 4, rate // 100)
    if fade:
        a[:fade] *= np.linspace(0, 1, fade)
        a[-fade:] *= np.linspace(1, 0, fade)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.astype(np.int16).tobytes())
    return out.getvalue()


class Admin:
    """The page's state, owned by the app. start() / stop() switch it on and off."""

    def __init__(self, root: Path = None):
        self.root = root or config.PICTURES
        self.server = None
        self.lock = threading.RLock()       # one change to the files at a time
        self.tts_lock = threading.Lock()
        self.thumbs = {}
        self.want_screenshot = threading.Event()   # "Take a screenshot" on the page
        self.want_power = None                     # "reboot" / "poweroff" from the top bar
        self.to_lang = queue.Queue()               # a language picked on the page
        self.lang_now = None                       # the language on the laptop (the app keeps it up to date)
        # The pictures that came up on the laptop lately, newest first (memory only: gone at a restart).
        self.recent = collections.deque(maxlen=30)
        self.recent_n = 0                          # goes up with each one, so the page can tell what's new
        self.to_say = queue.Queue()        # (language, text) for the app to say out loud
        self.handoffs = {}                 # one-time link token -> (until, path) for the HTTPS page
        self.tls_server = None
        self.to_play = queue.Queue()       # wav files to play on the laptop (voice samples)
        self.to_show = queue.Queue()       # (picture path, word id): tapped on the page, shown on the laptop
        self.sessions = self.load_sessions()   # sha256(login cookie) -> last used (epoch seconds)
        self.sessions_saved = 0.0
        try:                                # a request to switch the page on left from before
            (config.ADMIN_DIR / "on").unlink(missing_ok=True)   # a restart: the page starts off
        except OSError:
            pass
        self.generation = 0                 # +1 on every change; the app reloads when it moves
        self.changed_at = 0.0
        self.reset()

    # A login ends after this long without using the page (it survives restarts and reboots).
    SESSION_HOURS = 24

    def touch(self):
        """Something was changed: the app picks it up a moment later, without restarting."""
        self.changed = True
        self.generation += 1
        self.changed_at = time.monotonic()

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def load_sessions(self) -> dict:
        try:
            data = json.loads((config.ADMIN_DIR / "sessions.json").read_text())
            cutoff = time.time() - self.SESSION_HOURS * 3600
            return {h: t for h, t in data.items() if isinstance(t, (int, float)) and t > cutoff}
        except (OSError, ValueError, AttributeError):
            return {}

    def save_sessions(self):
        """Only hashes are kept on disk, so the file can't be used to log in."""
        self.sessions_saved = time.time()
        f = config.ADMIN_DIR / "sessions.json"
        try:
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.sessions))
            tmp.chmod(0o600)
            tmp.replace(f)
        except OSError as e:
            print("Could not save the page's logins:", e, file=sys.stderr)

    def token_ok(self, token: str) -> bool:
        """A login cookie that is known and was used in the last SESSION_HOURS. Using it
        moves the 24 hours on."""
        h, now = self._hash(token), time.time()
        with self.lock:
            last = self.sessions.get(h)
            if last is None or now - last > self.SESSION_HOURS * 3600:
                self.sessions.pop(h, None)
                return False
            self.sessions[h] = now
            if now - self.sessions_saved > 300:      # write now and then, not on every request
                self.save_sessions()
        return True

    def reset(self):
        self.code = ""
        self.failed = 0
        self.locked_until = 0.0
        self.last_used = time.monotonic()
        self.logged_in = False
        self.changed = False
        self.done = False

    @property
    def running(self) -> bool:
        return self.server is not None

    @property
    def url(self) -> str:
        return f"http://{local_ip()}:{config.ADMIN_PORT}/"

    @property
    def qr_url(self) -> str:
        return f"{self.url}?code={self.code}"

    def start(self):
        if self.running:
            return True
        self.reset()
        self.code = f"{secrets.randbelow(10**6):06d}"
        handler = type("Handler", (Handler,), {"admin": self})
        try:
            self.server = ThreadingHTTPServer(("0.0.0.0", config.ADMIN_PORT), handler)
        except OSError as e:
            print("Grown-ups' page: could not start:", e, file=sys.stderr)
            self.server = None
            return False
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        print("Grown-ups' page on at", self.url, file=sys.stderr)
        self.start_tls()
        self.write_address()
        return True

    # ---------- HTTPS, for the microphone ----------

    def certificate(self):
        """A self-made certificate for this laptop's address (made again if the address changed).
        Browsers warn about it once; it's still encrypted, which is what the microphone needs."""
        d = config.ADMIN_DIR / "tls"
        cert, key, made_for = d / "cert.pem", d / "key.pem", d / "address"
        ip = local_ip()
        try:
            if cert.exists() and key.exists() and made_for.read_text().strip() == ip:
                return cert, key
        except OSError:
            pass
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
                        "-subj", "/CN=ArthuriOS grown-ups' page",
                        "-addext", f"subjectAltName=IP:{ip},DNS:{socket.gethostname()}.local",
                        "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True, timeout=60)
        os.chmod(key, 0o600)
        made_for.write_text(ip + "\n")
        return cert, key

    def start_tls(self):
        import ssl
        try:
            cert, key = self.certificate()
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            handler = type("TLSHandler", (Handler,), {"admin": self, "secure": True})
            self.tls_server = ThreadingHTTPServer(("0.0.0.0", config.ADMIN_TLS_PORT), handler)
            self.tls_server.socket = ctx.wrap_socket(self.tls_server.socket, server_side=True)
            self.tls_server.daemon_threads = True
            threading.Thread(target=self.tls_server.serve_forever, daemon=True).start()
        except (OSError, subprocess.SubprocessError, ssl.SSLError) as e:
            print("Grown-ups' page: no HTTPS (recording off):", e, file=sys.stderr)
            self.tls_server = None

    @property
    def tls_url(self) -> str:
        return f"https://{local_ip()}:{config.ADMIN_TLS_PORT}/"

    def handoff(self, then: str) -> str:
        """A one-time link (2 minutes) from the HTTP page to the HTTPS one, logged in."""
        if not then.startswith("/") or then.startswith("//"):
            raise ValueError("bad target")
        t = secrets.token_urlsafe(24)
        now = time.monotonic()
        with self.lock:
            self.handoffs = {k: v for k, v in self.handoffs.items() if v[0] > now}
            self.handoffs[t] = (now + 120, then)
        return f"{self.tls_url}handoff?t={t}"

    def use_handoff(self, t: str):
        """-> (new login cookie, where to go) or None."""
        with self.lock:
            entry = self.handoffs.pop(t, None)
            if entry is None or entry[0] < time.monotonic():
                return None
            token = secrets.token_urlsafe(24)
            self.sessions[self._hash(token)] = time.time()
            self.save_sessions()
            self.logged_in = True
        return token, entry[1]

    def stop(self):
        dictionary.unload()
        if getattr(self, "tls_server", None) is not None:
            self.tls_server.shutdown()
            self.tls_server.server_close()
            self.tls_server = None
        if self.sessions:
            with self.lock:
                self.save_sessions()      # when each login was last used, for after a restart
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            print("Grown-ups' page off", file=sys.stderr)
        self.thumbs.clear()
        try:
            (config.ADMIN_DIR / "address").unlink(missing_ok=True)
        except OSError:
            pass

    def idle(self) -> bool:
        return self.running and time.monotonic() - self.last_used > config.ADMIN_IDLE_MINUTES * 60

    # ---------- switching on from elsewhere (tools/admin-on.sh) ----------

    def requested(self) -> bool:
        f = config.ADMIN_DIR / "on"
        try:
            if f.exists():
                f.unlink()
                return True
        except OSError:
            pass
        return False

    def write_address(self):
        try:
            config.ADMIN_DIR.mkdir(parents=True, exist_ok=True)
            f = config.ADMIN_DIR / "address"
            f.write_text(f"{self.qr_url}\ncode {self.code}\n")
            f.chmod(0o640)
        except OSError:
            pass

    # ---------- logging in ----------

    def login(self, code: str) -> str | None:
        now = time.monotonic()
        if now < self.locked_until:
            return None
        if code and secrets.compare_digest(code, self.code):
            token = secrets.token_urlsafe(24)
            now = time.time()
            with self.lock:
                cutoff = now - self.SESSION_HOURS * 3600
                self.sessions = {h: t for h, t in self.sessions.items() if t > cutoff}
                self.sessions[self._hash(token)] = now
                self.save_sessions()
            self.logged_in = True
            self.failed = 0
            return token
        self.failed += 1
        if self.failed >= 5:                 # guessing: wait a minute
            self.locked_until = now + 60
            self.failed = 0
        return None

    # ---------- reading ----------

    def picture_path(self, rel: str) -> Path:
        """A path from the page -> a file inside the picture folder (or ValueError)."""
        p = (self.root / content.nfc(rel)).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("outside the picture folder")
        return p

    # ---------- removed pictures (the archive) ----------

    def removed_root(self) -> Path:
        return config.ARCHIVE / "removed"

    def removed_path(self, rel: str) -> Path:
        """A path from the page -> a picture in the archive (or ValueError)."""
        base = self.removed_root().resolve()
        p = (base / content.nfc(rel)).resolve()
        if base not in p.parents or not p.is_file():
            raise ValueError("no such removed picture")
        return p

    def removed(self) -> list:
        """Removed pictures, newest first: [{path, word ("category/word" it came from, if that
        word is still there), when}]. Recordings and sounds aren't listed."""
        base = self.removed_root()
        if not base.is_dir():
            return []
        out = []
        for f in base.rglob("*"):
            rel = f.relative_to(base)
            if (f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp") or not f.is_file()
                    or any(part.startswith(".") for part in rel.parts) or rel.parts[0] == "sounds"):
                continue
            word = content.nfc(str(rel.parent)) if len(rel.parts) == 3 else ""
            if word and not (self.root / word).is_dir():
                word = ""
            out.append({"path": content.nfc(str(rel)), "word": word, "when": f.stat().st_mtime})
        return sorted(out, key=lambda r: -r["when"])[:300]

    def removed_thumbnail(self, rel: str, width: int) -> bytes:
        import cv2
        img = cv2.imread(str(self.removed_path(rel)), cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError("not a picture")
        img = on_white(img)
        h, w = img.shape[:2]
        f = width / max(h, w)
        if f < 1:
            img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
        return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()

    def restore(self, rel: str, word: str = "") -> str:
        """Puts a removed picture back: into the word it came from, or `word` ("category/word")."""
        with self.lock:
            src = self.removed_path(rel)
            if not word:
                parts = Path(rel).parts
                word = str(Path(*parts[:2])) if len(parts) == 3 else ""
            if not word:
                raise ValueError("choose a word to put it in")
            folder = self._folder(word)
            dest = self.next_name(folder).with_suffix(src.suffix.lower())
            shutil.move(src, dest)
            meta = src.parent / ".sources" / (src.stem + ".json")
            if meta.exists():
                (folder / ".sources").mkdir(exist_ok=True)
                shutil.move(meta, folder / ".sources" / (dest.stem + ".json"))
            new = content.nfc(str(dest.relative_to(self.root)))
            with open(self.removed_root() / "removed.log", "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{rel} put back as {new}\n")
            self.touch()
        return new

    def add_recent(self, rel: str, word_id: str, lang: str, text: str):
        """The app showed a picture. The same one again straight after only moves its time."""
        now = time.time()
        if self.recent and self.recent[0]["path"] == rel and self.recent[0]["word"] == word_id:
            self.recent[0].update(at=now, lang=lang, text=text)
        else:
            self.recent.appendleft({"path": rel, "word": word_id, "lang": lang, "text": text, "at": now})
        self.recent_n += 1

    def recent_list(self) -> dict:
        now = time.time()
        return {"n": self.recent_n,
                "items": [dict(r, ago=int(now - r["at"])) for r in list(self.recent)]}

    def state(self) -> dict:
        langs_csv, words = content.read_words(self.root)
        st = settings.load()
        pic_settings = content.read_picture_settings(self.root)
        cats, filed, also_from, versions = {}, set(), {}, {}
        for cat, wid, folder in content.word_folders(self.root):
            filed.add(wid)
            cells = words.get(wid, {})
            info = {"id": wid, "in_list": wid in words, "names": cells, "ok": {}, "says": {},
                    "recordings": [], "pictures": []}
            for code in LANGS:
                w = content.parse_word(code, cells.get(code, ""))
                info["ok"][code] = w is not None
                if w:
                    info["says"][code] = LANGS[code].phrase(w.letter, w.spoken, w.article)
            info["recordings"] = sorted(content._sounds(folder))
            for img in content.images_in(folder):
                rel = content.nfc(str(img.relative_to(self.root)))
                also = [w for w in content.also_ids(pic_settings.get(rel, {}).get("also", "")) if w != wid]
                versions[rel] = self.version(img)
                info["pictures"].append({
                    "path": rel, "colour": pic_settings.get(rel, {}).get("colour", ""),
                    "also": also,
                    "hidden": pic_settings.get(rel, {}).get("hidden", "").lower() in ("yes", "1", "true"),
                    "source": self._kind(folder / ".sources" / (img.stem + ".json"))})
                for other in also:
                    also_from.setdefault(other, []).append(rel)
            cats.setdefault(cat, []).append(info)
        for ws in cats.values():              # pictures filed elsewhere that also show this word
            for info in ws:
                info["also_from"] = also_from.get(info["id"], [])
        inbox = self.inbox()
        for rel in inbox:
            versions[rel] = self.version(self.root / rel)
        loose = []
        for cat in sorted(p for p in self.root.iterdir() if p.is_dir() and not p.name.startswith(".")):
            cats.setdefault(content.nfc(cat.name), [])
            loose += [content.nfc(str(f.relative_to(self.root))) for f in content.images_in(cat)]
        return {
            "languages": [{"code": c, "name": LANGS[c].name.strip("!¡"), "on": c in st["languages"]}
                          for c in LANGS],
            "lang_now": self.lang_now,
            "recent": self.recent_list(),
            "columns": langs_csv,
            "categories": [{"name": c, "private": c.lower() in PRIVATE, "words": ws}
                           for c, ws in sorted(cats.items())],
            "unfiled_words": sorted(set(words) - filed),
            "inbox": inbox,
            "all_words": sorted(words),
            "v": versions,           # picture path -> version, so thumbnails are never stale
            "screenshots": screenshots.listing(),
            "loose_pictures": loose,
            "removed": self.removed(),
            "colours": COLOURS,
            "games": self.games_state(st),
            "game_problems": [f"{where}: {what.strip().splitlines()[-1]}" for where, what in games.problems],
            "max_volume": st["max_volume"],
            "show_motion": st["show_motion"],
            "browse_hidden": st["browse_hidden"],
            "arrows_need_ctrl": st["arrows_need_ctrl"],
            "can_translate": dictionary.available(),
            "dim_minutes": st["dim_minutes"],
            "quit_minutes": st["quit_minutes"],
            "voices": self.voice_state(),
            "game_lines": self.game_lines_state(),
            "lang_info": {c: {"help": L.word_help, "example": L.example,
                                "colours": {k: v[""] for k, v in L.colours.items()}} for c, L in LANGS.items()},
        }

    def thumbnail(self, rel: str, width: int) -> bytes:
        return self._small_jpeg(self.picture_path(rel), width)

    def shot_thumbnail(self, name: str, width: int) -> bytes:
        """A screenshot made small, for the Screenshots tab (the PNG itself is large)."""
        return self._small_jpeg(screenshots.path(name), width)

    def _small_jpeg(self, path: Path, width: int) -> bytes:
        key = (str(path), width, self.version(path))
        if key in self.thumbs:
            return self.thumbs[key]
        import cv2
        img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError("not a picture")
        img = on_white(img)
        h, w = img.shape[:2]
        f = width / max(h, w)
        if f < 1:
            img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
        data = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
        if len(self.thumbs) > 2000:
            self.thumbs.clear()
        self.thumbs[key] = data
        return data

    def speech(self, lang: str, text: str) -> bytes:
        if lang not in LANGS or not text or len(text) > 200:
            raise ValueError("bad text")
        f = tts.cache_file(lang, text)
        if not f.exists():
            with self.tts_lock:              # one voice in memory at a time
                tts.synthesize([(lang, text)])
        return f.read_bytes()

    # ---------- own recordings ----------

    def recording(self, word: str, lang: str) -> Path:
        if lang not in LANGS:
            raise ValueError("no such language")
        f = content._sounds(self._folder(word)).get(lang)
        if f is None:
            raise ValueError("no recording")
        return f

    def save_recording(self, word: str, lang: str, ext: str, data: bytes) -> dict:
        """A recording from the page (WAV from the microphone, or an uploaded mp3/ogg/wav)
        -> <word folder>/<lang>.<ext>. Microphone WAVs are trimmed and evened out."""
        if lang not in LANGS:
            raise ValueError("no such language")
        ext = "." + ext.lower().lstrip(".")
        if ext not in RECORDING_TYPES:
            raise ValueError("use a .wav, .mp3 or .ogg file")
        if not data or len(data) > MAX_UPLOAD:
            raise ValueError("empty or too big")
        if ext == ".wav":
            data = tidy_wav(data)
        with self.lock:
            folder = self._folder(word)
            for e in content.SOUND_EXT:                   # one recording per language
                (folder / f"{lang}{e}").unlink(missing_ok=True)
            dest = folder / f"{lang}{ext}"
            tmp = folder / f".{lang}{ext}.tmp"
            tmp.write_bytes(data)
            tmp.replace(dest)
            self.touch()
        return {"ok": True, "file": dest.name}

    def remove_recording(self, word: str, lang: str):
        with self.lock:
            f = self.recording(word, lang)
            archive = config.ARCHIVE / "removed" / f.parent.relative_to(self.root)
            archive.mkdir(parents=True, exist_ok=True)
            shutil.move(f, archive / f"{f.stem}-{time.strftime('%Y%m%d-%H%M%S')}{f.suffix}")
            self.touch()

    # ---------- the games (Games tab and Settings) ----------

    @staticmethod
    def games_state(st) -> list:
        on = games.chosen(st)
        out = []
        for g in map(games.get, games.ordered(st)):
            out.append({
                "key": g.key, "name": games.name(g.key, LANGS["en"]).strip("!¡"), "on": g.key in on,
                "names": {c: games.name(g.key, LANGS[c]).strip("!¡") for c in LANGS},
                "about": g.about, "age": g.age, "addon": not g.source.startswith("built-in"),
                "options": [{"name": n, "label": o.label, "low": o.low, "high": o.high,
                             "kind": "bool" if isinstance(o.default, bool) else "int",
                             "default": o.default, "value": games.option(st, g.key, n)}
                            for n, o in g.options.items()]})
        return out

    def set_game_option(self, game: str, name: str, value):
        g = games.get(game)
        if g is None or name not in g.options:
            raise ValueError("no such option")
        with self.lock:
            st = settings.load()
            st["options"].setdefault(game, {})[name] = g.options[name].check(value)
            settings.save(st)
            self.touch()
        return self.games_state(settings.load())

    # ---------- what the games say (Games tab) ----------

    def game_lines_state(self) -> dict:
        st = settings.load()
        out = {}
        for game, lines in game_lines.all_lines().items():
            out[game] = {"lines": {line: ln.what for line, ln in lines.items()}, "langs": {}}
            for code in LANGS:
                out[game]["langs"][code] = {
                    line: {"texts": game_lines.texts(st, game, code, line),
                           "own": bool(((st["game_lines"].get(game) or {}).get(code) or {}).get(line)),
                           "default": game_lines.default_text(game, code, line),
                           "recordings": [f.name for f in game_lines.recordings(game, code, line)],
                           "off": sorted(game_lines.switched_off(st, game, code, line))}
                    for line in lines}
        return out

    @staticmethod
    def _game_line(game: str, lang: str, line: str):
        if lang not in LANGS or line not in game_lines.lines(game):
            raise ValueError("no such game line")

    def set_game_texts(self, game: str, lang: str, line: str, texts: list) -> dict:
        """The texts for one line; an empty list goes back to the language file's."""
        self._game_line(game, lang, line)
        with self.lock:
            st = settings.load()
            gl = st["game_lines"]
            gl.setdefault(game, {}).setdefault(lang, {})[line] = [str(t) for t in texts]
            st = settings.save(st)
            self.touch()
        return self.game_lines_state()

    def set_game_line_off(self, game: str, lang: str, line: str, vid: str, off: bool) -> dict:
        """Switches one version ("text:…" or "file:…") of a line off or on again (nothing is deleted)."""
        self._game_line(game, lang, line)
        with self.lock:
            st = settings.load()
            per = st["game_lines_off"].setdefault(game, {}).setdefault(lang, {})
            ids = [i for i in per.get(line, []) if i != vid] + ([vid] if off else [])
            per[line] = ids
            settings.save(st)
            self.touch()
        return self.game_lines_state()

    def game_recording(self, game: str, lang: str, line: str, name: str) -> Path:
        self._game_line(game, lang, line)
        for f in game_lines.recordings(game, lang, line):
            if f.name == name:
                return f
        raise ValueError("no recording")

    def save_game_recording(self, game: str, lang: str, line: str, ext: str, data: bytes) -> dict:
        self._game_line(game, lang, line)
        ext = "." + ext.lower().lstrip(".")
        if ext not in RECORDING_TYPES:
            raise ValueError("use a .wav, .mp3 or .ogg file")
        if not data or len(data) > MAX_UPLOAD:
            raise ValueError("empty or too big")
        if ext == ".wav":
            data = tidy_wav(data)
        with self.lock:
            folder = game_lines.folder(game, lang)
            folder.mkdir(parents=True, exist_ok=True)
            have = [int(f.stem.split("-")[1]) for f in game_lines.recordings(game, lang, line)]
            dest = folder / f"{line}-{max(have, default=0) + 1}{ext}"
            tmp = folder / f".{dest.name}.tmp"
            tmp.write_bytes(data)
            tmp.replace(dest)
            self.touch()
        return {"ok": True, "file": dest.name}

    def remove_game_recording(self, game: str, lang: str, line: str, name: str):
        with self.lock:
            f = self.game_recording(game, lang, line, name)
            archive = config.ARCHIVE / "removed" / "sounds" / game / lang
            archive.mkdir(parents=True, exist_ok=True)
            shutil.move(f, archive / f"{f.stem}-{time.strftime('%Y%m%d-%H%M%S')}{f.suffix}")
            # a later recording may get this name again: it starts switched on
            if f"file:{name}" in game_lines.switched_off(settings.load(), game, lang, line):
                self.set_game_line_off(game, lang, line, f"file:{name}", False)
            self.touch()

    # ---------- voices ----------

    def voice_state(self) -> dict:
        st = settings.load()["voices"]
        return {code: {"voice": L.voice, "speed": L.speed, "default_voice": L.default_voice,
                       "default_speed": L.default_speed, "chosen": code in st,
                       "installed": voices.installed(L.voice_locales or [L.voice.split("-")[0]])}
                for code, L in LANGS.items()} | {"_jobs": dict(voices.jobs)}

    def sample_text(self, lang: str) -> str:
        """What a voice sample says: the language's name, a letter phrase and a number."""
        L = LANGS[lang]
        _, words = content.read_words(self.root)
        for wid in ("bus", "banana", "ball", "bear"):
            w = content.parse_word(lang, words.get(wid, {}).get(lang, ""))
            if w:
                return f"{L.name} {L.phrase(w.letter, w.spoken, w.article)} {L.count_text(3)}"
        return f"{L.name} {L.idle_text}"

    def voice_sample(self, lang: str, voice: str, speed: float) -> Path:
        """A wav of `voice` saying the sample at `speed` (made in this process, then cached)."""
        if lang not in LANGS or voice not in voices.installed():
            raise ValueError("that voice isn't installed")
        speed = min(2.5, max(0.6, float(speed)))
        text = self.sample_text(lang)
        f = config.TTS_CACHE / f"sample-{voice}-{speed:.2f}-{hashlib.sha1(text.encode()).hexdigest()[:10]}.wav"
        if not f.exists():
            import wave
            try:
                from piper_tts import PiperVoice, SynthesisConfig     # piper1-gpl, 1.9 and later
            except ImportError:
                from piper import PiperVoice, SynthesisConfig         # older piper-tts
            with self.tts_lock:
                v = PiperVoice.load(str(config.VOICES / f"{voice}.onnx"))
                tmp = f.with_suffix(".tmp")
                with wave.open(str(tmp), "wb") as w:
                    v.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=speed))
                del v
                tmp.replace(f)
        return f

    def set_voice(self, lang: str, voice: str, speed) -> dict:
        if lang not in LANGS:
            raise ValueError("no such language")
        if voice not in voices.installed():
            raise ValueError("that voice isn't installed")
        with self.lock:
            st = settings.load()
            st["voices"][lang] = {"voice": voice, "speed": float(speed)}
            if voice == LANGS[lang].default_voice and abs(float(speed) - LANGS[lang].default_speed) < 0.01:
                st["voices"].pop(lang)                 # back to the language file's own
            out = settings.save(st)
            self.touch()
        return out["voices"].get(lang, {})

    def say_on_laptop(self, lang: str, text: str):
        """Makes the speech if needed; the app then plays it through the laptop's speakers."""
        self.speech(lang, text)
        self.to_say.put((lang, text))

    # ---------- changing ----------

    def _folder(self, word: str) -> Path:
        """ "category/word" -> its folder (must exist)."""
        p = self.picture_path(word)
        if not p.is_dir() or p.parent.parent != self.root.resolve():
            raise ValueError("no such word folder")
        return p

    UNNAMED = re.compile(r"^new-\d+$")

    def _taken(self, words) -> set:
        return set(words) | {w for _, w, _ in content.word_folders(self.root)}

    def _unique(self, base: str, words) -> str:
        taken = self._taken(words)
        wid, n = base, 2
        while wid in taken:
            wid, n = f"{base}-{n}", n + 1
        return wid

    def save_word(self, data: dict) -> dict:
        """A new word (names may all be empty: it then waits, unseen, for its names),
        or new names for a word. A word still called new-N gets its real id from its first name."""
        names = {c: content._clean(str(data.get("names", {}).get(c, ""))) for c in LANGS}
        base = next((content.make_id(names[c]) for c in ("en", "sv", "fi") if names.get(c)), "")
        with self.lock:
            langs, words = content.read_words(self.root)
            for c in LANGS:
                if c not in langs:
                    langs.append(c)
            wid = data.get("id")
            here = next((c for c, w, _ in content.word_folders(self.root) if w == wid), None) if wid else \
                content.make_id(str(data.get("category", ""))) or "things"
            same = self._same_word(here, names) if any(names.values()) else None
            if same and same[1] != wid:               # the page offers "Put it there" for this
                raise ValueError(f'"{next(v for v in names.values() if v)}" is already a word ({same[0]}): '
                                 "put the photo there instead of making a second one")
            if wid:                                   # an existing word: new names
                if wid not in self._taken(words):
                    raise ValueError("no such word")
                words.setdefault(wid, {}).update(names)
                if self.UNNAMED.match(wid) and base:
                    wid = self._rename(wid, self._unique(base, words), words)
            else:                                     # a new word in a category
                cat = content.make_id(str(data.get("category", ""))) or "things"
                wid = self._unique(base, words) if base else self._unique_new(words)
                (self.root / cat / wid).mkdir(parents=True, exist_ok=True)
                words[wid] = names
            content.write_words(self.root, langs, words)
            self.touch()
        return {"id": wid}

    def _unique_new(self, words) -> str:
        taken = self._taken(words)
        n = 1
        while f"new-{n}" in taken:
            n += 1
        return f"new-{n}"

    def _rename(self, old: str, new: str, words) -> str:
        """Renames a word: its folder(s), its row in words.csv (in `words`, written by the caller),
        and its pictures' rows and "also" mentions in pictures.csv."""
        pics = content.read_picture_settings(self.root)
        for cat, wid, folder in content.word_folders(self.root):
            if wid == old:
                folder.rename(folder.parent / new)
                prefix = f"{cat}/{old}/"
                for rel in [r for r in pics if r.startswith(prefix)]:
                    pics[f"{cat}/{new}/" + rel[len(prefix):]] = pics.pop(rel)
        for v in pics.values():
            ids = content.also_ids(v.get("also", ""))
            if old in ids:
                v["also"] = ";".join(new if i == old else i for i in ids)
        content.write_picture_settings(self.root, pics)
        words[new] = words.pop(old, {})
        return new

    def upload_new(self, category: str, data: bytes) -> str:
        """A photo that becomes a new word of its own, without names for now."""
        with self.lock:
            wid = self.save_word({"category": category, "names": {}})["id"]
            cat = content.make_id(category) or "things"
            try:
                return self.upload(f"{cat}/{wid}", data)
            except Exception:
                (self.root / cat / wid).rmdir()
                langs, words = content.read_words(self.root)
                words.pop(wid, None)
                content.write_words(self.root, langs, words)
                raise

    def save_category(self, name: str):
        cat = content.make_id(name)
        if not cat:
            raise ValueError("no name")
        with self.lock:
            (self.root / cat).mkdir(exist_ok=True)
            self.touch()

    def _archive_away(self, folder: Path, what: str):
        """An emptied word or category folder goes: removed, or (if something is left in it, like
        a recording) moved to the archive. Logged in removed.log like a removed picture."""
        archive = config.ARCHIVE / "removed"
        rel = folder.relative_to(self.root)
        if any(folder.iterdir()):
            dest = archive / rel
            if dest.exists():
                dest = dest.with_name(f"{dest.name} {time.strftime('%Y%m%d-%H%M%S')}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(dest))
        else:
            folder.rmdir()
        archive.mkdir(parents=True, exist_ok=True)
        with open(archive / "removed.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{rel}/ ({what})\n")

    def remove_word(self, word: str):
        """Removes a word that has no pictures left: its folder and its row in words.csv."""
        with self.lock:
            folder = self._folder(word)
            if content.images_in(folder):
                raise ValueError("it still has pictures")
            wid = folder.name
            pics = content.read_picture_settings(self.root)
            users = [rel for rel, v in pics.items() if wid in content.also_ids(v.get("also", ""))]
            if users:
                raise ValueError(f"{len(users)} photo(s) filed under other words also show it "
                                 "(Also shows): take it off them first")
            self._archive_away(folder, "empty word")
            if not any(w == wid for _, w, _ in content.word_folders(self.root)):
                langs, words = content.read_words(self.root)
                if words.pop(wid, None) is not None:
                    content.write_words(self.root, langs, words)
            self.touch()

    def remove_category(self, name: str):
        """Removes a category that has no words left."""
        with self.lock:
            folder = self.picture_path(name)
            if not folder.is_dir() or folder.parent != self.root.resolve() or folder.name.startswith("."):
                raise ValueError("no such category")
            if any(not p.name.startswith(".") for p in folder.iterdir()):
                raise ValueError("it still has words or pictures in it")
            self._archive_away(folder, "empty category")
            self.touch()

    def next_name(self, folder: Path) -> Path:
        """The number after the highest in the folder. Gaps (moved or removed pictures) are not
        filled, so a file name never comes to mean a different picture while the page is open."""
        nums = [int(p.stem) for p in folder.iterdir() if p.stem.isdigit()]
        nums += [int(p.stem) for p in (folder / ".sources").glob("*.json") if p.stem.isdigit()]
        return folder / f"{max(nums, default=0) + 1}.jpg"

    @staticmethod
    def version(path: Path) -> str:
        """Changes whenever the file at this path is a different one (or was changed)."""
        st = path.stat()
        return f"{st.st_mtime_ns:x}-{st.st_size:x}-{st.st_ino:x}"

    def check(self, rel: str, v) -> Path:
        """The picture the page means: refused if the file at that path isn't the one the page showed."""
        img = self.picture_path(rel)
        if not img.is_file():
            raise ValueError("that picture isn't there any more: the page reloads")
        if v and self.version(img) != v:
            raise ValueError("that file has changed since the page loaded: the page reloads, try again")
        return img

    INBOX = ".inbox"          # imported photos waiting to be sorted (the app doesn't look in dot folders)

    def upload_inbox(self, data: bytes) -> str:
        """An imported photo, waiting on the page's "To sort" list for a category and a name."""
        return self._save_image(self.root / self.INBOX, data)

    def inbox(self) -> list:
        folder = self.root / self.INBOX
        return [content.nfc(str(f.relative_to(self.root))) for f in content.images_in(folder)] \
            if folder.is_dir() else []

    def file_inbox(self, rel: str, category: str = "", names: dict = None, word: str = "") -> dict:
        """Sorts an imported photo: into an existing word ("category/word id"), or as a new word
        with these names in a category (made if it's new)."""
        img = self.picture_path(rel)
        if img.parent != (self.root / self.INBOX).resolve() or not img.is_file():
            raise ValueError("that photo has been sorted already: the page reloads")
        if word:
            return {"path": self.move(rel, word)}
        names = {c: str(v) for c, v in (names or {}).items() if str(v).strip()}
        if not names:
            raise ValueError("type a name in at least one language (or pick a word it's a photo of)")
        if not content.make_id(category):
            raise ValueError("choose a category")
        cat = content.make_id(category)
        with self.lock:
            found = self._same_word(cat, names)     # named like a word already there: file it with that
            if found:
                cat, wid = found
            else:
                wid = self.save_word({"category": category, "names": names})["id"]
            path = self.move(rel, f"{cat}/{wid}")
        return {"path": path, "id": wid, "category": cat}

    def _same_word(self, cat: str, names: dict):
        """(category, word id) of the word with these names (every name typed is the same, ignoring
        case; at least one), or None: in this category if there is one, else in any other. So a
        second photo named "fish" joins the first one, even if a different category was picked,
        instead of becoming a word "fish-2" of its own."""
        plain = lambda v: re.sub(r"^(en|ett|der|die|das)\s+", "", content._clean(content.shown(v)).casefold())   # "en fisk" = "fisk"
        typed = {c: plain(v) for c, v in names.items() if c in LANGS}
        typed = {c: v for c, v in typed.items() if v}
        if not typed:
            return None
        _, words = content.read_words(self.root)
        same = [(c, wid) for c, wid, _ in content.word_folders(self.root)
                if all(plain(words.get(wid, {}).get(k, "")) == v for k, v in typed.items())]
        return next((m for m in same if m[0] == cat), same[0] if same else None)

    # ---- photos from Wikimedia Commons ----

    @staticmethod
    def _kind(meta: Path):
        """What a photo's .sources file says: "private" (from a pasted link), True (free license), False (none)."""
        if not meta.is_file():
            return False
        try:
            return "private" if json.loads(meta.read_text()).get("private") else True
        except (OSError, ValueError):
            return True

    def source(self, rel: str) -> dict:
        """Who made a picture and its license, for the photo panel: from .sources/<n>.json, or the
        OpenMoji license for a drawing; {} for your own photo."""
        img = self.picture_path(rel)
        meta = img.parent / ".sources" / (img.stem + ".json")
        if meta.is_file():
            m = json.loads(meta.read_text())
            lic = m.get("license", "")
            return {"title": m.get("title", "").removeprefix("File:"), "page": m.get("page", ""),
                    "author": m.get("author", ""), "license": lic, "license_url": commons.license_url(lic) or "",
                    "private": bool(m.get("private")), "via": "Openverse" if m.get("openverse") else ""}
        if img.suffix.lower() == ".png":
            return {"title": "OpenMoji", "page": "https://openmoji.org", "author": "OpenMoji",
                    "license": "CC BY-SA 4.0", "license_url": commons.license_url("CC BY-SA 4.0")}
        return {}

    def commons_have(self) -> dict:
        """Commons file name -> where that photo is here (pictures, and those waiting to be sorted)."""
        have = {}
        for meta in self.root.glob("**/.sources/*.json"):
            try:
                m = json.loads(meta.read_text())
            except (OSError, ValueError):
                continue
            img = meta.parent.parent / (meta.stem + ".jpg")
            if not img.is_file():
                continue
            where = content.nfc(str(img.relative_to(self.root)))
            for key in (m.get("title"), m.get("openverse") and "openverse:" + m["openverse"],
                        m.get("private") and m.get("thumb") and "link:" + m["thumb"]):
                if key:
                    have[key] = where
        return have

    def commons_search(self, query: str, quality: bool, offset: int, where: str = "commons") -> dict:
        query = " ".join(query.split())[:100]
        if not query:
            raise ValueError("type what to look for")
        if where == "openverse":
            try:
                found, more = openverse.search(query, openverse.PAGE, max(1, offset))
            except OSError as e:
                raise ValueError(f"couldn't reach Openverse ({e})")
            have = self.commons_have()
            for r in found:
                r["have"] = have.get(r["title"], "")
            return {"results": found, "more": more, "quality": False}
        try:
            found, more = commons.search(query, 24, quality, offset)
            if quality and not found and not offset:          # nothing among the best: look at all
                quality = False
                found, more = commons.search(query, 24, False, 0)
        except OSError as e:
            raise ValueError(f"couldn't reach Wikimedia Commons ({e})")
        have = self.commons_have()
        for r in found:
            r["have"] = have.get(r["title"], "")
        return {"results": found, "more": more, "quality": quality}

    def commons_add(self, title: str, word: str = "") -> str:
        """Fetches the photo (at most 1280 px) into a word ("category/word id"), or to "To sort",
        with its source and license next to it."""
        have = self.commons_have().get(title)
        if have:
            raise ValueError(f"that photo is here already: {have}")
        if title.startswith("openverse:"):                  # from Openverse (Flickr, museums…)
            try:
                r = openverse.details(title.removeprefix("openverse:"))
            except OSError as e:
                raise ValueError(f"couldn't reach Openverse ({e})")
            try:
                data = commons.get(r["url"])
            except OSError as e:
                raise ValueError(f"couldn't fetch it from {r['provider'] or 'its website'} ({e})")
            return self._save_with_source(word, data, openverse.source_record(r))
        try:
            r = commons.details(title)
            data = commons.get(r["thumb"])
        except OSError as e:
            raise ValueError(f"couldn't reach Wikimedia Commons ({e})")
        return self._save_with_source(word, data, commons.source_record(r))

    def link_preview(self, url: str) -> dict:
        """What a pasted link would add, small, to look at before adding (kept for link_add, so the
        picture isn't fetched twice)."""
        import base64
        import cv2
        import numpy as np
        data, record = weblink.fetch(url)
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError("that isn't a picture the laptop can read (try another size or format)")
        img = on_white(img)
        h, w = img.shape[:2]
        f = 640 / max(h, w)
        small = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA) if f < 1 else img
        ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 82])
        self.link_cache = (url, data, record)
        have = self.commons_have().get("link:" + record["thumb"]) if record["thumb"] else None
        return {"image": "data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode(),
                "width": w, "height": h, "from": record["author"] or "a pasted picture",
                "title": record["title"], "have": have or ""}

    def link_add(self, url: str, word: str = "") -> str:
        """A picture from a pasted link: kept private (never copied to GitHub), the link kept with it."""
        cached = getattr(self, "link_cache", None)
        data, record = cached[1:] if cached and cached[0] == url else weblink.fetch(url)
        self.link_cache = None
        have = self.commons_have().get("link:" + record["thumb"]) if record["thumb"] else None
        if have:
            raise ValueError(f"that picture is here already: {have}")
        return self._save_with_source(word, data, record)

    def _save_with_source(self, word: str, data: bytes, record: dict) -> str:
        with self.lock:
            folder = self._folder(word) if word else self.root / self.INBOX
            rel = self._save_image(folder, data)
            img = self.root / rel
            (img.parent / ".sources").mkdir(exist_ok=True)
            (img.parent / ".sources" / (img.stem + ".json")).write_text(
                json.dumps(record, ensure_ascii=False, indent=1))
        return rel

    def upload(self, word: str, data: bytes) -> str:
        return self._save_image(self._folder(word), data)

    def _save_image(self, folder: Path, data: bytes) -> str:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError("not a picture the laptop can read (try JPEG)")
        img = on_white(img)
        h, w = img.shape[:2]
        f = MAX_SIDE / max(h, w)
        if f < 1:
            img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
        with self.lock:
            folder.mkdir(exist_ok=True)
            dest = self.next_name(folder)
            cv2.imwrite(str(dest), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
            self.touch()
        return content.nfc(str(dest.relative_to(self.root)))

    def remove(self, rel: str):
        with self.lock:
            img = self.picture_path(rel)
            if not img.is_file():
                raise ValueError("no such picture")
            if remove.remove_picture(SimpleNamespace(image=img), self.root) is None:
                raise ValueError("could not remove it")
            pics = content.read_picture_settings(self.root)
            if pics.pop(rel, None) is not None:
                content.write_picture_settings(self.root, pics)
            self._drop_if_empty_new(img.parent)
            self.touch()

    def move(self, rel: str, word: str) -> str:
        with self.lock:
            img = self.picture_path(rel)
            dest = self.next_name(self._folder(word)).with_suffix(img.suffix.lower())
            meta = img.parent / ".sources" / (img.stem + ".json")
            shutil.move(img, dest)
            if meta.exists():
                (dest.parent / ".sources").mkdir(exist_ok=True)
                shutil.move(meta, dest.parent / ".sources" / (dest.stem + ".json"))
            new = content.nfc(str(dest.relative_to(self.root)))
            pics = content.read_picture_settings(self.root)
            if rel in pics:
                pics[new] = pics.pop(rel)
                content.write_picture_settings(self.root, pics)
            self._drop_if_empty_new(img.parent)
            self.touch()
        return new

    def move_word(self, word: str, category: str) -> str:
        """Moves a word ("category/word id") with all its photos and recordings to another
        category (made if it's new). Its id stays, so "also shows" and the word list still fit."""
        cat = content.make_id(category)
        if not cat:
            raise ValueError("choose a category")
        with self.lock:
            src = self._folder(word)
            old_cat, wid = src.parent.name, src.name
            if cat == old_cat:
                return f"{cat}/{wid}"
            dest = self.root / cat / wid
            if dest.exists():
                raise ValueError(f"{cat} already has a word folder called {wid}")
            dest.parent.mkdir(exist_ok=True)
            shutil.move(src, dest)
            pics = content.read_picture_settings(self.root)
            prefix = f"{old_cat}/{wid}/"
            moved = [r for r in pics if r.startswith(prefix)]
            for rel in moved:
                pics[f"{cat}/{wid}/" + rel[len(prefix):]] = pics.pop(rel)
            if moved:
                content.write_picture_settings(self.root, pics)
            self.touch()
        return f"{cat}/{wid}"

    def _drop_if_empty_new(self, folder: Path):
        """A new photo was filed under an existing word: its empty new-N word goes."""
        if not self.UNNAMED.match(folder.name) or content.images_in(folder):
            return
        langs, words = content.read_words(self.root)
        if any(words.get(folder.name, {}).values()):
            return
        shutil.rmtree(folder / ".sources", ignore_errors=True)
        try:
            folder.rmdir()
        except OSError:
            return                                 # something else in it (a recording): keep it
        words.pop(folder.name, None)
        content.write_words(self.root, langs, words)

    def set_colour(self, rel: str, colour: str):
        if colour and colour not in COLOURS:
            raise ValueError("unknown colour")
        with self.lock:
            self.picture_path(rel)
            pics = content.read_picture_settings(self.root)
            pics.setdefault(rel, {})["colour"] = colour
            content.write_picture_settings(self.root, pics)
            self.touch()

    def set_hidden(self, rel: str, hidden: bool):
        with self.lock:
            if not self.picture_path(rel).is_file():
                raise ValueError("no such picture")
            content.set_hidden(self.root, rel, hidden)
            self.touch()

    def set_also(self, rel: str, ids: list) -> list:
        """Other words this picture shows (dad holding Arthuri in front of a train: "train")."""
        with self.lock:
            img = self.picture_path(rel)
            if not img.is_file():
                raise ValueError("no such picture")
            _, words = content.read_words(self.root)
            own = img.parent.name
            clean = []
            for w in ids:
                w = content.nfc(str(w).strip())
                if w not in words:
                    raise ValueError(f"no such word: {w}")
                if w != own and w not in clean:
                    clean.append(w)
            pics = content.read_picture_settings(self.root)
            pics.setdefault(rel, {})["also"] = ";".join(clean)
            content.write_picture_settings(self.root, pics)
            self.touch()
        return clean

    def save_settings(self, data: dict) -> dict:
        with self.lock:
            out = settings.save({**settings.load(), **data})     # keeps what the page didn't send
            self.touch()
        return out

    def words_csv(self) -> bytes:
        return (self.root / content.WORDS_FILE).read_bytes() if (self.root / content.WORDS_FILE).exists() else b"word\n"

    def replace_words_csv(self, data: bytes):
        text = data.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text)))
        if not rows or rows[0][0].strip().lower() != "word":
            raise ValueError('the first column must be called "word"')
        with self.lock:
            old = self.root / content.WORDS_FILE
            if old.exists():
                shutil.copy2(old, self.root / ".words.csv.before-upload")
            (self.root / (content.WORDS_FILE + ".tmp")).write_text(text, encoding="utf-8")
            (self.root / (content.WORDS_FILE + ".tmp")).replace(old)
            self.touch()


class Handler(BaseHTTPRequestHandler):
    admin: Admin = None
    server_version = "ArthuriOS"

    def log_message(self, fmt, *args):          # keep app.log quiet
        pass

    # ---------- helpers ----------

    def send(self, code=200, body=b"", ctype="application/json", headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        # Pictures and sounds may be kept a while; the page itself always fresh (after updates).
        cacheable = ctype.startswith(("image/", "audio/"))
        self.send_header("Cache-Control", "private, max-age=300" if cacheable else "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    secure = False                           # True in the HTTPS server's handler

    @property
    def cookie_name(self) -> str:
        # Its own name on HTTPS: a "Secure" cookie there would replace the plain one.
        return "arthurios_admin_s" if self.secure else "arthurios_admin"

    def authed(self) -> bool:
        c = SimpleCookie(self.headers.get("Cookie", ""))
        tok = c.get(self.cookie_name)
        if tok is not None and self.admin.token_ok(tok.value):
            self.admin.logged_in = True      # still logged in from before: the laptop hides the QR code
            return True
        return False

    def body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise ValueError("too big")
        return self.rfile.read(n)

    def json_body(self) -> dict:
        return json.loads(self.body() or b"{}")

    def login_cookie(self, token):
        return {"Set-Cookie": f"{self.cookie_name}={token}; HttpOnly; SameSite=Lax; Path=/; "
                              f"Max-Age={30 * 24 * 3600}" + ("; Secure" if self.secure else "")}

    # ---------- requests ----------

    def do_GET(self):
        self.admin.last_used = time.monotonic()
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        path = url.path
        try:
            if path == "/" and "code" in q:                    # from the QR code
                token = self.admin.login(q["code"])
                headers = {"Location": "/"}
                if token:
                    headers.update(self.login_cookie(token))
                return self.send(303, b"", "text/plain", headers)
            if path in ("/", "/index.html"):
                return self.send(200, (PAGE_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/admin.js":
                return self.send(200, (PAGE_DIR / "admin.js").read_bytes(), "text/javascript; charset=utf-8")
            if path == "/record.js":
                return self.send(200, (PAGE_DIR / "record.js").read_bytes(), "text/javascript; charset=utf-8")
            if path == "/i18n.js":
                return self.send(200, (PAGE_DIR / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
            m = re.fullmatch(r"/lang/([a-z]{2})\.json", path)
            if m and (PAGE_DIR / "lang" / f"{m[1]}.json").is_file():   # the page in other languages
                return self.send(200, (PAGE_DIR / "lang" / f"{m[1]}.json").read_bytes(), "application/json; charset=utf-8")
            if path == "/record.html":
                return self.send(200, (PAGE_DIR / "record.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/handoff" and self.secure:            # from the HTTP page: log in here too
                got = self.admin.use_handoff(q.get("t", ""))
                if not got:
                    return self.send(403, "That link has run out: go back and press Record again.", "text/plain")
                token, then = got
                return self.send(303, b"", "text/plain", {"Location": then, **self.login_cookie(token)})
            if not self.authed():
                return self.send(401, {"error": "login"})
            if path == "/api/state":
                return self.send(200, self.admin.state())
            if path == "/api/recent":
                return self.send(200, self.admin.recent_list())
            if path == "/img" and q.get("removed"):
                return self.send(200, self.admin.removed_thumbnail(q["p"], min(1280, int(q.get("w", 240)))), "image/jpeg")
            if path == "/img":
                return self.send(200, self.admin.thumbnail(q["p"], min(1280, int(q.get("w", 240)))), "image/jpeg")
            if path == "/api/say":
                return self.send(200, self.admin.speech(q.get("lang", ""), q.get("text", "")), "audio/wav")
            if path == "/api/handoff":
                return self.send(200, {"url": self.admin.handoff(q.get("then", "/"))})
            if path == "/rec":
                f = self.admin.recording(q.get("word", ""), q.get("lang", ""))
                return self.send(200, f.read_bytes(), RECORDING_TYPES[f.suffix])
            if path == "/gamerec":
                f = self.admin.game_recording(q.get("game", ""), q.get("lang", ""), q.get("line", ""),
                                              q.get("name", ""))
                return self.send(200, f.read_bytes(), RECORDING_TYPES[f.suffix])
            if path == "/api/voice-sample":
                f = self.admin.voice_sample(q.get("lang", ""), q.get("voice", ""), q.get("speed", 1))
                return self.send(200, f.read_bytes(), "audio/wav")
            if path == "/api/source":
                return self.send(200, self.admin.source(q.get("p", "")))
            if path == "/api/commons/search":
                return self.send(200, self.admin.commons_search(q.get("q", ""), q.get("quality", "1") == "1",
                                                                int(q.get("offset", 0) or 0), q.get("where", "commons")))
            if path == "/api/voices/available":
                L = LANGS[q["lang"]]
                return self.send(200, voices.available(L.voice_locales or [L.voice.split("-")[0]]))
            if path == "/shot" and q.get("w") and not q.get("dl"):
                return self.send(200, self.admin.shot_thumbnail(q.get("n", ""), min(1280, int(q["w"]))), "image/jpeg")
            if path == "/shot":
                f = screenshots.path(q.get("n", ""))
                headers = {"Content-Disposition": f'attachment; filename="{f.name}"'} if q.get("dl") else None
                return self.send(200, f.read_bytes(), "image/png", headers)
            if path == "/words.csv":
                return self.send(200, self.admin.words_csv(), "text/csv; charset=utf-8",
                                 {"Content-Disposition": 'attachment; filename="words.csv"'})
            return self.send(404, {"error": "not found"})
        except (ValueError, KeyError, OSError) as e:
            return self.send(400, {"error": str(e)})

    def do_POST(self):
        self.admin.last_used = time.monotonic()
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        path = url.path
        a = self.admin
        try:
            if path == "/api/login":
                token = a.login(str(self.json_body().get("code", "")).strip())
                if not token:
                    return self.send(403, {"error": "wrong code"})
                return self.send(200, {"ok": True}, headers=self.login_cookie(token))
            if not self.authed():
                return self.send(401, {"error": "login"})
            if path == "/api/upload":
                if q.get("inbox"):
                    return self.send(200, {"path": a.upload_inbox(self.body())})
                if "category" in q:
                    return self.send(200, {"path": a.upload_new(q["category"], self.body())})
                return self.send(200, {"path": a.upload(q["word"], self.body())})
            if path == "/api/recording":
                return self.send(200, a.save_recording(q.get("word", ""), q.get("lang", ""),
                                                       q.get("ext", "wav"), self.body()))
            if path == "/api/game-recording":
                return self.send(200, a.save_game_recording(q.get("game", ""), q.get("lang", ""),
                                                            q.get("line", ""), q.get("ext", "wav"), self.body()))
            if path == "/api/words.csv":
                a.replace_words_csv(self.body())
                return self.send(200, {"ok": True})
            d = self.json_body()
            if path == "/api/word":
                return self.send(200, a.save_word(d))
            if path == "/api/inbox/file":
                return self.send(200, a.file_inbox(str(d.get("path", "")), str(d.get("category", "")),
                                                   d.get("names") or {}, str(d.get("word", ""))))
            if path == "/api/category":
                a.save_category(d.get("name", ""))
                return self.send(200, {"ok": True})
            if path == "/api/word/move":
                return self.send(200, {"word": a.move_word(str(d.get("word", "")), str(d.get("category", "")))})
            if path == "/api/word/remove":
                a.remove_word(str(d.get("word", "")))
                return self.send(200, {"ok": True})
            if path == "/api/category/remove":
                a.remove_category(str(d.get("name", "")))
                return self.send(200, {"ok": True})
            if path == "/api/link/preview":
                return self.send(200, a.link_preview(str(d.get("url", ""))[:200000]))
            if path == "/api/link/add":
                return self.send(200, {"path": a.link_add(str(d.get("url", ""))[:200000], str(d.get("word", "")))})
            if path == "/api/commons/add":
                return self.send(200, {"path": a.commons_add(str(d.get("title", "")), str(d.get("word", "")))})
            if path == "/api/restore":
                return self.send(200, {"path": a.restore(str(d.get("path", "")), str(d.get("word", "")))})
            if path == "/api/remove":
                a.check(d["path"], d.get("v"))
                a.remove(d["path"])
                return self.send(200, {"ok": True})
            if path == "/api/move":
                a.check(d["path"], d.get("v"))
                return self.send(200, {"path": a.move(d["path"], d["word"])})
            if path == "/api/recording/remove":
                a.remove_recording(str(d.get("word", "")), str(d.get("lang", "")))
                return self.send(200, {"ok": True})
            if path == "/api/game-option":
                return self.send(200, a.set_game_option(str(d.get("game", "")), str(d.get("name", "")),
                                                        d.get("value")))
            if path == "/api/game-line-off":
                return self.send(200, a.set_game_line_off(str(d.get("game", "")), str(d.get("lang", "")),
                                                          str(d.get("line", "")), str(d.get("id", "")),
                                                          d.get("off") is True))
            if path == "/api/game-lines":
                texts = d.get("texts")
                if not isinstance(texts, list):
                    raise ValueError("texts must be a list")
                return self.send(200, a.set_game_texts(str(d.get("game", "")), str(d.get("lang", "")),
                                                       str(d.get("line", "")), texts))
            if path == "/api/game-recording/remove":
                a.remove_game_recording(str(d.get("game", "")), str(d.get("lang", "")),
                                        str(d.get("line", "")), str(d.get("name", "")))
                return self.send(200, {"ok": True})
            if path == "/api/game-recording/play":           # on the laptop
                a.to_play.put(a.game_recording(str(d.get("game", "")), str(d.get("lang", "")),
                                               str(d.get("line", "")), str(d.get("name", ""))))
                return self.send(200, {"ok": True})
            if path == "/api/voice-sample":
                f = a.voice_sample(str(d.get("lang", "")), str(d.get("voice", "")), d.get("speed", 1))
                a.to_play.put(f)
                return self.send(200, {"ok": True})
            if path == "/api/voice":
                return self.send(200, a.set_voice(str(d.get("lang", "")), str(d.get("voice", "")),
                                                  d.get("speed", 1)))
            if path == "/api/voice/install":
                voices.start_download(str(d.get("name", "")))
                return self.send(200, {"ok": True})
            if path == "/api/show":
                a.picture_path(d["path"])
                a.to_show.put((content.nfc(d["path"]), str(d.get("word", ""))))
                return self.send(200, {"ok": True})
            if path == "/api/hidden":
                a.check(d["path"], d.get("v"))
                a.set_hidden(d["path"], bool(d.get("hidden")))
                return self.send(200, {"ok": True})
            if path == "/api/also":
                return self.send(200, {"also": a.set_also(d["path"], list(d.get("words") or []))})
            if path == "/api/language":                   # the language picker in the top bar
                code = str(d.get("code", ""))
                if code not in LANGS:
                    raise ValueError("unknown language")
                a.to_lang.put(code)
                a.lang_now = code
                return self.send(200, {"ok": True})
            if path == "/api/power":                      # Restart / Shut down on Settings
                action = d.get("action")
                if action not in ("reboot", "poweroff"):
                    raise ValueError("unknown action")
                a.want_power = action
                return self.send(200, {"ok": True})
            if path == "/api/screenshot":
                a.want_screenshot.set()
                return self.send(200, {"ok": True})
            if path == "/api/screenshot/remove":
                screenshots.remove(str(d.get("name", "")))
                return self.send(200, {"ok": True})
            if path == "/api/colour":
                a.set_colour(d["path"], d.get("colour", ""))
                return self.send(200, {"ok": True})
            if path == "/api/say":
                a.say_on_laptop(str(d.get("lang", "")), str(d.get("text", "")))
                return self.send(200, {"ok": True})
            if path == "/api/settings":
                return self.send(200, a.save_settings(d))
            if path == "/api/translate":
                lang = str(d.get("lang", ""))
                if lang not in LANGS:
                    raise ValueError("unknown language")
                return self.send(200, {"choices": dictionary.translate(lang, str(d.get("text", ""))[:80], tuple(LANGS))})
            if path == "/api/done":
                a.done = True
                return self.send(200, {"ok": True, "changed": a.changed})
            return self.send(404, {"error": "not found"})
        except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
            return self.send(400, {"error": str(e)})
