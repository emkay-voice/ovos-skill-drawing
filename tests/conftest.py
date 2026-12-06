"""Shared fixtures: the words of each language, and the skill on a fake bus."""
import importlib
import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="boardgame-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PACKAGE = "ovos_skill_drawing"
CLASS = "DrawingSkill"
WORDS = "game.json"
LANGS = sorted(p.name for p in (ROOT / "locale").iterdir() if (p / WORDS).exists())
_ids = itertools.count(1)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def words_for(lang):
    w = load(ROOT / "locale" / lang / WORDS)
    w["say"] = {k: (v[0] if isinstance(v, list) else v) for k, v in w["say"].items()}
    return w


@pytest.fixture
def words():
    return words_for("en-US")


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    package = importlib.import_module(PACKAGE)
    boardgame = importlib.import_module(PACKAGE + ".boardgame")
    cls = getattr(package, CLASS)
    cls.__del__ = lambda self: None
    boardgame.random.choice = lambda options: options[0]
    bus = FakeBus()
    bus.sent = []
    original = bus.emit

    def emit(message):
        bus.sent.append(message)
        return original(message)
    bus.emit = emit
    s = cls(bus=bus, skill_id=f"{PACKAGE.replace('_', '-')}.test{next(_ids)}")
    s.said, s.pages = [], []
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.gui.show_page = lambda page, **k: s.pages.append(page)
    s.gui.release = lambda: None
    s.synced_game = lambda: None
    yield s
    s.shutdown()


def sent(skill, msg_type):
    return [m for m in skill.bus.sent if m.msg_type == msg_type]
