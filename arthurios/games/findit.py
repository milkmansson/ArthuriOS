"""Find it: for a child who can use the mouse (or touchpad). Two to four pictures come up and
the voice asks for one of them: "Where is the dog?", or "Which one is red?". Clicking the right
one gets a cheer and the next round; clicking another says what that one is (or its colour),
and asks again.

Space, Enter or a click away from the pictures asks again. The pictures are the app's own
(switched-off ones and "also shows" copies left out); the colour questions use the colours game's
pictures. What is asked comes from the language file: "find": {"word": "Where is {word}?",
"colour": "Which one is {colour}?", "the": the article for a word without one (English "the"),
"colour_form": which article's form of the colour to use (Swedish "ett": "något rött")}.
"""

import math
import random
import sys
import threading
from collections import OrderedDict

import pygame

from .. import content, tts
from ..gamekit import Game, Line, Option
from ..lang import COLOURS, LANGS, _tidy
from ..ui import FONT, INK, IDLE_BG, WHITE, Mode, clamp01, ease_out_back, smooth

ASK = {"word": "Where is {word}?", "colour": "Which one is {colour}?", "the": ""}
CARD_BG = WHITE
GOOD = (60, 180, 90)
NEXT_AFTER = 2.6         # seconds from the right click to the next round
ASK_AGAIN = 2.2          # seconds from a wrong click to asking again
HISTORY = 6              # don't ask for the same word again within this many rounds


def find_text(L, key: str) -> str:
    return (L.data.get("find") or {}).get(key) or ASK[key]


def noun(L, w) -> str:
    """The word as it goes in the question: "the dog", "en brandbil", "der Hund", "Mormor"."""
    if L.articles:
        art = w.article
    else:
        art = find_text(L, "the") if w.word[:1].islower() else ""      # English: "the dog", but "Grandpa"
    return f"{art} {w.spoken}".strip()


def colour_name(L, colour: str) -> str:
    """The colour as asked: Swedish asks for "något rött", so it takes the ett form."""
    form = (L.data.get("find") or {}).get("colour_form", "")
    return L.colour_word(colour, form)


def own(pictures, hidden):
    """Each picture once, under its own word (not its "also shows" copies), if it's on."""
    return [p for p in pictures if p.image.parent.name == p.word_id and p.image not in hidden]


def word_question(L, w) -> str:
    return _tidy(find_text(L, "word").format(word=noun(L, w)))


def word_answer(L, w) -> str:
    return _tidy(noun(L, w) + ".")


def colour_question(L, colour) -> str:
    return _tidy(find_text(L, "colour").format(colour=colour_name(L, colour)))


def speech(pictures, colours, settings) -> list:
    """What the game will say, made in the background beforehand (see tts.everything)."""
    out = []
    langs = [c for c in settings.get("languages", LANGS) if c in LANGS]
    seen = set()
    for p in pictures:
        for code in langs:
            w = p.words.get(code)
            if w is None or (code, w) in seen:
                continue
            seen.add((code, w))
            out += [(code, word_question(LANGS[code], w)), (code, word_answer(LANGS[code], w))]
    for colour, pics in (colours or {}).items():
        if pics:
            out += [(code, colour_question(LANGS[code], colour)) for code in langs]
    return out


class Card:
    def __init__(self, picture, colour=None):
        self.picture = picture
        self.colour = colour
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.wrong_at = -9.0


