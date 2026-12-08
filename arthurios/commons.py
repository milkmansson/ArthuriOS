"""Freely licensed photos from Wikimedia Commons: searching, and the details kept with a photo.

Used by the grown-ups' page (the Commons tab); tools/commons.py does the same from a terminal. Each photo taken from
Commons keeps where it came from in .sources/<n>.json next to it (title, page, author, license):
that file moves with the photo, and tools/base_pictures.py makes the credits list from them.
Only the search words and the file names go to Wikimedia; nothing about the family does.
"""
import json
import re
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "ArthuriOS/1.0 (https://github.com/milkmansson/ArthuriOS; picture fetcher)"
# Not for a small child (in the file name), or not a photo.
BAD_WORDS = re.compile(r"dead|death|blood|kill|hunt|carcass|corpse|meat|slaughter|skull|skelet|"
                       r"injur|wound|attack|prey|eating|eaten|fight|mating|taxiderm|stuffed|crash|accident|"
                       r"fire\b.*burn|burning|wreck|logo|map|diagram|scheme|schema|stamp|\.svg", re.I)
OK_LICENSES = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? [1-4]\.0)", re.I)
SAVE_WIDTH = 1400          # what's fetched to keep (the page then makes it at most 1280 px)
SHOW_WIDTH = 330           # the small pictures in the search results (a width Wikimedia keeps ready)


def get(url: str, timeout=30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _query(params: dict, width: int) -> dict:
    params = {"action": "query", "format": "json", "prop": "imageinfo",
              "iiprop": "url|extmetadata|size", "iiurlwidth": str(width), **params}
    return json.loads(get(API + "?" + urllib.parse.urlencode(params)))


def _sized(url: str, width: int) -> str:
    """The same thumbnail at another width (Wikimedia's thumbnail addresses end in /<width>px-<name>;
    a file smaller than that has its own address, kept as it is)."""
    return re.sub(r"/\d+px-", f"/{width}px-", url or "", count=1)


def _result(page: dict, loose: bool = False) -> dict | None:
    """One search hit as the page and the .sources file want it; None if its license isn't free,
    its name sounds wrong for a small child, or (unless loose) it's too small or oddly shaped."""
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata", {})
    lic = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
    if not OK_LICENSES.match(lic) or BAD_WORDS.search(page["title"]) or not info.get("thumburl"):
        return None
    w, h = info.get("width", 0), info.get("height", 1) or 1
    if not loose and (not 0.5 <= w / h <= 2.2 or min(w, h) < 500):
        return None
    return {"title": page["title"], "page": info.get("descriptionurl"), "thumb": info.get("thumburl"),
            "license": lic, "author": strip_html(meta.get("Artist", {}).get("value", ""))[:200],
            "big": _sized(info.get("thumburl"), 960), "width": w, "height": h}


def search(query: str, limit: int, quality: bool = True, offset: int = 0) -> tuple[list, int | None]:
    """Up to `limit` usable photos for these words, and the offset to ask for more (None: no more).
    quality = only Commons' "Quality images" (fewer, but well taken)."""
    q = f"{query} filetype:bitmap" + (' incategory:"Quality images"' if quality else "")
    data = _query({"generator": "search", "gsrsearch": q, "gsrnamespace": "6",
                   "gsrlimit": str(min(50, limit * 2)), "gsroffset": str(offset)}, SHOW_WIDTH)
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = [r for r in map(_result, pages) if r][:limit]
    more = data.get("continue", {}).get("gsroffset")
    return out, (int(more) if more is not None else None)


def details(title: str) -> dict:
    """The details of one file, asked afresh (so a license is never taken from the page's word)."""
    if not title.startswith("File:") or "|" in title:
        raise ValueError("not a Commons file name")
    pages = list(_query({"titles": title}, SAVE_WIDTH).get("query", {}).get("pages", {}).values())
    r = _result(pages[0], loose=True) if pages and "missing" not in pages[0] else None
    if not r:
        raise ValueError("that file isn't on Commons with a free license")
    return r


def license_url(name: str) -> str | None:
    """Where a license's text is (for the CC licenses and CC0), e.g. "CC BY-SA 4.0"."""
    n = name.strip()
    if n.upper() in ("CC0", "CC0 1.0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    m = re.fullmatch(r"CC (BY(?:-SA)?) (\d\.\d)(?: (\w\w))?", n, re.I)
    if not m:
        return None
    kind, ver, port = m.group(1).lower(), m.group(2), m.group(3)
    return f"https://creativecommons.org/licenses/{kind}/{ver}/" + (f"{port.lower()}/" if port else "")


def source_record(r: dict) -> dict:
    """What's kept in .sources/<n>.json (the same fields tools/commons.py has always written)."""
    return {k: r[k] for k in ("title", "page", "thumb", "license", "author")}
