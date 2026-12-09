"""A picture from a link pasted on the grown-ups' page (from Google Images, a shop, anywhere).

Such a picture's copyright is usually someone else's, so it is kept as a *private* photo: its
.sources/<n>.json says "private": true, it shows at home like your own photos, and
tools/base_pictures.py never copies it to GitHub. The link is kept, so you can see where it came from.

What is accepted: an image address (https://…/x.jpg), a web page with a picture of its own
(its og:image), a Google Images result link (its imgurl=…), or a data:image/…;base64 address
(what "Copy image address" gives for some Google results). Only addresses on the internet are
fetched: never the laptop itself or anything on the home network.
"""
import base64
import html
import ipaddress
import re
import socket
import urllib.parse
import urllib.request

from .commons import UA

MAX_BYTES = 20 * 1024 * 1024
BROWSER_UA = f"Mozilla/5.0 (X11; Linux x86_64) {UA}"     # some sites refuse a bare script


def _public(host: str) -> bool:
    """True if every address the name points to is on the internet (not this machine, not the home network)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for *_, addr in infos:
        ip = ipaddress.ip_address(addr[0].split("%")[0])
        if not ip.is_global:
            return False
    return bool(infos)


def _check(url: str) -> str:
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("paste an address starting with http:// or https://")
    if not _public(u.hostname):
        raise ValueError("that address isn't on the internet")
    return url


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):     # every hop is checked again
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_Redirect)


def _get(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(_check(url), headers={"User-Agent": BROWSER_UA, "Accept": "image/*,text/html;q=0.9,*/*;q=0.5"})
    try:
        with _opener.open(req, timeout=30) as r:
            data = r.read(MAX_BYTES + 1)
            kind = r.headers.get_content_type()
    except OSError as e:
        raise ValueError(f"couldn't fetch it ({getattr(e, 'reason', e)})")
    if len(data) > MAX_BYTES:
        raise ValueError("that file is too big (over 20 MB)")
    return data, kind


def _unwrap(url: str) -> str:
    """A Google Images (or similar) result link -> the picture's own address."""
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    for key in ("imgurl", "mediaurl", "img_url"):
        if q.get(key):
            return q[key][0]
    return url


def _page_image(page: str, base: str) -> str | None:
    """The picture a web page says is its own (og:image / twitter:image)."""
    for prop in ("og:image", "og:image:url", "twitter:image"):
        m = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(prop) + r'["\'][^>]*>', page, re.I)
        if m:
            c = re.search(r'content=["\']([^"\']+)', m.group(0), re.I)
            if c:
                return urllib.parse.urljoin(base, html.unescape(c.group(1)))
    return None


def fetch(url: str) -> tuple[bytes, dict]:
    """The picture's bytes, and what to keep in .sources (private)."""
    url = " ".join((url or "").split())
    if url.startswith("data:image/"):
        m = re.match(r"data:image/[\w.+-]+;base64,(.+)$", url, re.S)
        if not m:
            raise ValueError("that data address isn't a picture")
        data = base64.b64decode(m.group(1) + "===")
        if len(data) > MAX_BYTES:
            raise ValueError("that picture is too big")
        return data, {"title": "Pasted picture", "page": "", "thumb": "", "license": "unknown",
                      "author": "", "private": True}
    url = _unwrap(url)
    data, kind = _get(url)
    page_url, image_url, title = "", url, ""
    if kind in ("text/html", "application/xhtml+xml"):
        page = data.decode("utf-8", "replace")
        image_url = _page_image(page, url)
        if not image_url:
            raise ValueError("that page has no picture of its own: open the picture itself and copy its address")
        t = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
        title = html.unescape(t.group(1)).strip()[:200] if t else ""
        page_url = url
        data, kind = _get(image_url)
    if not kind.startswith("image/") and not data[:4] in (b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1", b"\x89PNG"):
        raise ValueError("that address isn't a picture")
    host = urllib.parse.urlsplit(page_url or image_url).hostname or ""
    return data, {"title": title or urllib.parse.unquote(image_url.rsplit("/", 1)[-1].split("?")[0])[:200] or host,
                  "page": page_url or image_url, "thumb": image_url, "license": "unknown",
                  "author": host, "private": True}
