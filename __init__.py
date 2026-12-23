# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Draw and guess, and the drawing teacher.

"Play draw and guess" - Emkay asks who plays ("Anna, Peter and me", or
"just me"), then draws a line at a time, and you guess: "no", "nope",
"noooo" and one more line, or "close!". Each drawing is the next player's
turn, and the points are kept by name. "Teach me to draw a cat" - Emkay
draws one part at a time and says what it is, and you draw along on paper.

Built on emkay-voice's board-game base (boardgame.py, as Ludo): the game is
saved after every turn and on your other devices (My Emkay), "stop" saves it
and "play draw and guess" goes on, the control panel has its page, and the
picture fits a lying or a standing screen. Nobody saying anything for a
while gives one more line - or, in a lesson, the next step. Made for Emkay,
works on any OpenVoiceOS."""
import json
import random

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler

from .boardgame import BoardGameSkill
from . import drawing as D
from .engine import Game, new_guess, new_teach
from .picture import BG, compose

IDLE = "drawing.idle"
REMEMBER = 60
UNANSWERED = 2          # times it speaks to nobody before it stops: "who is playing?", a step without a screen


class DrawingSkill(BoardGameSkill):
    WORDS = "game.json"
    VOC = "draw_skill"
    BUS = "drawing"
    URI = "drawing:game"
    ICON = "https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/icon.png"
    BACKGROUND = BG
    DEFAULTS = {"pictures": True, "layout": "auto", "drawings_per_player": 3, "drawings_per_round": 5,
                "describe_lines": False, "seconds_per_line": 12, "seconds_per_step": 30}
    REMIND = False                 # the drawing goes on by itself: guesses are heard, no reminders

    def __init__(self, *args, **kwargs):
        self._mode = "guess"           # what the next start is: "guess" or "teach"
        self._lesson = None            # the drawing a lesson asked for
        self._screen = False           # a screen shows the drawing
        self._unanswered = 0           # times it spoke since somebody last said something
        super().__init__(*args, **kwargs)

    # -- what the game is ---------------------------------------------------------------

    def _number(self, key, low=1, high=20):
        try:
            return max(low, min(int(self.setting(key)), high))
        except (TypeError, ValueError):
            return self.DEFAULTS[key]

    def _on(self, key):
        value = self.setting(key)
        return value is True or str(value).strip().lower() in ("true", "1", "yes", "on")

    def new_game(self, utterance=""):
        if self._mode == "teach":
            return new_teach(self._lesson)
        return new_guess(self.lang, self._number("drawings_per_player"), self._number("drawings_per_round"),
                         self._category(utterance), self.settings.get("recent") or [])

    def make_game(self, g):
        game = Game(g, self._words(), self.lang)
        remembered = self.settings.get("players")
        game.remembered = remembered if isinstance(remembered, list) and len(remembered) >= 2 else None
        try:
            screen = bool(self.gui.connected)
        except Exception:
            screen = False
        self._screen = screen
        game.voice = not (screen and self._on("pictures")) or self._on("describe_lines")
        return game

    def picture(self, game, portrait):
        return compose(game.g, game.words, self.lang, portrait)

    def panel_status(self, g):
        if g.get("mode") == "teach":
            return {"players": "–", "drawing": D.name(g["drawing"], self.lang)}
        players = ", ".join(f"{p} ({s})" for p, s in g.get("scores", {}).items() if p) or "–"
        return {"players": players, "drawing": f'{min(g["at"] + 1, g["total"])} / {g["total"]}'}

    def resumable(self, g):
        return super().resumable(g) and g.get("mode") == self._mode and \
            (self._mode != "teach" or self._lesson in (None, g.get("drawing")))

    # -- saving: a game and a lesson each have their own place ---------------------------

    def _save_path(self):
        return super()._save_path().with_name(f"{self._mode}.json")

    def save(self):
        if not self.game:
            return
        self._save_path().write_text(json.dumps(self.game.g), encoding="utf-8")
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": self._mode, "value": self.game.g}))
        g = self.game.g
        if g.get("mode") == "guess" and not g.get("setup"):
            if len(g["players"]) >= 2 and self.settings.get("players") != g["players"]:
                self.settings["players"] = list(g["players"])
            recent = list(self.settings.get("recent") or [])
            done = g["queue"][:g["at"] + 1]
            if not set(done) <= set(recent):
                self.settings["recent"] = ([i for i in recent if i not in done] + done)[-REMEMBER:]

    def forget_save(self):
        self._save_path().unlink(missing_ok=True)
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": self._mode, "value": None}))

    def synced_game(self):
        answer = self.bus.wait_for_response(Message("ovos.sync.get", {"ns": self.skill_id, "key": self._mode}),
                                            "ovos.sync.get.response", timeout=1.5)
        value = answer.data.get("value") if answer else None
        return value if self.resumable(value) else None

    # -- starting: a game or a lesson ----------------------------------------------------

    def _category(self, text):
        """The category named in text - the longest name wins ("famous places")."""
        best, length = None, 0
        for c in D.index():
            for w in D._list(D.words(self.lang).get(f"category.{c}")):
                if text and len(w) > length and D._said(w, text, self.lang):
                    best, length = c, len(w)
        return best

    def _find(self, thing):
        """The drawing a name means ("a dog", "the Eiffel tower"), or None."""
        hits = [i for i in D.playable(self.lang) if thing and D.judge(i, thing, self.lang) == "right"]
        if not hits:
            return None
        said = D.normalize(thing)
        return min(hits, key=lambda i: min(abs(len(D.normalize(n)) - len(said)) for n in D.names(i, self.lang)))

    def _examples(self, n=3):
        ids = random.sample(D.playable(self.lang), min(n, len(D.playable(self.lang))))
        return Game({}, self._words(), self.lang).listing(D.name(i, self.lang) for i in ids)

    @intent_handler("play.intent")
    def handle_play(self, message):
        """"Play draw and guess", "start draw and guess over"."""
        utterance = message.data.get("utterance", "")
        self._mode = "guess"
        self.start(fresh=self.match(utterance, "restart"), utterance=utterance)

    @intent_handler("play_category.intent")
    def handle_play_category(self, message):
        """"Draw and guess with animals": a new game of that category."""
        self._mode = "guess"
        self.start(fresh=True, utterance=message.data.get("utterance", ""))

    @intent_handler("teach.intent")
    def handle_teach(self, message):
        """"Teach me to draw": the lesson that was stopped, or an easy drawing."""
        self._mode, self._lesson = "teach", None
        saved = self.load_game() or self.synced_game()
        if self.resumable(saved):
            self.start()
            return
        self._lesson = D.pick(self.lang, recent=self.settings.get("recent") or [], level=1)
        self.start(fresh=True)

    @intent_handler("teach_thing.intent")
    def handle_teach_thing(self, message):
        """"Teach me to draw a cat"."""
        thing = message.data.get("thing") or ""
        found = self._find(thing)
        if not found:
            self.speak(self.say("teach_unknown", thing=thing, examples=self._examples()))
            return
        self._mode = "teach"
        saved = self.load_game()
        self._lesson = found
        self.start(fresh=not saved or saved.get("drawing") != found)

    @intent_handler("what_can.intent")
    def handle_what_can(self, message):
        game = Game({}, self._words(), self.lang)
        names = [D._list(D.words(self.lang).get(f"category.{c}"))[0] for c in D.index() if c != "emkay"]
        self.speak(self.say("what_can", count=len(D.playable(self.lang)), categories=game.listing(names),
                            examples=self._examples()))

    def _ocp_play(self, message=None):
        self._mode = "guess"
        super()._ocp_play(message)

    # -- turns, and nobody saying anything ----------------------------------------------

    def say(self, key, **values):
        if key == "bye" and self._mode == "teach":
            key = "teach_bye"              # what to say to go on with the lesson, not the game
        return super().say(key, **values)

    def start(self, fresh=False, utterance=""):
        self._unanswered = 0
        super().start(fresh=fresh, utterance=utterance)
        self._wait()

    def play_turn(self, utterance):
        self._cancel_wait()
        self._unanswered = 0
        super().play_turn(utterance)
        if not self.on_break:                  # a break: the drawing waits too
            self._wait()

    def _wait(self):
        """When nobody says anything: one more line, or the next step."""
        self._cancel_wait()
        if not self.game:
            return
        g = self.game.g
        if g.get("mode") == "teach":
            seconds = self._number("seconds_per_step", 5, 600)
        elif g.get("pause"):
            seconds = 4
        else:
            seconds = self._number("seconds_per_line", 5, 600)
        try:
            self.schedule_event(self.handle_idle, seconds, name=IDLE)
        except Exception as e:  # no scheduler: then "one more line" by voice
            self.log.debug(f"no idle timer: {e}")

    def _cancel_wait(self):
        try:
            self.cancel_scheduled_event(IDLE)
        except Exception:
            pass

    def handle_idle(self, message=None):
        game = self.game
        if not game or self.on_break:
            return
        if game.g.get("setup") or (game.g["mode"] == "teach" and not self._screen):
            # "who is playing?" would be asked for ever, and a lesson would talk to itself
            # to the end (#9). With a screen somebody may well be drawing along in silence
            if self._unanswered >= UNANSWERED:
                self.save()
                self.end()
                self.speak(self.say("bye"))
                return
            self._unanswered += 1
        game.words = self._words()
        answer = game.idle()
        self._show()
        if game.g.get("over"):
            self.forget_save()
            self.speak(answer)
            self.game = None
            self.done_waiting()
            self._leave()
            self._ocp_stopped()
            return
        self.save()
        self.speak(answer, expect_response=True)
        self.wait_patiently(remind=self.REMIND)
        self._wait()

    def end(self):
        self._cancel_wait()
        super().end()

    def stop(self):
        self._cancel_wait()
        return super().stop()
