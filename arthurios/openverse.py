"""Freely licensed photos from Openverse (openverse.org, run by WordPress): Flickr, museums and
other collections, searched together. No account or key is needed.

Used by the grown-ups' page (the Find photos tab, beside Wikimedia Commons). A photo taken from
here keeps its source in .sources/<n>.json like a Commons one (title, page, author, license, plus
"openverse": its id), so it is credited and may go to GitHub like the rest. Only freely licensed,
adaptable ones are offered (CC0, public domain, CC BY, CC BY-SA). Only the search words go out.
"""
import json
import re
import urllib.parse

from .commons import BAD_WORDS, UA, get  # noqa: F401  (UA: the same polite User-Agent)

API = "https://api.openverse.org/v1/images/"
LICENSES = "cc0,pdm,by,by-sa"
PAGE = 20          # the most Openverse gives without an account
ID = re.compile(r"^[0-9a-f-]{36}$")


def _license(r: dict) -> str:
    """Openverse's ("by-sa", "4.0") -> "CC BY-SA 4.0", as Commons writes it."""
    lic, ver = (r.get("license") or "").lower(), r.get("license_version") or ""
    if lic == "cc0":
        return "CC0"
    if lic == "pdm":
        return "Public domain"
    return f"CC {lic.upper()} {ver}".strip()


def _result(r: dict, loose: bool = False) -> dict | None:
    """One hit as the page and the .sources file want it; None if it isn't one to offer."""
    if (r.get("license") or "").lower() not in LICENSES.split(",") or r.get("mature"):
        return None
    title = (r.get("title") or "").strip() or "Untitled"
    if BAD_WORDS.search(title) or BAD_WORDS.search(" ".join(t.get("name", "") for t in r.get("tags") or [])):
        return None
    w, h = r.get("width") or 0, r.get("height") or 0
    if not loose and w and h and (not 0.5 <= w / h <= 2.2 or min(w, h) < 400):
        return None
    thumb = r.get("thumbnail") or r.get("url")
    return {"title": "openverse:" + r["id"], "name": title, "openverse": r["id"],
            "page": r.get("foreign_landing_url") or "", "thumb": thumb, "big": r.get("url") or thumb,
            "url": r.get("url") or "", "license": _license(r), "author": (r.get("creator") or "")[:200],
            "provider": r.get("source") or r.get("provider") or "", "width": w, "height": h}


def search(query: str, limit: int, page: int = 1) -> tuple[list, int | None]:
    """Up to `limit` photos for these words, and the next page to ask for (None: no more)."""
    params = {"q": query, "license": LICENSES, "page_size": str(PAGE), "page": str(page),
              "category": "photograph", "mature": "false"}
    data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
    out = [r for r in map(_result, data.get("results", [])) if r][:limit]
    more = page + 1 if page < (data.get("page_count") or 0) else None
    return out, more


def details(oid: str) -> dict:
    """One photo's details, asked afresh (a license is never taken from the page's word)."""
    if not ID.match(oid or ""):
        raise ValueError("not an Openverse id")
    r = _result(json.loads(get(API + oid + "/")), loose=True)
    if not r or not r["url"]:
        raise ValueError("that photo isn't on Openverse with a free license")
    return r


def source_record(r: dict) -> dict:
    """What's kept in .sources/<n>.json: the Commons fields, the real title, and the Openverse id."""
    return {"title": r["name"], "page": r["page"], "thumb": r["url"], "license": r["license"],
            "author": r["author"], "openverse": r["openverse"], "provider": r["provider"]}
