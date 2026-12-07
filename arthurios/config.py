"""Settings. Each can be overridden with an environment variable (handy for testing)."""

import os
from pathlib import Path


def _path(var: str, default: str) -> Path:
    return Path(os.environ.get(var, default))


# The pictures (base pictures + the family's own). Readable by the child, writable by the parent.
PICTURES = _path("ARTHURIOS_PICTURES", "/srv/arthurios/pictures")

# Settings the grown-ups' page can change (languages, games, maximum volume): see settings.py.
SETTINGS = _path("ARTHURIOS_SETTINGS", "/srv/arthurios/settings.json")

# The grown-ups' page (Ctrl+Shift+Insert): its port, and a folder the app watches for a
# request to switch it on from elsewhere (tools/admin-on.sh), where it also writes the address.
ADMIN_PORT = int(os.environ.get("ARTHURIOS_ADMIN_PORT", "8080"))
# The same page over HTTPS (a certificate the laptop makes itself), only for recording with the
# phone's microphone: browsers allow the microphone on secure pages only.
ADMIN_TLS_PORT = int(os.environ.get("ARTHURIOS_ADMIN_TLS_PORT", "8443"))
ADMIN_DIR = _path("ARTHURIOS_ADMIN_DIR", "/var/cache/arthurios/admin")
ADMIN_IDLE_MINUTES = 60

# Own recordings for the games (Games tab on the grown-ups' page): <game>/<lang>/<line>-<n>.wav
GAME_SOUNDS = _path("ARTHURIOS_GAME_SOUNDS", "/srv/arthurios/sounds")

# Add-on games (docs/making-a-game.md): one .py file or folder each. Only the owner may write
# here; files the child's account could change are not loaded (games/__init__.py).
GAMES_DIR = _path("ARTHURIOS_GAMES", "/srv/arthurios/games")

# Where removed pictures go (Ctrl+Shift+Delete in the app), so nothing is lost by mistake.
ARCHIVE = _path("ARTHURIOS_ARCHIVE", "/srv/arthurios/archive")

# Saved speech files, so text-to-speech only has to run once per phrase.
TTS_CACHE = _path("ARTHURIOS_SPEECH_CACHE", "/var/cache/arthurios/speech")

# The Piper voices (each language file names its voice and speed; the page can change them).
VOICES = _path("ARTHURIOS_VOICES", "/opt/arthurios/voices")

# Picture folders not used for counting (three grannies would be odd).
NUMBER_EXCLUDE = {"family", "familj", "familjen", "perhe"}

# Where the last chosen language is saved.
STATE_DIR = _path("ARTHURIOS_STATE", os.path.expanduser("~/.config/arthurios"))

# Volume keys: step size and the highest allowed volume (1.0 = 100 %).
VOLUME_STEP = 0.05
VOLUME_MAX = float(os.environ.get("ARTHURIOS_MAX_VOLUME", "1.0"))

# How long the door (log out) and the globe (language) must be held, in seconds.
DOOR_HOLD_SECONDS = 3.0

# Screenshots (Print Screen in the app, or "Take a screenshot" on the grown-ups' page).
# They can show the camera picture, so they stay on this laptop: see the README.
SCREENSHOTS = _path("ARTHURIOS_SCREENSHOTS", "/srv/arthurios/screenshots")
SCREENSHOTS_KEEP = 200      # the oldest are deleted beyond this many
