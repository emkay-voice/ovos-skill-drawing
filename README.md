# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/icon.png' card_color='#D35400' width='50' height='50' style='vertical-align:bottom'/> Draw and Guess

Emkay draws, and you guess - or Emkay teaches you to draw. Over 200
drawings of animals, food, things at home, vehicles, nature, buildings,
famous places, things you do, people and holidays, all drawn a line at a
time on the screen. Works without a screen too.

Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

[![Build](https://github.com/emkay-voice/ovos-skill-drawing/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-drawing/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-drawing.svg)](https://pypi.org/project/ovos-skill-drawing/)

<p align="center"><img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/screens.svg" width="900" alt="Five screens: a dog being drawn - first the body, then the head, then the whole dog with the answer 'Dog' in green; the drawing teacher at step 3 of 7 of a snowman with the newest part in blue; the Eiffel tower."></p>

## Examples

```
"let's play draw and guess"
"Anna, Peter and me"                    (who plays)
"Peter says a dog"                      (a guess, points to Peter)
"one more line" / "I give up" / "what's the score"
"show the rules"
"guess the drawing"
"draw and guess with animals"
"teach me to draw a cat"
"how do I draw the Eiffel tower"
"what can you draw"
"lad os spille tegn og gæt"              (Danish)
"lær mig at tegne en hund"              (Danish)
```

## Settings

In the control panel, on the skill's page, where you can also start, stop or throw away the saved game.

Guesses are heard without the wake word the whole time a drawing is on – the listener's hybrid mode, through [ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening).

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-drawing.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `pictures` | `true` | Draw on the screen |
| `layout` | `"auto"` | `"auto"` (as the screen stands), `"portrait"` or `"landscape"` |
| `drawings_per_player` | `3` | Drawings for each player, when you are more than one |
| `drawings_per_round` | `5` | Drawings when you play alone |
| `describe_lines` | `false` | Also say what is drawn when there is a screen |
| `seconds_per_line` | `12` | Seconds of silence before one more line is drawn |
| `seconds_per_step` | `30` | Seconds of silence before the teacher goes on |

For example, shorter rounds, with the drawing told too:

```json
{
  "drawings_per_player": 2,
  "describe_lines": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work at once.

The skill keeps `players` and `recent` here too; leave them be.

## Languages

All of Emkay's languages: English, Danish, German, Dutch, French, Spanish,
Italian, Portuguese (Brazil and Portugal), Catalan, Galician, Basque, Swedish
and Norwegian Bokmål. English and Danish are written by hand; the others are
machine translated – names, close guesses and the teacher's words included –
and Swedish and Norwegian have only been loosely read through by a native
Dane. Corrections are very welcome, here or through OVOS Localize.

## Draw and guess

Emkay first asks who plays: say your names ("Anna, Peter and me"), "just
me", or "the same as last time". Then it draws a line at a time, and you
guess whenever you like. A wrong guess gets a "no", a "nope" or a "noooo" -
and one more line. A guess that is near it - "a wolf" for a dog, "a house"
for a skyscraper, "walking" for running - gets "close!". Nobody saying
anything for a while gives one more line too, or "one more line" asks for it.

With more players, each drawing is the next player's turn, by name, and the
points are kept by name: one for every line that wasn't needed, and one for
the guess. Say a name with the guess ("Peter says a dog") and the points go
to Peter, even on Anna's turn. "What's the score", "whose turn", and at the
end the winner. "Show the rules" puts the rules on the screen and reads them.

A thing can have several right names, and all of them are right: a
skyscraper is also a hotel, a block of flats or apartments; running is
also jogging; a dog is also a puppy. Endings don't matter either - "the
dog", "hunden", "cats".

Ask for a category to play only that: animals, food, things at home,
clothes, vehicles, nature, buildings, famous places, things you do, people,
holidays, sport and play.

### Saved as you go

Like emkay-voice's board games (it is built on the same base, `boardgame.py`),
the game is saved after every turn - and on your other Emkays too, with My
Emkay. "Stop" saves it; "play draw and guess" goes on where you were, with
the same players and points. When nobody answers who is playing, it asks
twice more and stops. A lesson has its own save, so stopping a lesson
doesn't lose the game, or the other way round.

## The drawing teacher

Emkay draws one part at a time and says what it is - "start with an oval
for the body", "now four lines for the legs" - and you draw along on
paper. The newest part is blue on the screen. Say "again" to hear a step
once more, "back" for the one before; silence or "next" goes on. Stopped
halfway, "teach me to draw" goes on at the step you were at.

Ask for something ("teach me to draw a lighthouse"), or just "teach me to
draw", and Emkay picks an easy one.

## Without a screen

Both still work. In the game Emkay says what it draws, line by line ("I'm
drawing an oval for the body") - a guessing game of words. The teacher
dictates the drawing, which is what it does anyway - but when nobody has said
anything for two steps, it saves the lesson and stops. "Next" keeps it going.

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

All drawings are on sheets in `docs/` - [animals](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-animals.svg),
[food](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-food.svg), [home](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-home.svg),
[clothes](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-clothes.svg), [transport](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-transport.svg),
[nature](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-nature.svg), [places](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-places.svg),
[famous places](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-landmarks.svg), [things you do](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-actions.svg),
[people](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-people.svg), [holidays](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-festive.svg),
[sport and play](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-sport.svg) and [Emkay](https://raw.githubusercontent.com/emkay-voice/ovos-skill-drawing/main/docs/sheet-emkay.svg).
They are our own, drawn with `tools/draw.py` - see
[DEVELOPMENT.md](https://github.com/emkay-voice/ovos-skill-drawing/blob/main/DEVELOPMENT.md) to add one.

## Category

**Entertainment**

## Tags

#game #drawing #draw-and-guess #teacher #kids #family #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-drawing/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
The drawings are our own, drawn with `tools/draw.py`, under the same license.
