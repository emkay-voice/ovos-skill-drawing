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

"""The drawings without OVOS: loading them, drawing them as SVG, and
telling whether a guess is right.

A drawing (drawings/<id>.json) is a list of strokes; a stroke is one part
("head", "legs") with one or more lines of points on a 100 x 100 sheet.
It holds no words. The words are in locale/<lang>/drawings.json, as flat
keys so OVOS Localize can translate them:

    "dog":        "dog|doggy|puppy"     every name that is right, the first is said
    "dog.close":  "wolf|fox|cat"        guesses that get "close!"
    "part.head":  "the head"            the parts, for the teacher
    "shape.circle": "a circle"          the shapes, for the teacher
    "category.animals": "animal|animals"  a category: close for all its drawings
"""
import json
import math
import random
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WHITE, BLUE = "#ffffff", "#22a7f0"


# -- the drawings ------------------------------------------------------------

@lru_cache(maxsize=1)
def index():
    """{category: [ids]}, in the order of the categories."""
    return json.loads((ROOT / "drawings" / "index.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load(drawing_id):
    return json.loads((ROOT / "drawings" / f"{drawing_id}.json").read_text(encoding="utf-8"))


def all_ids(category=None):
    return [i for c, ids in index().items() if category in (None, c) for i in ids]


# -- the words ---------------------------------------------------------------

@lru_cache(maxsize=None)
def words(lang):
    """The flat word file of a language (en-us, da-dk ...), {} when there is none."""
    lang = (lang or "en-us").lower()
    base = lang.split("-")[0]
    folders = {p.name.lower(): p for p in (ROOT / "locale").iterdir() if p.is_dir()}
    for name in [lang] + [n for n in folders if n.split("-")[0] == base]:
        f = folders.get(name)
        if f and (f / "drawings.json").exists():
            return json.loads((f / "drawings.json").read_text(encoding="utf-8"))
    return {}


def _list(value):
    return [w.strip() for w in str(value or "").split("|") if w.strip()]


def names(drawing_id, lang):
    """Every name that is right; the first is the one Emkay says."""
    return _list(words(lang).get(drawing_id))


def name(drawing_id, lang):
    n = names(drawing_id, lang)
    return n[0] if n else drawing_id.replace("_", " ")


def close_words(drawing_id, lang):
    w = words(lang)
    category = load(drawing_id)["category"]
    return _list(w.get(f"{drawing_id}.close")) + _list(w.get(f"category.{category}"))


def playable(lang, category=None):
    """The drawings that have names in this language."""
    w = words(lang)
    return [i for i in all_ids(category) if w.get(i)]


# -- guessing ----------------------------------------------------------------

#: Endings a guess may have and still be the same word: "hunden", "dogs".
ENDINGS = {
    "da": ["erne", "ene", "ers", "er", "en", "et", "e", "n", "t", "s"],
    "en": ["es", "s"],
    "sv": ["arna", "orna", "erna", "en", "et", "na", "ar", "or", "er", "n", "t"],
    "nb": ["ene", "en", "et", "er", "a", "e"],
    "de": ["en", "er", "es", "n", "s", "e"],
    "nl": ["en", "s"],
    "fr": ["s", "x"],
    "es": ["es", "s"],
    "pt": ["es", "s"],
    "ca": ["es", "s"],
    "gl": ["es", "s"],
    "eu": ["arekin", "aren", "ari", "ak", "a"],
}


def normalize(text):
    text = unicodedata.normalize("NFC", str(text or "").lower())
    text = text.replace("-", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _said(phrase, guess, lang):
    """Is phrase (a name, maybe several words) said in the guess?"""
    phrase, guess = normalize(phrase), normalize(guess)
    if not phrase or not guess:
        return False
    if re.search(rf"(^| ){re.escape(phrase)}( |$)", guess):
        return True
    endings = ENDINGS.get((lang or "en").split("-")[0], [])
    if endings:
        pattern = rf"(^| ){re.escape(phrase)}({'|'.join(endings)})( |$)"
        if re.search(pattern, guess):
            return True
    # written together or apart: "eiffel tårnet" / "eiffeltårnet"
    return phrase.replace(" ", "") in guess.replace(" ", "") and len(phrase) >= 6


def judge(drawing_id, guess, lang):
    """'right', 'close' or 'wrong'."""
    if any(_said(n, guess, lang) for n in names(drawing_id, lang)):
        return "right"
    if any(_said(c, guess, lang) for c in close_words(drawing_id, lang)):
        return "close"
    return "wrong"


def pick(lang, category=None, recent=(), level=None, rng=random):
    """A drawing not drawn lately (of a category, at most a level)."""
    ids = [i for i in playable(lang, category) if level is None or load(i)["level"] <= level]
    fresh = [i for i in ids if i not in recent] or ids
    return rng.choice(fresh) if fresh else None


# -- the teacher's words -----------------------------------------------------

def part_name(part, lang):
    return words(lang).get(f"part.{part}") or part.replace("_", " ")


def shape_name(stroke, lang):
    """'a circle', 'four lines' - or '' when the stroke's lines are of
    different shapes."""
    w = words(lang)
    shape, n = stroke["shape"], len(stroke["lines"])
    if shape == "mixed":
        return ""
    if n == 1:
        return w.get(f"shape.{shape}", "")
    many = w.get(f"shape.{shape}.n", "")
    return many.replace("{n}", w.get(f"num.{n}", str(n))) if many else ""


# -- pictures ----------------------------------------------------------------

def _length(line):
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def _path(line):
    return "M" + " L".join(f"{x:g} {y:g}" for x, y in line)


def strokes_svg(drawing, upto=None, animate_last=False, highlight_last=False, width=2.2, seconds=0.9):
    """The paths of the first `upto` strokes. The last one can be drawn
    line by line (SMIL, which runs in an <img> too) and/or in blue."""
    strokes = drawing["strokes"][:upto]
    out = ""
    for k, st in enumerate(strokes):
        last = k == len(strokes) - 1
        colour = BLUE if (last and highlight_last) else WHITE
        lines = st["lines"]
        each = seconds / max(1, len(lines)) if len(lines) > 3 else seconds
        for j, line in enumerate(lines):
            attrs = f'd="{_path(line)}" stroke="{colour}" stroke-width="{width}"'
            if last and animate_last:
                n = round(_length(line) + 1, 1)
                begin = round(j * each if len(lines) > 3 else j * seconds * 0.6, 2)
                out += (f'<path {attrs} stroke-dasharray="{n}" stroke-dashoffset="{n}">'
                        f'<animate attributeName="stroke-dashoffset" from="{n}" to="0" begin="{begin}s" '
                        f'dur="{each if len(lines) > 3 else seconds}s" fill="freeze"/></path>')
            else:
                out += f"<path {attrs}/>"
    return out


def picture(drawing, upto=None, size=400, frame=True, **kw):
    """The drawing as an <svg> of `size` pixels, white on black."""
    bg = '<rect x="-4" y="-4" width="108" height="108" fill="#000"/>' if frame else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="-4 -4 108 108" '
            f'fill="none" stroke-linecap="round" stroke-linejoin="round">{bg}'
            f'{strokes_svg(drawing, upto, **kw)}</svg>')
