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

"""The pen the drawings are written with.

A drawing is a list of strokes, drawn in order: the big shapes first, the
details last - the order a teacher draws in, and the order that makes a
good guessing game. A stroke is one part of the thing ("body", "ears") and
holds one or more lines; a line is a list of points on a 100 x 100 sheet,
y going down.

Every function here gives a line that knows its shape (circle, oval, line
...), so the teacher can say "a circle for the head" in every language
without anybody writing that sentence for each drawing.

    d("dog", "animals",
      s("body", E(48, 58, 22, 10)),
      s("head", C(76, 42, 9)),
      s("legs", L((34, 66), (34, 82)), L((60, 66), (60, 82))))
"""
import math

DRAWINGS = []


def _pt(p):
    return [round(float(p[0]), 1), round(float(p[1]), 1)]


class Line(list):
    """A list of points that knows its shape."""

    def __init__(self, shape, points):
        super().__init__(_pt(p) for p in points)
        self.shape = shape


# -- lines -------------------------------------------------------------------

def L(*p):
    """A line through the points: a straight line with two, a bent one with more."""
    return Line("line", p)


def Z(*p):
    """A zigzag (hair, teeth, grass, a lightning bolt)."""
    return Line("zigzag", p)


def G(*p):
    """A closed shape through the points (back to the first)."""
    return Line("shape", list(p) + [p[0]])


def D(x, y):
    """A dot."""
    return Line("dot", [(x, y), (x + 0.6, y + 0.2)])


def C(cx, cy, r, n=None):
    """A circle."""
    n = n or max(14, int(r * 1.6))
    return Line("circle", [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                           for i in range(n + 1)])


def E(cx, cy, rx, ry, rot=0, n=None):
    """An oval, turned `rot` degrees."""
    n = n or max(16, int((rx + ry) * 0.9))
    a = math.radians(rot)
    pts = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return Line("circle" if rx == ry else "oval", pts)


def A(cx, cy, r, a0, a1, ry=None, n=None):
    """An arc of a circle (or oval, with ry) from angle a0 to a1, in degrees:
    0 is right, 90 down, 180 left, 270 up."""
    ry = r if ry is None else ry
    n = n or max(6, int(abs(a1 - a0) / 12))
    return Line("arc", [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                         cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)])


def R(x, y, w, h):
    """A rectangle (a square when w == h), top left at x, y."""
    return Line("square" if abs(w - h) < 0.5 else "rect", [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)])


def T(a, b, c):
    """A triangle."""
    return Line("triangle", [a, b, c, a])


def Q(a, c, b, n=12):
    """A curve from a to b, pulled towards c."""
    return Line("curve", [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0],
                           (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])
                          for t in (i / n for i in range(n + 1))])


def B(a, c1, c2, b, n=16):
    """A curve from a to b, pulled towards c1 and c2."""
    def at(t):
        u = 1 - t
        return (u ** 3 * a[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * b[0],
                u ** 3 * a[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * b[1])
    return Line("curve", [at(i / n) for i in range(n + 1)])


def W(x0, x1, y, amp, waves, n=None):
    """A wave from x0 to x1."""
    n = n or int(waves * 12)
    return Line("wave", [(x0 + (x1 - x0) * i / n, y - amp * math.sin(2 * math.pi * waves * i / n))
                         for i in range(n + 1)])


def S(cx, cy, r, turns=2.5, n=None):
    """A spiral from the middle out."""
    n = n or int(turns * 20)
    return Line("spiral", [(cx + r * i / n * math.cos(2 * math.pi * turns * i / n),
                            cy + r * i / n * math.sin(2 * math.pi * turns * i / n)) for i in range(n + 1)])


def ST(cx, cy, r, points=5, inner=0.45):
    """A star."""
    pts = []
    for i in range(points * 2 + 1):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(-90 + i * 180 / points)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return Line("star", pts)


def cloud(cx, cy, w, h, bumps=5):
    """A fluffy outline (a cloud, a sheep's wool, a tree top)."""
    pts = []
    n = bumps * 8
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        k = 1 + 0.14 * abs(math.sin(bumps * t / 2 * 2))
        pts.append((cx + w / 2 * k * math.cos(t), cy + h / 2 * k * math.sin(t)))
    return Line("cloud", pts)


def move(line, dx=0, dy=0):
    return Line(line.shape, [(x + dx, y + dy) for x, y in line])


# -- strokes and drawings ----------------------------------------------------

def s(part, *lines):
    """A stroke: one part of the drawing, one or more lines."""
    return {"part": part, "lines": list(lines)}


def d(id, category, *strokes, level=1):
    """A drawing. level 1 is easy, 2 is ok, 3 is hard."""
    strokes = [x for st in strokes for x in (st if isinstance(st, list) else [st])]
    DRAWINGS.append({"id": id, "category": category, "level": level, "strokes": strokes})


def note(x, y):
    """A music note (two lines: the head and the stem)."""
    return [E(x, y, 3, 2.2, -20), L((x + 2.8, y - 1), (x + 2.8, y - 12))]


# -- people ------------------------------------------------------------------

def _toward(a, b, dist):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1
    return (a[0] + dx / n * dist, a[1] + dy / n * dist)


def person(head, hip, arms=(), legs=(), r=6, parts=("head", "body", "arms", "legs")):
    """A stick figure: the head's centre, the hip, and for every arm and leg
    the points it bends through ((elbow, hand), (knee, foot))."""
    neck = _toward(head, hip, r)
    shoulder = _toward(neck, hip, 4)
    out = [s(parts[0], C(head[0], head[1], r)), s(parts[1], L(neck, hip))]
    if arms:
        out.append(s(parts[2], *[L(shoulder, *a) for a in arms]))
    if legs:
        out.append(s(parts[3], *[L(hip, *g) for g in legs]))
    return out


def face(cx, cy, r, mouth="smile", eyes="dots"):
    """A face: the circle, the eyes and the mouth as three strokes."""
    out = [s("face", C(cx, cy, r))]
    ex, ey = r * 0.38, cy - r * 0.2
    if eyes == "dots":
        out.append(s("eyes", D(cx - ex, ey), D(cx + ex, ey)))
    elif eyes == "closed":
        out.append(s("eyes", A(cx - ex, ey, r * 0.13, 0, 180), A(cx + ex, ey, r * 0.13, 0, 180)))
    elif eyes == "happy":
        out.append(s("eyes", A(cx - ex, ey + 1, r * 0.13, 180, 360), A(cx + ex, ey + 1, r * 0.13, 180, 360)))
    my = cy + r * 0.35
    if mouth == "smile":
        out.append(s("mouth", A(cx, cy + r * 0.05, r * 0.5, 30, 150)))
    elif mouth == "sad":
        out.append(s("mouth", A(cx, my + r * 0.3, r * 0.4, 210, 330)))
    elif mouth == "open":
        out.append(s("mouth", E(cx, my, r * 0.22, r * 0.3)))
    elif mouth == "flat":
        out.append(s("mouth", L((cx - r * 0.3, my), (cx + r * 0.3, my))))
    elif mouth == "laugh":
        out.append(s("mouth", G((cx - r * 0.5, cy + r * 0.15), (cx + r * 0.5, cy + r * 0.15),
                               (cx + r * 0.3, cy + r * 0.55), (cx - r * 0.3, cy + r * 0.55))))
    return out
