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
"""A skill without a bus: what it says is recorded, and the answers it
waits for are handed to it from a list."""
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import ovos_skill_drawing as skill_module

DrawingSkill = skill_module.DrawingSkill
ROOT = Path(__file__).resolve().parents[1]


def make_skill(monkeypatch, lang="en-us", answers=(), screen=True, settings=None):
    s = DrawingSkill.__new__(DrawingSkill)
    s.log = MagicMock()
    s.status = MagicMock()
    s.skill_id = "ovos-skill-drawing.test"
    s._bus = MagicMock()
    monkeypatch.setattr(DrawingSkill, "lang", lang, raising=False)
    monkeypatch.setattr(DrawingSkill, "settings", settings if settings is not None else {}, raising=False)
    monkeypatch.setattr(DrawingSkill, "root_dir", str(ROOT), raising=False)
    s.res_dir = str(ROOT)
    s._lang_resources = {}
    s._voc_cache = {}
    s._recent = []
    gui = MagicMock()
    gui.connected = screen
    s.__dict__["_gui"] = gui
    monkeypatch.setattr(DrawingSkill, "gui", property(lambda self: self.__dict__["_gui"]), raising=False)
    s.said = []      # (dialog, data) in order, also the questions
    s.shown = []     # every picture shown

    def speak_dialog(name, data=None, **kw):
        s.said.append((name, dict(data or {})))
    s.speak_dialog = speak_dialog
    queue = list(answers)

    def listen_for_answer(dialog="", data=None, num_retries=0, message=None):
        if dialog:
            s.said.append((dialog, dict(data or {})))
        return queue.pop(0) if queue else None
    s.listen_for_answer = listen_for_answer
    s.leave = lambda: None

    def setitem(key, value):
        if key == "image":
            s.shown.append(value)
    gui.__setitem__.side_effect = setitem
    return s


@pytest.fixture
def make(monkeypatch):
    return lambda **kw: make_skill(monkeypatch, **kw)
