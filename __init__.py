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

"""
Drawing: Emkay draws, and you guess - or Emkay teaches you to draw.

Two ways to use the same drawings (drawings/*.json, see drawing.py):

- Draw and guess: Emkay draws a line at a time, and you guess. A wrong
  guess gets "no", "nope", "noooo" and one more line; a guess near it gets
  "close!". The fewer lines it took, the more points.
- The drawing teacher: Emkay draws one part at a time and says what it is
  ("a circle for the head"), and you draw along on paper.

Without a screen both still work: Emkay says what it draws ("I'm drawing
an oval for the body"), so the game becomes a guessing game of words, and
the teacher dictates a drawing.
"""

import functools
import random
import threading

from ovos_bus_client.message import Message
from ovos_bus_client.session import SessionManager
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType, PlayerState, Playlist
from ovos_workshop.decorators import intent_handler, ocp_featured_media, ocp_search
from ovos_workshop.skills.converse import ConversationalSkill
from ovos_workshop.skills.common_play import OVOSCommonPlaybackSkill

from .asking import Asking
from . import drawing as D
from .screen import Screen, page, dots, GREEN, BLUE

DEFAULT_ROUND = 5
REMEMBER = 60          # drawings remembered, so the next games bring others
SILENCES = 3           # silent listening windows in a row that end a game
RELEASE_AFTER = 8      # seconds the last picture stays up
ICON = "https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/icon.png"


class Stopped(Exception):
    """Raised inside a game or lesson once "stop" was requested."""


class Abandoned(Exception):
    """Raised when nobody answers any more."""


def _session_id(message):
    try:
        return SessionManager.get(message).session_id
    except Exception:
        return "default"


def stoppable(handler):
    """While the handler runs, can_stop() is True for its session, and a stop
    for that session ends it (as in emkay-voice's quiz skills)."""
    @functools.wraps(handler)
    def wrapper(self, message, *args):
        sid = _session_id(message)
        state = self._stop_state()
        state["active"].add(sid)
        state["requested"].discard(sid)
        state["local"].sid = sid
        state["local"].message = message
        try:
            return handler(self, message, *args)
        except Stopped:
            self.log.info(f"stopped in session {sid}")
        except Abandoned:
            self.speak_dialog("no_answer")
        finally:
            screen = self.__dict__.get("_screen")
            if screen is not None:
                screen.end(0 if sid in state["requested"] else RELEASE_AFTER)
            state["active"].discard(sid)
            state["requested"].discard(sid)
            state["local"].sid = None
            state["local"].message = None
            self.leave()
    return wrapper


def _on(value):
    """A setting that is on: True, or "true" as the control panel writes it."""
    return value is True or str(value).strip().lower() in ("true", "1", "yes", "on")


def _join(items, word):
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


