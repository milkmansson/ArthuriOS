"""The languages, read from the data files in arthurios/languages/<code>.json.

Each file has everything a language needs: its letter names, numbers, the phrase
("{letter} is for {word}!"), how its words are written (articles), the colours, the names
of the games and the texts for grown-ups. To add a language, copy a file and translate it;
see the README ("Adding a language"). The voice and its speed can be changed on the
grown-ups' page (settings.json "voices"), which overrides the file.
"""

import json
import re
import sys
from pathlib import Path

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ"
COLOURS = ["red", "yellow", "blue", "green", "orange", "purple", "brown", "black", "white"]  # the colours game, in this order
NUMBERS = "123456789"
LANG_DIR = Path(__file__).resolve().parent / "languages"


def _phonemes(text: str) -> bool:
    return text.startswith("[[")


def _tidy(text: str) -> str:
    """Spaces left by an empty part ("{article} {word}" for a name), and a capital first letter."""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([!.,?])", r"\1", text)
    if not text or _phonemes(text):
        return text
    i = len(text) - len(text.lstrip("¡¿\"'"))           # Spanish starts with ¡ or ¿: capitalise after it
    return text[:i] + text[i:i + 1].upper() + text[i + 1:]


class Language:
    def __init__(self, data: dict):
        self.data = data
        self.code = data["code"]
        self.order = data.get("order", 99)
        self.name = data["name"]                       # said when switching to this language
        self.voice = data["voice"]                     # Piper voice (file name without .onnx)
        self.default_voice = self.voice
        self.speed = float(data.get("speed", 1.0))     # higher = slower
        self.default_speed = self.speed
        self.voice_locales = data.get("voice_locales", [])
        self.flag = data.get("flag", {})
        w = data.get("words", {})
        self.articles = [a.lower() for a in w.get("articles", [])]
        self.no_article = w.get("no_article", "")     # a word written without one (Swedish: "en")
        self.capital_is_name = w.get("capital_is_name", False)
        self.say_article = w.get("say_article", True)
        # for the page's Translate button (dictionary.py): the article a word gets from its
        # gender in Wiktionary (m f n c, p = plural), and words to drop before looking one up
        self.gender_articles = w.get("gender_articles", {})
        self.lookup_drop = [a.lower() for a in w.get("lookup_drop", [])]
        self.word_help = w.get("help", "")
        self.example = w.get("example", "")
        self.phrase_template = data["phrase"]
        self.letters = data["letters"]                 # letter -> how the voice says it
        self.numbers = data["numbers"]                 # digit -> number word
        self.counting = data.get("counting", {})       # "10".."20" -> number word, for counting up
        self.slow = data.get("slow", {})               # texts to say at another speed
        self.colours = data["colours"]                 # colour -> {article: form, "": plain}
        self.colour_template = data.get("colour_phrase", "{colour} {word}!")
        self.colour_template_name = data.get("colour_phrase_name", self.colour_template)
        # the colour after the word ("un tulipán rojo"), as the phrase has it: the screen shows it that way too
        self.colour_after = self.colour_template.find("{word}") < self.colour_template.find("{colour}")
        self.a = data.get("a", {})                     # article -> "a"/"an"/"ein"/"eine"...
        self.a_before_vowel = data.get("a_before_vowel", "")
        self.idle_text = data["idle_text"]
        self.tiles = data["tiles"]                     # names of the games (said when one is chosen)
        self.says = data.get("says", {})               # other things the games say
        self.admin = data.get("admin", {})             # for grown-ups: shown, never said
        missing = [k for k in ALPHABET if k not in self.letters] + [n for n in NUMBERS if n not in self.numbers]
        if missing:
            raise ValueError(f"{self.code}.json: no letter or number for {', '.join(missing)}")

    def __repr__(self):
        return f"<Language {self.code}>"

    # ---------- words ----------

    def parse(self, text: str):
        """A words.csv cell -> (word, article), article "" for a name. None if empty."""
        text = text.strip()
        if not text:
            return None
        lower = text.lower()
        for art in self.articles:
            if lower.startswith(art + " ") and len(text) > len(art) + 1:
                return text[len(art) + 1:].strip(), art
        if self.capital_is_name and text[0].isupper():
            return text, ""
        return text, self.no_article

    # ---------- what is said ----------

    def say(self, key: str) -> str:
        return self.says.get(key, "")

    def speed_for(self, text: str) -> float:
        return self.slow.get(text, self.speed)

    def phrase(self, letter: str, word, article: str) -> str:
        return _tidy(self.phrase_template.format(
            letter=self.letters[letter], word=word, article=article if self.say_article else ""))

    def colour_word(self, colour: str, article: str = "") -> str:
        """The colour as it goes before the word: "röd" brandbil, "rött" äpple, "roter" Apfel."""
        forms = self.colours[colour]
        return forms.get(article, forms.get(""))

    def colour_text(self, colour: str) -> str:
        return _tidy(self.colours[colour][""] + "!")

    def colour_phrase(self, colour: str, word: str, article: str) -> str:
        """ "En röd brandbil!"  "Punainen paloauto!"  "A red fire engine!"  "Ein roter Apfel!" """
        adj = self.colour_word(colour, article)
        a = self.a.get(article, self.a.get("", ""))
        if a and self.a_before_vowel and adj[:1].lower() in "aeiou":
            a = self.a_before_vowel
        template = self.colour_template if article or not self.articles else self.colour_template_name
        return _tidy(template.format(a=a, colour=adj, word=word))

    @staticmethod
    def _end(word: str, mark: str) -> str:
        return word if _phonemes(word) else word + mark     # phonemes get no punctuation

    def letter_text(self, letter: str) -> str:
        return self._end(self.letters[letter], "!")

    def number_text(self, digit: str) -> str:
        return self._end(self.numbers[digit], "!")

    def count_text(self, n: int) -> str:
        word = self.numbers.get(str(n)) or self.counting.get(str(n))
        return self._end(word, ".") if word else str(n)


def load_languages(folder: Path = LANG_DIR) -> dict:
    out = []
    for f in sorted(folder.glob("*.json")):
        try:
            out.append(Language(json.loads(f.read_text(encoding="utf-8"))))
        except (ValueError, KeyError) as e:
            print("Language file", f.name, "skipped:", e, file=sys.stderr)
    return {L.code: L for L in sorted(out, key=lambda L: (L.order, L.code))}


LANGS = load_languages()


def all_articles() -> set:
    return {a for L in LANGS.values() for a in L.articles} | {L.no_article for L in LANGS.values() if L.no_article}


def apply_voices(voices: dict):
    """Voice and speed per language from settings.json ({"de": {"voice": ..., "speed": ...}})."""
    for code, L in LANGS.items():
        v = (voices or {}).get(code) or {}
        L.voice = v.get("voice") or L.default_voice
        try:
            L.speed = min(2.5, max(0.6, float(v.get("speed", L.default_speed))))
        except (TypeError, ValueError):
            L.speed = L.default_speed