class FindGame(Mode):
    key = "findit"

    def __init__(self, shell):
        super().__init__(shell)
        self.W, self.H = shell.W, shell.area_h
        self.font = pygame.font.Font(FONT, int(self.H * 0.075))
        self.cache = OrderedDict()
        self.cards = []
        self.target = None
        self.question = ""
        self.state = "ask"
        self.t_round = 0.0
        self.t_right = 0.0
        self.ask_at = None
        self.recent = []
        self.item = None             # the picture asked for (the page's "Recently on the laptop")
        self.question_surf = None
        self.waiting = None          # (lang, text) being made, to say when ready

    # ---------- rounds ----------

    def enter(self, now):
        self.new_round(now)

    def set_lang(self):
        self.new_round(0.0)

    def refresh(self):
        """The pictures changed on the page: start again with the new ones."""
        self.new_round(0.0)

    def new_round(self, now):
        sh = self.shell
        L = LANGS[sh.lang]
        hidden = getattr(sh, "hidden", set())
        n = self.option("pictures")
        self.cards, self.target = [], None
        if self.option("colours") and random.random() < 0.35:
            self.colour_round(L, hidden, n)
        if not self.cards:
            self.word_round(L, hidden, n)
        random.shuffle(self.cards)
        self.layout()
        self.state = "ask"
        self.t_round = now
        self.waiting = None
        self.item = None
        if self.target is not None:
            try:
                self.item = content.Item(self.target.picture, sh.lang)
                self.item.word
            except KeyError:
                self.item = None
        self.ask(now + 0.5)

    def word_round(self, L, hidden, n):
        code = L.code
        pics = [p for p in own(self.shell.pictures, hidden) if code in p.words and p.image.exists()]
        by_word = {}
        for p in pics:
            by_word.setdefault(p.word_id, []).append(p)
        # every picture showing a word, also the ones filed under another word ("also shows")
        shows = {}
        for p in self.shell.pictures:
            shows.setdefault(p.word_id, set()).add(p.image)
        words = list(by_word)
        if len(words) < 2:
            return
        fresh = [w for w in words if w not in self.recent] or words
        target = random.choice(fresh)
        self.recent = (self.recent + [target])[-HISTORY:]
        said = {by_word[target][0].words[code].word.lower()}
        cards = [Card(random.choice(by_word[target]))]
        others = [w for w in words if w != target]
        random.shuffle(others)
        # other categories first: a sky picture next to "Where is the sun?" would be unfair
        cat = by_word[target][0].category
        others.sort(key=lambda w: by_word[w][0].category == cat)
        for w in others:
            if len(cards) >= n:
                break
            name = by_word[w][0].words[code].word.lower()
            choices = [p for p in by_word[w] if p.image not in shows.get(target, set())]
            if name in said or not choices:
                continue
            said.add(name)
            cards.append(Card(random.choice(choices)))
        self.cards, self.target = cards, cards[0]
        self.question = word_question(L, cards[0].picture.words[code])

    def colour_round(self, L, hidden, n):
        colours = getattr(self.shell, "colours", {}) or {}
        ok = {c: [p for p in colours.get(c, []) if p.image not in hidden and p.image.exists()] for c in COLOURS}
        ok = {c: ps for c, ps in ok.items() if ps}
        if len(ok) < 2:
            return
        target = random.choice([c for c in ok if c not in self.recent] or list(ok))
        self.recent = (self.recent + [target])[-HISTORY:]
        cards = [Card(random.choice(ok[target]), target)]
        others = [c for c in ok if c != target]
        random.shuffle(others)
        for c in others[:n - 1]:
            cards.append(Card(random.choice(ok[c]), c))
        self.cards, self.target = cards, cards[0]
        self.question = colour_question(L, target)

    def ask(self, when):
        self.ask_at = when

    def speak(self, text):
        """Says a text; one not made yet is made now (a moment) and said if still wanted."""
        lang = self.shell.lang
        if tts.cache_file(lang, text).exists():
            self.waiting = None
            self.shell.sounds.speak(lang, text)
            return
        self.waiting = (lang, text)

        def make():
            try:
                tts.synthesize([(lang, text)])
            except Exception as e:
                print("Find it: could not make speech:", e, file=sys.stderr)
        threading.Thread(target=make, daemon=True).start()

    # ---------- events ----------

    def handle(self, ev, now):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.click(ev.pos, now)
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.state == "ask":
                self.ask(now)

    def click(self, pos, now):
        if self.state != "ask" or now - self.t_round < 0.4:
            return
        card = next((c for c in self.cards if c.rect.collidepoint(pos)), None)
        if card is None:
            self.ask(now)
            return
        if card is self.target:
            self.state = "right"
            self.t_right = now
            self.ask_at = None
            self.effect("tada")
            self.say_line("right")
            return
        card.wrong_at = now
        self.effect("boing")
        L = LANGS[self.shell.lang]
        if card.colour:
            self.speak(L.colour_text(card.colour))
        else:
            w = card.picture.words.get(L.code)
            if w is not None:
                self.speak(word_answer(L, w))
        self.ask(now + ASK_AGAIN)

    def update(self, now):
        if self.ask_at is not None and now >= self.ask_at:
            self.ask_at = None
            self.speak(self.question)
        if self.waiting and tts.cache_file(*self.waiting).exists():
            lang, text = self.waiting
            self.waiting = None
            if lang == self.shell.lang:
                self.shell.sounds.speak(lang, text)
        if self.state == "right" and now - self.t_right > NEXT_AFTER:
            self.new_round(now)

    # ---------- drawing ----------

    def layout(self):
        W, H = self.W, self.H
        n = max(1, len(self.cards))
        top = H * 0.2
        gap = W * 0.03
        size = min((W * 0.94 - gap * (n - 1)) / n, H * 0.72)
        x0 = (W - (size * n + gap * (n - 1))) / 2
        y = top + (H - top - size) / 2
        for i, c in enumerate(self.cards):
            c.rect = pygame.Rect(int(x0 + i * (size + gap)), int(y), int(size), int(size))
        self.question_surf = self.font.render(self.question.replace("[[", "").replace("]]", ""), True, INK)

    def image(self, path, size):
        key = (path, size)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        try:
            img = pygame.image.load(str(path)).convert_alpha()
        except (pygame.error, FileNotFoundError) as e:
            print("Could not read picture", path, e, file=sys.stderr)
            img = None
        if img is not None:
            f = min(size / img.get_width(), size / img.get_height())
            img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * f)), max(1, int(img.get_height() * f))))
        self.cache[key] = img
        if len(self.cache) > 40:
            self.cache.popitem(last=False)
        return img

    def background(self):
        return IDLE_BG

    def draw(self, screen, now):
        if self.question_surf:
            screen.blit(self.question_surf, self.question_surf.get_rect(center=(self.W / 2, self.H * 0.1)))
        right = self.state == "right"
        t_r = clamp01((now - self.t_right) / 0.5) if right else 0.0
        for i, c in enumerate(self.cards):
            pop = ease_out_back((now - self.t_round - i * 0.08) / 0.45)
            if pop <= 0.01:
                continue
            r = c.rect.copy()
            is_target = c is self.target
            scale = pop
            if right:
                scale *= 1 + 0.08 * smooth(t_r) if is_target else 1 - 0.25 * smooth(t_r)
            w = max(1, int(r.w * scale))
            box = pygame.Rect(0, 0, w, w)
            shake = 0.0
            dt = now - c.wrong_at
            if 0 <= dt < 0.5:
                shake = math.sin(dt * 40) * (1 - dt / 0.5) * r.w * 0.04
            box.center = (r.centerx + shake, r.centery)
            card = pygame.Surface(box.size, pygame.SRCALPHA)
            radius = int(w * 0.07)
            pygame.draw.rect(card, CARD_BG, card.get_rect(), border_radius=radius)
            if right and is_target:
                pygame.draw.rect(card, GOOD, card.get_rect(), width=max(4, int(w * 0.03)), border_radius=radius)
            img = self.image(c.picture.image, int(r.w * 0.88))
            if img is not None:
                if w != r.w:
                    img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * scale)),
                                                             max(1, int(img.get_height() * scale))))
                card.blit(img, img.get_rect(center=(w / 2, w / 2)))
            if right and not is_target:
                card.set_alpha(int(255 * (1 - 0.6 * smooth(t_r))))
            screen.blit(card, box)
        if right:
            self.draw_stars(screen, now)

    def draw_stars(self, screen, now):
        r = self.target.rect
        t = now - self.t_right
        for k in range(10):
            a = k / 10 * math.tau + t * 0.8
            d = r.w * (0.45 + 0.35 * smooth(t / 0.8))
            x, y = r.centerx + math.cos(a) * d, r.centery + math.sin(a) * d
            size = r.w * 0.045 * (1 - clamp01((t - 1.4) / 1.0))
            if size > 1:
                pts = [(x + math.cos(math.radians(j * 36 - 90)) * (size if j % 2 == 0 else size * 0.45),
                        y + math.sin(math.radians(j * 36 - 90)) * (size if j % 2 == 0 else size * 0.45))
                       for j in range(10)]
                pygame.draw.polygon(screen, (255, 200, 40), pts)

    def animating(self, now):
        return True

    def icon(self, size):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(s, (250, 190, 70), s.get_rect().inflate(-size * 0.1, -size * 0.1),
                         border_radius=int(size * 0.18))
        u = size * 0.22
        for i, col in enumerate([(222, 41, 41), (36, 96, 220)]):
            x = size * 0.27 + i * size * 0.3
            pygame.draw.rect(s, WHITE, pygame.Rect(x - u * 0.55, size * 0.22, u * 1.1, u * 1.1), border_radius=int(u * 0.2))
            pygame.draw.circle(s, col, (x, size * 0.22 + u * 0.55), u * 0.35)
        # a mouse pointer
        x, y, k = size * 0.55, size * 0.5, size * 0.42
        pts = [(0, 0), (0, 0.72), (0.18, 0.56), (0.32, 0.86), (0.42, 0.81), (0.28, 0.52), (0.52, 0.52)]
        poly = [(x + px * k * 0.75, y + py * k * 0.75) for px, py in pts]
        pygame.draw.polygon(s, WHITE, poly)
        pygame.draw.polygon(s, INK, poly, max(2, int(size * 0.03)))
        return s


GAMES = [Game(
    "findit", FindGame, order=12, age="3+",
    about="For a child who can use the mouse: click the picture the voice asks for (\"Where is the dog?\", \"Which one is red?\").",
    names={"sv": "Hitta!", "fi": "Etsi!", "en": "Find it!", "de": "Finde es!", "es": "¡Encuéntralo!"},
    lines={"right": Line("When the right picture is clicked", {
        "sv": "Ja! Bra!", "fi": "Kyllä! Hienoa!", "en": "Yes! Well done!", "de": "Ja! Super!", "es": "¡Sí! ¡Muy bien!"})},
    options={"pictures": Option("Pictures to choose from", 3, 2, 4),
             "colours": Option("Ask about colours too (\"Which one is red?\")", True)},
    speech=speech,
)]
