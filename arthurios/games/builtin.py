"""The games that come with ArthuriOS (their code is in the modules imported below; their names
are in the language files, "tiles"). Moles, in moles.py next to this file, is written the way an
add-on would be: a complete example.
"""

from ..camera_games import BubbleGame, FallingGame, MaskGame
from ..colour_game import ColourGame
from ..gamekit import Game, Line, Option
from ..letter_game import LetterGame
from ..more_games import PaintGame, PeekabooGame, XylophoneGame

MASKS = ["dog", "cat", "lion", "firefighter", "police", "builder", "crown"]

GAMES = [
    Game("abc", LetterGame, order=0, age="2+", about="Letters and pictures: a key shows a picture for its letter."),
    Game("colours", ColourGame, order=10, age="2+", about="Space goes through red, yellow, blue and green."),
    *[Game(m, lambda shell, m=m: MaskGame(shell, m), order=20 + i, age="1+",
           about="A mask that follows the face in the camera picture.") for i, m in enumerate(MASKS)]
    ,
    Game("peekaboo", PeekabooGame, order=40, age="1+", about="Hide (or cover your eyes) and come back.",
         lines={"found": Line("When the child comes back (\"Peekaboo!\")"),
                "hidden": Line("While the child is hiding (\"Where are you?\")")},
         options={"everyone": Option("Everyone in the picture plays: all of them hide and all come back "
                                     "(off = only the closest face)", False)}),
    Game("bubbles", BubbleGame, order=41, age="1+", about="Wave to pop the bubbles."),
    Game("paint", PaintGame, order=42, age="1+", about="Paint with your body."),
    Game("xylophone", XylophoneGame, order=43, age="1+", about="Wave at a bar to play its note."),
    Game("snow", lambda shell: FallingGame(shell, "snow"), order=60, age="1+", about="Snow falls and settles; wave it away."),
    Game("leaves", lambda shell: FallingGame(shell, "leaves"), order=61, age="1+", about="Leaves fall and swirl away."),
]
