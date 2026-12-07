"""The languages: Swedish (sv), Finnish (fi) and British English (en)."""

from dataclasses import dataclass

from . import config

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ"
COLOURS = ["red", "yellow", "blue", "green"]     # the colours game, in this order
NUMBERS = "123456789"


@dataclass(frozen=True)
class Language:
    code: str
    name: str                 # said when switching to this language
    voice: str                # Piper voice (file name without .onnx)
    speed: float              # higher = slower
    letters: dict             # letter -> how the voice says it
    numbers: dict             # digit -> number word
    idle_text: str
    # Texts to say at a different speed (e.g. words written in phonemes).
    slow: dict = None
    # Names of the activities in the icon row (said when one is chosen).
    tiles: dict = None
    # Other things the games say, e.g. {"peekaboo_hidden": "Where are you?"}.
    says: dict = None
    # Colour names. Swedish has two forms: (for "en" words, for "ett" words).
    colours: dict = None
    # Texts for grown-ups, shown but never said (e.g. when removing a picture).
    admin: dict = None

    def say(self, key: str) -> str:
        return (self.says or {}).get(key, "")

    def speed_for(self, text: str) -> float:
        return (self.slow or {}).get(text, self.speed)

    @staticmethod
    def _end(word: str, mark: str) -> str:
        # Phonemes ([[ ... ]]) get no punctuation after them.
        return word if word.startswith("[[") else word + mark

    def phrase(self, letter: str, word, article: str) -> str:
        if self.code == "sv":
            middle = f"{article} {word}" if article else word
            return f"{self.letters[letter]} som {middle}!"
        if self.code == "en":
            return f"{self.letters[letter]} is for {word}!"
        return f"{self.letters[letter]} niin kuin {word}!"

    def colour_word(self, colour: str, article: str = "") -> str:
        """The colour as it goes before the word: "röd" brandbil, "rött" äpple."""
        name = self.colours[colour]
        if isinstance(name, tuple):
            return name[1] if article == "ett" else name[0]
        return name

    def colour_text(self, colour: str) -> str:
        name = self.colour_word(colour)
        return name[0].upper() + name[1:] + "!"

    def colour_phrase(self, colour: str, word: str, article: str) -> str:
        """ "En röd brandbil!"  "Punainen paloauto!"  "A red fire engine!" """
        adj = self.colour_word(colour, article)
        if self.code == "sv":
            text = f"{article or 'en'} {adj} {word}"
        elif self.code == "en":
            text = f"{'an' if adj[0] in 'aeiou' else 'a'} {adj} {word}"
        else:
            text = f"{adj} {word}"
        return text[0].upper() + text[1:] + "!"

    def letter_text(self, letter: str) -> str:
        return self.letters[letter] + "!"

    def number_text(self, digit: str) -> str:
        return self._end(self.numbers[digit], "!")

    def count_text(self, n: int) -> str:
        return self._end(self.numbers[str(n)], ".")


# The voice says "sju" (seven) unclearly; phonemes with ʂ instead (chosen by the family).
# Could be replaced by a recording later.
SJU = "[[ ʂˈʉː ]]"

SV = Language(
    code="sv", name="Svenska!", voice="sv_SE-alma-medium", speed=config.SPEED,
    letters={
        "A": "A", "B": "Be", "C": "Se", "D": "De", "E": "E", "F": "Eff",
        "G": "Ge", "H": "Hå", "I": "I", "J": "Ji", "K": "Kå", "L": "Ell",
        "M": "Emm", "N": "Enn", "O": "O", "P": "Pe", "Q": "Ku", "R": "Ärr",
        "S": "Ess", "T": "Te", "U": "U", "V": "Ve", "W": "Dubbelve", "X": "Ex",
        "Y": "Y", "Z": "Säta", "Å": "Å", "Ä": "Ä", "Ö": "Ö",
    },
    numbers={"1": "Ett", "2": "Två", "3": "Tre", "4": "Fyra", "5": "Fem",
             "6": "Sex", "7": SJU, "8": "Åtta", "9": "Nio"},
    idle_text="Tryck på en bokstav!",
    slow={SJU: 1.8},
    tiles={"abc": "Bokstäver!", "dog": "Hund!", "cat": "Katt!", "lion": "Lejon!",
           "firefighter": "Brandman!", "builder": "Byggarbetare!", "crown": "Krona!",
           "bubbles": "Bubblor!", "police": "Polis!", "snow": "Snö!", "leaves": "Löv!",
           "peekaboo": "Tittut!", "paint": "Måla!", "xylophone": "Xylofon!", "colours": "Färger!"},
    says={"peekaboo_hidden": "Var är du?", "peekaboo_found": "Tittut!"},
    admin={"hidden": "Dold  (Ctrl+Shift+Delete visar den igen)", "not_loaded": "Bilden är ny: tryck Klar på sidan först", "no_name": "Ordet har inget namn på det här språket", "screenshot": "Skärmbild sparad",
           "hide_failed": "Kunde inte dölja bilden",
           "page_scan": "Vuxensidan: skanna med mobilen", "page_code": "Kod", "page_on": "Vuxensidan är på",
           "page_close": "Ctrl+Shift+Insert stänger"},
    colours={"red": ("röd", "rött"), "yellow": ("gul", "gult"), "blue": ("blå", "blått"),
             "green": ("grön", "grönt")},
)

