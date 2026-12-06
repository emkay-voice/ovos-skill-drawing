"""What every board game does the same way (boardgame.py): start and resume,
turns through converse, stop, OCP's search, the control panel, the picture
in both layouts. The same file is in every board game of emkay-voice."""
import json
import xml.etree.ElementTree as ET
from base64 import b64decode

from ovos_bus_client.message import Message
from ovos_utils.ocp import MediaType

from conftest import LANGS, ROOT, WORDS, load, sent


def _picture(skill):
    url = skill.gui["image"]
    svg = b64decode(url.split(",", 1)[1]).decode("utf-8")
    ET.fromstring(svg)
    return svg


def test_play_starts_a_game_and_shows_it(skill):
    skill.start()
    assert skill.game is not None
    assert skill.said and skill.pages == ["SYSTEM_ImageFrame"]
    _picture(skill)
    assert skill.load_game() == skill.game.g


def test_turn_comes_through_converse(skill):
    skill.start()
    msg = Message("x", {"utterances": ["help"], "lang": "en-US"})
    assert skill.can_converse(msg)
    assert skill.converse(msg) is True
    assert sent(skill, f"{skill.skill_id}.turn")


def test_help_is_answered(skill):
    skill.start()
    skill.said.clear()
    skill.play_turn("help")
    assert skill.said and skill.game is not None


def test_stop_saves_and_ends(skill):
    skill.start()
    g = skill.game.g
    assert skill.can_stop()
    assert skill.stop() is True
    assert skill.game is None and not skill.can_stop() and not skill.can_converse()
    assert skill.load_game() == g
    assert skill.stop() is False


def test_play_again_resumes(skill):
    skill.start()
    g = json.loads(json.dumps(skill.game.g))
    skill.stop()
    skill.said.clear()
    skill.start()
    assert skill.game.g == g


def test_quit_words_end_the_game(skill, words):
    skill.start()
    skill.play_turn(words["quit"][0])
    assert skill.game is None


def test_restart_words_start_over(skill, words):
    skill.start()
    skill.play_turn(words["restart"][0])
    assert skill.game is not None


def test_ocp_finds_the_game(skill, words):
    for name in words["names"]:
        found = skill.search_game(f"{name}", MediaType.GAME)
        assert found and found[0].match_confidence == 100, name
    assert skill.search_game("the beatles", MediaType.MUSIC) == []


def test_ocp_plays_it(skill, words):
    skill.search_game(words["names"][0], MediaType.GAME)
    skill._ocp_play()
    assert skill.game is not None


def test_both_layouts_draw(skill):
    skill.start()
    for layout in ("portrait", "landscape"):
        skill.settings["layout"] = layout
        skill._show()
        svg = _picture(skill)
        assert ('480' in svg.split("viewBox", 1)[1][:20]) == (layout == "portrait")


def test_panel(skill):
    replies = []
    skill.bus.on(f"ovos.{skill.BUS}.status.response", lambda m: replies.append(m.data))
    skill.bus.emit(Message(f"ovos.{skill.BUS}.status"))
    assert replies[-1] == {"saved": False, "playing": False}
    skill.bus.emit(Message(f"ovos.{skill.BUS}.start"))
    skill.bus.emit(Message(f"ovos.{skill.BUS}.status"))
    assert replies[-1]["saved"] and replies[-1]["playing"]
    page = load(ROOT / "controlpanel.json")
    status = next(b for b in page["blocks"] if b["type"] == "status")
    for row in status["rows"][2:]:
        key = row["value"].strip("{}")
        assert key in replies[-1], key
    skill.bus.emit(Message(f"ovos.{skill.BUS}.reset"))
    assert skill.game is None and skill.load_game() is None


def test_every_language_has_the_page_texts():
    page = json.dumps(load(ROOT / "controlpanel.json"))
    import re
    keys = set(re.findall(r'"([a-z]+\.[a-z_]+)"', page)) - {"controlpanel.svg"}
    keys = {k for k in keys if not k.startswith("ovos.")}
    for lang in LANGS:
        texts = load(ROOT / "locale" / lang / "controlpanel.json")
        missing = keys - set(texts)
        assert not missing, (lang, missing)
        store = load(ROOT / "locale" / lang / "skill.json")
        assert store["name"] and store["description"] and store["examples"], lang


def test_rules_page(skill, words):
    skill.start()
    skill.said.clear()
    skill.play_turn(words["rules_q"][0])
    svg = _picture(skill)
    assert words["rules_page"][0].split()[0] in svg
    assert skill.said and skill.game is not None
    assert len(words["rules_page"]) >= 3
