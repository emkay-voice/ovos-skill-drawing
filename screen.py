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

"""The drawing on the screen.

Every picture is an SVG made on the spot - white lines on a dark screen,
like the rest of Emkay - and shown through OVOS' own image page,
SYSTEM_ImageFrame, so it works on any OVOS screen: Emkay, a Mark II, the Qt
GUI. The newest stroke draws itself line by line (SMIL, which runs inside
an <img>). Without a screen, or with the `show_pictures` setting off,
nothing here does anything.
"""
import base64
import json
import threading
from pathlib import Path

from .drawing import strokes_svg

W = H = 400
GREEN, GREY, BLUE = "#7ee0a0", "#8a8a8a", "#22a7f0"
FONT = "system-ui,sans-serif"
RELEASE_AFTER = 8


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def text(x, y, s, size=24, fill="#fff", weight="normal"):
    return (f'<text x="{x}" y="{y}" fill="{fill}" stroke="none" font-size="{size}" font-family="{FONT}" '
            f'font-weight="{weight}" text-anchor="middle">{esc(s)}</text>')


def dots(done, total, y=22):
    """A dot per drawing in a game: filled for those drawn."""
    if not total:
        return ""
    step = min(26, 300 / total)
    x0 = W / 2 - step * (total - 1) / 2
    return "".join(f'<circle cx="{x0 + i * step:.1f}" cy="{y}" r="{7 if i == done else 6}" '
                   f'fill="{"#fff" if i == done else (GREY if i < done else "#2a2a2a")}" stroke="none"/>'
                   for i in range(total))


def page(drawing, upto=None, caption="", caption_colour="#fff", top="", **kw):
    """The whole picture: the drawing in the middle, a line of text under it."""
    body = f'<g transform="translate(46,34) scale(3.08)">{strokes_svg(drawing, upto, width=1.6, **kw)}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round"><rect width="{W}" height="{H}" fill="#000"/>'
            f'{top}{body}{text(W / 2, 388, caption, 22, caption_colour) if caption else ""}</svg>')


def data_uri(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def skill_name(skill):
    root = Path(skill.root_dir) / "locale" if getattr(skill, "root_dir", None) else None
    lang = (getattr(skill, "lang", "") or "").lower()
    try:
        for d in root.iterdir():
            if d.name.lower() == lang:
                return json.loads((d / "skill.json").read_text(encoding="utf-8")).get("name", "")
    except Exception:
        pass
    return ""


class Screen:
    """What one game or lesson shows. Every method does nothing when there
    is no screen or pictures are turned off."""

    def __init__(self, skill=None):
        self.skill = skill
        self.on = False
        self._shown = False
        self._ended = False
        try:
            if skill is not None and str(skill.settings.get("show_pictures", True)).strip().lower() not in ("false", "0", "no", "off"):
                self.on = bool(skill.gui.connected)
        except Exception:
            self.on = False

    def show(self, svg):
        if not self.on or self._ended:
            return
        try:
            if not self._shown:
                self.skill.gui["title"] = skill_name(self.skill)
                self.skill.gui["caption"] = ""
                self.skill.gui["fill"] = "PreserveAspectFit"
                self.skill.gui["background_color"] = "#000000"
            self.skill.gui["image"] = data_uri(svg)
            if not self._shown:
                self.skill.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
                self._shown = True
        except Exception as e:  # a screen must never break the game
            self.skill.log.debug(f"screen: {e}")

    def end(self, after=0):
        """Back to the face - now, or once the last picture has been seen."""
        if not self._shown or self._ended:
            self._ended = True
            return
        self._ended = True
        if after:
            timer = threading.Timer(after, self._release)
            timer.daemon = True
            timer.start()
        else:
            self._release()

    def _release(self):
        if getattr(self.skill, "_screen", None) not in (None, self):
            return  # a new game has the screen now
        try:
            self.skill.gui.release()
        except Exception:
            pass
