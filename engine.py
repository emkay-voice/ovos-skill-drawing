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

"""The game without OVOS: draw and guess, and the drawing teacher.

Everything is in g, a dict that is saved after every turn (boardgame.py),
so a game goes on where it stopped - also on another device.

Draw and guess:
    {"mode": "guess", "setup": True, "players": ["Anna", "Peter"], "turn": 0,
     "scores": {"Anna": 4, "Peter": 2}, "queue": ["dog", "cat", ...], "at": 2,
     "shown": 3, "pause": False, "over": None}
  players [] is one player without a name. Each drawing is the turn of the
  next player; a right guess with a player's name in it ("Peter says dog")
  gives the points to that player. One point for every line not needed,
  and one for the guess.

The teacher:
    {"mode": "teach", "drawing": "cat", "step": 2, "over": None}

Game(g, words, lang).handle(said) -> what to say; .idle() -> what to say
when nobody said anything for a while (one more line, the next step);
.describe() -> where it stands. g["over"] is None while it goes on.
"""
import random

from . import drawing as D

MAX_PLAYERS = 8


def new_guess(lang, per_player=3, solo=5, category=None, recent=(), rng=random):
    ids = D.playable(lang, category) or D.playable(lang)
    fresh = [i for i in ids if i not in recent] or ids
    rng.shuffle(fresh)
    return {"mode": "guess", "setup": True, "players": [], "turn": 0, "scores": {},
            "queue": fresh[:max(per_player * MAX_PLAYERS, solo)], "per_player": per_player, "solo": solo,
            "total": solo, "at": 0, "shown": 0, "pause": False, "category": category, "over": None}


def new_teach(drawing_id):
    return {"mode": "teach", "drawing": drawing_id, "step": 0, "over": None}


