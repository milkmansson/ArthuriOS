"""The letter game: press a letter, see it big, see something starting with that
letter and hear what it is. Press a digit and count things.

Keys:  a letter = that letter,  digit 1-9 = count,
       space/enter/click = a random letter,
       up/down arrows = step through all pictures in order (for checking them).
       The file name is shown faintly at the top, so bad pictures can be noted down.
"""

import math
import random
import sys
from collections import OrderedDict

import pygame

from . import content
from .lang import ALPHABET, NUMBERS
from .letters import colors
from .ui import FONT, INK, IDLE_BG, WHITE, Mode, blit_scaled, ease_out_back, lerp, smooth

LETTER_POP = 0.45      # s, the letter "pops" up
ITEM_DELAY_MIN = 1.3   # s before the picture appears
MOVE_TIME = 0.5        # s, the letter moves aside
INPUT_LOCK = 0.8       # s before the next key press counts
COUNT_STEP = 0.9       # s, shortest time between things when counting
COUNT_GAP = 0.3        # s pause after each number word before the next
IMAGE_BOX = 0.70       # picture height, share of the area
BROWSE_LOCK = 0.25     # s between pictures when stepping with up/down
HISTORY = 30           # pictures Backspace can go back through

# How many things per row when counting.
COUNT_ROWS = {1: [1], 2: [2], 3: [3], 4: [2, 2], 5: [3, 2], 6: [3, 3],
              7: [4, 3], 8: [4, 4], 9: [3, 3, 3]}


