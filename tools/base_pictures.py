"""Make the repository's base pictures (content/pictures/) a copy of the pictures in use
on the computer right now, and write the picture credits to content/CREDITS-PICTURES.md.

    python tools/base_pictures.py [/srv/arthurios/pictures]

- Private folders (family, familj, perhe, commercial) are never copied.
- Switched-off pictures (pictures.csv "hidden") are never copied: often they're switched off
  for being wrong for a small child, and the repository has no "hidden" column to pass it on.
- A photo is only included if it has source details (.sources/<name>.json, saved by
  tools/commons.py). Photos without a source (your own, say) are skipped and listed.
- A drawing (.png) is only included if it is already in the repository (OpenMoji).
- Photos are scaled down to at most 1280 px (enough for the screen, and keeps the repo small).
- Pictures deleted on the computer are deleted from the repository too.
- words.csv and pictures.csv are copied with only the rows for the pictures copied.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from arthurios import content  # noqa: E402
from arthurios.commons import license_url  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
DEST = REPO / "content" / "pictures"
CREDITS = REPO / "content" / "CREDITS-PICTURES.md"
PRIVATE = {"family", "familj", "familjen", "perhe", "commercial", "paw-patrol"}
PHOTO = {".jpg", ".jpeg", ".webp"}
MAX_SIDE = 1280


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
    credits = []          # (category, picture path, source details)
    skipped = []
    off = []              # switched off: not copied
    hidden = content.hidden_pictures(live)
    for cat, wid, folder in content.word_folders(live):
        if cat.lower() in PRIVATE:
            continue
        for src in content.images_in(folder):
            rel = src.relative_to(live)
            ext = src.suffix.lower()
            if src in hidden:
                off.append(str(rel))
                continue
            if ext in PHOTO:
                meta = folder / ".sources" / (src.stem + ".json")
                if not meta.exists() or json.loads(meta.read_text()).get("private"):   # own, or from a pasted link
                    skipped.append(str(rel))
                    continue
                out = DEST / rel.with_suffix(".jpg")
                if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
                    shrink(src, out)
                mdst = out.parent / ".sources" / meta.name
                mdst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(meta, mdst)
                keep |= {out.relative_to(DEST), mdst.relative_to(DEST)}
                credits.append((cat, str(out.relative_to(DEST)), json.loads(meta.read_text())))
            elif ext == ".png":
                if (DEST / rel).exists():
                    keep.add(rel)
                else:
                    skipped.append(str(rel))
    removed = 0
    for f in sorted(DEST.rglob("*"), reverse=True):
        rel = f.relative_to(DEST)
        if rel.parts[0].lower() in PRIVATE or f.name == ".gitkeep" or len(rel.parts) == 1:
            continue
        if f.is_file() and rel not in keep:
            f.unlink()
            removed += 1
        elif f.is_dir() and not any(f.iterdir()):
            f.rmdir()

    # words.csv: only the words that have pictures in the repository, so the names in
    # private folders (family members, say) never end up in it.
    langs, words = content.read_words(live)
    used = {Path(k).parts[1] for k in map(str, keep)}
    content.write_words(DEST, langs, {w: v for w, v in words.items() if w in used})
    settings = content.read_picture_settings(live)
    kept = {str(k) for k in keep}
    repo_settings = {}
    for k, v in settings.items():
        if str(Path(k).with_suffix(".jpg")) in kept or k in kept:
            # "also" may name private words (a family member): keep only words in the repo.
            also = ";".join(w for w in content.also_ids(v.get("also", "")) if w in used)
            repo_settings[k] = {"colour": v.get("colour", ""), "also": also}
    content.write_picture_settings(DEST, repo_settings)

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
    if off:
        print(f"Left out {len(off)} switched-off pictures.")
    if skipped:
        print(f"Skipped {len(skipped)} pictures without source details:")
        for s in skipped:
            print("  ", s)


if __name__ == "__main__":
    main()
