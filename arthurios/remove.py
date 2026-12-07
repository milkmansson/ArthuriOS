"""Removing a picture from inside the app (for grown-ups vetting the pictures).

Ctrl+Shift+Delete while a picture is on screen asks "Remove this picture?"; Enter says yes.
Nothing is deleted: the picture and its source details are moved to
<archive>/removed/<category>/<word>/, and a line is added to <archive>/removed/removed.log,
so a picture removed by mistake can be moved back.
"""

import shutil
import sys
import time
from pathlib import Path

from . import config


def _move(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    return dest


def remove_picture(picture, root: Path = None, archive: Path = None) -> Path | None:
    """Moves the picture (and what belongs to it) to the archive. Returns its new path."""
    root = root or config.PICTURES
    archive = (archive or config.ARCHIVE) / "removed"
    image = picture.image
    try:
        rel = image.relative_to(root)
    except ValueError:
        rel = Path(image.name)
    dest_dir = archive / rel.parent
    try:
        dest = dest_dir / image.name
        if dest.exists():                  # a picture with this name was removed before
            dest = dest_dir / f"{image.stem} {time.strftime('%Y%m%d-%H%M%S')}{image.suffix}"
        _move(image, dest)
        meta = image.parent / ".sources" / (image.stem + ".json")
        if meta.exists():
            _move(meta, dest_dir / ".sources" / (dest.stem + ".json"))
        log = archive / "removed.log"
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{rel}\n")
        try:
            log.chmod(0o664)          # the grown-ups' accounts add to it too
        except OSError:
            pass
    except OSError as e:
        print("Could not remove picture", image, e, file=sys.stderr)
        return None
    print("Removed picture", rel, "->", dest, file=sys.stderr)
    return dest
