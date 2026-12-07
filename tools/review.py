"""Contact sheets of the pictures in a category folder, one word (sub-folder) per row.

Usage: python tools/review.py <category-folder> <out-prefix> [words per sheet] [file of words already reviewed]
Writes <out-prefix>-1.png, -2.png ... Each row: the word, its pictures numbered by file name.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

import pygame

src = Path(sys.argv[1])
prefix = sys.argv[2]
per_sheet = int(sys.argv[3]) if len(sys.argv) > 3 else 8
words = defaultdict(list)
for f in src.glob("*/*.jpg"):
    if f.stem.isdigit():
        words[f.parent.name].append((int(f.stem), f))
done = set()
if len(sys.argv) > 4 and Path(sys.argv[4]).exists():
    done = set(Path(sys.argv[4]).read_text(encoding="utf-8").splitlines())
names = sorted(n for n in words if n not in done)
cell, label, cols = 240, 30, 7
pygame.init()
font = pygame.font.Font("/usr/share/fonts/truetype/andika/Andika-Bold.ttf", 22)
for s in range(0, len(names), per_sheet):
    chunk = names[s:s + per_sheet]
    sheet = pygame.Surface((cols * cell, len(chunk) * (cell + label)))
    sheet.fill((255, 255, 255))
    for r, name in enumerate(chunk):
        y = r * (cell + label)
        sheet.blit(font.render(name, True, (0, 0, 0)), (6, y + 2))
        for k, f in sorted(words[name]):
            img = pygame.image.load(str(f))
            z = (cell - 8) / max(img.get_size())
            scale = pygame.transform.smoothscale if img.get_bitsize() in (24, 32) else pygame.transform.scale
            img = scale(img, (int(img.get_width() * z), int(img.get_height() * z)))
            cx = (k - 1) * cell + cell // 2
            sheet.blit(img, img.get_rect(center=(cx, y + label + cell // 2)))
            sheet.blit(font.render(str(k), True, (255, 255, 255), (200, 30, 30)), ((k - 1) * cell + 4, y + label + 2))
    out = f"{prefix}-{s // per_sheet + 1}.png"
    pygame.image.save(sheet, out)
    print(out, ", ".join(chunk))
