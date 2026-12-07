"""Make a contact sheet (one image with many numbered candidate photos) for picking photos.

Usage: python tools/contact_sheet.py <candidate-folder> <out.png> [search words ...]
"""
import sys
from pathlib import Path

import pygame

src = Path(sys.argv[1])
dirs = [src / q for q in sys.argv[3:]] or sorted(p for p in src.iterdir() if p.is_dir())
cell, label = 300, 34
cols = max(len(list(d.glob("*.jpg"))) for d in dirs)
pygame.init()
font = pygame.font.Font("/usr/share/fonts/truetype/andika/Andika-Bold.ttf", 26)
sheet = pygame.Surface((cols * cell, len(dirs) * (cell + label)))
sheet.fill((255, 255, 255))
for r, d in enumerate(dirs):
    y = r * (cell + label)
    sheet.blit(font.render(d.name, True, (0, 0, 0)), (8, y + 2))
    for f in sorted(d.glob("*.jpg"), key=lambda p: int(p.stem)):
        c = int(f.stem) - 1
        img = pygame.image.load(str(f))
        k = (cell - 10) / max(img.get_size())
        img = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
        sheet.blit(img, img.get_rect(center=(c * cell + cell // 2, y + label + cell // 2)))
        tag = font.render(f.stem, True, (255, 255, 255), (200, 30, 30))
        sheet.blit(tag, (c * cell + 6, y + label + 4))
pygame.image.save(sheet, sys.argv[2])
