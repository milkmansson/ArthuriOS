"""Läser in bilderna och räknar ut ord, bokstav och vad rösten ska säga.

Filnamnet innehåller ordet på svenska och finska, med " = " emellan:
  brandbil = paloauto.jpg     -> sv: "Be som en brandbil"   fi: "Pee niin kuin paloauto"
  ett lejon = leijona.png     -> sv: "Ell som ett lejon"     (ett-ord skrivs med "ett ")
  Mormor = Mummi.jpg          -> stor bokstav = namn, ingen artikel
  brandbil = paloauto 2.jpg   -> en till bild (siffran i slutet tas bort)
  brandbil.jpg                -> bara på svenska
  = paloauto.jpg              -> bara på finska
Egna inspelningar: samma namn + .sv.mp3 eller .fi.mp3 (eller .ogg/.wav).
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import config
from .lang import ALPHABET, LANGS, NUMBERS

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
SOUND_EXT = (".ogg", ".mp3", ".wav", ".flac")


@dataclass(frozen=True)
class Word:
    word: str       # det som visas, t.ex. "brandbil" eller "Mormor"
    article: str    # "en", "ett" eller "" (namn, och alltid på finska)

    @property
    def letter(self) -> str:
        return self.word[0].upper()


@dataclass(frozen=True)
class Picture:
    image: Path
    category: str
    words: dict          # språkkod -> Word
    sounds: dict         # språkkod -> egen inspelning (Path)


@dataclass(frozen=True)
class Item:
    """En bild sedd på ett visst språk."""
    picture: Picture
    lang: str

    @property
    def word(self) -> Word:
        return self.picture.words[self.lang]

    @property
    def letter(self) -> str:
        return self.word.letter

    @property
    def sound(self):
        return self.picture.sounds.get(self.lang)

    @property
    def phrase(self) -> str:
        w = self.word
        return LANGS[self.lang].phrase(w.letter, w.word, w.article)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _parse_sv(text: str):
    text = _clean(text)
    if not text:
        return None
    lower = text.lower()
    for art in ("en", "ett"):
        if lower.startswith(art + " ") and len(text) > len(art) + 1:
            return Word(text[len(art) + 1:].strip(), art)
    return Word(text, "" if text[0].isupper() else "en")


def _parse_fi(text: str):
    text = _clean(text)
    return Word(text, "") if text else None


def parse_name(stem: str) -> dict:
    """Filnamn (utan ändelse) -> {språkkod: Word}."""
    name = unicodedata.normalize("NFC", stem)
    name = re.sub(r"[\s_-]*\d+$", "", name.strip())       # "brandbil 2" -> "brandbil"
    sv, _, fi = name.partition("=")
    words = {"sv": _parse_sv(sv), "fi": _parse_fi(fi)}
    return {k: w for k, w in words.items() if w and w.letter in ALPHABET}


def _sounds(image: Path) -> dict:
    found = {}
    for code in LANGS:
        for ext in SOUND_EXT:
            p = image.with_name(f"{image.stem}.{code}{ext}")
            if p.is_file():
                found[code] = p
                break
    if "sv" not in found:                      # äldre namn: brandbil.mp3 = svenska
        for ext in SOUND_EXT:
            p = image.with_suffix(ext)
            if p.is_file():
                found["sv"] = p
                break
    return found


def load(root: Path) -> list[Picture]:
    pictures = []
    if not root.is_dir():
        return pictures
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in IMAGE_EXT or not path.is_file():
            continue
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        words = parse_name(path.stem)
        if not words:
            continue
        category = path.parent.name if path.parent != root else ""
        pictures.append(Picture(path, category, words, _sounds(path)))
    return pictures


def by_letter(pictures, lang: str) -> dict[str, list[Item]]:
    out: dict[str, list[Item]] = {c: [] for c in ALPHABET}
    for p in pictures:
        if lang in p.words:
            item = Item(p, lang)
            out[item.letter].append(item)
    return out


def for_numbers(pictures) -> list[Picture]:
    return [p for p in pictures if p.category.lower() not in config.NUMBER_EXCLUDE]


def all_phrases(pictures) -> list[tuple[str, str]]:
    """Allt rösterna kan behöva säga, som (språkkod, text)."""
    out = []
    for code, lang in LANGS.items():
        out.append((code, lang.name))
        out += [(code, lang.letter_text(c)) for c in ALPHABET]
        out += [(code, lang.number_text(d)) for d in NUMBERS]
        out += [(code, lang.count_text(int(d))) for d in NUMBERS]
        out += [(code, t) for t in (lang.tiles or {}).values()]
        out += [(code, t) for t in (lang.says or {}).values()]
    for p in pictures:
        for code in p.words:
            if code not in p.sounds:
                out.append((code, Item(p, code).phrase))
    return out
