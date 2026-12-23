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
"""Draw and guess and the teacher, played through: players with names, turns,
points, saving, the lesson, and nobody saying anything."""
import json
import re
from base64 import b64decode

import pytest
from ovos_bus_client.message import Message

from conftest import LANGS, ROOT, load
from ovos_skill_drawing import drawing as D
from ovos_skill_drawing.engine import Game, new_guess, new_teach


def game(lang="en-US", **kw):
    words = load(ROOT / "locale" / lang / "game.json")
    words["say"] = {k: (v[0] if isinstance(v, list) else v) for k, v in words["say"].items()}
    g = new_guess(lang.lower(), **kw)
    return Game(g, words, lang.lower())


def first_name(gm):
    return D.name(gm.drawing_id(), gm.lang)


# -- the engine ---------------------------------------------------------------------------

def test_players_with_names():
    gm = game()
    assert gm.g["setup"]
    gm.handle("Anna, Peter and me")
    assert gm.g["players"] == ["Anna", "Peter", "You"]
    assert gm.g["total"] == 9 and gm.g["shown"] == 1
    gm = game("da-DK")
    gm.handle("det er mor, far og mig")
    assert gm.g["players"] == ["Mor", "Far", "Dig"]


def test_just_me():
    gm = game()
    gm.handle("just me")
    assert gm.g["players"] == [] and gm.g["total"] == 5


def test_the_same_as_last_time():
    gm = game()
    gm.remembered = ["Anna", "Peter"]
    assert "Anna and Peter" in gm.describe()
    gm.handle("the same as last time")
    assert gm.g["players"] == ["Anna", "Peter"]


def test_turns_and_points_by_name():
    gm = game()
    gm.handle("Anna and Peter")
    assert gm.player() == "Anna"
    gm.handle("a banana" if gm.drawing_id() != "banana" else "a car")   # wrong: one more line
    assert gm.g["shown"] == 2
    n = len(gm.strokes())
    answer = gm.handle(f"Peter says {first_name(gm)}")             # Peter got it on Anna's turn
    assert "Peter" in answer and gm.g["scores"]["Peter"] == n - 1
    assert gm.g["pause"] and gm.g["revealed"]
    gm.handle("")                                                  # the next drawing
    assert gm.player() == "Peter" and gm.g["shown"] == 1 and not gm.g["revealed"]


def test_give_up_and_the_end():
    gm = game(per_player=1)
    gm.handle("Anna and Peter")
    gm.handle(first_name(gm))
    gm.handle("")
    answer = gm.handle("I give up")
    assert gm.g["over"] == "won" and "Anna" in answer


def test_a_draw():
    gm = game(per_player=1)
    gm.handle("Anna and Peter")
    gm.handle("I give up")
    gm.handle("")
    answer = gm.handle("I give up")
    assert gm.g["over"] == "won" and "draw" in answer.lower()


def test_idle_draws_a_line_then_shows_the_answer():
    gm = game()
    gm.handle("just me")
    n = len(gm.strokes())
    for _ in range(n - 1):
        gm.idle()
    assert gm.g["shown"] == n
    gm.idle()
    assert gm.g["revealed"] and gm.g["pause"]


def test_score_and_turn_questions():
    gm = game()
    gm.handle("Anna and Peter")
    assert "Anna 0" in gm.handle("what's the score")
    assert "Anna" in gm.handle("whose turn")


def test_no_screen_says_the_lines():
    gm = game("da-DK")
    gm.voice = True
    answer = gm.handle("bare mig")
    st = gm.strokes()[0]
    assert D.part_name(st["part"], "da-dk") in answer


def test_teacher_steps():
    words = load(ROOT / "locale" / "en-US" / "game.json")
    words["say"] = {k: (v[0] if isinstance(v, list) else v) for k, v in words["say"].items()}
    gm = Game(new_teach("snowman"), words, "en-us")
    gm.describe()
    assert gm.g["step"] == 1
    before = gm.handle("again")
    assert gm.g["step"] == 1 and before
    gm.handle("next")
    gm.handle("back")
    assert gm.g["step"] == 1
    for _ in range(len(D.load("snowman")["strokes"])):
        gm.handle("next")
    assert gm.g["over"] == "done"


# -- the skill ------------------------------------------------------------------------------

def test_a_whole_game_by_voice(skill):
    skill.settings["drawings_per_player"] = 1
    skill.start()
    skill.play_turn("Anna and Peter")
    for _ in range(2):
        name = D.name(skill.game.drawing_id(), "en-us")
        skill.play_turn(name)
        if skill.game:
            skill.play_turn("")
    assert skill.game is None and skill.load_game() is None
    assert skill.settings["players"] == ["Anna", "Peter"]
    assert len(skill.settings["recent"]) == 2


def test_stop_and_go_on_with_the_players(skill):
    skill.start()
    skill.play_turn("Anna and Peter")
    g = json.loads(json.dumps(skill.game.g))
    skill.stop()
    skill.said.clear()
    skill.start()
    assert skill.game.g == g and "Anna" in skill.said[-1]


