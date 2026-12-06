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
"""The drawings and their words: every drawing is whole, on the sheet, and
has names, parts and shapes in every language."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from ovos_skill_drawing import drawing as D

ROOT = Path(__file__).resolve().parents[1]
LANGS = sorted(p.name for p in (ROOT / "locale").iterdir() if (p / "drawings.json").exists())
IDS = D.all_ids()


def test_many_drawings_in_every_category():
    assert len(IDS) >= 200
    assert len(set(IDS)) == len(IDS)
    for category, ids in D.index().items():
        assert len(ids) >= 5, category


@pytest.mark.parametrize("drawing_id", IDS)
def test_drawing_is_whole(drawing_id):
    dr = D.load(drawing_id)
    assert dr["id"] == drawing_id and dr["level"] in (1, 2, 3)
    assert 2 <= len(dr["strokes"]) <= 12
    for st in dr["strokes"]:
        assert st["lines"], st["part"]
        for line in st["lines"]:
            assert len(line) >= 2
            for x, y in line:
                assert -3 <= x <= 103 and -3 <= y <= 103, (drawing_id, st["part"], x, y)


@pytest.mark.parametrize("lang", LANGS)
def test_every_word_is_there(lang):
    w = D.words(lang)
    for i in IDS:
        assert D.names(i, lang), (lang, i)
        for st in D.load(i)["strokes"]:
            assert f"part.{st['part']}" in w, (lang, i, st["part"])
            if st["shape"] != "mixed":
                assert D.shape_name(st, lang), (lang, i, st["part"], st["shape"])
    for c in D.index():
        assert w.get(f"category.{c}"), (lang, c)


def test_pictures_are_svg():
    for i in IDS[:40]:
        ET.fromstring(D.picture(D.load(i), animate_last=True, highlight_last=True))


def test_json_files_are_what_the_pen_writes():
    """drawings/ is made by tools/draw.py - run it after changing a motif."""
    import subprocess, sys, shutil, tempfile
    before = {p.name: p.read_text() for p in (ROOT / "drawings").glob("*.json")}
    subprocess.run([sys.executable, str(ROOT / "tools" / "draw.py")], check=True, capture_output=True)
    after = {p.name: p.read_text() for p in (ROOT / "drawings").glob("*.json")}
    assert before == after