class DrawingSkill(Asking, ConversationalSkill, OVOSCommonPlaybackSkill):
    """A common play skill too, so "let's play draw and guess" comes here
    through OCP's search, as a game, instead of being swallowed by OCP."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("supported_media", list(MediaType))
        kwargs.setdefault("skill_voc_filename", "draw_skill")
        kwargs.setdefault("skill_icon", ICON)
        super().__init__(*args, playback_handler=self._ocp_play, **kwargs)

    def initialize(self):
        self._recent = []

    # ------------------------------------------------------------------
    # stop
    # ------------------------------------------------------------------

    def _stop_state(self):
        state = self.__dict__.get("_stop_state_data")
        if state is None:
            state = {"active": set(), "requested": set(), "local": threading.local()}
            self.__dict__["_stop_state_data"] = state
        return state

    def _raise_if_stopped(self):
        state = self._stop_state()
        sid = getattr(state["local"], "sid", None)
        if sid is not None and sid in state["requested"]:
            raise Stopped()

    def can_stop(self, message) -> bool:
        return _session_id(message) in self._stop_state()["active"]

    def stop_session(self, session) -> bool:
        state = self._stop_state()
        if session.session_id in state["active"]:
            state["requested"].add(session.session_id)
            self.wake(session.session_id)
            return True
        return False

    def stop(self):
        state = self._stop_state()
        state["requested"].update(state["active"])
        self.wake()

    # ------------------------------------------------------------------
    # small helpers
    # ------------------------------------------------------------------

    def _listen(self, dialog="", data=None, num_retries=0):
        """What was said next (None for silence); ends on stop and "cancel"."""
        self._raise_if_stopped()
        message = getattr(self._stop_state()["local"], "message", None) or Message("")
        said = self.listen_for_answer(dialog=dialog, data=data, num_retries=num_retries, message=message)
        self._raise_if_stopped()
        if said and self._voc(said, "cancel"):
            raise Stopped()
        return said

    def _voc(self, text, name):
        try:
            return bool(self.voc_match(text, name))
        except Exception:
            return False

    def _dialog(self, name, data=None):
        return self.resources.load_dialog_file(name, data or {})[0]

    def _say(self, name, data=None):
        self._raise_if_stopped()
        self.speak_dialog(name, data or {}, wait=True)

    @property
    def screen(self):
        return self.__dict__.get("_screen") or Screen()

    def _new_screen(self):
        self._screen = Screen(self)
        return self._screen

    def _round_length(self):
        try:
            n = int(self.settings.get("drawings_per_round", DEFAULT_ROUND))
        except (TypeError, ValueError, AttributeError):
            n = DEFAULT_ROUND
        return max(1, min(n, 20))

    def _describe(self):
        """Say what is drawn: always without a screen, or when the setting asks."""
        return not self.screen.on or _on(self.settings.get("describe_lines", False))

    def _stroke_words(self, stroke):
        return {"shape": D.shape_name(stroke, self.lang), "part": D.part_name(stroke["part"], self.lang)}

    def _name(self, drawing_id):
        n = D.name(drawing_id, self.lang)
        return n[:1].upper() + n[1:]

    def _category(self, text):
        """The category named in text - the longest name wins, so "famous
        places" is landmarks and not places."""
        best, length = None, 0
        for c in D.index():
            for w in D._list(D.words(self.lang).get(f"category.{c}")):
                if text and len(w) > length and D._said(w, text, self.lang):
                    best, length = c, len(w)
        return best

    def _category_name(self, c):
        return (D._list(D.words(self.lang).get(f"category.{c}")) or [c])[0]

    def _examples(self, n=3):
        ids = random.sample(D.playable(self.lang), min(n, len(D.playable(self.lang))))
        return _join([D.name(i, self.lang) for i in ids], self._dialog("and"))

    # ------------------------------------------------------------------
    # draw and guess
    # ------------------------------------------------------------------

    def _guess_one(self, drawing_id, number, total):
        """One drawing, a line at a time, until it is guessed. Returns the
        points: one for every line that was not needed, and one for the guess."""
        dr = D.load(drawing_id)
        strokes = dr["strokes"]
        n = len(strokes)
        name = self._name(drawing_id)
        top = dots(number, total)
        shown, silent, last_try = 0, 0, False
        prompt = "what_is_it"
        while True:
            if shown < n:
                shown += 1
                self.screen.show(page(dr, shown, top=top, animate_last=True))
                if self._describe():
                    words = self._stroke_words(strokes[shown - 1])
                    self._say("voice_line" if words["shape"] else "voice_part", words)
            said = self._listen(prompt)
            prompt = ""
            if said is None:
                silent += 1
                if silent >= SILENCES:
                    raise Abandoned()
                if shown >= n:
                    break  # all of it is drawn, and nobody knows
                continue
            silent = 0
            if self._voc(said, "give_up"):
                break
            verdict = D.judge(drawing_id, said, self.lang)
            if verdict == "right":
                points = n - shown + 1
                self.screen.show(page(dr, None, caption=name, caption_colour=GREEN, top=top))
                self._say("right", {"name": name, "points": points})
                return points
            if shown >= n:
                if verdict == "close" and not last_try:
                    prompt, last_try = "close", True
                    continue
                self._say("no")
                break
            prompt = "close" if verdict == "close" else "no"
        self.screen.show(page(dr, None, caption=name, top=top))
        self._say("reveal", {"name": name})
        return 0

    def _play(self, category=None):
        total = self._round_length()
        self._new_screen()
        if category:
            self._say("start_category", {"count": total, "category": self._category_name(category)})
        else:
            self._say("start", {"count": total})
        if not self.screen.on:
            self._say("start_no_screen")
        points = 0
        for number in range(total):
            drawing_id = D.pick(self.lang, category, self._recent)
            if drawing_id is None:
                break
            self._recent = (self._recent + [drawing_id])[-REMEMBER:]
            if number:
                self._say("next_drawing")
            points += self._guess_one(drawing_id, number, total)
        self._say("finished", {"points": points})

    @intent_handler("play.intent")
    @stoppable
    def handle_play(self, message):
        self._play()

    @intent_handler("play_category.intent")
    @stoppable
    def handle_play_category(self, message):
        said = message.data.get("category") or message.data.get("utterance", "")
        category = self._category(said)
        if category is None:
            names = [self._category_name(c) for c in D.index()]
            self.speak_dialog("category_not_understood", {
                "category": message.data.get("category", ""), "categories": _join(names, self._dialog("or"))})
            return
        self._play(category)

    # ------------------------------------------------------------------
    # the drawing teacher
    # ------------------------------------------------------------------

    def _find(self, thing):
        """The drawing a name means ("a dog", "the Eiffel tower"), or None."""
        if not thing:
            return None
        hits = [i for i in D.playable(self.lang) if D.judge(i, thing, self.lang) == "right"]
        if not hits:
            return None
        # the one whose name is closest to what was said
        said = D.normalize(thing)
        return min(hits, key=lambda i: min(abs(len(D.normalize(n)) - len(said)) for n in D.names(i, self.lang)))

    def _teach(self, drawing_id):
        dr = D.load(drawing_id)
        strokes = dr["strokes"]
        self._new_screen()
        self.screen.show(page(dr, 0))
        self._say("teach_start", {"name": D.name(drawing_id, self.lang)})
        k = 0
        while k < len(strokes):
            self.screen.show(page(dr, k + 1, animate_last=True, highlight_last=True,
                                  caption=f"{k + 1} / {len(strokes)}", caption_colour=BLUE))
            words = self._stroke_words(strokes[k])
            if not words["shape"]:
                dialog = "teach_step_part"
            elif k == 0:
                dialog = "teach_step_first"
            elif k == len(strokes) - 1:
                dialog = "teach_step_last"
            else:
                dialog = "teach_step"
            said = self._listen(dialog, words)
            if said and self._voc(said, "repeat"):
                continue
            if said and self._voc(said, "back") and k > 0:
                k -= 1
                continue
            k += 1
        self.screen.show(page(dr, None, caption=self._name(drawing_id)))
        self._say("teach_done", {"name": D.name(drawing_id, self.lang)})

    @intent_handler("teach.intent")
    @stoppable
    def handle_teach(self, message):
        self._teach_request(message)

    @intent_handler("teach_thing.intent")
    @stoppable
    def handle_teach_thing(self, message):
        self._teach_request(message)

    def _teach_request(self, message):
        thing = message.data.get("thing")
        drawing_id = self._find(thing) if thing else D.pick(self.lang, recent=self._recent, level=1)
        if drawing_id is None:
            self.speak_dialog("teach_unknown", {"thing": thing or "", "examples": self._examples()})
            return
        self._recent = (self._recent + [drawing_id])[-REMEMBER:]
        self._teach(drawing_id)

    @intent_handler("what_can.intent")
    def handle_what_can(self, message):
        names = [self._category_name(c) for c in D.index() if c != "emkay"]
        self.speak_dialog("what_can", {"count": len(D.playable(self.lang)),
                                       "categories": _join(names, self._dialog("and")),
                                       "examples": self._examples()})

    # ------------------------------------------------------------------
    # OCP: "play draw and guess", "lad os spille tegn og gæt"
    # ------------------------------------------------------------------

    def _title(self):
        return (self.__dict__.get("skill_aliases") or ["Draw and guess"])[0]

    def _entry(self, confidence):
        return MediaEntry(uri="drawing:play", title=self._title(), image=ICON, skill_icon=ICON,
                          playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=confidence)

    @ocp_search()
    def search_drawing(self, phrase, media_type=MediaType.GENERIC):
        if not self._voc(phrase, "draw_skill"):
            return []
        return [self._entry(100 if media_type in (MediaType.GAME, MediaType.GENERIC) else 80)]

    @ocp_featured_media()
    def featured_drawing(self):
        playlist = Playlist(title=self._title(), image=ICON, skill_icon=ICON,
                            playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=100)
        playlist.add_entry(self._entry(100))
        return playlist

    def _ocp_play(self, message=None):
        threading.Thread(target=self._ocp_thread, args=(message or Message(""),), daemon=True).start()

    def _ocp_thread(self, message):
        try:
            self._ocp_game(message)
        finally:
            playing = getattr(self, "_playing", None)
            if playing is not None and playing.is_set():
                playing.clear()
                self.bus.emit(Message("ovos.common_play.player.state", {"state": PlayerState.STOPPED}))

    @stoppable
    def _ocp_game(self, message):
        self._play()
