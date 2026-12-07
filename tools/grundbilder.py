"""Gör grundbilderna i repot (innehall/bilder/) till en kopia av de bilder som används
på datorn just nu, och skriv bildkällorna i innehall/CREDITS-BILDER.md.

    python tools/grundbilder.py [/srv/arthurios/bilder]

- Personliga mappar (familj, perhe, paw-patrol) kopieras aldrig.
- Ett foto kommer bara med om det har källuppgifter (.kallor/<namn>.json, sparade av
  tools/commons.py). Foton utan källa (t.ex. egna) hoppas över och listas.
- En teckning (.png) kommer bara med om den redan finns i repot (OpenMoji).
- Foton skalas ner till högst 1280 px (det räcker för skärmen och håller repot litet).
- Bilder som har tagits bort på datorn tas bort ur repot också.

Builds the repository's base pictures from the live picture folder, with credits.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import cv2

REPO = Path(__file__).resolve().parent.parent
DEST = REPO / "innehall" / "bilder"
CREDITS = REPO / "innehall" / "CREDITS-BILDER.md"
PRIVATE = {"familj", "familjen", "perhe", "paw-patrol"}
PHOTO = {".jpg", ".jpeg", ".webp"}
MAX_SIDE = 1280


def license_url(name):
    n = name.strip()
    if n.upper() in ("CC0", "CC0 1.0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    m = re.fullmatch(r"CC (BY(?:-SA)?) (\d\.\d)(?: (\w\w))?", n, re.I)
    if not m:
        return None
    kind, ver, port = m.group(1).lower(), m.group(2), m.group(3)
    return f"https://creativecommons.org/licenses/{kind}/{ver}/" + (f"{port.lower()}/" if port else "")


def shrink(src, dst):
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)        # följer EXIF-rotationen, tar bort EXIF
    if img is None:
        raise ValueError(f"kan inte läsa {src}")
    h, w = img.shape[:2]
    f = MAX_SIDE / max(h, w)
    if f < 1:
        img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst.with_suffix(".jpg")), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    live = Path(sys.argv[1] if len(sys.argv) > 1 else "/srv/arthurios/bilder")
    keep = set()          # relativa sökvägar i DEST som ska finnas kvar
    credits = []          # (kategori, filnamn, källuppgifter)
    skipped = []
    for src in sorted(live.rglob("*")):
        rel = src.relative_to(live)
        if not src.is_file() or any(p.startswith(".") for p in rel.parts):
            continue
        if rel.parts[0].lower() in PRIVATE or len(rel.parts) != 2:
            continue
        ext = src.suffix.lower()
        if ext in PHOTO:
            meta = src.parent / ".kallor" / (src.stem + ".json")
            if not meta.exists():
                skipped.append(str(rel))
                continue
            out = DEST / rel.with_suffix(".jpg")
            if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
                shrink(src, out)
            mdst = DEST / rel.parts[0] / ".kallor" / meta.name
            mdst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(meta, mdst)
            keep |= {out.relative_to(DEST), mdst.relative_to(DEST)}
            credits.append((rel.parts[0], out.name, json.loads(meta.read_text())))
        elif ext == ".png":
            if (DEST / rel).exists():
                keep.add(rel)
            else:
                skipped.append(str(rel))
    removed = 0
    for f in sorted(DEST.rglob("*")):
        rel = f.relative_to(DEST)
        if f.is_file() and rel not in keep and f.name != ".gitkeep" and rel.parts[0].lower() not in PRIVATE:
            f.unlink()
            removed += 1

    lines = ["# Bildkällor / Picture credits", "",
             "Fotona kommer från Wikimedia Commons. De är nedskalade (högst 1280 px) och har fått nya",
             "filnamn, annars är de oförändrade. Varje foto har sin egen licens, se listan.",
             "",
             "The photos are from Wikimedia Commons, scaled down (max 1280 px) and renamed, otherwise",
             "unchanged. Each photo keeps its own license, listed below. The drawings (.png) are from",
             "OpenMoji (https://openmoji.org), CC BY-SA 4.0.", ""]
    cat = None
    for c, name, m in credits:
        if c != cat:
            cat = c
            lines += ["", f"## {c}", ""]
        title = m.get("title", "").removeprefix("File:")
        lic = m.get("license", "?")
        url = license_url(lic)
        lic_txt = f"[{lic}]({url})" if url else lic
        author = (m.get("author") or "okänd / unknown").replace("|", "/")
        lines.append(f"- `{name}`: [{title}]({m.get('page', '')}), {author}, {lic_txt}")
    CREDITS.write_text("\n".join(lines) + "\n")
    print(f"{len(credits)} foton med källa, {removed} borttagna ur repot, källor i {CREDITS.relative_to(REPO)}")
    if skipped:
        print(f"Hoppade över {len(skipped)} bilder utan källuppgifter:")
        for s in skipped:
            print("  ", s)


if __name__ == "__main__":
    main()
