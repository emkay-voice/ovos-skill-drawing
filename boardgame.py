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

"""What every board game of emkay-voice does the same way, so each game is
only its rules (engine.py) and its picture (picture.py).

* "play <game>" comes through OCP's search (OCP takes every "play ...") as a
  game, and through the skill's own play.intent.
* While a game is on, what is said goes to the game first (converse), so
  "down" or "seven" is the game's and not another skill's. The answer to
  ovos-core is quick; the turn is played on the skill's own event.
* "stop" (can_stop/stop) saves the game and ends it; "play <game>" goes on.
* While a game is on, your move is heard without the wake word, however long
  you think (ovos-patient-listening: the listener's hybrid mode, kept open),
  with a kind "take your time" and "are you still there?" – then the game just
  waits, saved, for the wake word. How long is the setting answer_seconds,
  half as long again in calm mode.
* "I need a break" starts a break: the game is saved and waits for "ready"
  (ovos-patient-listening, the same as in the teachers).
* The game is saved after every turn, and on your other devices too (My
  Emkay sync).
* The picture is drawn for a lying or a standing screen, as the screen says
  (ovos-phal-plugin-browser) or as set.
* The control panel's page asks ovos.<bus>.status/start/reset/stop.
* "Show the rules" (words "rules_q") puts the rules (words "rules_page", a
  list of short lines) on the screen as a page of their own and reads them;
  the next turn shows the board again.

The same file is in every board game of emkay-voice; keep them alike.

A game (engine.Game) is made from its saved dict and the words of the
language: Game(g, words). It has .g (the dict that is saved), .handle(said)
-> the answer to say, .describe() -> where the game stands, and g["over"]
is None while it goes on, else "won", "lost" or "draw"."""
import json
import random
import re
import threading
import unicodedata
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_patient_listening import PatientListening
from ovos_utils import classproperty
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType, PlayerState, Playlist
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler, ocp_featured_media, ocp_search
from ovos_workshop.skills.common_play import OVOSCommonPlaybackSkill
from ovos_workshop.skills.converse import ConversationalSkill


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def wrap(text, width):
    """Lines of at most width characters (words are not broken)."""
    lines, line = [], ""
    for word in str(text).split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + ([line] if line else [])


def rules_page(title, rules, portrait=False, background="#0b1020", accent="#ffd23f"):
    """The rules as a page: the title, and each rule as a bullet, wrapped to fit."""
    from xml.sax.saxutils import escape
    W, H = (480, 960) if portrait else (800, 500)
    width = 30 if portrait else 54
    size = 22 if portrait else 21
    step = size * 1.38
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           f'<rect width="{W}" height="{H}" fill="{background}"/>',
           f'<text x="{W / 2}" y="{58 if portrait else 46}" text-anchor="middle" font-size="{30 if portrait else 28}" '
           f'font-weight="bold" letter-spacing="3" fill="{accent}" font-family="DejaVu Sans, Arial, sans-serif">'
           f'{escape(str(title).upper())}</text>']
    y = (110 if portrait else 84)
    for rule in rules:
        lines = wrap(rule, width)
        out.append(f'<circle cx="{28}" cy="{y - size * 0.35:.1f}" r="4.5" fill="{accent}"/>')
        for line in lines:
            out.append(f'<text x="44" y="{y:.1f}" font-size="{size}" fill="#eef2ff" '
                       f'font-family="DejaVu Sans, Arial, sans-serif">{escape(line)}</text>')
            y += step
        y += step * 0.35
    out.append("</svg>")
    return "".join(out)


def data_url(svg):
    import base64
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


