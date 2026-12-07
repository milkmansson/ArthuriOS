"""Removing a picture from inside the app (for grown-ups vetting the pictures).

Ctrl+Shift+Delete while a picture is on screen asks "Remove this picture?"; Enter says yes.
Nothing is deleted: the picture, its source details and any own recordings are moved to
<archive>/removed/<category>/, and a line is added to <archive>/removed/removed.log,
so a picture removed by mistake can be moved back.
"""

import shutil
import sys
import time
from pathlib import Path

from . import config


def _move(src: Path, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    if dest.exists():                      # removed before, put back and removed again
        dest = dest_dir / f"{src.stem} {time.strftime('%Y%m%d-%H%M%S')}{src.suffix}"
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
        dest = _move(image, dest_dir)
        meta = image.parent / ".sources" / (image.stem + ".json")
        if meta.exists():
            _move(meta, dest_dir / ".sources")
        for rec in picture.sounds.values():
            if rec.exists():
                _move(rec, dest_dir)
        with open(archive / "removed.log", "a", encoding="utf-8") as log:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{rel}\n")
    except OSError as e:
        print("Could not remove picture", image, e, file=sys.stderr)
        return None
    print("Removed picture", rel, "->", dest, file=sys.stderr)
    return dest
