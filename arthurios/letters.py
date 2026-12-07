"""Färger för bokstäver och siffror."""

from .lang import ALPHABET, NUMBERS

# Klara färger för bokstaven, och en ljus bakgrund som passar till.
_PALETTE = [
    ((220, 40, 40), (255, 235, 230)),    # röd
    ((235, 120, 0), (255, 240, 220)),    # orange
    ((40, 140, 40), (230, 250, 225)),    # grön
    ((30, 100, 210), (225, 238, 255)),   # blå
    ((150, 50, 190), (243, 230, 252)),   # lila
    ((210, 40, 130), (255, 230, 242)),   # rosa
    ((0, 140, 150), (222, 248, 248)),    # turkos
    ((190, 140, 0), (255, 248, 215)),    # gul
]


def colors(letter: str):
    """(bokstavsfärg, bakgrundsfärg) för en bokstav."""
    i = (ALPHABET + NUMBERS).find(letter)
    return _PALETTE[max(i, 0) % len(_PALETTE)]
