"""Inställningar. Alla kan ändras med miljövariabler (bra för test)."""

import os
from pathlib import Path


def _path(var: str, default: str) -> Path:
    return Path(os.environ.get(var, default))


# Bilderna (startbilder + egna). Läsbar för arthuri, skrivbar för one.
PICTURES = _path("ARTHURIOS_BILDER", "/srv/arthurios/bilder")

# Sparade röstfiler, så att talsyntesen bara behöver köras en gång per fras.
TTS_CACHE = _path("ARTHURIOS_LJUDCACHE", "/var/cache/arthurios/tal")

# Rösterna (Piper): svenska Alma och finska Harri, lite långsammare än normalt.
VOICES = _path("ARTHURIOS_ROSTER", "/opt/arthurios/voices")
SPEED = float(os.environ.get("ARTHURIOS_TAKT", "1.4"))   # högre = långsammare

# Bildmappar som inte används till siffrorna (tre mormödrar blir konstigt).
NUMBER_EXCLUDE = {"familj", "familjen", "perhe"}

# Här sparas vilket språk som valdes senast.
STATE_DIR = _path("ARTHURIOS_TILLSTAND", os.path.expanduser("~/.config/arthurios"))

# Volymknapparna (Fn-tangenterna): steg och högsta tillåtna volym (1.0 = 100 %).
VOLUME_STEP = 0.05
VOLUME_MAX = float(os.environ.get("ARTHURIOS_MAXVOLYM", "1.0"))

# Så länge dörren måste hållas in för att logga ut (sekunder).
DOOR_HOLD_SECONDS = 3.0
