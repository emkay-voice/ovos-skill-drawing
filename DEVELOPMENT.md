# Development

## Architecture at a glance

- `drawing.py` - the drawings without OVOS: loading `drawings/*.json`,
  the words of a language, telling a right guess from a close one
  (`judge()`), the teacher's words for a stroke, and the SVG. Plain
  functions, easy to test.
- `__init__.py` - the skill: draw and guess (a game of drawings, a line
  at a time) and the teacher (a part at a time, with a spoken step).
  Questions go through converse (`asking.py`, the same file as in every
  quiz skill of emkay-voice); stop works as in the quiz skills.
- `screen.py` - the picture on the screen (SYSTEM_ImageFrame); the newest
  stroke draws itself with SMIL.
- `tools/pen.py` and `tools/motifs/*.py` - where the drawings are written.
- `tools/draw.py` - writes `drawings/*.json` from the motifs, and with
  `--sheet` the sheets in `docs/`.

## Adding a drawing

1. Draw it in the right `tools/motifs/<category>.py` with the pen:

   ```python
   d("teddy_bear", "people",
     s("body", E(50, 64, 18, 22)),
     s("head", C(50, 32, 13)),
     s("ears", C(39, 21, 5), C(61, 21, 5)),
     s("face", D(45, 30), D(55, 30), C(50, 36, 2.5)),
     s("arms", E(31, 58, 5, 10, 30), E(69, 58, 5, 10, -30)), level=1)
   ```

   The sheet is 100 x 100 with y going down. Big shapes first, details
   last: that is the order a teacher draws in, and it makes a good game.
   Keep it between 2 and 12 strokes.

2. Run `python tools/draw.py --sheet` and look at `docs/sheet-<category>.svg`.
3. Give it names in every `locale/*/drawings.json`: `"teddy_bear"` (every
   right name, the one Emkay says first) and `"teddy_bear.close"`. A new
   part needs `"part.<part>"` in every language, written the way the
   teacher says it ("the ears", "ørerne").
4. `pytest -q tests` checks that every drawing is whole and has its words.

## Setup and tests

```bash
pip install -e ".[test]"
pytest -q tests
```
