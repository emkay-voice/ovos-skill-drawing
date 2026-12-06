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
"""Telling a right guess from a close one and a wrong one."""
import pytest

from ovos_skill_drawing import drawing as D


@pytest.mark.parametrize("lang,drawing_id,guess,verdict", [
    ("da-dk", "dog", "det er en hund", "right"),
    ("da-dk", "dog", "hunden", "right"),
    ("da-dk", "dog", "vovsen", "right"),
    ("da-dk", "dog", "er det en ulv", "close"),
    ("da-dk", "dog", "et dyr", "close"),
    ("da-dk", "dog", "en bil", "wrong"),
    ("da-dk", "skyscraper", "et hotel", "right"),
    ("da-dk", "skyscraper", "lejligheder", "right"),
    ("da-dk", "skyscraper", "et hus", "close"),
    ("da-dk", "eiffel_tower", "eiffeltårnet", "right"),
    ("da-dk", "eiffel_tower", "eiffel tårnet", "right"),
    ("da-dk", "eiffel_tower", "et tårn", "close"),
    ("da-dk", "run", "han løber", "right"),
    ("da-dk", "run", "går han", "close"),
    ("da-dk", "sleep", "sover", "right"),
    ("da-dk", "christmas_tree", "juletræet", "right"),
    ("en-us", "dog", "is it a dog", "right"),
    ("en-us", "cat", "cats", "right"),
    ("en-us", "skyscraper", "a hotel", "right"),
    ("en-us", "run", "running", "right"),
    ("en-us", "run", "walking", "close"),
    ("en-us", "statue_of_liberty", "the statue of liberty", "right"),
    ("en-us", "dog", "a banana", "wrong"),
])
def test_judge(lang, drawing_id, guess, verdict):
    assert D.judge(drawing_id, guess, lang) == verdict


def test_pick_avoids_recent():
    ids = D.playable("en-us", "emkay")
    recent = ids[:-1]
    assert D.pick("en-us", "emkay", recent) == ids[-1]
