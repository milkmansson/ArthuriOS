"""Loads the pictures and works out the word, the letter and what the voice should say.

The file name holds the word in Swedish, Finnish and English, separated by " = ":
  brandbil = paloauto = fire engine.jpg  -> sv: "Be som en brandbil"  fi: "Pee niin kuin paloauto"
                                            en: "Eff is for fire engine!"
  ett lejon = leijona = lion.png         -> sv: "Ell som ett lejon"   (Swedish "ett" words start with "ett ")
  Mormor = Mummi = Granny.jpg            -> capital letter = a name, no article
  brandbil = paloauto 2.jpg              -> another picture (the trailing number is dropped); no English
  brandbil.jpg                           -> Swedish only
  = paloauto.jpg                         -> Finnish only
  = = fire engine.jpg                    -> English only
Own recordings: the same name + .sv.mp3, .fi.mp3 or .en.mp3 (or .ogg/.wav).
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import config
from .lang import ALPHABET, COLOURS, LANGS, NUMBERS

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
SOUND_EXT = (".ogg", ".mp3", ".wav", ".flac")


@dataclass(frozen=True)
class Word:
    word: str       # what is shown, e.g. "brandbil" or "Mormor"
    article: str    # "en", "ett" or "" (names, and always in Finnish/English)

    @property
    def letter(self) -> str:
        return self.word[0].upper()


@dataclass(frozen=True)
class Picture:
    image: Path
    category: str
    words: dict          # language code -> Word
    sounds: dict         # language code -> own recording (Path)


@dataclass(frozen=True)
class Item:
    """A picture seen in one language."""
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


@dataclass(frozen=True)
class ColourItem:
    """A picture in the colours game: "A red fire engine!"."""
    picture: Picture
    lang: str
    colour: str

    @property
    def word(self) -> Word:
        return self.picture.words[self.lang]

    @property
    def letter(self) -> str:          # the colours game uses the colour where letters go
        return self.colour

    @property
    def sound(self):
        return None

    @property
    def phrase(self) -> str:
        w = self.word
        return LANGS[self.lang].colour_phrase(self.colour, w.word, w.article)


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
    """File name (without extension) -> {language code: Word}."""
    name = unicodedata.normalize("NFC", stem)
    name = re.sub(r"[\s_-]*\d+$", "", name.strip())       # "brandbil 2" -> "brandbil"
    parts = name.split("=") + ["", ""]
    words = {"sv": _parse_sv(parts[0]), "fi": _parse_fi(parts[1]), "en": _parse_fi(parts[2])}
    return {k: w for k, w in words.items() if w and w.letter in ALPHABET}


def _sounds(image: Path) -> dict:
    found = {}
    for code in LANGS:
        for ext in SOUND_EXT:
            p = image.with_name(f"{image.stem}.{code}{ext}")
            if p.is_file():
                found[code] = p
                break
    if "sv" not in found:                      # older naming: brandbil.mp3 = Swedish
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


def load_colours(root: Path, pictures) -> dict[str, list[Picture]]:
    """Reads colours.tsv in the picture folder: "red<TAB>vehicles/brandbil = paloauto = fire engine 1.jpg"."""
    out = {c: [] for c in COLOURS}
    f = root / "colours.tsv"
    if not f.is_file():
        return out
    by_path = {unicodedata.normalize("NFC", str(p.image.relative_to(root))): p for p in pictures}
    for line in f.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if line.startswith("#") or len(parts) != 2:
            continue
        colour, rel = parts[0].strip(), unicodedata.normalize("NFC", parts[1].strip())
        p = by_path.get(rel)
        if colour in out and p is not None and p not in out[colour]:
            out[colour].append(p)
    return out


def for_numbers(pictures) -> list[Picture]:
    return [p for p in pictures if p.category.lower() not in config.NUMBER_EXCLUDE]


def all_phrases(pictures, colours=None) -> list[tuple[str, str]]:
    """Everything the voices may need to say, as (language code, text)."""
    out = []
    for colour, pics in (colours or {}).items():
        for code, lang in LANGS.items():
            out.append((code, lang.colour_text(colour)))
            out += [(code, ColourItem(p, code, colour).phrase) for p in pics if code in p.words]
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
