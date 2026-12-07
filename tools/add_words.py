"""Add a word in a new language to the pictures' file names, from a word list.

    python tools/add_words.py tools/words_en.tsv /srv/arthurios/pictures [--dry-run]

"brandbil = paloauto 3.jpg" becomes "brandbil = paloauto = fire engine 3.jpg". The source files
(.sources/*.json) and own recordings (*.sv.mp3 etc.) are renamed the same way.
Files that already have a third word, or whose word is missing from the list, are left alone.
"""

import re
import sys
import unicodedata
from pathlib import Path

NAME = re.compile(r"^(?P<sv>[^=]*?) = (?P<fi>[^=]+?)(?P<num> \d+)?(?P<rest>(\.[a-z]{2})?\.[A-Za-z0-9]+)$")


def main():
    table, root = Path(sys.argv[1]), Path(sys.argv[2])
    dry = "--dry-run" in sys.argv or "--prova" in sys.argv
    words = {}
    for line in table.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            sv, en = line.split("\t")
            words[unicodedata.normalize("NFC", sv.strip())] = en.strip()
    done, missing = 0, set()
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        m = NAME.match(unicodedata.normalize("NFC", p.name))
        if not m:
            continue
        sv = m["sv"].strip()
        if sv not in words:
            missing.add(sv)
            continue
        new = p.with_name(f"{sv} = {m['fi']} = {words[sv]}{m['num'] or ''}{m['rest']}")
        if new.exists():
            continue
        if not dry:
            p.rename(new)
        done += 1
    print(f"{done} files {'would be' if dry else 'were'} renamed")
    if missing:
        print("Missing from the word list:", ", ".join(sorted(missing)))


if __name__ == "__main__":
    main()
