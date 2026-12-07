"""Build the drawings in content/pictures from OpenMoji (CC BY-SA 4.0).

Usage: python tools/build_drawings.py <folder of OpenMoji 618x618 png files>
Add the English word afterwards with tools/add_words.py.
"""
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1])
dest = root / "content" / "pictures"
for line in (root / "tools" / "drawing_words.tsv").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    category, sv, fi, code = line.split("\t")
    name = f"{sv} = {fi}"
    (dest / category).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / f"{code}.png", dest / category / f"{name}.png")
    print(category, name)