class BoardGameSkill(PatientListening, ConversationalSkill, OVOSCommonPlaybackSkill):
    """Subclasses set the class names below and implement new_game, make_game,
    picture and (optionally) panel_status."""

    WORDS = "game.json"            # the texts of the language (locale/<lang>/)
    VOC = "game_skill"             # OCP's keywords for this skill (locale/<lang>/<VOC>.voc)
    BUS = "game"                   # the control panel's messages: ovos.<BUS>.status ...
    URI = "game:play"
    ICON = ""
    BACKGROUND = "#0b1020"
    DEFAULTS = {"pictures": True, "layout": "auto"}
    answer_seconds = 60            # quiet seconds before "take your time" (ovos-patient-listening)
    REMIND = True                  # "take your time", "are you still there?" - not where the game goes on by itself

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        self.game = None               # the Game while one is on
        self._query = ""               # what OCP was last asked to play
        self._orientation = None       # "portrait" or "landscape", as the screen says
        kwargs.setdefault("supported_media", list(MediaType))
        kwargs.setdefault("skill_voc_filename", self.VOC)
        kwargs.setdefault("skill_icon", self.ICON)
        super().__init__(*args, playback_handler=self._ocp_play, pause_handler=self._ocp_pause,
                         resume_handler=self._ocp_resume, **kwargs)

    # -- what each game is -------------------------------------------------------

    def new_game(self, utterance=""):
        """The dict of a new game (as said: "play code breaker with five colours")."""
        raise NotImplementedError

    def make_game(self, g):
        """The Game for this dict, in the words of the language."""
        raise NotImplementedError

    def picture(self, game, portrait):
        """The SVG of the game as it is."""
        raise NotImplementedError

    def panel_status(self, g):
        """Extra rows for the control panel's status block (saved game g)."""
        return {}

    def wants_new(self, utterance):
        """Was a new game of some kind asked for ("play chess as black")? Then a
        saved game is not taken up."""
        return False

    def resumable(self, g):
        return isinstance(g, dict) and bool(g) and not g.get("over")

    # -- start -------------------------------------------------------------------

    def initialize(self):
        self.add_event(f"{self.skill_id}.turn", self.handle_turn)
        for msg_type, handler in (("status", self.handle_panel_status), ("start", self.handle_panel_start),
                                  ("reset", self.handle_panel_reset), ("stop", self.handle_panel_stop)):
            self.add_event(f"ovos.{self.BUS}.{msg_type}", handler)
        self.add_event("ovos.phal.sensor", self.handle_sensor)
        threading.Thread(target=self._ask_orientation, daemon=True).start()
        try:
            words = self._words()
            self.register_ocp_keyword(MediaType.GAME, "game_name", words["names"] + [words["title"]])
        except Exception as e:                      # an older OCP, or none
            self.log.debug(f"no OCP keywords: {e}")

    # -- the screen: standing or lying -----------------------------------------

    def _ask_orientation(self):
        """Emkay's browser tells which way the screen stands (ovos-phal-plugin-browser)."""
        answer = self.bus.wait_for_response(
            Message("ovos.phal.sensor.get", {"sensor_ids": ["screen_orientation"]}),
            "ovos.phal.sensor.get.response", timeout=3)
        reading = ((answer.data.get("sensors") or {}).get("screen_orientation") or {}) if answer else {}
        if reading.get("state") in ("portrait", "landscape"):
            self._orientation = reading["state"]

    def handle_sensor(self, message):
        data = message.data or {}
        if data.get("sensor_id") == "screen_orientation" and data.get("state") in ("portrait", "landscape"):
            changed = data["state"] != self._orientation
            self._orientation = data["state"]
            if changed and self.game:
                self._show()

    def portrait(self):
        """A standing screen: set so, or (auto) the screen says it stands."""
        layout = self.setting("layout")
        if layout in ("portrait", "landscape"):
            return layout == "portrait"
        return self._orientation == "portrait"

    # -- settings and texts --------------------------------------------------

    def setting(self, key):
        return self.settings.get(key, self.DEFAULTS.get(key))

    def _words(self):
        return self.resources.load_json_file(self.WORDS)

    def say(self, key, **values):
        text = self._words()["say"][key]
        return (random.choice(text) if isinstance(text, list) else text).format(**values)

    def match(self, utterance, key):
        said = f" {normalize(utterance)} "
        return any(f" {normalize(w)} " in said for w in self._words().get(key, []))

    # -- saving --------------------------------------------------------------------

    def _save_path(self):
        folder = Path(self.file_system.path)
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "game.json"

    def load_game(self):
        try:
            return json.loads(self._save_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def save(self):
        if self.game:
            self._save_path().write_text(json.dumps(self.game.g), encoding="utf-8")
            self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": "game", "value": self.game.g}))

    def forget_save(self):
        self._save_path().unlink(missing_ok=True)
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": "game", "value": None}))

    def synced_game(self):
        """A game saved on another of your devices (My Emkay)."""
        answer = self.bus.wait_for_response(Message("ovos.sync.get", {"ns": self.skill_id, "key": "game"}),
                                            "ovos.sync.get.response", timeout=1.5)
        value = answer.data.get("value") if answer else None
        return value if self.resumable(value) else None

    # -- playing ---------------------------------------------------------------------

    @intent_handler("play.intent")
    def handle_play(self, message):
        """"Play <game>", "start <game> over"."""
        utterance = message.data.get("utterance", "")
        self.start(fresh=self.match(utterance, "restart"), utterance=utterance)

    def start(self, fresh=False, utterance=""):
        fresh = fresh or self.wants_new(utterance)
        saved = None if fresh else (self.load_game() or self.synced_game())
        if self.resumable(saved):
            self.game = self.make_game(saved)
            opening = self.say("welcome_back") + " " + self.game.describe()
        else:
            self.game = self.make_game(self.new_game(utterance))
            opening = self.say("intro") + " " + self.game.describe()
        self._show()
        self.speak(opening.strip(), expect_response=True)
        self.save()
        self.wait_patiently(remind=self.REMIND)

    def _leave(self):
        """Out of the active skills: what is said is everybody's again."""
        try:
            self.deactivate()
        except Exception:
            pass

    def can_converse(self, message=None):
        return self.game is not None

    def converse(self, message=None):
        if not self.game or message is None:
            return False
        utterance = (message.data.get("utterances") or [""])[0]
        self.answered()
        self.bus.emit(message.forward(f"{self.skill_id}.turn", {"utterance": utterance}))
        return True

    def handle_turn(self, message):
        if self.game:
            self.play_turn(message.data.get("utterance", ""))

    def play_turn(self, utterance):
        turn = self.break_turn(utterance)      # "I need a break" ... "ready" (ovos-patient-listening)
        if turn == "break":
            self.save()
            return
        if turn == "back":
            self._ocp_resume()
            return
        if turn:                               # on a break: only "ready" goes on
            return
        if self.match(utterance, "quit"):
            self.save()
            self.end()
            self.speak(self.say("bye"))
            return
        if self.match(utterance, "restart"):
            self.start(fresh=True, utterance=utterance)
            return
        if self.match(utterance, "rules_q"):
            self.show_rules()
            return
        game = self.game
        game.words = self._words()
        answer = game.handle(utterance)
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

    def end(self):
        self.game = None
        self.done_waiting()
        self._leave()
        self._ocp_stopped()
        try:
            self.gui.release()
        except Exception:
            pass

    def can_stop(self, message=None):
        """The stop pipeline asks first: "stop" ends a game that is on."""
        return bool(self.game)

    def stop(self):
        """"Stop": the game is saved and ends - "play ..." goes on with it."""
        if self.game:
            self.save()
            bye = self.say("bye")
            self.end()
            self.speak(bye)
            return True
        return False

    # -- OCP: "play ..." -------------------------------------------------------------------

    def _entry(self, confidence):
        return MediaEntry(uri=self.URI, title=self._words()["title"], image=self.ICON, skill_icon=self.ICON,
                          playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=confidence)

    @ocp_search()
    def search_game(self, phrase, media_type=MediaType.GENERIC):
        """"play <game>" -> the game."""
        said = normalize(phrase)
        self._query = phrase
        names = sorted((normalize(n) for n in self._words()["names"]), key=len, reverse=True)
        for n in names:
            if n and f" {n} " in f" {said} ":
                whole = len(n) >= len(said) - 4
                game = media_type in (MediaType.GAME, MediaType.GENERIC)
                confidence = (100 if whole else 90) if game else (80 if whole else 0)
                return [self._entry(confidence)] if confidence else []
        return []

    @ocp_featured_media()
    def featured_game(self):
        playlist = Playlist(title=self._words()["title"], image=self.ICON, skill_icon=self.ICON,
                            playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=100)
        playlist.add_entry(self._entry(100))
        return playlist

    def _ocp_play(self, message=None):
        self.start(utterance=self._query)

    def _ocp_pause(self, message=None):
        self.save()
        self.done_waiting()            # paused: the wake word again until it goes on
        return True

    def _ocp_resume(self, message=None):
        if self.game:
            self.speak(self.game.describe(), expect_response=True)
            self.wait_patiently(remind=self.REMIND)
        return True

    def _ocp_stopped(self):
        """Tell OCP the game is over, so "next", "pause" and "play" are its own again."""
        playing = getattr(self, "_playing", None)
        if playing is not None and playing.is_set():
            playing.clear()
            self.bus.emit(Message("ovos.common_play.player.state", {"state": PlayerState.STOPPED}))

    # -- the screen ------------------------------------------------------------------------

    def _show(self):
        if not self.game or not self.setting("pictures"):
            return
        words = self._words()
        self.game.words = words
        self.gui["image"] = data_url(self.picture(self.game, self.portrait()))
        self.gui["title"] = words["title"]
        self.gui["caption"] = ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = self.BACKGROUND
        self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)

    def show_rules(self):
        """The rules on the screen, and read aloud (the board comes back with the next turn)."""
        words = self._words()
        rules = words.get("rules_page", [])
        if self.setting("pictures"):
            accent = getattr(self, "ACCENT", "#ffd23f")
            self.gui["image"] = data_url(rules_page(words["title"], rules, self.portrait(), self.BACKGROUND, accent))
            self.gui["title"] = words["title"]
            self.gui["caption"] = ""
            self.gui["fill"] = "PreserveAspectFit"
            self.gui["background_color"] = self.BACKGROUND
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
        self.speak(" ".join(rules), expect_response=bool(self.game))
        if self.game:
            self.wait_patiently(remind=self.REMIND)

    # -- the control panel ----------------------------------------------------------------

    def handle_panel_status(self, message):
        """The game on now, or the saved one: for the page's status block."""
        g = self.game.g if self.game else self.load_game()
        saved = self.resumable(g)
        data = {"saved": saved, "playing": self.game is not None}
        if saved:
            data.update(self.panel_status(g))
        self.bus.emit(message.response(data))

    def handle_panel_start(self, message):
        self.start()
        self.bus.emit(message.response({"started": True}))

    def handle_panel_reset(self, message):
        if self.game:
            self.end()
        self.forget_save()
        self.bus.emit(message.response({"reset": True}))

    def handle_panel_stop(self, message):
        self.bus.emit(message.response({"stopped": self.stop()}))
