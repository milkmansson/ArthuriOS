"""Make the repository's base pictures (content/pictures/) a copy of the pictures in use
on the computer right now, and write the picture credits to content/CREDITS-PICTURES.md.

    python tools/base_pictures.py [/srv/arthurios/pictures]

- Private folders (family, familj, perhe, commercial) are never copied.
- A photo is only included if it has source details (.sources/<name>.json, saved by
  tools/commons.py). Photos without a source (your own, say) are skipped and listed.
- A drawing (.png) is only included if it is already in the repository (OpenMoji).
- Photos are scaled down to at most 1280 px (enough for the screen, and keeps the repo small).
- Pictures deleted on the computer are deleted from the repository too.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import cv2

REPO = Path(__file__).resolve().parent.parent
DEST = REPO / "content" / "pictures"
CREDITS = REPO / "content" / "CREDITS-PICTURES.md"
PRIVATE = {"family", "familj", "familjen", "perhe", "commercial", "paw-patrol"}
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
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)        # follows the EXIF rotation, drops EXIF
    if img is None:
        raise ValueError(f"cannot read {src}")
    h, w = img.shape[:2]
    f = MAX_SIDE / max(h, w)
    if f < 1:
        img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst.with_suffix(".jpg")), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    live = Path(sys.argv[1] if len(sys.argv) > 1 else "/srv/arthurios/pictures")
    keep = set()          # relative paths in DEST to keep
    credits = []          # (category, file name, source details)
    skipped = []
    for src in sorted(live.rglob("*")):
        rel = src.relative_to(live)
        if not src.is_file() or any(p.startswith(".") for p in rel.parts):
            continue
        if rel.parts[0].lower() in PRIVATE or len(rel.parts) != 2:
            continue
        ext = src.suffix.lower()
        if ext in PHOTO:
            meta = src.parent / ".sources" / (src.stem + ".json")
            if not meta.exists():
                skipped.append(str(rel))
                continue
            out = DEST / rel.with_suffix(".jpg")
            if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
                shrink(src, out)
            mdst = DEST / rel.parts[0] / ".sources" / meta.name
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

    # The colours game's list, without the pictures that didn't come along
    colours = live / "colours.tsv"
    if colours.exists():
        rows = []
        for line in colours.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) == 2 and not line.startswith("#"):
                rel = Path(parts[1].strip())
                rel = rel.with_suffix(".jpg") if rel.suffix.lower() in PHOTO else rel
                if rel not in keep:
                    continue
                line = f"{parts[0]}\t{rel}"
            rows.append(line)
        (DEST / "colours.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    lines = ["# Picture credits", "",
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
        author = (m.get("author") or "unknown").replace("|", "/")
        lines.append(f"- `{name}`: [{title}]({m.get('page', '')}), {author}, {lic_txt}")
    CREDITS.write_text("\n".join(lines) + "\n")
    print(f"{len(credits)} photos with sources, {removed} removed from the repo, credits in {CREDITS.relative_to(REPO)}")
    if skipped:
        print(f"Skipped {len(skipped)} pictures without source details:")
        for s in skipped:
            print("  ", s)


if __name__ == "__main__":
    main()
