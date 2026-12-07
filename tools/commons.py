"""Fetch candidate photos from Wikimedia Commons (freely licensed only).

Usage:
  python tools/commons.py <out-dir> <count> "search words" ...   -> <out-dir>/<search words>/<n>.jpg
  python tools/commons.py --list <words.tsv> <out-dir> <count>
      -> <out-dir>/<category>/<sv = fi n>.jpg, source/license in <category>/.sources/<same>.json
The word list has the columns: category, Swedish, Finnish, search words (see photo_words.tsv).
Words already fetched are skipped. Add the English word afterwards with tools/add_words.py.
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
                       r"injur|wound|attack|prey|eating|fight|mating|taxiderm|stuffed|crash|accident|"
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


def from_list(tsv, out, n):
    seen = set()
    for line in Path(tsv).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        kat, sv, fi, query = line.split("\t")
        d = out / kat
        meta = d / ".sources"
        meta.mkdir(parents=True, exist_ok=True)
        name = f"{sv} = {fi}"
        if list(d.glob(f"{name} *.jpg")):
            print("already there:", name)
            continue
        try:
            results = search(query, n)
            if len(results) < n:
                titles = {r["title"] for r in results}
                results += [r for r in search(query, n, quality=False) if r["title"] not in titles]
        except Exception as e:  # network error: go on with the next word
            print("ERROR", name, e)
            continue
        k = 0
        for r in results:
            if r["title"] in seen or k >= n:
                continue
            seen.add(r["title"])
            k += 1
            try:
                (d / f"{name} {k}.jpg").write_bytes(get(r["thumb"]))
            except Exception as e:
                print("ERROR", name, k, e)
                k -= 1
                continue
            (meta / f"{name} {k}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
            time.sleep(0.2)
        print(kat, name, k, flush=True)


def main():
    if sys.argv[1] in ("--list", "--lista"):
        return from_list(sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]))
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
