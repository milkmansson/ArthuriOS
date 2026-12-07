# ArthuriOS

Turn an old laptop into a safe first computer for a young child.

ArthuriOS started as a present for Arthuri, a three-year-old who hears Swedish and
Finnish at home, on a 2015 Lenovo laptop that was too slow for anything else. When the
child logs in, the app is all there is: no desktop, no browser, no way out except a door
button that has to be held for three seconds. The parents' account keeps the normal desktop.

It speaks **Swedish**, **Finnish** and **British English**. Adding another language is
mostly a list of letter names and a voice (see [Adding a language](#adding-a-language)).

## What the child can do

**Letters.** Press a letter and it appears big (**B b**) while the voice says its name.
Then a picture comes up: "B is for bus!" (Swedish: "Be som en brandbil!", Finnish:
"Pee niin kuin paloauto!"). The same key again shows the next picture for that letter.

**Numbers.** Press 1–9 and the number appears, then that many things pop up one at a time
while the voice counts.

**Space, Enter or a click** picks a random letter.

**Colours** (the four paint blobs in the icon row). Space, Enter or a click shows the next
colour as a big blob of paint ("Red!"), then something that colour ("A red fire engine!",
"Ett rött äpple!"). It goes round red, yellow, blue and green. The pictures for each colour
are listed in `colours.tsv` in the picture folder (see [Pictures](#pictures)).

**Masks and camera games** (in the row of icons at the bottom; they need a webcam):

| Game | What happens |
|---|---|
| Dog, cat, lion, firefighter, police, builder, crown | A mask or hat follows the child's face. Opening the mouth makes the lion roar and the fire engine and police car sound their sirens. |
| Bubbles | Bubbles float over the camera picture; a hand moving over one pops it. Counts the pops. |
| Snow | Frost slowly covers the picture; waving wipes it away. Counts how much was wiped. |
| Leaves | Leaves fall and can be kept in the air by waving. Counts the seconds they fly. |
| Peekaboo | "Where are you?" when the child hides (or covers their eyes), "Peekaboo!" when they come back. Counts the finds. |
| Painting | Anything that moves leaves colour behind on the screen. |
| Xylophone | Coloured bars over the camera picture; a hand moving over one plays its note. Counts the hits per bar. |

**Grown-up controls**

- **Globe** (top right): hold for 3 seconds to choose the language. The choice is remembered.
- **Door** (bottom right): hold for 3 seconds to log out.
- **Volume and brightness keys** work and show a bar.
- **Up / Down arrows** in the letter game step through every picture in order. Handy for
  checking which photos make sense to a small child. Any picture shown also has its file name
  in small print at the top.
- **Ctrl + Shift + Delete** while a picture is on screen asks "Remove this picture?".
  **Enter** removes it, **Esc** (or any other key) keeps it. See [Removing a picture](#removing-a-picture).

## Requirements

- Ubuntu 24.04 (other Linux systems with GDM and systemd should work with small changes).
- `cage` (the kiosk compositor), `rsync`, `curl`, Python 3.12 with `venv`.
- About 1 GB of disk for the Python environment, voices and pictures.
- A webcam for the camera games (the letter game works without one).

It runs fine on an i3-5005U with 4 GB of RAM.

## Installing

1. Create a standard user for the child (no admin rights). An empty password lets the
   child log in with one click:

       sudo adduser arthuri            # or any name; see CHILD below
       sudo passwd -d arthuri

2. Install the packages and the app:

       sudo apt install cage rsync curl python3-venv
       git clone https://github.com/milkmansson/ArthuriOS.git
       cd ArthuriOS
       sudo CHILD=arthuri ./install.sh

   This puts the program in `/opt/arthurios`, downloads the voices and the face-tracking
   model, copies the base pictures to `/srv/arthurios/pictures`, makes the speech for every
   word in advance, and adds the login session "ArthuriOS".

3. Make the child's account use the ArthuriOS session (find the user's number with `id -u arthuri`):

       sudo busctl call org.freedesktop.Accounts /org/freedesktop/Accounts/User1001 \
           org.freedesktop.Accounts.User SetSession s arthurios
       sudo systemctl restart gdm      # logs everyone out

After a `git pull`, run `sudo ./install.sh` again. It keeps the pictures you have deleted
deleted; `sudo ./install.sh --pictures` brings back any base pictures that are missing.

## Pictures

The pictures live in `/srv/arthurios/pictures/`, one sub-folder per category (any name).
The file name holds the word in each language, separated by ` = `, in the order
Swedish = Finnish = English. The first letter of each word decides the letter, so the
same picture can appear under different letters in different languages.

| File name | Swedish | Finnish | English |
|---|---|---|---|
| `brandbil = paloauto = fire engine.jpg` | Be som en brandbil! | Pee niin kuin paloauto! | F is for fire engine! |
| `ett lejon = leijona = lion.png` | Ell som ett lejon! | Äl niin kuin leijona! | L is for lion! |
| `Mormor = Mummi = Granny.jpg` | Emm som Mormor! | Äm niin kuin Mummi! | G is for Granny! |
| `brandbil = paloauto = fire engine 2.jpg` | another picture of the same thing | | |
| `= = fire engine.jpg` | – | – | English only |

- Swedish words that take "ett" are written with `ett ` in front. A capital first letter
  marks a name, said without "en"/"ett".
- **Own recordings:** the same name as the picture plus `.sv.mp3`, `.fi.mp3` or `.en.mp3`
  (`.ogg` and `.wav` work too). Lovely for family members saying their own names.
- Pictures in a folder called `family`, `familj` or `perhe` are not used for counting.
- **Colours:** `colours.tsv` in the picture folder lists the pictures for the colours game, one
  per line: the colour, a tab, and the picture's path, e.g.
  `red<TAB>vehicles/brandbil = paloauto = fire engine 4.jpg`. Choose pictures where the thing is
  clearly that colour. Up/Down in the colours game steps through them with their file names.
- New pictures show up the next time the app starts. Their speech is made in the
  background, or straight away with:

      cd /opt/arthurios/app && sudo -u arthuri /opt/arthurios/venv/bin/python -m arthurios.tts

### Removing a picture

The easy way, with no computer needed: while a picture you don't want is on screen (in the letter,
number or colours game), press **Ctrl + Shift + Delete**, then **Enter**. It disappears straight
away. Nothing is really deleted: the picture, its source details and any own recordings are
moved to `/srv/arthurios/archive/removed/` (same folder layout), and `removed.log` there lists
what was removed and when. To bring one back, move it back to `/srv/arthurios/pictures/`.

To remove pictures from a terminal instead: every picture on screen has its file name in small, faint print at the top, with its folder,
for example `vehicles/bil = auto = car 6.jpg`. Up / Down in the letter game step through all
the pictures, and also show the number, e.g. `(312/844)`. Write down the names of pictures you
don't want, then delete those files from `/srv/arthurios/pictures/`:

    rm "/srv/arthurios/pictures/vehicles/bil = auto = car 6.jpg"

The names have spaces, so keep the quotes. If the picture is in `colours.tsv`, its line there is
simply ignored from then on. The change shows after the app restarts (log out and in, or see
[How it works](#how-it-works)). `sudo ./install.sh` won't bring deleted pictures back, unless
you run it with `--pictures`.

### Keeping personal pictures private

`.gitignore` keeps folders named `family`, `familj`, `familjen` and `perhe` out of git, as well
as `commercial` (for copyrighted characters from toys and TV shows), recordings, voices and logs.
If you fork this, put photos of real people only in the family folders, and anything from a
shop or a TV show only in `commercial`.

`tools/base_pictures.py` refreshes `content/pictures/` from the pictures in use on the
computer. It only takes photos that have source details (from `tools/commons.py`), scales
them down to 1280 px, never takes the private folders, and rewrites
`content/CREDITS-PICTURES.md`.

### Finding more photos

`tools/commons.py` searches Wikimedia Commons for freely licensed photos and saves their
author and license next to them. `tools/review.py` and `tools/contact_sheet.py` make
contact sheets to choose from, and `tools/remove.sh` deletes the ones you don't want.
`tools/add_words.py` adds a word in a new language to existing file names from a word list
(`tools/words_en.tsv` is the Swedish → English one).

## Languages

### US English

The English is British: the voice is Piper's `en_GB-alba-medium`, Z is "Zed", and the words
are things like *lorry*, *digger* and *courgette*. To make it American:

1. **Voice.** Pick a US voice from the [Piper voice list](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US),
   for example `en_US-amy-medium` or `en_US-lessac-medium`. Add its `.onnx` and `.onnx.json`
   files to the voice list in `install.sh` and set `voice=` in the `EN` block of
   `arthurios/lang.py`.
2. **Letters.** In the same block, change `"Z": "Zed"` to `"Z": "Zee"`.
3. **Words.** Change the third part of the file names that differ. In the base pictures these are:
   aeroplane → airplane, bin lorry → garbage truck, cockerel → rooster, courgette → zucchini,
   digger → excavator, dumper truck → dump truck, elk → moose, lorry → truck, motorbike → motorcycle,
   teddy → teddy bear. Swedish and Finnish don't change.
4. Run `sudo ./install.sh` so the new speech is made, and restart the app.

### Adding a language

1. Add a `Language` block to `arthurios/lang.py` (copy `EN`): the letter names, the numbers,
   the phrase ("{L} is for {word}!"), the names of the games and the peekaboo lines.
   Add it to `LANGS`.
2. Pick a Piper voice and add it to `install.sh`.
3. Add a flag to `arthurios/flags.py` so it shows in the language picker.
4. Add the word as a fourth part of the file names (`content.py` reads the parts in order),
   for example with a word list and `tools/add_words.py`.

## How it works

- `system/arthurios.desktop` goes in `/usr/share/wayland-sessions/`: the "ArthuriOS" login session.
- `system/session.sh` starts the kiosk compositor **cage** with `system/run-app.sh`, which runs
  the app and restarts it if it crashes (it gives up after 5 crashes in a minute). When the app
  exits normally (the door), the session ends and the computer goes back to the login screen.
- Speech: [Piper](https://github.com/rhasspy/piper), with the voices `sv_SE-alma-medium`,
  `fi_FI-harri-medium` and `en_GB-alba-medium`. Each phrase is saved as a wav file in
  `/var/cache/arthurios/speech/`.
- Camera games: [MediaPipe](https://ai.google.dev/edge/mediapipe) face landmarks. The camera image
  is levelled per colour channel, as cheap webcams look washed out in room light.
- Settings are in `arthurios/config.py`; each can be overridden with an environment variable
  (`ARTHURIOS_PICTURES`, `ARTHURIOS_SPEED`, `ARTHURIOS_MAX_VOLUME` and so on).
- Log: `~/.cache/arthurios/app.log` in the child's home folder.
- To restart the app: `sudo pkill -u arthuri -f "python -W ignore -m arthurios$"`.

The layout can be checked without a screen or camera:

    SDL_VIDEODRIVER=offscreen ARTHURIOS_PICTURES=content/pictures ARTHURIOS_SPEECH_CACHE=/tmp/speech \
      /opt/arthurios/venv/bin/python tools/screenshots.py /tmp/screens sv:B fi:P en:C sv:3 mask:dog

## Credits and license

The code is under the MIT license (`LICENSE`). The pictures, voices and sounds have their own
licenses: see `content/CREDITS.md` and `content/CREDITS-PICTURES.md`.
