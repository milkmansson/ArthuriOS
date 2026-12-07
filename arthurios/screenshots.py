"""Screenshots: Print Screen in the app, or "Take a screenshot" on the grown-ups' page.

Saved as PNG files in config.SCREENSHOTS (/srv/arthurios/screenshots). Only the newest
config.SCREENSHOTS_KEEP are kept. A screenshot of a camera game shows the camera picture, so
these files never leave the laptop unless a grown-up downloads them from the page.
"""

import os
import re
import sys
import time
from pathlib import Path

from . import config

NAME = re.compile(r"^screenshot-\d{8}-\d{6}(-\d+)?\.png$")


def folder() -> Path:
    return config.SCREENSHOTS


def save(surface) -> Path | None:
    """Saves what is on the screen now. Returns the file, or None when it could not."""
    import pygame
    try:
        d = folder()
        d.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        f = d / f"screenshot-{stamp}.png"
        n = 1
        while f.exists():
            n += 1
            f = d / f"screenshot-{stamp}-{n}.png"
        tmp = f.with_suffix(".tmp.png")
        pygame.image.save(surface, str(tmp))
        os.chmod(tmp, 0o640)
        tmp.replace(f)
        for old in listing()[config.SCREENSHOTS_KEEP:]:
            (d / old["name"]).unlink(missing_ok=True)
        print("Screenshot saved:", f, file=sys.stderr)
        return f
    except (OSError, pygame.error) as e:
        print("Screenshot failed:", e, file=sys.stderr)
        return None


def listing() -> list[dict]:
    """Newest first: [{"name", "size", "time"}]."""
    d = folder()
    out = []
    try:
        for f in d.iterdir():
            if NAME.match(f.name) and f.is_file():
                st = f.stat()
                out.append({"name": f.name, "size": st.st_size, "time": int(st.st_mtime)})
    except OSError:              # no folder yet, or not ours to read
        return []
    return sorted(out, key=lambda x: (x["time"], x["name"]), reverse=True)


def path(name: str) -> Path:
    if not NAME.match(name or ""):
        raise ValueError("not a screenshot")
    f = folder() / name
    if not f.is_file():
        raise ValueError("no such screenshot")
    return f


def remove(name: str):
    path(name).unlink()
