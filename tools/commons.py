"""Fetch candidate photos from Wikimedia Commons (freely licensed only).

Usage:
  python tools/commons.py <out-dir> <count> "search words" ...
      candidates to choose from: <out-dir>/<search words>/<n>.jpg (+ <n>.json with the source)
  python tools/commons.py --into <pictures>/<category>/<word> <count> "search words"
      straight into a word folder: the next free numbers, source/license in .sources/<n>.json
      (add the word to words.csv if it's new).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = "ArthuriOS/1.0 (https://github.com/milkmansson/ArthuriOS; picture fetcher)"
BAD_WORDS = re.compile(r"dead|death|blood|kill|hunt|carcass|corpse|meat|slaughter|skull|skelet|"
                       r"injur|wound|attack|prey|eating|eaten|fight|mating|taxiderm|stuffed|crash|accident|"
                       r"fire\b.*burn|burning|wreck|logo|map|diagram|stamp", re.I)
OK_LICENSES = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? [1-4]\.0)", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def strip_html(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def search(query, limit, quality=True):
    q = f'{query} filetype:bitmap' + (' incategory:"Quality images"' if quality else "")
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": q, "gsrnamespace": "6", "gsrlimit": str(limit * 3),
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": "1400",
    }
    data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
        if not OK_LICENSES.match(lic) or BAD_WORDS.search(p["title"]):
            continue
        w, h = info.get("width", 0), info.get("height", 1)
        if not 0.6 <= w / h <= 1.9 or min(w, h) < 700:
            continue
        out.append({
            "title": p["title"], "page": info.get("descriptionurl"),
            "thumb": info.get("thumburl"), "license": lic,
            "author": strip_html(meta.get("Artist", {}).get("value", "")),
        })
        if len(out) >= limit:
            break
    return out


def into_word(folder, n, query):
    folder = Path(folder)
    meta = folder / ".sources"
    meta.mkdir(parents=True, exist_ok=True)
    taken = {p.stem for p in folder.iterdir()}
    k = 0
    for r in search(query, n) or search(query, n, quality=False):
        k += 1
        while str(k) in taken:
            k += 1
        (folder / f"{k}.jpg").write_bytes(get(r["thumb"]))
        (meta / f"{k}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        taken.add(str(k))
        print(folder / f"{k}.jpg", flush=True)
        time.sleep(0.3)


def main():
    if sys.argv[1] == "--into":
        return into_word(sys.argv[2], int(sys.argv[3]), " ".join(sys.argv[4:]))
    out = Path(sys.argv[1])
    n = int(sys.argv[2])
    for query in sys.argv[3:]:
        d = out / query
        d.mkdir(parents=True, exist_ok=True)
        results = search(query, n) or search(query, n, quality=False)
        for i, r in enumerate(results, 1):
            (d / f"{i}.jpg").write_bytes(get(r["thumb"]))
            (d / f"{i}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
            time.sleep(0.3)
        print(query, len(results))


if __name__ == "__main__":
    main()