class LetterGame(Mode):
    key = "abc"

    def __init__(self, shell):
        self.shell = shell
        self.W, self.H = shell.W, shell.area_h     # the area above the icon row
        H = self.H
        self.font_letter = pygame.font.Font(FONT, int(H * 0.66))
        self.font_word = pygame.font.Font(FONT, int(H * 0.15))
        self.font_idle = pygame.font.Font(FONT, int(H * 0.10))
        self.font_idle_abc = pygame.font.Font(FONT, int(H * 0.18))
        self.font_label = pygame.font.Font(FONT, max(11, int(H * 0.014)))
        self.number_pictures = content.for_numbers(shell.pictures)
        self.glyph_surfs = {}
        self.img_cache: OrderedDict = OrderedDict()
        self.history = []          # the pictures shown lately, oldest first (Backspace goes back)
        self.back = 0              # how many steps back from the newest we are
        self.history_lang = None
        self.reset()
        self.set_lang()

    def reset(self):
        self.state = "idle"        # idle | letter | item | number | count
        self.letter = None         # the letter or digit being shown
        self.item = None
        self.count_picture = None
        self.count_said = 0
        self.count_times = []      # when each thing appeared
        self.next_count_at = 0.0
        self.t_letter = 0.0
        self.t_item = 0.0
        self.item_at = 0.0
        self.word_surf = None
        self.image_surf = None
        self.label_surf = None

    def set_lang(self):
        if self.history_lang != self.shell.lang:      # the words would be in the other language
            self.history, self.back, self.history_lang = [], 0, self.shell.lang
        self.items = content.by_letter(self.shell.pictures, self.shell.lang)
        # all pictures in order (folder, then file name), for stepping with up/down
        self.browse_list = [content.Item(p, self.shell.lang) for p in self.shell.pictures
                            if self.shell.lang in p.words and p.words[self.shell.lang].letter in ALPHABET]
        self.browse_pos = -1
        # Word first, then one of its photos, so a word with 19 photos doesn't come up 19 times
        # as often as a word with one. Each word once (shuffled) before any comes back, per letter
        # and for the space bar; a word's photos take turns the same way.
        self.word_queues: dict = {}     # letter (None = space bar) -> word ids still to come
        self.photo_queues: dict = {}    # word id -> image paths still to come
        self.pick_note = ""
        print(f"Pictures: order starts over ({self.shell.lang}, {len(self.browse_list)} pictures)", flush=True)
        self.reset()

    def enter(self, now):
        self.reset()

    def current_picture(self):
        """The picture on screen right now, if any (for removing it)."""
        if self.state == "item" and self.item:
            return self.item.picture
        if self.state == "count" and self.count_picture:
            return self.count_picture
        return None

    # What reset() clears, kept over a refresh so the screen doesn't change.
    KEEP = ("state", "letter", "item", "count_picture", "count_said", "count_times", "next_count_at",
            "t_letter", "t_item", "item_at", "word_surf", "image_surf", "label_surf", "next_colour")

    def refresh(self):
        """New pictures and words (from the page): new lists, but what's on screen stays."""
        self.number_pictures = content.for_numbers(self.shell.pictures)
        saved = {k: getattr(self, k) for k in self.KEEP if hasattr(self, k)}
        pos = self.browse_pos
        self.set_lang()
        for k, v in saved.items():
            setattr(self, k, v)
        if pos >= 0:
            self.browse_pos = min(pos, len(self.browse_list) - 1)

    def forget(self):
        """A picture was removed: rebuild the lists, but keep the place when stepping through."""
        pos = self.browse_pos
        self.number_pictures = content.for_numbers(self.shell.pictures)
        self.set_lang()
        self.browse_pos = pos - 1 if pos >= 0 else -1

    def show_picture(self, picture, now) -> bool:
        """Shows this picture just as when the child finds it: the letter first, then the picture
        and its word (tapped on the grown-ups' page). False if it has no name in this language."""
        if self.shell.lang not in picture.words:
            return False
        item = content.Item(picture, self.shell.lang)
        self.letter = item.letter
        self.item = item
        self.log_pick("page", item.letter, item)
        self.remember(item)
        self.state = "letter"
        self.t_letter = now
        self.show_item(item, None)
        dur = self.say(self.shell.L.letter_text(item.letter))
        self.item_at = now + max(ITEM_DELAY_MIN, dur + 0.4)
        return True

    # ---------- choosing a letter and a thing ----------

    def next_item(self, letter):
        return self._pick(letter, self.items.get(letter) or [])

    def next_any(self):
        """The next picture for the space bar. (Choosing a letter first would show the few Q
        pictures as often as the hundred B ones; choosing a word first keeps it even.)"""
        return self._pick(None, self.browse_list)

    def _pick(self, key, items):
        hidden = getattr(self.shell, "hidden", set())        # switched off (Ctrl+Shift+Delete)
        groups: dict[str, dict] = {}                          # word id -> {image: item}
        for it in items:
            if it.picture.image not in hidden:
                groups.setdefault(it.picture.word_id, {})[it.picture.image] = it
        if not groups:
            return None
        now_word = self.item.picture.word_id if self.item else None
        now_image = self.item.picture.image if self.item else None
        words = [w for w in self.word_queues.get(key) or [] if w in groups]
        if not words:
            words = list(groups)
            random.shuffle(words)
            # the same thing twice in a row feels like nothing happened
            if len(words) > 1 and words[-1] == now_word:
                words.insert(0, words.pop())
        word = words.pop()
        self.word_queues[key] = words
        photos = groups[word]
        q = [i for i in self.photo_queues.get(word) or [] if i in photos]
        if not q:
            q = list(photos)
            random.shuffle(q)
            if len(q) > 1 and q[-1] == now_image:
                q.insert(0, q.pop())
        image = q.pop()
        self.photo_queues[word] = q
        self.pick_note = f"{len(words)} words and {len(q)} of its {len(photos)} photos still to come"
        return photos[image]

    def log_pick(self, how, letter, item):
        """One line per picture in app.log, to see how even the choice really is."""
        if item is None:
            print(f"Picture: {how} {letter} -> nothing", flush=True)
            return
        img = item.picture.image
        print(f"Picture: {how} {letter} -> {item.picture.word_id} "
              f"{img.parent.parent.name}/{img.parent.name}/{img.name}"
              + (f" ({self.pick_note})" if how != "page" else ""), flush=True)

    def random_letter(self):
        choices = [c for c in ALPHABET if self.items.get(c) and c != self.letter]
        return random.choice(choices or list(ALPHABET))

    def locked(self, now):
        return self.state != "idle" and now - self.t_letter < INPUT_LOCK

    def say(self, text):
        return self.shell.sounds.speak(self.shell.lang, text)

    def trigger(self, letter, now, item=None, how="key"):
        if self.locked(now):
            print(f"Picture: {how} {letter} ignored (still showing the last one)", flush=True)
            return
        L = self.shell.L
        self.letter = letter
        self.item = item or self.next_item(letter)
        self.log_pick(how, letter, self.item)
        self.remember(self.item)
        self.state = "letter"
        self.t_letter = now
        self.show_item(self.item, None)
        dur = self.say(L.letter_text(letter))
        self.item_at = now + max(ITEM_DELAY_MIN, dur + 0.4)

    def show_item(self, item, pos):
        self.image_surf = self.load_image(item.picture.image, self.image_box()) if item else None
        self.word_surf = self.render_word(item) if item else None
        self.label_surf = self.render_label(item, pos) if item and getattr(self.shell, "show_labels", True) else None

    def image_box(self):
        return (self.W * 0.62, self.H * IMAGE_BOX)     # (width, height) the picture must fit in

    def remember(self, item):
        """A picture came up (not by going back): it goes on the end of the history."""
        if item is None:
            return
        self.history.append(item)
        del self.history[:-HISTORY]
        self.back = 0

    def go_back(self, now):
        """Backspace: the picture before the one on screen (up to HISTORY back), straight away,
        e.g. to switch it off with Ctrl+Shift+Delete. Pictures moved, removed or switched off since
        are skipped (Up / Down can still show switched-off ones, marked: the browse_hidden setting)."""
        if self.state != "idle" and now - self.t_letter < BROWSE_LOCK:
            return
        hidden = getattr(self.shell, "hidden", set())
        gone = lambda it: not it.picture.image.exists() or it.picture.image in hidden
        k = self.back + 1
        while k < len(self.history) and gone(self.history[-1 - k]):
            k += 1
        if k >= len(self.history):
            return
        self.back = k
        self.show_now(self.history[-1 - k], None, now)

    def show_now(self, item, pos, now):
        """Shows a picture and its word at once, without the letter step."""
        self.item = item
        self.letter = item.letter
        self.state = "item"
        self.t_letter = now
        self.t_item = now - MOVE_TIME          # the letter is already in place
        self.show_item(item, pos)
        if item.sound:
            self.shell.sounds.play(item.sound)
        else:
            self.say(item.phrase)

    def browse(self, step, now):
        """Up/down: next/previous picture in order, straight away without the letter step."""
        if not self.browse_list or (self.state != "idle" and now - self.t_letter < BROWSE_LOCK):
            return
        # Carry on from the picture on screen (e.g. after pressing B), not from where the
        # last round of stepping ended.
        shown = self.current_picture()
        if shown is not None and (self.browse_pos < 0 or self.browse_list[self.browse_pos].picture is not shown):
            for i, it in enumerate(self.browse_list):
                if it.picture is shown:
                    self.browse_pos = i
                    break
        # Switched-off pictures too (marked "Hidden", to switch them on again), unless the
        # setting says not to.
        hidden = set() if self.shell.settings.get("browse_hidden", True) else getattr(self.shell, "hidden", set())
        for _ in range(len(self.browse_list)):
            self.browse_pos = (self.browse_pos + step) % len(self.browse_list)
            if self.browse_list[self.browse_pos].picture.image not in hidden:
                break
        else:
            return                      # every picture is switched off
        item = self.browse_list[self.browse_pos]
        self.remember(item)
        self.show_now(item, self.browse_pos, now)

    def render_label(self, item, pos):
        path = item.picture.image
        try:
            text = str(path.relative_to(self.shell.pictures_root))
        except (AttributeError, ValueError):
            text = f"{path.parent.name}/{path.name}"
        if pos is not None:
            text += f"   ({pos + 1}/{len(self.browse_list)})"
        surf = self.font_label.render(text, True, INK)
        surf.set_alpha(120)
        return surf

    def trigger_number(self, digit, now):
        if self.locked(now):
            return
        self.letter = digit
        self.state = "number"
        self.t_letter = now
        self.item = None
        hidden = getattr(self.shell, "hidden", set())
        choices = [p for p in self.number_pictures
                   if p is not self.count_picture and p.image not in hidden]
        self.count_picture = random.choice(choices) if choices else None
        self.count_said = 0
        self.count_times = []
        dur = self.say(self.shell.L.number_text(digit))
        self.item_at = now + max(ITEM_DELAY_MIN, dur + 0.4)

    def update(self, now):
        L = self.shell.L
        if self.state == "letter" and self.item and now >= self.item_at:
            self.state = "item"
            self.t_item = now
            if self.item.sound:
                self.shell.sounds.play(self.item.sound)
            else:
                self.say(self.item.phrase)
        elif self.state == "number" and self.count_picture and now >= self.item_at:
            self.state = "count"
            self.t_item = now
            self.next_count_at = now
        if self.state == "count" and self.count_said < int(self.letter) and now >= self.next_count_at:
            # The next thing pops up and the voice counts. The next number word waits
            # until this one has been said, so nothing gets cut off.
            self.count_said += 1
            self.count_times.append(now)
            dur = self.say(L.count_text(self.count_said))
            self.next_count_at = now + max(COUNT_STEP, dur + COUNT_GAP)

    def animating(self, now):
        if self.state in ("idle", "letter", "number"):
            return True
        if self.state == "item":
            return now - self.t_item < 1.2
        if self.state == "count":
            return self.count_said < int(self.letter) or now - self.count_times[-1] < 1.0
        return False

    # ---------- pictures and text ----------

    def glyph_surf(self, glyph):
        """The letter as "B b", or the digit as "3"."""
        if glyph not in self.glyph_surfs:
            color = colors(glyph)[0]
            if glyph in NUMBERS:
                surf = self.font_letter.render(glyph, True, color)
            else:
                up = self.font_letter.render(glyph, True, color)
                low = self.font_letter.render(glyph.lower(), True, color)
                gap = int(self.H * 0.06)
                surf = pygame.Surface((up.get_width() + gap + low.get_width(),
                                       max(up.get_height(), low.get_height())), pygame.SRCALPHA)
                surf.blit(up, (0, 0))
                surf.blit(low, (up.get_width() + gap, 0))
            self.glyph_surfs[glyph] = surf
        return self.glyph_surfs[glyph]

    def render_word(self, item):
        text = item.word.word
        color = colors(item.letter)[0]
        first = self.font_word.render(text[0], True, color)
        rest = self.font_word.render(text[1:], True, INK)
        surf = pygame.Surface((first.get_width() + rest.get_width(),
                               max(first.get_height(), rest.get_height())), pygame.SRCALPHA)
        surf.blit(first, (0, 0))
        surf.blit(rest, (first.get_width(), 0))
        max_w = int(self.W * 0.9)
        if surf.get_width() > max_w:
            f = max_w / surf.get_width()
            surf = pygame.transform.smoothscale(surf, (max_w, int(surf.get_height() * f)))
        return surf

    def load_image(self, path, box):
        bw, bh = (int(box[0]), int(box[1])) if isinstance(box, tuple) else (int(box), int(box))
        key = (path, bw, bh)
        if key in self.img_cache:
            self.img_cache.move_to_end(key)
            return self.img_cache[key]
        try:
            img = pygame.image.load(str(path))
        except (pygame.error, FileNotFoundError) as e:
            print("Could not read picture", path, e, file=sys.stderr)
            return None
        has_alpha = img.get_flags() & pygame.SRCALPHA or img.get_colorkey() is not None
        img = img.convert_alpha()
        pad = 0 if has_alpha else max(4, int(min(bw, bh) * 0.035))
        f = min((bw - 2 * pad) / img.get_width(), (bh - 2 * pad) / img.get_height())
        img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * f)),
                                                 max(1, int(img.get_height() * f))))
        if pad:
            # photos get a white "card" frame with rounded corners
            card = pygame.Surface((img.get_width() + 2 * pad, img.get_height() + 2 * pad),
                                  pygame.SRCALPHA)
            pygame.draw.rect(card, WHITE, card.get_rect(), border_radius=pad * 2)
            card.blit(img, (pad, pad))
            img = card
        self.img_cache[key] = img
        if len(self.img_cache) > 60:
            self.img_cache.popitem(last=False)
        return img

    # ---------- drawing ----------

    def background(self):
        return IDLE_BG if self.state == "idle" else colors(self.letter)[1]

    def draw(self, screen, now):
        W, H = self.W, self.H
        if self.state == "idle":
            self.draw_idle(screen, now)
            return
        surf = self.glyph_surf(self.letter)
        if self.state in ("letter", "number"):
            scale = ease_out_back((now - self.t_letter) / LETTER_POP)
            blit_scaled(screen, surf, (W / 2, H * 0.48), scale)
        elif self.state == "item":
            t = smooth((now - self.t_item) / MOVE_TIME)
            center = (lerp(W / 2, W * 0.165, t), lerp(H * 0.48, H * 0.42, t))
            blit_scaled(screen, surf, center, lerp(1.0, 0.42, t))
            if self.image_surf:
                pop = ease_out_back((now - self.t_item - 0.15) / 0.5)
                blit_scaled(screen, self.image_surf, (W * 0.64, H * 0.45), pop)
            if self.word_surf:
                a = smooth((now - self.t_item - 0.35) / 0.4)
                if a > 0:
                    y = lerp(H * 1.0, H * 0.905, a)
                    ws = self.word_surf
                    ws.set_alpha(int(255 * a))
                    screen.blit(ws, ws.get_rect(center=(W / 2, y)))
            if self.label_surf:
                screen.blit(self.label_surf, self.label_surf.get_rect(midtop=(W / 2, H * 0.012)))
        elif self.state == "count":
            t = smooth((now - self.t_item) / MOVE_TIME)
            center = (lerp(W / 2, W * 0.17, t), lerp(H * 0.48, H * 0.50, t))
            blit_scaled(screen, surf, center, lerp(1.0, 0.7, t))
            self.draw_count(screen, now)

    def draw_count(self, screen, now):
        W, H = self.W, self.H
        n = int(self.letter)
        rows = COUNT_ROWS[n]
        area = pygame.Rect(int(W * 0.33), int(H * 0.13), int(W * 0.62), int(H * 0.84))
        cell = min(area.w / max(rows), area.h / len(rows))
        img = self.load_image(self.count_picture.image, cell * 0.88)
        if img is None:
            return
        y0 = area.centery - cell * len(rows) / 2 + cell / 2
        i = 0
        for r, count in enumerate(rows):
            x0 = area.centerx - cell * count / 2 + cell / 2
            for c in range(count):
                if i < len(self.count_times):
                    pop = ease_out_back((now - self.count_times[i]) / 0.35)
                    blit_scaled(screen, img, (x0 + c * cell, y0 + r * cell), pop)
                i += 1

    def draw_idle(self, screen, now):
        W, H = self.W, self.H
        text = self.font_idle.render(self.shell.L.idle_text, True, INK)
        screen.blit(text, text.get_rect(center=(W / 2, H * 0.32)))
        x0 = W / 2 - H * 0.18 * 1.1
        for i, ch in enumerate("ABC"):
            s = self.font_idle_abc.render(ch, True, colors(ch)[0])
            y = H * 0.62 + math.sin(now * 2.5 + i * 0.9) * H * 0.02
            screen.blit(s, s.get_rect(center=(x0 + i * H * 0.18 * 1.1, y)))

    # ---------- events ----------

    def handle(self, ev, now):
        if ev.type == pygame.TEXTINPUT:
            for ch in ev.text.upper():
                if ch in ALPHABET:
                    self.trigger(ch, now)
                    break
                if ch in NUMBERS:
                    self.trigger_number(ch, now)
                    break
        elif ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_DOWN, pygame.K_UP):
                self.browse(1 if ev.key == pygame.K_DOWN else -1, now)
            elif ev.key == pygame.K_BACKSPACE:
                self.go_back(now)
            elif ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.surprise(now)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.surprise(now)

    def surprise(self, now):
        """Space or a click: any picture."""
        if self.locked(now):
            return
        it = self.next_any()
        if it is not None:
            self.trigger(it.letter, now, it, how="space")
        else:
            self.trigger(self.random_letter(), now, how="space")

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        f = pygame.font.Font(FONT, int(size * 0.42))
        for i, ch in enumerate("ABC"):
            g = f.render(ch, True, colors(ch)[0])
            s.blit(g, g.get_rect(center=(size * (0.22 + i * 0.28), size * 0.52 + (i - 1) ** 2 * -size * 0.04)))
        return s
