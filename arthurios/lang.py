"""Språken: svenska (sv) och finska (fi)."""

from dataclasses import dataclass

from . import config

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ"
NUMBERS = "123456789"


@dataclass(frozen=True)
class Language:
    code: str
    name: str                 # sägs när man byter språk
    voice: str                # Piper-röst (filnamn utan .onnx)
    speed: float              # högre = långsammare
    letters: dict             # bokstav -> hur rösten säger den
    numbers: dict             # siffra -> räkneord
    idle_text: str
    # Texter som ska sägas med annan takt (t.ex. ord skrivna med ljudskrift).
    slow: dict = None
    # Namnen på aktiviteterna i raden längst ner (sägs när man väljer dem).
    tiles: dict = None
    # Övriga saker lekarna säger, t.ex. {"tittut_borta": "Var är du?"}.
    says: dict = None

    def say(self, key: str) -> str:
        return (self.says or {}).get(key, "")

    def speed_for(self, text: str) -> float:
        return (self.slow or {}).get(text, self.speed)

    @staticmethod
    def _end(word: str, mark: str) -> str:
        # Ljudskrift ([[ ... ]]) får inget skiljetecken efter sig.
        return word if word.startswith("[[") else word + mark

    def phrase(self, letter: str, word, article: str) -> str:
        if self.code == "sv":
            middle = f"{article} {word}" if article else word
            return f"{self.letters[letter]} som {middle}!"
        return f"{self.letters[letter]} niin kuin {word}!"

    def letter_text(self, letter: str) -> str:
        return self.letters[letter] + "!"

    def number_text(self, digit: str) -> str:
        return self._end(self.numbers[digit], "!")

    def count_text(self, n: int) -> str:
        return self._end(self.numbers[str(n)], ".")


# Talsyntesen säger "sju" otydligt; ljudskrift med ʂ (valt av familjen, 2026-12-06).
# Kan ersättas med en egen inspelning senare.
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
    tiles={"abc": "Bokstäver!", "hund": "Hund!", "katt": "Katt!", "lejon": "Lejon!",
           "brandman": "Brandman!", "bygg": "Byggarbetare!", "krona": "Krona!",
           "bubblor": "Bubblor!", "polis": "Polis!", "sno": "Snö!", "lov": "Löv!",
           "tittut": "Tittut!", "mala": "Måla!", "xylofon": "Xylofon!"},
    says={"tittut_borta": "Var är du?", "tittut_hittad": "Tittut!"},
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
    tiles={"abc": "Kirjaimet!", "hund": "Koira!", "katt": "Kissa!", "lejon": "Leijona!",
           "brandman": "Palomies!", "bygg": "Rakentaja!", "krona": "Kruunu!",
           "bubblor": "Kuplat!", "polis": "Poliisi!", "sno": "Lumi!", "lov": "Lehdet!",
           "tittut": "Kukkuu!", "mala": "Maalaa!", "xylofon": "Ksylofoni!"},
    says={"tittut_borta": "Missä sinä olet?", "tittut_hittad": "Kukkuu!"},
)

LANGS = {"sv": SV, "fi": FI}
