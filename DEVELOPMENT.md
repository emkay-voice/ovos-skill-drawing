# Development

## Architecture at a glance

- `boardgame.py` - the same file as in every board game of emkay-voice
  (Ludo, chess …): start and resume, turns through converse, saving after
  every turn and My Emkay sync, stop, OCP's search, the control panel's
  messages, the picture for a lying or a standing screen, the rules page.
  Change it in one game and copy it to the others.
- `engine.py` - the game without OVOS: players, turns, points, a drawing a
  line at a time, the teacher's steps. All of it in one dict, `g`, which is
  what gets saved.
- `drawing.py` - the drawings: loading `drawings/*.json`, the words of a
  language, telling a right guess from a close one (`judge()`), the
  teacher's words for a stroke, and the SVG of the lines.
- `picture.py` - the screen: the drawing, whose turn and the points.
- `__init__.py` - the skill: the intents (play, a category, teach, what can
  you draw), a lesson's own save, and the idle timer (one more line when
  nobody says anything).
- `tools/pen.py` and `tools/motifs/*.py` - where the drawings are written.
- `tools/draw.py` - writes `drawings/*.json` from the motifs, and with
  `--sheet` the sheets in `docs/`.
- `tools/golden.py` - the ovoscope golden utterances in `test/end2end/`.

The words of the game (what Emkay says, the words it listens for, the rules
page) are in `locale/<lang>/game.json`; the control panel's texts in
`locale/<lang>/controlpanel.json`; the drawings' names and the teacher's
parts and shapes in `locale/<lang>/drawings.json`.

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