FI = Language(
    code="fi", name="Suomi!", voice="fi_FI-harri-medium", speed=config.SPEED,
    letters={
        "A": "Aa", "B": "Bee", "C": "See", "D": "Dee", "E": "Ee", "F": "Äf",
        "G": "Gee", "H": "Hoo", "I": "Ii", "J": "Jii", "K": "Koo", "L": "Äl",
        "M": "Äm", "N": "Än", "O": "Oo", "P": "Pee", "Q": "Kuu", "R": "Är",
        "S": "Äs", "T": "Tee", "U": "Uu", "V": "Vee", "W": "Kaksois-vee", "X": "Äks",
        "Y": "Yy", "Z": "Tset", "Å": "Ruotsalainen oo", "Ä": "Ää", "Ö": "Öö",
    },
    numbers={"1": "Yksi", "2": "Kaksi", "3": "Kolme", "4": "Neljä", "5": "Viisi",
             "6": "Kuusi", "7": "Seitsemän", "8": "Kahdeksan", "9": "Yhdeksän"},
    idle_text="Paina kirjainta!",
    tiles={"abc": "Kirjaimet!", "dog": "Koira!", "cat": "Kissa!", "lion": "Leijona!",
           "firefighter": "Palomies!", "builder": "Rakentaja!", "crown": "Kruunu!",
           "bubbles": "Kuplat!", "police": "Poliisi!", "snow": "Lumi!", "leaves": "Lehdet!",
           "peekaboo": "Kukkuu!", "paint": "Maalaa!", "xylophone": "Ksylofoni!", "colours": "Värit!"},
    says={"peekaboo_hidden": "Missä sinä olet?", "peekaboo_found": "Kukkuu!"},
    admin={"hidden": "Piilotettu  (Ctrl+Shift+Delete näyttää sen taas)", "not_loaded": "Kuva on uusi: paina ensin Valmis sivulla", "no_name": "Sanalla ei ole nimeä tällä kielellä", "screenshot": "Kuvakaappaus tallennettu",
           "hide_failed": "Kuvaa ei voitu piilottaa",
           "page_scan": "Aikuisten sivu: skannaa puhelimella", "page_code": "Koodi", "page_on": "Aikuisten sivu on auki",
           "page_close": "Ctrl+Shift+Insert sulkee"},
    colours={"red": "punainen", "yellow": "keltainen", "blue": "sininen", "green": "vihreä"},
)

# British English. For American English, see the README ("US English").
EN = Language(
    code="en", name="English!", voice="en_GB-alba-medium", speed=1.25,
    letters={
        "A": "A", "B": "Bee", "C": "See", "D": "Dee", "E": "Ee", "F": "Eff",
        "G": "Gee", "H": "Aitch", "I": "Eye", "J": "Jay", "K": "Kay", "L": "Ell",
        "M": "Em", "N": "En", "O": "Oh", "P": "Pee", "Q": "Queue", "R": "Ar",
        "S": "Ess", "T": "Tee", "U": "You", "V": "Vee", "W": "Double you", "X": "Ex",
        "Y": "Why", "Z": "Zed", "Å": "Aw", "Ä": "Air", "Ö": "Er",
    },
    numbers={"1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five",
             "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"},
    idle_text="Press a letter!",
    tiles={"abc": "Letters!", "dog": "Dog!", "cat": "Cat!", "lion": "Lion!",
           "firefighter": "Firefighter!", "builder": "Builder!", "crown": "Crown!",
           "bubbles": "Bubbles!", "police": "Police!", "snow": "Snow!", "leaves": "Leaves!",
           "peekaboo": "Peekaboo!", "paint": "Painting!", "xylophone": "Xylophone!", "colours": "Colours!"},
    says={"peekaboo_hidden": "Where are you?", "peekaboo_found": "Peekaboo!"},
    admin={"hidden": "Hidden  (Ctrl+Shift+Delete shows it again)", "not_loaded": "That picture is new: press Done on the page first", "no_name": "The word has no name in this language", "screenshot": "Screenshot saved",
           "hide_failed": "Could not hide the picture",
           "page_scan": "Grown-ups' page: scan with your phone", "page_code": "Code", "page_on": "Grown-ups' page is on",
           "page_close": "Ctrl+Shift+Insert closes it"},
    colours={"red": "red", "yellow": "yellow", "blue": "blue", "green": "green"},
)

LANGS = {"sv": SV, "fi": FI, "en": EN}
