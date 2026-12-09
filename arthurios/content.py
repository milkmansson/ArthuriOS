"""Loads the pictures and works out the word, the letter and what the voice should say.

The picture folder looks like this:

  pictures/
    words.csv                 the words in each language, one row per word
    pictures.csv              settings for single pictures (for now: their colour)
    vehicles/                 a category (any name)
      fire-engine/            a word: the folder name is the word's id in words.csv
        1.jpg  2.jpg ...      its pictures (any file names)
        sv.mp3                own recordings, optional: <language>.mp3 (or .ogg/.wav/.flac)
        .sources/1.json       where a photo comes from (author, license), optional

words.csv (UTF-8, opens in any spreadsheet program; one column per language):

  word,sv,fi,en
  fire-engine,brandbil,paloauto,fire engine
  lion,ett lejon,leijona,lion          Swedish "ett" words start with "ett "
  granny,Mormor,Mummi,Granny            a capital letter = a name, said without "en"/"ett"

An empty cell means the word isn't used in that language. Pictures in a category called
family, familj or perhe aren't used for counting.
"""

import csv
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import config
from .lang import ALPHABET, COLOURS, LANGS, NUMBERS, all_articles

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
SOUND_EXT = (".ogg", ".mp3", ".wav", ".flac")
WORDS_FILE = "words.csv"
PICTURES_FILE = "pictures.csv"


@dataclass(frozen=True)
class Word:
    word: str       # what is shown, e.g. "brandbil" or "Mormor"
    article: str    # "en", "ett" or "" (names, and always in Finnish/English)
    say: str = ""   # how the voice says it, if not as written: "Moormor", or phonemes "[[ ʂˈʉː ]]"

    @property
    def spoken(self) -> str:
        return self.say or self.word

    @property
    def letter(self) -> str:
        return self.word[0].upper()


@dataclass(frozen=True)
class Picture:
    image: Path
    category: str
    word_id: str
    words: dict          # language code -> Word (only languages where the word can be shown)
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
        return LANGS[self.lang].phrase(w.letter, w.spoken, w.article)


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
        return LANGS[self.lang].colour_phrase(self.colour, w.spoken, w.article)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", nfc(text or "")).strip()


SAY = re.compile(r"\s*\[\[(.*?)\]\]\s*")


def split_say(text: str) -> tuple[str, str]:
    """A name with a hint for the voice -> (what is shown, what is said, or ""):
    "Joakim [[Jo-akim]]" -> ("Joakim", "Jo-akim"); sounds between slashes are phonemes for the
    voice (eSpeak IPA): "Sju [[/ʂˈʉː/]]" -> ("Sju", "[[ ʂˈʉː ]]")."""
    m = SAY.search(text or "")
    if not m:
        return text, ""
    shown = _clean(SAY.sub(" ", text))
    say = m.group(1).strip()
    if len(say) > 1 and say.startswith("/") and say.endswith("/"):
        say = f"[[ {say[1:-1].strip()} ]]"
    return shown, say


def shown(text: str) -> str:
    """A words.csv cell without its hint for the voice."""
    return split_say(text)[0]


def parse_word(lang: str, text: str):
    """The text in a words.csv cell -> Word, or None if it can't be shown. How a language writes
    its words (articles, names) is in its language file. [[...]] after the name is how the voice
    should say it (split_say)."""
    text, say = split_say(_clean(text))
    if not text or lang not in LANGS:
        return None
    word, article = LANGS[lang].parse(text)
    if say:     # the hint may carry the article too ("ett lejon [[ett leejon]]"): the article is said anyway
        art = LANGS[lang].parse(say)[1] if not say.startswith("[[") else ""
        if art and say.lower().startswith(art + " "):
            say = say[len(art) + 1:].strip()
    word = Word(word, article, say)
    return word if word.letter in ALPHABET else None


def make_id(text: str) -> str:
    """A word's id (its folder name) from its name: "ett lejon" -> "lejon", "fire engine" -> "fire-engine"."""
    text = _clean(shown(text)).lower()
    for art in sorted(all_articles(), key=len, reverse=True):     # "ett lejon" -> "lejon"
        if text.startswith(art + " "):
            text = text[len(art) + 1:]
            break
    text = re.sub(r"[/\\\0]", "", text)
    return re.sub(r"\s+", "-", text).strip(".-")


# ---------- words.csv and pictures.csv ----------

