"""Screen brightness keys. In the kiosk session there is no GNOME to handle them, so the
app does it itself. logind lets the logged-in user change the backlight without root
(Session.SetBrightness via busctl)."""

import os
import subprocess
from pathlib import Path

# SDL scancodes for the brightness keys (pygame has no constants for them).
SC_DOWN = {275}
SC_UP = {276}
STEP = 0.10
MIN = 0.05          # never a completely black screen


def _device():
    for d in sorted(Path("/sys/class/backlight").glob("*")):
        return d
    return None


def get():
    """Brightness 0.0-1.0, or None."""
    d = _device()
    try:
        return int((d / "brightness").read_text()) / int((d / "max_brightness").read_text())
    except (TypeError, OSError, ValueError, ZeroDivisionError):
        return None


def _set(frac):
    d = _device()
    if d is None:
        return
    top = int((d / "max_brightness").read_text())
    value = int(round(max(MIN, min(1.0, frac)) * top))
    sid = os.environ.get("XDG_SESSION_ID")
    path = "/org/freedesktop/login1/session/" + (
        "".join(c if c.isalpha() else f"_{ord(c):x}" for c in sid) if sid else "auto")
    try:
        subprocess.run(["busctl", "call", "org.freedesktop.login1", path,
                        "org.freedesktop.login1.Session", "SetBrightness", "ssu",
                        "backlight", d.name, str(value)], capture_output=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        pass


def set_level(frac):
    """Sets the brightness (0.0-1.0; never below MIN)."""
    _set(frac)


def handle_scancode(sc):
    """Act on a brightness key. Returns True if it was one."""
    if sc not in SC_UP and sc not in SC_DOWN:
        return False
    cur = get()
    if cur is not None:
        _set(cur + (STEP if sc in SC_UP else -STEP))
    return True
