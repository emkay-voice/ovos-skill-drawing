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

"""Write the drawings as JSON, and a sheet to look at them.

    python tools/draw.py              # drawings/<id>.json and drawings/index.json
    python tools/draw.py --sheet      # also docs/sheet-<category>.svg

The drawings are written in tools/motifs/*.py with the pen in tools/pen.py.
The JSON is what the skill (and anybody else) reads; it holds no words,
so every language uses the same files. The words - names, close guesses,
the names of the parts - are in locale/<lang>/drawings.json.
"""
import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT)]

import pen  # noqa: E402

CATEGORIES = ["animals", "food", "home", "clothes", "transport", "nature", "places", "landmarks",
              "actions", "people", "festive", "sport", "emkay"]


def load():
    for c in CATEGORIES:
        if (HERE / "motifs" / f"{c}.py").exists():
            importlib.import_module(f"motifs.{c}")
    return pen.DRAWINGS


def to_json(dr):
    strokes = []
    for st in dr["strokes"]:
        shapes = {ln.shape for ln in st["lines"]}
        strokes.append({"part": st["part"], "shape": shapes.pop() if len(shapes) == 1 else "mixed",
                        "lines": [list(ln) for ln in st["lines"]]})
    return {"id": dr["id"], "category": dr["category"], "level": dr["level"], "strokes": strokes}


def main():
    drawings = [to_json(x) for x in load()]
    ids = [x["id"] for x in drawings]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise SystemExit(f"the same id twice: {sorted(dupes)}")
    out = ROOT / "drawings"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    for x in drawings:
        (out / f"{x['id']}.json").write_text(json.dumps(x, separators=(",", ":")) + "\n")
    index = {c: [x["id"] for x in drawings if x["category"] == c] for c in CATEGORIES}
    (out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(drawings)} drawings")
    if "--sheet" in sys.argv:
        from drawing import picture
        docs = ROOT / "docs"
        docs.mkdir(exist_ok=True)
        for c in CATEGORIES:
            items = [x for x in drawings if x["category"] == c]
            if not items:
                continue
            cols = 6
            rows = (len(items) + cols - 1) // cols
            cells = ""
            for i, x in enumerate(items):
                tx, ty = (i % cols) * 210, (i // cols) * 230
                cells += (f'<g transform="translate({tx},{ty})">{picture(x, size=200, frame=False)}'
                          f'<text x="100" y="218" fill="#aaa" font-size="16" font-family="sans-serif" '
                          f'text-anchor="middle">{x["id"]}</text></g>')
            (docs / f"sheet-{c}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols * 210} {rows * 230}">'
                f'<rect width="100%" height="100%" fill="#000"/>{cells}</svg>\n')


if __name__ == "__main__":
    main()
