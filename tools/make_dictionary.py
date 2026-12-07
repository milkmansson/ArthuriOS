"""Builds the offline word list for the page's Translate button (arthurios/dictionary/nouns.tsv.gz).

It reads the English Wiktionary as extracted by kaikki.org (wiktextract) and keeps only the
translation tables of English nouns into the app's other languages, with their genders.
Run it again after adding a language (it takes every language in arthurios/languages/), or now and
then to refresh the list; the app itself never goes online for this (about 530 MB is read, once).

Usage: python tools/make_dictionary.py [kaikki-English.jsonl(.gz) or URL]
Data: Wiktionary contributors, CC BY-SA 4.0 (see content/CREDITS.md).
"""
import gzip
import io
import json
import sys
import urllib.request
from pathlib import Path

URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz"
OUT = Path(__file__).resolve().parent.parent / "arthurios" / "dictionary" / "nouns.tsv.gz"
LANG_DIR = Path(__file__).resolve().parent.parent / "arthurios" / "languages"
# every language the app has a file for (their codes are the ones Wiktionary uses: sv, fi, de, nl ...)
LANGS = {json.loads(f.read_text())["code"] for f in LANG_DIR.glob("*.json")} - {"en"}
GENDER = {"masculine": "m", "feminine": "f", "neuter": "n", "common-gender": "c"}
FINE_TAGS = set(GENDER) | {"plural", "singular", "uncountable", "countable"}


def lines(source):
    if source.startswith("http"):
        raw = urllib.request.urlopen(source)
    else:
        raw = open(source, "rb")
    if source.endswith(".gz"):
        raw = gzip.GzipFile(fileobj=raw)
    return io.TextIOWrapper(raw, encoding="utf-8")


def clean(text):
    text = (text or "").strip()
    if (not text or any(c in text for c in "()[]{}<>|=;:/\t\n") or len(text) > 40
            or text.lower().startswith("see ")):           # "see Thesaurus:..." cross-references
        return ""
    return text


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else URL
    rows, seen, entries = [], set(), 0
    for line in lines(source):
        if '"pos": "noun"' not in line:
            continue
        e = json.loads(line)
        if e.get("pos") != "noun" or e.get("lang_code") != "en":
            continue
        word = clean(e.get("word"))
        if not word:
            continue
        trans = list(e.get("translations") or [])
        for s in e.get("senses") or []:
            trans += s.get("translations") or []
        # how many languages translate each meaning: the everyday meanings have the most
        popular = {}
        for t in trans:
            popular.setdefault(t.get("sense") or "", set()).add(t.get("lang_code") or t.get("code"))
        got = False
        for t in trans:
            code = t.get("lang_code") or t.get("code")
            if code not in LANGS:
                continue
            tags = set(t.get("tags") or [])
            if tags - FINE_TAGS:           # dialects, old forms, slang ...
                continue
            other = clean(t.get("word"))
            if not other:
                continue
            gender = "".join(sorted(GENDER[g] for g in tags if g in GENDER))
            if "plural" in tags:
                gender += "p"
            sense = clean((t.get("sense") or "").replace("\t", " "))[:40] if t.get("sense") else ""
            key = (word, sense, code, other)
            if key in seen:
                continue
            seen.add(key)
            rows.append("\t".join((word, sense, code, other, gender, str(len(popular.get(t.get("sense") or "", ()))))))
            got = True
        entries += got
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write("# English noun\tsense\tlanguage\ttranslation\tgender (m f n c, p = plural)"
                "\thow many languages translate this meaning\n")
        f.write("# From Wiktionary (CC BY-SA 4.0) via kaikki.org; made by tools/make_dictionary.py\n")
        f.write("\n".join(rows) + "\n")         # Wiktionary's order: the usual word first
    print(f"{entries} English nouns, {len(rows)} translations -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
