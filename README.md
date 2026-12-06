# <img src='icon.png' card_color='#D35400' width='50' height='50' style='vertical-align:bottom'/> Draw and Guess

Emkay draws, and you guess - or Emkay teaches you to draw. Over 200
drawings of animals, food, things at home, vehicles, nature, buildings,
famous places, things you do, people and holidays, all drawn a line at a
time on the screen. Works without a screen too.

Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

[![Build](https://github.com/emkay-voice/ovos-skill-drawing/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-drawing/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-drawing.svg)](https://pypi.org/project/ovos-skill-drawing/)

<p align="center"><img src="docs/screens.svg" width="900" alt="Five screens: a dog being drawn - first the body, then the head, then the whole dog with the answer 'Dog' in green; the drawing teacher at step 3 of 7 of a snowman with the newest part in blue; the Eiffel tower."></p>

## Examples

```
"let's play draw and guess"
"guess the drawing"
"draw and guess with animals"
"teach me to draw a cat"
"how do I draw the Eiffel tower"
"what can you draw"
"lad os spille tegn og gæt"              (Danish)
"lær mig at tegne en hund"              (Danish)
```

## Settings

| Setting | Default | |
|---|---|---|
| `drawings_per_round` | 5 | How many drawings a game has (1 to 20) |
| `show_pictures` | on | Draw on the screen |
| `describe_lines` | off | Also say what is drawn when there is a screen |

## Languages

All of Emkay's languages: English, Danish, German, Dutch, French, Spanish,
Italian, Portuguese (Brazil and Portugal), Catalan, Galician, Basque, Swedish
and Norwegian Bokmål. English and Danish are written by hand; the others are
machine translated – names, close guesses and the teacher's words included –
and Swedish and Norwegian have only been loosely read through by a native
Dane. Corrections are very welcome, here or through OVOS Localize.

## Draw and guess

Emkay draws a line at a time, and you guess whenever you like. A wrong
guess gets a "no", a "nope" or a "noooo" - and one more line. A guess that is
near it - "a wolf" for a dog, "a house" for a skyscraper, "walking" for
running - gets "close!". The fewer lines it took, the more points: one for
every line that wasn't needed, and one for the guess. A game is five
drawings; say "I give up" to see the answer.

A thing can have several right names, and all of them are right: a
skyscraper is also a hotel, a block of flats or apartments; running is
also jogging; a dog is also a puppy. Endings don't matter either - "the
dog", "hunden", "cats".

Ask for a category to play only that: animals, food, things at home,
clothes, vehicles, nature, buildings, famous places, things you do, people,
holidays, sport and play.

## The drawing teacher

Emkay draws one part at a time and says what it is - "start with an oval
for the body", "now four lines for the legs" - and you draw along on
paper. The newest part is blue on the screen. Say "again" to hear a step
once more, "back" for the one before; silence or "next" goes on.

Ask for something ("teach me to draw a lighthouse"), or just "teach me to
draw", and Emkay picks an easy one.

## Without a screen

Both still work. In the game Emkay says what it draws, line by line ("I'm
drawing an oval for the body") - a guessing game of words. The teacher
dictates the drawing, which is what it does anyway.

## The drawings

`drawings/<id>.json` holds every drawing as strokes of points on a
100 x 100 sheet, in the order they are drawn: the big shapes first, the
details last. They hold no words, so every language uses the same files,
and anybody can use them - another game, Emkay Blocks, a printed sheet.

```json
{"id": "dog", "category": "animals", "level": 1, "strokes": [
  {"part": "body", "shape": "oval", "lines": [[[68, 59], [67.5, 61.6], "…"]]},
  {"part": "head", "shape": "circle", "lines": [["…"]]},
  "…"]}
```

The words are in `locale/<lang>/drawings.json`, as flat keys (so OVOS
Localize can translate them): every right name of a drawing, the close
guesses, the names of the parts and the shapes the teacher talks about.

```json
"skyscraper": "skyscraper|high rise|tower block|block of flats|apartments|hotel",
"skyscraper.close": "house|building|tower",
"part.legs": "the legs",
"shape.line.n": "{n} lines"
```

All drawings are on sheets in `docs/` - [animals](docs/sheet-animals.svg),
[food](docs/sheet-food.svg), [home](docs/sheet-home.svg),
[clothes](docs/sheet-clothes.svg), [transport](docs/sheet-transport.svg),
[nature](docs/sheet-nature.svg), [places](docs/sheet-places.svg),
[famous places](docs/sheet-landmarks.svg), [things you do](docs/sheet-actions.svg),
[people](docs/sheet-people.svg), [holidays](docs/sheet-festive.svg),
[sport and play](docs/sheet-sport.svg) and [Emkay](docs/sheet-emkay.svg).
They are our own, drawn with `tools/draw.py` - see
[DEVELOPMENT.md](DEVELOPMENT.md) to add one.

## Category

**Entertainment**

## Tags

#game #drawing #draw-and-guess #teacher #kids #family #emkay

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
The drawings are our own, drawn with `tools/draw.py`, under the same license.