def test_a_lesson_has_its_own_save(skill):
    skill.start()
    skill.play_turn("just me")
    skill.stop()
    skill.handle_teach_thing(Message("x", {"thing": "a cat", "utterance": "teach me to draw a cat"}))
    assert skill.game.g["mode"] == "teach" and skill.game.g["drawing"] == "cat"
    skill.play_turn("next")
    skill.stop()
    skill.handle_play(Message("x", {"utterance": "play draw and guess"}))
    assert skill.game.g["mode"] == "guess" and not skill.game.g["setup"]
    skill.stop()
    skill.handle_teach(Message("x", {"utterance": "teach me to draw"}))
    assert skill.game.g["drawing"] == "cat" and skill.game.g["step"] == 2


def test_unknown_thing(skill):
    skill.handle_teach_thing(Message("x", {"thing": "a unicorn"}))
    assert skill.game is None and "unicorn" in skill.said[-1]


def test_category_game(skill):
    skill.handle_play_category(Message("x", {"utterance": "draw and guess with famous places"}))
    assert skill.game.g["category"] == "landmarks"
    assert all(D.load(i)["category"] == "landmarks" for i in skill.game.g["queue"])


def test_idle_handler(skill):
    skill.start()
    skill.play_turn("just me")
    shown = skill.game.g["shown"]
    skill.handle_idle()
    assert skill.game.g["shown"] == shown + 1


def test_the_picture_shows_the_players(skill):
    skill.start()
    skill.play_turn("Anna and Peter")
    svg = b64decode(skill.gui["image"].split(",", 1)[1]).decode()
    assert "Anna" in svg and "Peter" in svg and "<animate" in svg


def test_settings_as_the_control_panel_writes_them(skill):
    skill.settings.update({"drawings_per_round": "3", "describe_lines": "false"})
    skill.start()
    skill.play_turn("just me")
    assert skill.game.g["total"] == 3


# -- every language ---------------------------------------------------------------------------

def test_every_emkay_language():
    assert len(LANGS) == 14


@pytest.mark.parametrize("lang", LANGS)
def test_words_have_the_same_slots(lang):
    en = load(ROOT / "locale" / "en-US" / "game.json")
    other = load(ROOT / "locale" / lang / "game.json")
    assert set(en) == set(other), lang
    assert set(en["say"]) == set(other["say"]), lang
    for k, v in en["say"].items():
        fields = lambda x: set(re.findall(r"{(\w+)}", json.dumps(x)))
        assert fields(v) == fields(other["say"][k]), (lang, k)
    assert len(other["rules_page"]) >= 4
    for f in (ROOT / "locale" / "en-US").iterdir():
        assert (ROOT / "locale" / lang / f.name).exists(), (lang, f.name)


@pytest.mark.parametrize("lang", LANGS)
def test_a_game_in_every_language(lang):
    gm = game(lang)
    gm.handle(gm.words["just_me"][0])
    assert not gm.g["setup"]
    assert gm.handle(first_name(gm))


@pytest.mark.parametrize("lang", LANGS)
def test_every_first_name_is_right(lang):
    for i in D.all_ids():
        assert D.judge(i, D.name(i, lang), lang) == "right", (lang, i)


# -- a lesson with nobody there (#9) -------------------------------------------------------------

def _lesson(skill, screen):
    skill.handle_teach_thing(Message("x", {"thing": "a cat", "utterance": "teach me to draw a cat"}))
    skill._screen = screen


def test_a_lesson_without_a_screen_stops_when_nobody_answers(skill):
    _lesson(skill, screen=False)
    skill.handle_idle()
    skill.handle_idle()
    step = skill.game.g["step"]
    assert step == 3
    skill.handle_idle()
    assert skill.game is None and "teach me to draw" in skill.said[-1]
    skill.handle_teach(Message("x", {"utterance": "teach me to draw"}))
    assert skill.game.g["drawing"] == "cat" and skill.game.g["step"] == step


def test_an_answer_keeps_the_lesson_going(skill):
    _lesson(skill, screen=False)
    for _ in range(2):
        skill.handle_idle()
    skill.play_turn("again")
    skill.handle_idle()
    assert skill.game is not None


def test_with_a_screen_the_lesson_goes_on_in_silence(skill):
    _lesson(skill, screen=True)
    for _ in range(3):
        skill.handle_idle()
    assert skill.game is not None


@pytest.mark.parametrize("lang", LANGS)
def test_what_to_say_to_go_on_with_a_lesson_is_understood(lang):
    said = D.normalize(load(ROOT / "locale" / lang / "game.json")["say"]["teach_bye"])
    lines = (ROOT / "locale" / lang / "teach.intent").read_text(encoding="utf-8").splitlines()
    assert any(D.normalize(x) in said for x in lines if x and "{" not in x and "(" not in x), lang


@pytest.mark.parametrize("screen", [True, False])
def test_who_is_playing_is_not_asked_for_ever(skill, screen):
    skill.start()
    skill._screen = screen
    skill.handle_idle()
    skill.handle_idle()
    assert skill.game.g["setup"]
    skill.handle_idle()
    assert skill.game is None and "play draw and guess" in skill.said[-1]


def test_a_game_goes_on_in_silence_once_the_players_are_known(skill):
    skill.start()
    skill.handle_idle()
    skill.play_turn("just me")
    for _ in range(3):
        skill.handle_idle()
    assert skill.game is not None
