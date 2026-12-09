# Making a game for ArthuriOS

Games are plain Python files using [pygame](https://pyga.me/docs/). Each one draws itself on the
screen about 30 times a second, gets the keyboard and mouse, and can use the camera, the voice
and a few sound effects. Two examples to start from:

- [`examples/games/sparkles.py`](../examples/games/sparkles.py): small (about 100 lines). Stars
  sparkle where the camera sees movement; wave at the big star. Start here.
- [`arthurios/games/moles.py`](../arthurios/games/moles.py): a complete game. Moles pop up
  away from the child's face, the voice counts the bonks, there's a party at the goal, and the
  family can set two options and change or record what it says.

Both are written only against [`arthurios/gamekit.py`](../arthurios/gamekit.py), the toolkit,
which lists everything a game can use.

## The shape of a game

```python
from arthurios.gamekit import CameraMode, Game, Line, Option

class Sparkles(CameraMode):          # CameraMode: the camera picture behind; Mode: no camera
    key = "sparkles"

    def enter(self, now):            # each time the game is chosen
        super().enter(now)

    def draw(self, screen, now):     # every frame: draw everything
        self.draw_camera(screen, now)
        ...

    def handle(self, ev, now):       # a key or mouse event (optional)
        ...

    def icon(self, size):            # the icon in the row at the bottom (size x size)
        ...

GAMES = [Game("sparkles", Sparkles,
              names={"en": "Sparkles!", "sv": "Gnistor!"},
              lines={"hello": Line("When the game starts", {"en": "Wave your hands!"})},
              options={"stars": Option("Small stars at most", 60, 10, 200)})]
```

`GAMES` is what the app looks for. Each `Game` has:

| | |
|---|---|
| `key` | a short id: lowercase letters, digits and `_` (the same as the class's `key`) |
| `make` | the class (or any function that takes the app and returns the game) |
| `names` | what the voice says when the game is chosen, per language code (`en`, `sv`, `fi`, `de`). A language without one uses English. |
| `lines` | things the game says. The grown-ups' page (Games tab) lets the family give each line several versions or record their own; `self.say_line("hello")` says one of them. |
| `options` | settings shown on the Games tab: a number from low to high, or on/off (`Option("Big moles", False)`). Read them with `self.option("stars")`. |
| `about` | one sentence for the page |
| `order` | where the icon goes in the row until the family drags it elsewhere on the Games tab (built-in games use 0-999; add-ons come after) |
| `age` | roughly from what age, as short text (`"2+"`), shown beside the game on the Games tab |
| `speech` | optional: `speech(pictures, colours, settings)` returns `[(language, text), ...]` the game will say with `self.say`, so the voice makes them in the background beforehand (a text it hasn't made yet is silent). Built-in Find it uses this for its questions. |

## What a game can use

From `self` (see `gamekit.py` for the details):

- `self.shell.W`, `self.shell.H`: the screen size. `self.shell.area_h`: the height above the
  icon row.
- `self.say(text)`, `self.say_line(name)`, `self.say_number(n)`: the voice, in the language the
  child has chosen. Saying something stops what was being said.
- `self.effect("pop" | "boing" | "tada" | "crunch" | "eep")`, `self.effect("bell", 440)`: sound effects, played
  alongside the voice.
- `self.option(name)`, `self.text(line)`.
- In a `CameraMode`: `self.draw_camera(screen, now)`, `self.movement()` (where something moved
  since the last frame: a 90 x 160 grid of True/False), `self.moved(rect)` (how many of those
  cells are inside a rectangle on the screen), `self.face_boxes()` (set `wants_faces = True`), `self.hands()` (21 points per hand; set
  `wants_hands = True`, slow on an old laptop: about 10 updates a second; snake.py uses it),
  `self.score = n` and `self.draw_score(screen, now)` (the score in the corner, with the game's icon).
- `debug_zones(self, screen)`: draw the areas the game listens to. They show when the page's
  Settings → For testing → "Show movement in the camera games" is on, together with rings where
  the camera sees movement. Very handy for tuning.

Things to keep in mind for a three-year-old: big targets, something happens for every touch,
nothing to lose, no text to read, and no sudden loud sounds.

## Trying it

On your own computer (with ArthuriOS's requirements installed), put the file in a folder and
run the app with that folder as the add-on folder:

```sh
ARTHURIOS_GAMES=~/my-games ARTHURIOS_GAMES_UNSAFE=1 python -m arthurios
```

(`ARTHURIOS_GAMES_UNSAFE=1` lets it load files your own account can change; see below.)
It opens full screen: hold the door at the top left for 3 seconds to quit. Errors go to the
terminal: a game that fails is switched off and the app carries on.

## Installing it on the laptop

Copy the file (or a folder with `__init__.py`) into `/srv/arthurios/games/` as the owner, restart
the app, and switch the game on in the grown-ups' page: Settings → Games in the icon row. Its
options and lines are on the Games tab.

**Add-ons are programs.** They run as the child's account and can do anything that account
can: see the camera, read the pictures and recordings, use the network. Only install games
from people you trust, and read them first. To make sure the grown-ups' page (which runs as the
child's account) can never be used to add code, the app only loads add-ons from files and
folders that account cannot change: `/srv/arthurios/games` belongs to the owner and isn't
writable by anyone else. Files it could change are skipped, and the page's Games tab says so.

Games that fail to load, or crash while being played, are listed in the app's log
(`~arthuri/.cache/arthurios/app.log`) and on the Games tab.

## Sharing a game

If you've made something a child enjoyed, a pull request to
[ArthuriOS](https://github.com/milkmansson/ArthuriOS) adding it under `examples/games/` is very
welcome. Please don't include copyrighted characters, pictures or sounds, and keep it free of
anything that collects or sends data.