class Game:
    remembered = None          # the players of the last game ("the same as last time")
    voice = False              # say what is drawn (no screen, or set so)

    def __init__(self, g, words, lang):
        self.g = g
        self.words = words
        self.lang = lang

    # -- words -----------------------------------------------------------------------

    def say(self, key, **values):
        text = self.words["say"][key]
        return (random.choice(text) if isinstance(text, list) else text).format(**values)

    def _said(self, utterance, key):
        said = f" {D.normalize(utterance)} "
        return any(f" {D.normalize(w)} " in said for w in self.words.get(key, []))

    def listing(self, items):
        items = list(items)
        if len(items) < 2:
            return "".join(items)
        return self.say("list", items=", ".join(items[:-1]), last=items[-1])

    def name(self, drawing_id):
        n = D.name(drawing_id, self.lang)
        return n[:1].upper() + n[1:]

    # -- the drawing teacher ---------------------------------------------------------------

    def _step_text(self):
        g = self.g
        strokes = D.load(g["drawing"])["strokes"]
        k = g["step"] - 1
        st = strokes[k]
        shape, part = D.shape_name(st, self.lang), D.part_name(st["part"], self.lang)
        if not shape:
            key = "step_part"
        elif k == 0:
            key = "step_first"
        elif k == len(strokes) - 1:
            key = "step_last"
        else:
            key = "step"
        return self.say(key, shape=shape, part=part)

    def _teach_next(self):
        g = self.g
        n = len(D.load(g["drawing"])["strokes"])
        if g["step"] >= n:
            g["over"] = "done"
            g["step"] = n
            return self.say("teach_done")
        g["step"] += 1
        return self._step_text()

    def _teach(self, utterance):
        g = self.g
        if self._said(utterance, "repeat") and g["step"]:
            return self._step_text()
        if self._said(utterance, "back") and g["step"] > 1:
            g["step"] -= 1
            return self._step_text()
        if self._said(utterance, "help"):
            return self.say("teach_help")
        return self._teach_next()

    # -- draw and guess: who plays ---------------------------------------------------------

    def _players_in(self, utterance):
        """["Anna", "Peter", "You"] from "Anna, Peter and me"; [] for "just me"."""
        ands = {D.normalize(w) for w in self.words.get("and_words", [])}
        chunks = []
        for part in str(utterance).split(","):
            chunk = []
            for w in D.normalize(part).split():
                if w in ands:
                    chunks.append(" ".join(chunk))
                    chunk = []
                else:
                    chunk.append(w)
            chunks.append(" ".join(chunk))
        filler = {D.normalize(w) for w in self.words.get("filler", [])}
        me = {D.normalize(w) for w in self.words.get("me", [])}
        players = []
        for chunk in chunks:
            chunk = f" {chunk} "
            for f in sorted(filler, key=len, reverse=True):
                chunk = chunk.replace(f" {f} ", " ")
            words = chunk.split()
            if not words:
                continue
            if any(w in me for w in words) and len(words) <= 2:
                name = self.say("me_name")
            else:
                name = " ".join(words[:2]).title()
            if name not in players:
                players.append(name)
        return players[:MAX_PLAYERS]

    def setup(self, utterance):
        g = self.g
        if self._said(utterance, "help"):
            return self.say("setup_ask")
        if self._said(utterance, "same_as_last") and self.remembered:
            players = list(self.remembered)
        elif self._said(utterance, "just_me"):
            players = []
        else:
            players = self._players_in(utterance)
            if not players:
                return self.say("setup_again")
        g["players"] = players
        g["scores"] = {p: 0 for p in players} if players else {"": 0}
        g["total"] = len(players) * g["per_player"] if len(players) > 1 else g["solo"]
        g["setup"] = False
        lead = self.say("players_are", names=self.listing(players)) + " " if len(players) > 1 else ""
        return lead + self._start_drawing()

    def player(self):
        g = self.g
        return g["players"][g["turn"] % len(g["players"])] if g["players"] else ""

    # -- draw and guess: a drawing ----------------------------------------------------------

    def drawing_id(self):
        g = self.g
        return g["queue"][g["at"] % len(g["queue"])]

    def strokes(self):
        return D.load(self.drawing_id())["strokes"]

    def _line_text(self):
        st = self.strokes()[self.g["shown"] - 1]
        shape, part = D.shape_name(st, self.lang), D.part_name(st["part"], self.lang)
        return self.say("voice_line" if shape else "voice_part", shape=shape, part=part)

    def _add_line(self):
        g = self.g
        g["shown"] += 1
        g["anim"] = True
        return self._line_text() if self.voice else ""

    def _start_drawing(self):
        g = self.g
        g["shown"], g["pause"], g["revealed"] = 0, False, None
        line = self._add_line()
        who = self.player()
        ask = self.say("turn", name=who) if len(g["players"]) > 1 else self.say("what_is_it")
        return f"{line} {ask}".strip()

    def _score(self, points, who):
        g = self.g
        key = who if g["players"] else ""
        g["scores"][key] = g["scores"].get(key, 0) + points

    def _finish_drawing(self, text):
        """After a drawing is guessed or shown: the next one, or the end."""
        g = self.g
        g["at"] += 1
        g["turn"] += 1
        if g["at"] >= g["total"]:
            return f"{text} {self._end()}".strip()
        g["pause"] = True
        return text

    def _end(self):
        g = self.g
        g["over"] = "done"
        if len(g["players"]) < 2:
            return self.say("finished_solo", points=sum(g["scores"].values()))
        best = max(g["scores"].values())
        winners = [p for p, s in g["scores"].items() if s == best]
        g["over"] = "won"
        board = self.say("score_line", scores=self._scores())
        if len(winners) == 1:
            return board + " " + self.say("winner", name=winners[0], points=best)
        return board + " " + self.say("draw_game", names=self.listing(winners), points=best)

    def _scores(self):
        g = self.g
        return self.listing(self.say("player_points", name=p, points=s)
                            for p, s in sorted(g["scores"].items(), key=lambda x: -x[1]))

    def _guesser(self, utterance):
        """The player whose name is in what was said, else the one whose turn it is."""
        said = f" {D.normalize(utterance)} "
        for p in self.g["players"]:
            if f" {D.normalize(p)} " in said:
                return p
        return self.player()

    def _reveal(self, key="reveal"):
        g = self.g
        g["revealed"] = self.drawing_id()
        g["shown"] = len(self.strokes())
        return self._finish_drawing(self.say(key, name=self.name(self.drawing_id())))

    def _guess(self, utterance):
        g = self.g
        if g["pause"]:
            return self._start_drawing()
        if self._said(utterance, "help"):
            return self.say("help")
        if self._said(utterance, "score_q"):
            if len(g["players"]) > 1:
                return self.say("score_line", scores=self._scores())
            return self.say("score_solo", points=sum(g["scores"].values()))
        if self._said(utterance, "turn_q") and len(g["players"]) > 1:
            return self.say("turn", name=self.player())
        if self._said(utterance, "give_up"):
            return self._reveal()
        if self._said(utterance, "more"):
            return self.idle()
        n = len(self.strokes())
        verdict = D.judge(self.drawing_id(), utterance, self.lang)
        if verdict == "right":
            who = self._guesser(utterance)
            points = n - g["shown"] + 1
            self._score(points, who)
            g["revealed"] = self.drawing_id()
            g["shown"] = n
            name = self.name(self.drawing_id())
            if len(g["players"]) > 1:
                text = self.say("right_player", player=who, name=name, points=points)
            else:
                text = self.say("right", name=name, points=points)
            return self._finish_drawing(text)
        if verdict == "close":
            return self.say("close")
        if g["shown"] >= n:
            return self.say("no") + " " + self._reveal()
        return f"{self.say('no')} {self._add_line()}".strip()

    # -- the game ----------------------------------------------------------------------------

    def handle(self, utterance):
        g = self.g
        if g["mode"] == "teach":
            return self._teach(utterance)
        if g["setup"]:
            return self.setup(utterance)
        return self._guess(utterance)

    def idle(self):
        """Nobody said anything: one more line (or the answer), the next step."""
        g = self.g
        if g["mode"] == "teach":
            return self._teach_next()
        if g["setup"]:
            return self.say("setup_again")
        if g["pause"]:
            return self._start_drawing()
        g["anim"] = False
        if g["shown"] >= len(self.strokes()):
            return self._reveal()
        line = self._add_line()
        return line or self.say("what_is_it")

    def describe(self):
        g = self.g
        if g["mode"] == "teach":
            if g["step"] == 0:
                return self.say("teach_start", name=D.name(g["drawing"], self.lang)) + " " + self._teach_next()
            return self.say("teach_where", step=g["step"]) + " " + self._step_text()
        if g["setup"]:
            if self.remembered:
                return self.say("rules") + " " + self.say("setup_ask_again", last=self.listing(self.remembered))
            return self.say("rules") + " " + self.say("setup_ask")
        where = self.say("where", number=g["at"] + 1, total=g["total"])
        if len(g["players"]) > 1:
            where += " " + self.say("score_line", scores=self._scores())
        if g["pause"]:
            return where + " " + self._start_drawing()
        who = self.say("turn", name=self.player()) if len(g["players"]) > 1 else self.say("what_is_it")
        return f"{where} {who}"
