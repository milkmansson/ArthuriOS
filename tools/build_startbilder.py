"""Bygg startbilderna i innehall/bilder från OpenMoji (CC BY-SA 4.0).

Användning: python tools/build_startbilder.py <mapp med OpenMoji 618x618 png>
"""
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1])
dest = root / "innehall" / "bilder"
for line in (root / "tools" / "startord.tsv").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    kategori, sv, fi, kod = line.split("\t")
    namn = f"{sv} = {fi}"
    (dest / kategori).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / f"{kod}.png", dest / kategori / f"{namn}.png")
    print(kategori, namn)
