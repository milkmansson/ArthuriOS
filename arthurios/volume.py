"""Volume keys. In the kiosk session there is no GNOME to handle them, so the app
does it itself through PipeWire (wpctl)."""

import re
import subprocess

from . import config

SINK = "@DEFAULT_AUDIO_SINK@"

# SDL scancodes for the volume keys (pygame has no constants for them).
SC_MUTE = {127, 262}
SC_UP = {128}
SC_DOWN = {129}


def _wpctl(*args) -> str:
    try:
        return subprocess.run(["wpctl", *args], capture_output=True, text=True,
                              timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def get():
    """(volume 0.0-1.0, muted?) or None if it could not be read."""
    out = _wpctl("get-volume", SINK)
    m = re.search(r"Volume:\s*([\d.]+)", out)
    if not m:
        return None
    return float(m.group(1)), "MUTED" in out


def handle_scancode(sc):
    """Act on a volume key. Returns True if it was one."""
    if sc in SC_UP:
        _wpctl("set-mute", SINK, "0")
        _wpctl("set-volume", "-l", str(config.VOLUME_MAX), SINK,
               f"{config.VOLUME_STEP:.2f}+")
    elif sc in SC_DOWN:
        _wpctl("set-volume", SINK, f"{config.VOLUME_STEP:.2f}-")
    elif sc in SC_MUTE:
        _wpctl("set-mute", SINK, "toggle")
    else:
        return False
    return True


def clamp_to_max():
    """Lower the volume if it is above the cap (e.g. set earlier in GNOME)."""
    v = get()
    if v and v[0] > config.VOLUME_MAX:
        _wpctl("set-volume", SINK, str(config.VOLUME_MAX))
