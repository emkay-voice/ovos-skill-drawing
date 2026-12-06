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

"""The game on the screen, for a lying (800 x 500) or a standing (480 x 960)
screen: the drawing on a sheet, the newest line drawing itself (SMIL, which
runs inside an <img>), and beside or under it whose turn it is and the
points. The teacher shows the part to draw now in blue."""
from xml.sax.saxutils import escape

from . import drawing as D

BG, SHEET, WHITE, GREY, BLUE, GREEN, GOLD = "#141019", "#000000", "#ffffff", "#8a8a8a", "#22a7f0", "#7ee0a0", "#ffd23f"
FONT = "DejaVu Sans, Arial, sans-serif"


def text(x, y, s, size=22, fill=WHITE, anchor="start", weight="normal"):
    return (f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" font-family="{FONT}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')


def sheet(drawing, x, y, size, upto=None, **kw):
    scale = size / 108
    body = D.strokes_svg(drawing, upto, width=1.7, **kw) if drawing else ""
    return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="18" fill="{SHEET}" stroke="#2a2433" stroke-width="2"/>'
            f'<g transform="translate({x + 4 * scale:.1f},{y + 4 * scale:.1f}) scale({scale:.3f})" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</g>')


def side(g, words, lang, x, y, w):
    """Whose turn, how far, and the points."""
    say = words["say"]
    out = ""
    if g.get("mode") == "teach":
        out += text(x, y + 30, D.name(g["drawing"], lang).capitalize(), 30, WHITE, weight="bold")
        n = len(D.load(g["drawing"])["strokes"])
        out += text(x, y + 72, f'{min(g["step"], n)} / {n}', 26, BLUE)
        return out
    players = g.get("players") or []
    if g.get("setup"):
        return out + text(x, y + 30, say["panel_who"], 26, GOLD, weight="bold")
    out += text(x, y + 30, f'{min(g["at"] + 1, g["total"])} / {g["total"]}', 24, GREY)
    if len(players) > 1:
        turn = players[g["turn"] % len(players)]
        top = max(g["scores"].values()) if g["scores"] else 0
        for i, p in enumerate(players):
            yy = y + 80 + i * 44
            now = p == turn and not g.get("over")
            won = g.get("over") and g["scores"].get(p) == top
            colour = GOLD if won else (BLUE if now else WHITE)
            out += text(x, yy, ("▶ " if now else "") + p, 26, colour, weight="bold" if now or won else "normal")
            out += text(x + w, yy, g["scores"].get(p, 0), 26, colour, anchor="end", weight="bold")
    else:
        out += text(x, y + 84, f'{sum(g["scores"].values())} {say["panel_points"]}', 30, WHITE, weight="bold")
    return out


def compose(g, words, lang, portrait=False):
    W, H = (480, 960) if portrait else (800, 500)
    size, sx, sy = (440, 20, 20) if portrait else (460, 20, 20)
    drawing, upto, kw, caption = None, None, {}, ""
    if g.get("mode") == "teach":
        drawing = D.load(g["drawing"])
        done = g.get("over")
        upto = None if done else g["step"]
        kw = {} if done else {"animate_last": True, "highlight_last": True}
    elif not g.get("setup"):
        shown = g.get("revealed") or (g["queue"][g["at"] % len(g["queue"])] if not g.get("over") else None)
        if shown:
            drawing = D.load(shown)
            upto = None if g.get("revealed") else g["shown"]
            kw = {"animate_last": bool(g.get("anim")) and not g.get("revealed")}
            if g.get("revealed"):
                n = D.name(shown, lang)
                caption = n[:1].upper() + n[1:]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           f'<rect width="{W}" height="{H}" fill="{BG}"/>', sheet(drawing, sx, sy, size, upto, **kw)]
    if caption:
        out.append(text(sx + size / 2, sy + size - 22, caption, 30, GREEN, anchor="middle", weight="bold"))
    if portrait:
        out.append(side(g, words, lang, 30, sy + size + 20, W - 60))
    else:
        out.append(side(g, words, lang, sx + size + 30, 30, W - sx - size - 60))
    out.append("</svg>")
    return "".join(out)
