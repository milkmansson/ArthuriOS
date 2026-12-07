"""Offline translation of names for the grown-ups' page: the Translate button.

The word list (dictionary/nouns.tsv.gz, made by tools/make_dictionary.py) holds Wiktionary's
translation tables for English nouns, with genders. A name typed in any language is looked up
(through English) and comes back as names for the other languages, written the way words.csv
wants them ("ett lejon", "der Zug": each language file's words.gender_articles).
Nothing is sent anywhere. A new language gets translations once tools/make_dictionary.py is run again.
"""
import gzip
import threading
from pathlib import Path

FILE = Path(__file__).resolve().parent / "dictionary" / "nouns.tsv.gz"
MAX_CHOICES = 8

_lock = threading.Lock()
_lines = None         # the word list's lines (about 10 MB of text; searched on each lookup)


def available() -> bool:
    return FILE.exists()


def _rows():
    global _lines
    with _lock:
        if _lines is None:
            with gzip.open(FILE, "rt", encoding="utf-8") as f:
                _lines = [line for line in f.read().split("\n") if line and not line.startswith("#")]
        lines = _lines
    for line in lines:
        parts = line.split("\t")
        if len(parts) == 6:
            yield parts


def unload():
    """Frees the memory (when the page closes)."""
    global _lines
    with _lock:
        _lines = None


def bare(lang: str, text: str) -> str:
    """The word without its article: "ett lejon" -> "lejon"."""
    from .lang import LANGS
    L = LANGS.get(lang)
    drop = set(L.articles) | set(L.lookup_drop) | {L.no_article.lower()} - {""} if L else set()
    text = " ".join(text.split())
    first, _, rest = text.partition(" ")
    return rest if rest and first.lower() in drop else text


def written(lang: str, word: str, gender: str) -> str:
    """How words.csv wants it, by the language file's gender_articles: Swedish writes only
    "ett", German always der/die/das; a language without articles just the word."""
    from .lang import LANGS
    L = LANGS.get(lang)
    article = L.gender_articles.get(gender[:1]) if L and gender else None
    return f"{article} {word}" if article else word


def translate(lang: str, text: str, want=("sv", "fi", "en", "de")) -> list[dict]:
    """The meanings the name could have, best first:
    [{"en": "bat", "sense": "small flying mammal", "names": {"sv": "fladdermus", ...}}]"""
    word = bare(lang, text)
    if not word or not available():
        return []
    low = word.lower()
    if lang == "en":
        english = {low}
    else:
        english = {en.lower() for en, _, tlang, tword, _, _ in _rows() if tlang == lang and tword.lower() == low}
    choices = {}
    for en_word, sense, tlang, tword, gender, popular in _rows():
        if en_word.lower() not in english:
            continue
        # coming from another language: only the meanings in which the word is that translation
        c = choices.setdefault((en_word, sense), {"en": en_word, "sense": sense, "names": {},
                                                  "match": lang == "en", "popular": int(popular or 0)})
        if tlang == lang and tword.lower() == low:
            c["match"] = True
        if tlang in want and tlang != lang and tlang not in c["names"]:
            c["names"][tlang] = written(tlang, tword, gender)
    out = []
    for c in choices.values():
        if not c.pop("match"):
            continue
        if "en" in want and lang != "en":
            c["names"]["en"] = c["en"]
        if c["names"]:
            out.append(c)
    # the everyday meaning first: the one most languages translate (and the exact word before relatives)
    out.sort(key=lambda c: (c["en"].lower() != low and lang == "en", -c.pop("popular"), -len(c["names"])))
    # the same names under several meanings: show them once
    seen, unique = set(), []
    for c in out:
        key = tuple(sorted(c["names"].items()))
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique[:MAX_CHOICES]
