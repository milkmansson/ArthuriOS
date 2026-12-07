"""Colours for letters and numbers."""

from .lang import ALPHABET, NUMBERS

# A bright colour for the letter, and a light background that goes with it.
_PALETTE = [
    ((220, 40, 40), (255, 235, 230)),    # red
    ((235, 120, 0), (255, 240, 220)),    # orange
    ((40, 140, 40), (230, 250, 225)),    # green
    ((30, 100, 210), (225, 238, 255)),   # blue
    ((150, 50, 190), (243, 230, 252)),   # purple
    ((210, 40, 130), (255, 230, 242)),   # pink
    ((0, 140, 150), (222, 248, 248)),    # turquoise
    ((190, 140, 0), (255, 248, 215)),    # yellow
]


def colors(letter: str):
    """(letter colour, background colour) for a letter."""
    i = (ALPHABET + NUMBERS).find(letter)
    return _PALETTE[max(i, 0) % len(_PALETTE)]
