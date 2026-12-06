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
"""A game and a lesson, played through with answers from a list."""
import base64
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ovos_skill_drawing import drawing as D

ROOT = Path(__file__).resolve().parents[1]


def names_said(s):
    return [n for n, _ in s.said]


def svg(uri):
    return base64.b64decode(uri.split(",", 1)[1]).decode()


def test_wrong_close_right(make):
    s = make(lang="da-dk", answers=["en bil", "en ulv", "det er en hund"])
    s._new_screen()
    assert s._guess_one("dog", 0, 1) == len(D.load("dog")["strokes"]) - 3 + 1
    said = names_said(s)
    assert said[:4] == ["what_is_it", "no", "close", "right"]
    assert len(s.shown) == 4                       # three lines and the answer
    for uri in s.shown:
        ET.fromstring(svg(uri))
    assert "Hund" in svg(s.shown[-1])


def test_give_up_reveals(make):
    s = make(answers=["pass"])
    s._new_screen()
    assert s._guess_one("cat", 0, 1) == 0
    assert names_said(s)[-1] == "reveal"


def test_all_lines_and_silence_reveals(make):
    n = len(D.load("sun")["strokes"])
    s = make(answers=["a ball"] * (n - 1) + [None])
    s._new_screen()
    assert s._guess_one("sun", 0, 1) == 0
    assert names_said(s)[-1] == "reveal"


def test_no_screen_describes_the_lines(make):
    s = make(lang="da-dk", answers=["hund"], screen=False)
    s._new_screen()
    s._guess_one("dog", 0, 1)
    assert s.said[0] == ("voice_line", {"shape": "en oval", "part": "kroppen"})


def test_a_whole_game(make):
    s = make(answers=["no idea"] * 3, settings={"drawings_per_round": 3})
    s._play()
    said = names_said(s)
    assert said[0] == "start" and said[-1] == "finished"
    assert said.count("reveal") == 3
    assert len(set(s._recent)) == 3


def test_teacher_steps_and_repeat(make):
    n = len(D.load("snowman")["strokes"])
    s = make(answers=[None, "again"] + [None] * n)
    s._teach("snowman")
    steps = [x for x in s.said if x[0].startswith("teach_step")]
    assert len(steps) == n + 1                     # one step heard twice
    assert steps[0][0] == "teach_step_first" and steps[0][1] == steps[0][1]
    assert steps[1] == steps[2]
    assert s.said[-1][0] == "teach_done"


def test_teacher_finds_things(make):
    s = make(lang="da-dk")
    assert s._find("en kat") == "cat"
    assert s._find("eiffeltårnet") == "eiffel_tower"
    assert s._find("en enhjørning") is None
    s = make()
    assert s._find("the eiffel tower") == "eiffel_tower"
    assert s._find("a cat") == "cat"


def test_category_from_words(make):
    s = make(lang="da-dk")
    assert s._category("dyr") == "animals"
    assert s._category("kendte steder") == "landmarks"


LANGS = sorted(p.name for p in (ROOT / "locale").iterdir() if p.is_dir())


def test_every_emkay_language():
    assert len(LANGS) == 14


@pytest.mark.parametrize("lang", LANGS)
def test_dialogs_have_the_same_slots(lang):
    en = ROOT / "locale" / "en-US"
    other = ROOT / "locale" / lang
    for f in en.glob("*.dialog"):
        mine = set(re.findall(r"{(\w+)}", f.read_text()))
        theirs = set(re.findall(r"{(\w+)}", (other / f.name).read_text()))
        assert mine == theirs, (lang, f.name)
    for f in en.iterdir():
        assert (other / f.name).exists(), (lang, f.name)


def test_settings_as_the_control_panel_writes_them(make):
    """settingsmeta.json's values come back as strings: "false" is off."""
    s = make(answers=["dog"], settings={"describe_lines": "false", "show_pictures": "true"})
    s._new_screen()
    assert s.screen.on
    s._guess_one("dog", 0, 1)
    assert "voice_line" not in names_said(s)
    s = make(settings={"show_pictures": "false"})
    assert not s._new_screen().on


@pytest.mark.parametrize("lang", LANGS)
def test_teacher_finds_a_cat_in_every_language(make, lang):
    """The {thing} of the golden utterances is a real drawing."""
    name = D.name("cat", lang)
    assert make(lang=lang.lower())._find(name) == "cat"


@pytest.mark.parametrize("lang", LANGS)
def test_every_first_name_is_right(lang):
    """The name Emkay says is a right guess for its own drawing."""
    for i in D.all_ids():
        assert D.judge(i, D.name(i, lang), lang) == "right", (lang, i)