def read_words(root: Path) -> tuple[list[str], dict[str, dict[str, str]]]:
    """-> (the language columns, {word id: {language: text}})."""
    f = root / WORDS_FILE
    if not f.is_file():
        return list(LANGS), {}
    with open(f, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return list(LANGS), {}
    header = [nfc(h.strip()) for h in rows[0]]
    langs = header[1:]
    words = {}
    for row in rows[1:]:
        if not row or not row[0].strip() or row[0].startswith("#"):
            continue
        cells = row + [""] * len(header)
        words[nfc(row[0].strip())] = {lang: _clean(cells[i + 1]) for i, lang in enumerate(langs)}
    return langs, words


def write_words(root: Path, langs: list[str], words: dict[str, dict[str, str]]):
    tmp = root / (WORDS_FILE + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["word"] + langs)
        for wid in sorted(words):
            w.writerow([wid] + [words[wid].get(lang, "") for lang in langs])
    tmp.replace(root / WORDS_FILE)


def read_picture_settings(root: Path) -> dict[str, dict[str, str]]:
    """-> {picture path relative to root: {"colour": ...}}."""
    f = root / PICTURES_FILE
    out = {}
    if f.is_file():
        with open(f, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                rel = nfc((row.get("picture") or "").strip())
                if rel:
                    out[rel] = {k: (v or "").strip() for k, v in row.items() if k != "picture"}
    return out


def write_picture_settings(root: Path, settings: dict[str, dict[str, str]]):
    tmp = root / (PICTURES_FILE + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        cols = ["colour", "also", "hidden"]
        w.writerow(["picture"] + cols)
        for rel in sorted(settings):
            row = [settings[rel].get(c, "") for c in cols]
            if any(row):
                w.writerow([rel] + row)
    tmp.replace(root / PICTURES_FILE)


def hidden_pictures(root: Path) -> set[Path]:
    """Pictures switched off (the "hidden" column, "yes"): they stay in their folder, but
    don't come up in the games. Ctrl+Shift+Delete in the app, or the dot on the grown-ups' page."""
    return {root / rel for rel, v in read_picture_settings(root).items()
            if v.get("hidden", "").lower() in ("yes", "1", "true")}


def set_hidden(root: Path, rel: str, hidden: bool):
    settings = read_picture_settings(root)
    settings.setdefault(nfc(rel), {})["hidden"] = "yes" if hidden else ""
    write_picture_settings(root, settings)


def also_ids(text: str) -> list[str]:
    """The "also" cell: extra word ids a picture shows for, separated by ";"."""
    out = []
    for part in (text or "").split(";"):
        part = part.strip()
        if part and part not in out:
            out.append(part)
    return out


# ---------- loading ----------

def _sounds(folder: Path) -> dict:
    found = {}
    for code in LANGS:
        for ext in SOUND_EXT:
            p = folder / f"{code}{ext}"
            if p.is_file():
                found[code] = p
                break
    return found


def word_folders(root: Path):
    """-> [(category, word id, folder)] for every word folder."""
    out = []
    if not root.is_dir():
        return out
    for cat in sorted(root.iterdir()):
        if not cat.is_dir() or cat.name.startswith("."):
            continue
        for folder in sorted(cat.iterdir()):
            if folder.is_dir() and not folder.name.startswith("."):
                out.append((nfc(cat.name), nfc(folder.name), folder))
    return out


def images_in(folder: Path) -> list[Path]:
    def key(p):
        return (0, int(p.stem), "") if p.stem.isdigit() else (1, 0, p.stem)
    return sorted((p for p in folder.iterdir()
                   if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in IMAGE_EXT), key=key)


def load(root: Path) -> list[Picture]:
    _, words = read_words(root)
    folders = word_folders(root)
    sounds_of = {}
    for cat, wid, folder in folders:
        sounds_of.setdefault(wid, _sounds(folder))

    def parsed_word(wid):
        cells = words.get(wid) or {}
        parsed = {lang: parse_word(lang, text) for lang, text in cells.items() if lang in LANGS}
        return {lang: w for lang, w in parsed.items() if w}

    extra = read_picture_settings(root)
    pictures = []
    for cat, wid, folder in folders:
        parsed = parsed_word(wid) if wid in words else {}
        sounds = _sounds(folder)
        for image in images_in(folder):
            if parsed:
                pictures.append(Picture(image, cat, wid, parsed, sounds))
            # One photo can show several things (dad in front of a train): it is
            # also listed under each word in its "also" cell. It keeps its own
            # category, so a family photo stays private and out of counting.
            rel = nfc(image.relative_to(root).as_posix())
            for other in also_ids(extra.get(rel, {}).get("also", "")):
                if other == wid:
                    continue
                other_parsed = parsed_word(other)
                if other_parsed:
                    pictures.append(Picture(image, cat, other, other_parsed,
                                            sounds_of.get(other, {})))
    return pictures


def by_letter(pictures, lang: str) -> dict[str, list[Item]]:
    out: dict[str, list[Item]] = {c: [] for c in ALPHABET}
    for p in pictures:
        if lang in p.words:
            item = Item(p, lang)
            out[item.letter].append(item)
    return out


def load_colours(root: Path, pictures) -> dict[str, list[Picture]]:
    """The colours game's pictures, from the colour column in pictures.csv."""
    out = {c: [] for c in COLOURS}
    settings = read_picture_settings(root)
    for p in pictures:
        if p.image.parent.name != p.word_id:
            continue    # an "also" copy: the picture is listed once, under its own word
        try:
            rel = nfc(str(p.image.relative_to(root)))
        except ValueError:
            continue
        colour = settings.get(rel, {}).get("colour")
        if colour in out:
            out[colour].append(p)
        elif colour:
            print("pictures.csv: unknown colour", colour, "for", rel, file=sys.stderr)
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
        out += [(code, lang.count_text(int(n))) for n in lang.counting]
        out += [(code, t) for t in (lang.tiles or {}).values()]
        out += [(code, t) for t in (lang.says or {}).values()]
    for p in pictures:
        for code in p.words:
            if code not in p.sounds:
                out.append((code, Item(p, code).phrase))
    return out
