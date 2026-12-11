# ArthuriOS

Turn an old laptop into a safe first computer for a young child.

ArthuriOS started as a present for Arthuri, who likes to try and work on his parents' laptops
when they are working from home.  He is a three-year-old who hears Swedish and
Finnish at home.  An old laptop was found in the e-waste - which sparked an idea.  An OS was 
needed so he could work on his own laptop, just like his parents. 

When the child logs in, the app is all there is: no desktop, no browser, no way out except a door
button. (This must be held for three seconds, using the mouse, preventing accidental exits.)  The 
parents' normal account is unchanged, and when logging in as them it is a normal laptop. 
ArthuriOS runs on Linux, which is free and good for laptops that are too old for Windows 11
or the latest macOS, etc (see [Why Linux](#why-linux)).

Currently it speaks **Swedish**, **Finnish**, **British English**, **German** and **Spanish**. 
Adding another language is one data file and a voice engine, added from free/open source 
capabilities. (See [Adding a language](#adding-a-language)). Questions, ideas and bugs? Please 
raise an [issue](https://github.com/milkmansson/ArthuriOS/issues).

> **Please look through the pictures yourself.** We've chosen every photo with care and checked
> them one by one, however, AI was used in finding the pictures, and nobody catches everything:
> a photo can show more than you notice at first and what suits one family doesn't suit another.
> Before your child uses ArthuriOS, go through the pictures (Up / Down on the laptop, or the
> Pictures tab on the grown-ups' page) and switch off anything you'd rather they didn't see.
> ArthuriOS is free software, given as it is, and you use it at your own risk.

![The same picture in the four languages: G for grävmaskin, K for kaivinkone, D for digger, B for Bagger](docs/languages-digger.png)

*One picture, four languages: the letter it comes under depends on the word. Photo:
"Caterpillar 330 excavator on a pile of dirt" by Matthew T Rader,
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), via
[Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Caterpillar_330_excavator_on_a_pile_of_dirt.jpg);
the screenshots are under the same license.*

## What the child can do

| Game | What happens | |
|---|---|---|
| Letters | Press a letter and it appears big (**B b**) while the voice says its name. Then a picture comes up: "B is for bus!" (Swedish: "Be som en brandbil!", Finnish: "Pee niin kuin paloauto!"). The same key again shows the next picture for that letter. **Space, Enter or a click** shows a random picture. Each word comes up once before any comes back (however many photos it has), and a word's photos take turns. | <img src="docs/games/letters.jpg" width="240" alt="Letters: B b, and a bus"> |
| Numbers | Press 1–9 and the number appears, then that many things pop up one at a time while the voice counts. | <img src="docs/games/numbers.jpg" width="240" alt="Numbers: 3, and three ducks"> |
| Colours (the paint blobs in the icon row) | Space, Enter or a click shows the next colour as a big blob of paint ("Red!"), then something that colour ("A red fire engine!", "Ett rött äpple!"). It goes round red, yellow, blue, green, orange, purple, brown, black and white, skipping the colours that have no pictures yet. | <img src="docs/games/colours.jpg" width="240" alt="Colours: red, and a red fire engine"> |
| Find it (for a child who can use the mouse or touchpad, about 3+) | Two to four pictures come up and the voice asks for one: "Where is the dog?" ("Kan du hitta en hund?", "Missä on koira?"), or "Which one is red?". The right one gets a cheer and the next round; another one says what that is ("A cat.") and asks again. On the Games tab: how many pictures (2–4), and whether it asks about colours too. Off until ticked; when it's switched on, the voice makes its questions in the background first (a few minutes per language). | |

The pictures for each colour are chosen on the grown-ups' page (see
[The grown-ups' page](#the-grown-ups-page)). Only give a colour to plain things ("a car"), not to
something with an owner or a name ("Grandpa's car"): the sentence puts the colour in front ("A red
Grandpa's car!"), which only sounds right for plain words.

**Masks and camera games** (in the row of icons at the bottom; they need a webcam). In these
pictures a photo stands in for the webcam: [“Laughing woman making both hands
gesture”](https://commons.wikimedia.org/wiki/File:Laughing_woman_making_both_hands_gesture.jpg)
by Basile Morin, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), cropped. The
pictures are made by `tools/readme_shots.py` and, like the photo, are CC BY-SA 4.0. The snow
picture is the exception: a real screenshot of the game, with one of the grown-ups in front of the
camera.

<img src="docs/games/masks.jpg" width="100%" alt="The seven masks: dog, cat, lion, firefighter, police, builder, crown">

| Game | What happens | |
|---|---|---|
| Dog, cat, lion, firefighter, police, builder, crown | A mask or hat follows the child's face. Opening the mouth makes the lion roar and the fire engine and police car sound their sirens. | (above) |
| Bubbles | Bubbles float over the camera picture; a hand moving over one pops it. Counts the pops. | <img src="docs/games/bubbles.jpg" width="240" alt="Bubbles"> |
| Snow | Frost slowly covers the picture; waving wipes it away. Counts how much was wiped. | <img src="docs/games/snow.jpg" width="240" alt="Snow"> |
| Leaves | Leaves fall and can be kept in the air by waving. Counts the seconds they fly. | <img src="docs/games/leaves.jpg" width="240" alt="Leaves"> |
| Peekaboo | "Where are you?" when the child hides (or covers their eyes), "Peekaboo!" when they come back. Counts the finds. Plays with the closest face, or (an option on the page) with everyone in the picture. | <img src="docs/games/peekaboo.jpg" width="240" alt="Peekaboo"> |
| Painting | Anything that moves leaves colour behind on the screen. | <img src="docs/games/painting.jpg" width="240" alt="Painting"> |
| Xylophone | Coloured bars over the camera picture; a hand moving over one plays its note. Counts the hits per bar. | <img src="docs/games/xylophone.jpg" width="240" alt="Xylophone"> |
| Moles | Moles dig holes all over the camera picture (never over a face), peek out, look around for the child and pop up; a wave over one bonks it, and the voice counts. At the goal (set on the Games tab, 3–20; how many come up at once, 1–6) there's a party and it starts again. | <img src="docs/games/moles.jpg" width="240" alt="Moles"> |
| Snake | A shy snake slithers over the camera picture looking for apples. Wave in front of its head and it gets a fright and turns away, so the child herds it to the apple (or, as an option, it follows the hand). Another option makes it look for hands rather than movement, so a hand held still works too: slower, and it falls back to movement when it finds none. Each apple makes it longer and the voice counts; at the goal (3–30) it's full and there's a party. It never dies. | <img src="docs/games/snake.jpg" width="240" alt="Snake"> |

**Small hands on the keyboard**

A key held down does its thing once, not again and again: nothing more happens until it's let go.
A hand on the keyboard (three or more keys down at once) counts as one press of Space, each
game's "do something" key (a new picture, the next colour, a new round), and then the keys do
nothing until every one of them is up again.

**Grown-up controls**

- **Globe** (top right): hold for 3 seconds to choose the language. The choice is remembered.
- **Door** (top left): hold for 3 seconds to log out.
- **Volume and brightness keys** work and show a bar.
- **Up / Down arrows** in the letter and colours games step through every picture in order,
  starting from the one on screen. Handy for checking which photos make sense to a small child.
  Any picture shown has its folder and file name in small print at the top.
- **Left / Right arrows** switch to the next or previous game. A small child presses the arrows
  a lot, so a setting (**The arrow keys need Ctrl**, on the page's Settings; off until you tick
  it) makes all four work only with Ctrl held down; on their own they then do nothing.
- **Backspace** in the letter game goes back to the pictures shown before, up to 30, e.g. to hide
  one that went by (Ctrl + Shift + Delete, below). Pictures switched off since are skipped.
- **Ctrl + Shift + Delete** while a picture is on screen hides it: it stays on screen (marked
  "Hidden" in small red letters), but doesn't come up again. Press it again to show it again.
  See [Hiding and removing a picture](#hiding-and-removing-a-picture).
- **Ctrl + Shift + Insert** opens the grown-ups' page: see below.
- **Print Screen** saves a screenshot of the screen. See [Screenshots](#screenshots), and
  please read the privacy note there.

## The grown-ups' page

A web page for the pictures, the words, recordings and the settings, used from a phone or a
computer on the same home network. No Linux needed. The page is in English, Swedish, Finnish, German
or Spanish: the phone's or computer's own language at first, then whatever is chosen under
Settings, **This page** (kept per browser, so each grown-up can have their own; the
language on the laptop is separate). The translations are new: corrections are welcome, in
`arthurios/admin_page/lang/` (see [Adding a language](#adding-a-language), step 5).

![The Pictures tab of the grown-ups' page: the word digger opened, with its phrases in four languages and its seven photos](docs/page/pictures.jpg)

*The Pictures tab, with "digger" opened. The photos are from this repository; each is credited in
[content/CREDITS-PICTURES.md](content/CREDITS-PICTURES.md), and the screenshot is under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).*

1. On the laptop, press **Ctrl + Shift + Insert**. A QR code with a 6-digit code appears in the
   top right corner:

   ![The app with the grown-ups' page box: a QR code, the code 123 456, the address, and "Ctrl+Shift+Insert closes it"](docs/page/qr.jpg)

   *(Made-up address and code. Photo: "Slussen Stan May 2015" by Arild Vågen,
   [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); the screenshot is under the same license.)*
2. Scan the QR code with your phone's camera (or type the address and the code shown).
3. Make your changes. Each one shows on the laptop a moment later (about two seconds after the
   last change), without a restart, and the picture on screen stays put. There's nothing to
   save: every change is saved as you make it (settings show "✓ Saved" next to the box).
4. When you're finished, press **Close page**. That only switches the page off.

![The grown-ups' page: a photo of a digger opened, with its colour, what else it shows, where to move it, and its credit](docs/page/photo.jpg)

*Tapping a photo opens it with everything you can do to it. Photo: "Caterpillar 330 excavator on a
pile of dirt" by Matthew T Rader, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/);
the screenshot is under the same license.*

The page is off the rest of the time: it switches off at Close page, at Ctrl + Shift + Insert, or after
an hour without use, and every time it is switched on it gets a new code. It is always off after
the app restarts or the laptop reboots, even if it was on before.

A phone or computer that has logged in stays logged in until it hasn't used the page for 24
hours, also across restarts and reboots, so opening the page again doesn't need the code (the
laptop then only shows the small red note). The laptop keeps only a hash of each login, in
`/var/cache/arthurios/admin/sessions.json` (readable by the child's account only); deleting that
file logs everyone out. Over SSH,
`tools/admin-on.sh` switches it on and prints the address and the code (the child must be
logged in, and you must be in the child's group).

On the page:

- **Pictures:** at the top, **🕘 Recently on the laptop**: the last 30 pictures that came up on
  the laptop, newest first, with the word each was shown as. Tap one to switch it off, move it or
  anything else, without searching for it. It updates by itself while the page is open, and is kept
  in memory only, so it starts empty after the app restarts. Below it, a tree of categories, words and pictures. A green dot means the word shows in
  the app; tap it to switch the word's pictures off (a red ✕), and each picture has its own dot
  too (see [Hiding and removing a picture](#hiding-and-removing-a-picture)). The language badges
  (**sv fi en**) show which languages have a name for it (red and crossed out: missing).
  **Tap a picture to open it**: big, with everything you can do to it in one panel. **▶ Show on
  the laptop** shows it exactly as the child would find it (the letter first, then the picture and
  its word, spoken; **💻** in the corner of each picture in the list does the same without opening
  it); switch it off or on, give it a colour for the colours game, say what else it
  shows, move it to another word, or remove it (moved to the archive, not deleted). It also shows
  the photo's credit: its Commons page, who took it and its license.
  **‹ ›** on the photo (or ← → on the keyboard, or a swipe on a phone) go to the next photo of the
  same word, or the same colour; after **Remove** the next one opens. Everything else
  for a word or a category is in its **⋯** menu. Add photos straight from the phone's camera or
  gallery (they are made smaller and turned the right way up). The bar at the top has the search,
  **All / Switched off / Removed**, **Import photos** and **+ New category**; what each mark means
  is in the key at the bottom.
  The long word lists (**Move to**, **Also shows**, **…or it's a photo of**, **Put back** into)
  open with a box to type in: the first letters of a name in any language, or of a category, find
  the word wherever it is (`ko` finds cow, *ko*, and dog, *koira*).
  At the bottom, **🎨 colours** lists every photo that has a colour, by colour (as the colours game
  sees them); the colours themselves are fixed, with their names in the language files.
- **Adding new things:** **Add new photos** in a category's **⋯** menu. Each photo becomes a new word of
  its own, with no names yet, so it doesn't show in the app. It waits under **Needs names** at the
  top, with its thumbnail and a box for each language: fill in what you know and press **Save**
  (or Enter). The word then gets its folder name from the name (`new-3` becomes `train`). If it's
  another photo of something already there, pick that word from **…or it's a photo of** instead.
  If a name you type is already a word's name (in any category, ignoring en/ett/der/die/das), a
  line under the boxes says so, with **Put it there**, so the photo joins that word instead of
  making a second one; saving it as a new word anyway is refused. In **To sort**, after you file a
  photo, the next ones ask "Is this a fish too?", and **Yes, put it there** files it the same way.
  More photos of the same thing: **Add photos of this** in the word's **⋯** menu.
  **Also shows** in a picture's panel lists the other things in it (see
  [One photo, several words](#one-photo-several-words)).
- **Find photos:** search **Wikimedia Commons** or **Openverse** (Flickr, museums and other
  collections together: many more photos, less carefully sorted) and add them straight to a word (**Add to**),
  or to **To sort** to name them there. Only freely licensed photos are shown, and each one keeps
  its title, author and license in `.sources/<n>.json` next to it, which moves with the photo; the
  credits list (`content/CREDITS-PICTURES.md`) is made from those files. **Find photos of it** in a
  word's **⋯** menu searches for that word. Photos you have already are marked "✓ here". Tap a
  result to see it big, with its credit and **+ Add** under it; ‹ ›, ← →, the mouse wheel or a
  swipe go to the next one.
  The third choice, **🔗 From a link**, takes a picture from anywhere else: **🦆 Search DuckDuckGo ↗**
  opens its image search in a new tab with the words typed (or use Google or any website), then
  **Copy image address** (or copy the page's address) and paste it in the box. The laptop fetches it
  and shows it, with where it's from and its size, before **+ Add** can be pressed (and says so if
  you have it already). Such pictures usually belong to someone, so
  they are kept **private**: they come up at home, but are never copied to GitHub (their
  `.sources` file says `"private": true`, with the link). Only addresses on the internet are
  fetched, never the laptop or the home network. Only the search words, or the pasted link, leave
  the laptop.
- **Words:** every word in every language, as a table with a thumbnail. ▶ plays what the voice will say.
  When the voice says a word wrong, write how it should sound in `[[ ]]` after it: `Joakim [[Jo-aakim]]`.
  Only the voice uses that part; the screen shows "Joakim". For the sounds themselves (eSpeak's phonetic
  letters, as Piper uses), put slashes inside: `sju [[/ʂˈʉː/]]`.
  The whole list can be downloaded as `words.csv`, filled in with any spreadsheet program
  (a translator adding a language, say), and uploaded again.
- **Games:** the games in the icon row, as rows with a rough age ("2+"): tick to switch one on or off, and
  drag ⠿ (or use the arrow keys on it) to change the order. The first one is where the laptop starts.
  Below that, each game's options and what it says.
- **Settings:** which languages the globe offers, the
  highest volume (the volume bar on the laptop shows the part above it in red), when the screen
  goes dark and the app logs out, the voices, and for checking: whether Up / Down also show
  switched-off pictures, and the camera games' movement rings. **Restart** and **Shut down** the
  laptop are in the top bar, beside Close page, each asking first. So is 🌐, which changes the
  language on the laptop right away (the same as holding the globe there); it offers the languages
  ticked here. Shutting down needs no extra permissions: Ubuntu lets
  the session on the screen (the child's) power off, as its own power menu would. After a shut
  down, someone has to press the power button to start it again.
- **Screenshots:** take a screenshot of the laptop's screen, and see, download or delete the
  screenshots (tap one to see it big; ‹ ›, ← → or a swipe go to the next). See [Screenshots](#screenshots).

## Recording your own voice

On the grown-ups' page, **🎤 Record** under a word opens the recording page: for each language,
**● Record**, say the word (or the whole phrase), **■ Stop**, listen, **Save**. Silence at both
ends is cut off and the loudness evened out. From then on the app plays the recording instead
of the computer voice. **Delete** brings the voice back (the recording goes to the archive), and
a sound file (`.mp3`, `.ogg`, `.wav`) can be uploaded instead. Recordings are saved in the word's
folder as `sv.wav`, `fi.mp3` and so on; in a private category they stay private.

**Why a second address, and the certificate warning.** Browsers only let a page use the
microphone over a secure (HTTPS) connection. HTTPS needs a certificate, and a certificate that
browsers trust needs an internet domain name, which a laptop on a home network doesn't have.
So the laptop makes its own certificate (`/var/cache/arthurios/admin/tls/`, readable by the
child's account only; made again when the laptop's address changes), and the page also listens
on HTTPS at port 8443, for recording. The connection is encrypted, but the browser can't check
who made the certificate, so the first time a phone or computer opens it, it warns that the
connection isn't private. That's expected here: choose "Advanced" / "Show details", then
"Proceed" / "Visit this website". **Record** passes the login over with a one-time link, so
there's no second code.

The alternatives, if the warning is a problem: install the laptop's certificate on each phone
as trusted (Settings → certificates; fiddly, and different on every phone), or give the laptop
a real domain name and a Let's Encrypt certificate (needs a domain and some setup). Uploading a
sound file works without HTTPS.

### Testing the camera games

Settings → **For testing** → **Show movement in the camera games** draws, over any camera game,
rings where the camera sees movement (the same movement the game reacts to), green dots on the
faces it finds, and the areas the game listens to (the xylophone's bars, the moles' heads, and
the face areas moles stay away from). Handy for seeing why something did or didn't react.
Switch it off again for the child.

### What the games say

The **Games** tab on the page sets what the games say, per language. For now that's peekaboo:
the line when the child comes back ("Peekaboo!") and the line while they're hiding ("Where are
you?"). Each line can have several versions, and the game picks one at random each time, never
the same one twice in a row:

- **texts**, said by the computer voice: type one and press **Add**. Without any of your own,
  the language's standard text (in grey) is used;
- **recordings**: **🎤 Record** opens the recording page for that line ("Where is Arthuri?!" in
  your own voice), or upload a sound file. Each one saved is added as another version.

The dot by each version switches it off (a red ✕) without deleting it, and on again: the standard
text and your recordings too. If every version of a line is off, the game says nothing there.

The texts are kept in `settings.json` (`game_lines`, and the switched-off ones in `game_lines_off`), and the recordings in
`/srv/arthurios/sounds/<game>/<language>/` as `found-1.wav`, `hidden-2.wav` and so on. The
recordings are personal (a name, a family voice), so they live outside the pictures and are
never copied to the repository. When a recording is played for "Peekaboo!", the screen shows
the first text.

## Screenshots

**Print Screen** on the laptop, or **Take a screenshot now** on the grown-ups' page, saves
exactly what is on the screen as a PNG file in `/srv/arthurios/screenshots/`
(`screenshot-<date>-<time>.png`). A short note on the screen says it was saved. Useful for
showing a bug, or for keeping a nice moment.

![The Screenshots tab: nine screenshots of the games, each with Download and Delete](docs/page/screenshots.jpg)

*The Screenshots tab. These "screenshots" are the pictures from
[What the child can do](#what-the-child-can-do), with the same stand-in photo for the webcam
(Basile Morin, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)), not real ones.*

> **Privacy: please read.** In the camera games (masks, peekaboo, bubbles, painting,
> xylophone, snow, leaves) the screen shows the webcam picture, so **a screenshot is a photo of
> your child**, and of whoever else is in the room. Treat the screenshots like any family photo:
>
> - They stay on this laptop. Nothing is uploaded anywhere. The folder can only be read by the
>   child's account and the parent account in its group (mode 2770), and the screenshots are
>   never part of the pictures, so they never go to git or into `content/`.
> - Only someone logged in to the grown-ups' page (with the code from the laptop's screen) can
>   see or download them. Once downloaded to a phone or computer, they are as private as that
>   device is, and may end up in its photo backup.
> - The child can press Print Screen by accident. Only the newest 200 are kept (older ones are
>   deleted), but look through them now and then and delete what you don't want kept.
> - If you fork this or show someone the laptop, remember the folder is there.
> - A screenshot taken while the grown-ups' page is starting shows its QR code and 6-digit code.
>   That code only works until the page is closed, so an old screenshot can't open the page.

From a terminal: `ls /srv/arthurios/screenshots/` (as the child's account, or as a member of its
group), and `rm` to delete.

The page has no password of its own: the code on the laptop's screen is the key, so only
someone next to the laptop can open it. It uses plain HTTP, so use it on your home network only.

## Making your own games

Games can be added without touching the app: each is one Python file that describes itself
(its name in each language, what it says, its options) and draws with pygame. Put add-ons in
`/srv/arthurios/games/`, restart the app, and switch them on in the page's Settings; their
options and lines then show on the Games tab. **Sparkles** is installed there as an example
(off until switched on), and the built-in **Moles** is written the same way, as a complete
example. See [docs/making-a-game.md](docs/making-a-game.md).

Add-ons are programs that run as the child's account, so only install games from people you
trust. The app only loads them from files that account can't change, so the grown-ups' page
can never be used to add code.

## Why Linux

ArthuriOS is meant for the laptop that's already in a drawer. Many older laptops can't run
Windows 11, which needs a newer processor and a TPM 2.0 chip, and Windows 10 no longer gets
security updates. Older Macs are dropped from macOS updates after some years, whether or not
they still work well. Linux runs on all of these, gets security updates for years, and costs
nothing. That makes it the best choice for a first computer made from an old one.

### Putting Linux on the laptop

ArthuriOS is developed on **Ubuntu 24.04 LTS** (desktop), and `install.sh` is written for it:
it uses `apt`, GDM (Ubuntu's login screen) and `ufw`. Other systems built on Ubuntu or
Debian with GDM should work with small changes; on anything else, expect to adapt the script.

Installing Linux itself is best explained by the people who make it, so follow their guides:

- Ubuntu: [Install Ubuntu Desktop](https://ubuntu.com/tutorials/install-ubuntu-desktop)
  (the official tutorial; other systems have their own).

What you need to install Linux:

- **A USB stick** of 8 GB or more. It's wiped when the installer is written to it.
- **A backup of anything on the laptop you want to keep.** Installing Linux as the only
  system erases the disk.
- **The laptop plugged in**, and a network connection (Wi-Fi works; a cable is easiest).
- A way to start the laptop from the USB stick: usually a key pressed right after switching
  on (often F12, F2, Esc or a small button beside the power button; the guide and the
  laptop's manual say which). Secure Boot can stay on.
- Enough for Ubuntu itself: its guide asks for about 4 GB of RAM and 25 GB of disk. ArthuriOS
  needs only about 1 GB more (see Requirements below).

During the installation, create **your own account** (the grown-up's, with a password and
admin rights). The child's account comes later, in [Installing](#installing).

## Full System Requirements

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
   word in advance (on the laptop itself; see [How it works](#how-it-works)), and adds the login session "ArthuriOS". It also turns on the firewall (ufw):
   nothing may connect in except SSH, and the grown-ups' page from home-network addresses
   (skip this with `sudo FIREWALL=no ./install.sh`).

3. Make the child's account use the ArthuriOS session (find the user's number with `id -u arthuri`):

       sudo busctl call org.freedesktop.Accounts /org/freedesktop/Accounts/User1001 \
           org.freedesktop.Accounts.User SetSession s arthurios
       sudo systemctl restart gdm      # logs everyone out

After a `git pull`, run `sudo ./install.sh` again. It keeps the pictures you have deleted
deleted; `sudo ./install.sh --pictures` brings back any base pictures that are missing.

## Pictures

The pictures live in `/srv/arthurios/pictures/`. The grown-ups' page is the easy way to change
them. To add a batch, use **📥 Import photos** at the top of the Pictures tab and select as many
as you like: they wait under **To sort**, one card each. Choose a category (it remembers the last
one), type the name and press Enter, and the next card is ready; or pick the word a photo is
another picture of. Photos waiting there don't show in the app.

Beside each name box, **⇅** copies the name into the other empty boxes (for names and brands),
and **🌐** translates it into the other languages, with *en/ett* and *der/die/das*. The
translations come from Wiktionary, kept on the laptop as a small word list
(`arthurios/dictionary/`, made by `tools/make_dictionary.py`): the word you type is looked up
there, and nothing is sent to the internet. When a word has several meanings ("bat"), you pick
one. The filled-in names are suggestions, shown in yellow until you change or save them.

This is how the pictures are kept:

    pictures/
      words.csv                the words in each language: one row per word
      pictures.csv             settings for single pictures: their colour, and "also" (below)
      family/                  private: the family's own photos (see below)
      .inbox/                  imported photos waiting on the page's "To sort" list (not shown)
      vehicles/                a category (any name)
        fire-engine/           a word: the folder name is the word's id in words.csv
          1.jpg  2.jpg ...     its pictures (any file names)
          sv.mp3               own recordings, if you like: <language>.mp3 (.ogg, .wav)
          .sources/1.json      where a photo comes from (author and license)

`words.csv` has one column per language:

| word | sv | fi | en | What the app says |
|---|---|---|---|---|
| fire-engine | brandbil | paloauto | fire engine | Be som en brandbil! / Pee niin kuin paloauto! / F is for fire engine! |
| lion | ett lejon | leijona | lion | Ell som ett lejon! / Äl niin kuin leijona! / L is for lion! |
| granny | Mormor | Mummi | Granny | Emm som Mormor! / Äm niin kuin Mummi! / G is for Granny! |

- The first letter of the word decides the letter, so the same picture can come under
  different letters in different languages.
- Swedish words that take "ett" are written with `ett ` in front. A capital first letter
  marks a name, said without "en"/"ett".
- German words are written with their article: `der Apfel`, `die Banane`, `das Auto`. The
  article isn't said with the letter ("A wie Apfel!"), but the colours game needs it ("Ein roter
  Apfel!", "Eine rote Banane!", "Ein rotes Auto!"). Without an article it's a name (`Oma`).
- An empty cell means the word isn't used in that language.
- **Own recordings** (`sv.mp3`, `fi.mp3`, `en.mp3` in the word's folder) are played instead of
  the voice. Lovely for family members saying their own names.
- Uploads are saved as JPEG (at most 1280 px). Transparent parts of a PNG become white.
- Pictures in a category called `family`, `familj` or `perhe` are not used for counting, and
  are never copied to the repository. `install.sh` creates `family/` so it's ready for uploads.
- New pictures show up straight away when added on the page; added by hand, the next time the
  app starts. Their speech is made in the
  background, or straight away with:

      cd /opt/arthurios/app && sudo -u arthuri /opt/arthurios/venv/bin/python -m arthurios.tts

### One photo, several words

A photo often shows more than one thing: dad holding the child in front of a train is both
"daddy" and "train". Keep the file in one place (`family/daddy/1.jpg`) and list the other words
in the `also` column of `pictures.csv`, separated by `;`:

    picture,colour,also
    family/daddy/1.jpg,,train;arthuri

On the grown-ups' page: **+ Also shows…** under the picture. The photo then also comes up for
"train" (under T in English, under T for "tåg" in Swedish, and so on), with that word's name and
recordings. It stays in its own folder and category, so a family photo stays private and out of
the counting game even when it shows for "train". A word's tree entry lists the photos filed
elsewhere that also show it, with **Not for this word** to undo.

### Hiding and removing a picture

**Hiding** switches a picture off without moving it. While a picture you don't want is on screen
(in the letter, number or colours game), press **Ctrl + Shift + Delete**. The picture stays where
it is, marked "Hidden" in small red letters under the file name, so you can carry on with
Up / Down, or press Ctrl + Shift + Delete again if it was a mistake. It won't come up again in
the games. Up / Down still step through hidden pictures, so you can find one and show it again
(untick **Up / Down also show switched-off pictures** in Settings to skip them there too).
On the grown-ups' page it's the dot by each picture: a green dot means it comes up, tap it and it
turns into a red ✕ (switched off, the picture looks faded), tap again to switch it back on. The
dot by a word switches all its pictures, and **Switched off** at the top lists the ✕ ones.
The app and the page share one setting (the `hidden` column in `pictures.csv`, `yes`), so it
doesn't matter where you switch a picture off.

To move a whole word to another category (or a new one), use **Move to another category** in its **⋯** menu: its
photos, recordings, colours and "also shows" go with it.

To move a photo to a word that doesn't exist yet, choose **+ New word** in the category's **⋯** menu: the
new word appears at the top under "Needs names"; once it has a name it's in every **Move to…**
list. (It doesn't show in the app until it has a picture.)

A word with no pictures left gets **Remove this empty word** in its **⋯** menu (it also goes from
`words.csv`; not while another photo still "also shows" it), and a category with no words left
gets **Remove this empty category** in the category's **⋯** menu. Anything still in the folder, such as a recording, is moved
to the archive like a removed picture.

**Removing** is for good: **Remove** on the grown-ups' page. Even then nothing is really
deleted: the picture and its source details are moved to `/srv/arthurios/archive/removed/`
(same folder layout), and `removed.log` there lists what was removed and when. To bring one back,
choose **Removed** at the top of Pictures and press **Put back** (or put it into another word).

From a terminal: every picture on screen has its path in small print at the top, for example
`vehicles/car/6.jpg`. Up / Down step through all the pictures and also show the number, e.g.
`(312/844)`. Delete the file, and it's gone after the app restarts:

    rm /srv/arthurios/pictures/vehicles/car/6.jpg

`sudo ./install.sh` won't bring deleted pictures back, unless you run it with `--pictures`.

### Keeping personal pictures private

`.gitignore` keeps folders named `family`, `familj`, `familjen` and `perhe` out of git, as well
as `commercial` (for copyrighted characters from toys and TV shows), recordings, voices and logs.
If you fork this, put photos of real people only in the family folders, and anything from a
shop or a TV show only in `commercial`.

`tools/base_pictures.py` refreshes `content/pictures/` from the pictures in use on the
computer. It only takes photos that have source details (from `tools/commons.py`), scales
them down to 1280 px, never takes the private folders, keeps only the words (and `also`
entries) for pictures in the repository, so family names don't leak, and rewrites
`content/CREDITS-PICTURES.md`. Screenshots are never in the picture folder.

### Finding more photos

The easiest way is the **Find photos** tab on the grown-ups' page (see above): search Wikimedia
Commons or Openverse, then **+ Add**; or choose **From a link** and paste a picture's address.
From a terminal, `tools/commons.py` searches Wikimedia Commons for freely licensed photos and saves their
author and license with them, either as candidates to choose from or straight into a word folder:

    python tools/commons.py --into /srv/arthurios/pictures/animals/spider 5 "spider"

`tools/review.py` and `tools/contact_sheet.py` make contact sheets of photos to choose from.

## Languages

Swedish, Finnish, British English, German and Spanish. Which ones the globe offers is set on the
grown-ups' page (Settings). German is there but switched off on an existing installation until
you tick it. The German voice is Piper's `de_DE-thorsten-medium` (others, such as `de_DE-kerstin-medium`, can
be tried on the page under Settings, Voices); the letters have no Ü key, so German words starting with Ü don't come up.

For Finnish, Piper's own list has only `fi_FI-harri-medium` (the standard). The page also offers
`fi_FI-asmo-medium`, a community voice by [Asmo Koskinen](https://huggingface.co/AsmoKoskinen/Piper_Finnish_Model)
that many find clearer. It is CC BY-NC 4.0: fine at home, not for commercial use. More voices from
outside Piper's list go in `OTHERS` in `arthurios/voices.py`.
Spanish (Spain) is off until ticked too. Its voice is `es_ES-davefx-medium` (Piper has no female voice from
Spain; `es_AR-daniela-high` from Argentina and the Mexican ones can be tried on the page), and there is no Ñ key.

On the page, the Words tab shows how many words have a name in each language, and which
language columns to show (pick the one you're filling in, and one to translate from).

### US English

The English is British: the voice is Piper's `en_GB-alba-medium`, Z is "Zed", and the words
are things like *lorry*, *digger* and *courgette*. To make it American:

1. **Voice.** Pick a US voice from the [Piper voice list](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US),
   for example `en_US-amy-medium` or `en_US-lessac-medium`. Add its `.onnx` and `.onnx.json`
   files to the voice list in `install.sh` and set `voice=` in the `EN` block of
   `arthurios/lang.py`.
2. **Letters.** In the same block, change `"Z": "Zed"` to `"Z": "Zee"`.
3. **Words.** Change the English column on the grown-ups' page (Words) or in `words.csv`.
   In the base pictures these differ: aeroplane → airplane, bin lorry → garbage truck,
   cockerel → rooster, courgette → zucchini, digger → excavator, dumper truck → dump truck,
   elk → moose, lorry → truck, motorbike → motorcycle, teddy → teddy bear.
4. Run `sudo ./install.sh` so the new speech is made, and restart the app.

### Adding a language

Each language is one data file, `arthurios/languages/<code>.json`; no Python needed.

1. **Copy a file** that works like the new language (`en.json` for a language without articles
   before nouns, `sv.json` or `de.json` for one with them), name it after the language code
   (e.g. `nl.json`), and translate it:
   - `name` (said when switching to it), `order` (place in the picker), `flag`
     (`nordic` with `background`/`cross` colours, `stripes` with a list of `colours` and
     optionally `"vertical": true`, or `union_jack`);
   - `voice` (a [Piper voice](https://huggingface.co/rhasspy/piper-voices/tree/main) name),
     `voice_locales` (which voices the page offers) and `speed` (higher = slower);
   - `words`: the `articles` the words in `words.csv` start with (`der`, `die`, `das`), the
     article for a word written without one (`no_article`, Swedish "en"), whether a capital
     letter makes a name (`capital_is_name`), whether the article is said in the phrase
     (`say_article`), and a `help` line and an `example` for the page; for the page's 🌐
     Translate button, `gender_articles`: the article a word gets from its gender in Wiktionary
     (`m`, `f`, `n`, `c` = common, `p` = plural), e.g. `{"m": "der", "f": "die", "n": "das"}`, or
     `{"n": "ett"}` in Swedish, where "en" words are written bare (and `lookup_drop`: words to
     ignore before looking a name up, English "a", "the");
   - `phrase`, e.g. `"{letter} is for {word}!"` (`{article}` too, if it's said);
   - `letters` (how the voice should say each letter: check by ear, and use phonemes like
     `"[[ ˈeɪ ]]"` where the voice gets one wrong), `numbers`, `counting` (10 to 20, for the
     games that count), `slow` (texts said at another speed). Every letter on the keyboard needs
     an entry, Å Ä Ö too, even where the language has no words starting with them;
   - `colours`: the plain form under `""` plus a form per article (`"der": "roter"`), and
     `colour_phrase`, e.g. `"{a} {colour} {word}!"` with `a` mapping articles to "a"/"ein"/"eine";
     where the colour comes after the word (Spanish `"¡{a} {word} {colour}!"`, "¡una vaca roja!"),
     the screen shows it in that order too;
   - `idle_text`, `tiles` (the names of the games), `says` (peekaboo), `admin` (notes shown on
     the screen for grown-ups).
   Games that keep their own names and lines (moles, snake, add-ons: `names={...}` and
   `Line(..., {...})` in `arthurios/games/`) need the new code added there too; without it they
   use English.
2. **The words:** add a column to `words.csv` with the code as its heading, and fill it in on the
   grown-ups' page (Words: show just the new column and one to translate from) or in a
   spreadsheet program.
3. **Translations (optional):** run `python tools/make_dictionary.py` so the 🌐 button knows
   the new language. It reads the English Wiktionary once (about 530 MB, from kaikki.org) and
   rewrites `arthurios/dictionary/nouns.tsv.gz` with every language that has a file; the
   language code must be the one Wiktionary uses (`nl`, `fr`, ...).
4. Run `sudo ./install.sh`: it downloads the voice and makes the speech. Then tick the language
   under Settings on the page.

5. **The grown-ups' page (optional):** run `python3 tools/page_strings.py --new <code>`. It
   writes `arthurios/admin_page/lang/<code>.json` with every text on the page in English and an
   empty translation beside it; fill them in (keep `{n}`, `{word}` and the like as they are,
   and the `<b>` tags in the longer `#` texts), add the language to `PAGE_LANGS` in
   `arthurios/admin_page/i18n.js`, and install. A text left empty shows in English.
   `python3 tools/page_strings.py` says how complete each language is, `--missing <code>` lists
   what's left, and `--write` adds new texts to every file after the page has changed.

The voice and speed of any language can also be changed on the page (Settings, Voices): ▶ plays
a sample, **Get another voice…** downloads one from Piper's list, and **Use this** saves it to
`settings.json`, which overrides the language file. The speech is then made again in the
background (a few minutes).

## How it works

- `system/arthurios.desktop` goes in `/usr/share/wayland-sessions/`: the "ArthuriOS" login session.
- `system/session.sh` starts the kiosk compositor **cage** with `system/run-app.sh`, which runs
  the app and restarts it if it crashes (it gives up after 5 crashes in a minute). When the app
  exits normally (the door), the session ends and the computer goes back to the login screen.
  The first second or two after logging in is cage starting (a black screen); the app then shows
  the time and three dots while it loads, and logs how long each step took in `app.log`
  (`Ready: imports … first picture …`).
- Speech: [Piper](https://github.com/OHF-Voice/piper1-gpl) (the `piper-tts` package, GPL-3.0, installed alongside, not part of this repository), with the voices `sv_SE-alma-medium`,
  `fi_FI-harri-medium`, `en_GB-alba-medium`, `de_DE-thorsten-medium` and `es_ES-davefx-medium`.
  The speech is made on the laptop itself, never downloaded or kept in this repository: every
  home has its own words, names, languages and voice settings (and family names stay private).
  Each phrase is saved once as a wav file in `/var/cache/arthurios/speech/`, named after the voice,
  speed and text, so changing a word, a voice or its speed makes new speech and leaves the old
  unused. `install.sh` makes what's missing; the app also starts a background job for it when it
  starts and after changes on the page, and a phrase still missing when needed (▶ on the page,
  Find it's questions) is made there and then, after a short pause. The first time takes a
  while on an old laptop (tens of minutes with every language and Find it on); after that, only
  new words. The folder can be deleted at any time: it is all made again.
- Camera games: [MediaPipe](https://ai.google.dev/edge/mediapipe) face landmarks. The camera image
  is levelled per colour channel, as cheap webcams look washed out in room light.
- The grown-ups' page (`arthurios/admin.py`, `arthurios/admin_page/`) runs inside the app, as the
  child's account, using Python's own web server; its settings go to `/srv/arthurios/settings.json`.
- Other settings are in `arthurios/config.py`; each can be overridden with an environment variable
  (`ARTHURIOS_PICTURES`, `ARTHURIOS_ADMIN_PORT` and so on).
- Screenshots: `arthurios/screenshots.py`, saved to `/srv/arthurios/screenshots/`.
- Log: `~/.cache/arthurios/app.log` in the child's home folder.
- To restart the app: `sudo pkill -u arthuri -f "python -W ignore -m arthurios$"`.

The layout can be checked without a screen or camera:

    SDL_VIDEODRIVER=offscreen ARTHURIOS_PICTURES=content/pictures ARTHURIOS_SPEECH_CACHE=/tmp/speech \
      /opt/arthurios/venv/bin/python tools/screenshots.py /tmp/screens sv:B fi:P en:C sv:3 mask:dog

## Questions, ideas and bugs

Found a bug, a picture that shows the wrong thing, or have an idea for a game? Please open an
issue: [github.com/milkmansson/ArthuriOS/issues](https://github.com/milkmansson/ArthuriOS/issues).
Never attach screenshots or recordings that show a child.

## Credits and license

The code is under the MIT license (`LICENSE`). The pictures, voices and sounds have their own
licenses: see `content/CREDITS.md` and `content/CREDITS-PICTURES.md`.
