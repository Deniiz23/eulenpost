"""The castle above the lake as a stone model, after the picture (`build_castle` in `tools/landscape/render.py`).

Every tower, hall and wall has the position and height it has in the picture, so the model can replace it unnoticed.
Details that the picture only hints at are built here: corbels, coping, tracery, buttresses, dormers, weathervanes.
"""
import math

import numpy as np

from model import arch
from picture import SCALE

TAU = math.tau


class Lights:
    """Decides which windows are lit. Windows of the picture keep their brightness, others are lit at random."""

    def __init__(self, windows, seed=3):
        self.windows, self.luck = windows, np.random.default_rng(seed)

    def at(self, model, chance=0.0):
        gap = np.linalg.norm(self.windows[:, :3] - model.place[:3, 3], axis=1)
        if gap.min() < 0.9:
            return self.windows[gap.argmin(), 3]
        return float(self.luck.choice((1.0, 0.61, 0.4))) if self.luck.random() < chance else 0.0


# Small parts ----------------------------------------------------------------

#: Where each type of window lies in the glass picture: left, bottom, width and height as shares of it. `tiles.py` paints them there.
GLASS = {
    'great': (0.0, 0.0, 0.25, 1.0), 'great 2': (0.25, 0.0, 0.25, 1.0), 'pair': (0.5, 0.0, 0.1875, 0.75), 'lancet': (0.6875, 0.0, 0.15625, 0.5),
    'lancet 2': (0.84375, 0.0, 0.15625, 0.5), 'door': (0.6875, 0.5, 0.15625, 0.375), 'small': (0.84375, 0.5, 0.125, 0.3125),
}


def pane(m, outline, z, kind, glow):
    """Glass in an opening. `glow` is its brightness."""
    outline = np.asarray(outline, float)
    low, high = outline.min(0), outline.max(0)
    left, bottom, wide, tall = GLASS[kind]
    with m.tinted(glow):
        m.plate(outline, z=z, kind='glass', tile=lambda p: (left, bottom) + (0.01 + 0.98 * (p - low) / (high - low)) * (wide, tall))


def window(m, lights, w, h, kind='lancet', chance=0.0, share=0.68, hood=True):
    """A window with a stone frame, for walls without an opening."""
    glow = lights.at(m, chance)
    line = arch(w, h, share, 3)
    pane(m, line, 0.03, kind, glow)
    m.sweep(line, ((-0.02, 0.03), (0.0, 0.15), (0.13, 0.17), (0.19, 0.0)) if hood else ((0, 0.03), (0, 0.10), (0.12, 0.0)))
    m.box(w + 0.42, 0.13, 0.26, 0, -0.13, 0.10, faces='lfrt')
    return glow


def finial(m, y, s=1.0, vane=None):
    """The gilded copper tip of a roof. `vane` is the angle of its weathervane, if it has one."""
    with m.tinted(2.6):
        m.lathe([(0.15 * s, y), (0.21 * s, y + 0.10 * s), (0.08 * s, y + 0.24 * s), (0.07 * s, y + 0.55 * s), (0.23 * s, y + 0.74 * s), (0.23 * s, y + 0.86 * s), (0.06 * s, y + 1.02 * s), (0.025 * s, y + 2.7 * s)], 6, 'slate', sharp=False)
        if vane is not None:
            flag = [(0.04, 2.0), (1.0, 2.14), (0.72, 2.3), (1.0, 2.46), (0.04, 2.6)]
            with m.at(0, y, 0, vane):
                m.plate(np.array(flag) * s, z=0.012, kind='slate')
                m.plate(np.array(flag) * s, z=-0.012, kind='slate', back=True)


def pinnacle(m, s=1.0):
    """A small spire of stone with a bud on its tip."""
    m.box(0.5 * s, 0.9 * s, 0.5 * s, faces='lfrb')
    m.box(0.66 * s, 0.14 * s, 0.66 * s, 0, 0.9 * s, faces='lfrbt')
    m.box(0.5 * s, 2.0 * s, 0.5 * s, 0, 1.04 * s, faces='lfrb', top=0.12)
    m.box(0.2 * s, 0.2 * s, 0.2 * s, 0, 2.98 * s, faces='lfrbt', top=0.4)


def merlon(m, w, h, d):
    m.box(w, h, d, faces='lfrb')
    m.box(w + 0.1, 0.15, d + 0.12, 0, h, faces='lfrbt', top=0.5)


def console(m, w, h, out):
    """A stepped corbel. The wall is behind it."""
    side = np.array(((0, 0), (0.34, 0.20), (0.46, 0.42), (0.74, 0.55), (0.88, 0.76), (1.0, 0.84), (1.0, 1.0))) * (out, h)
    m.sheet([[(-w / 2, y, z), (w / 2, y, z)] for z, y in side])
    for face, turn in ((1, math.pi / 2), (-1, -math.pi / 2)):
        with m.at(face * w / 2, 0, 0, turn):
            m.plate(np.concatenate([side, [(0, h)]]) * (-face, 1))


def corbelled(m, radius, out, y, count, h, sides, top, w=0.42):
    """A projecting walkway on corbels, with small arches between them."""
    for k in range(count):
        with m.at(0, 0, 0, TAU * k / count):
            with m.at(0, y - h, radius):
                console(m, w, h, out)
    turns = np.concatenate([(k + np.array((0.0, 0.18, 0.32, 0.5, 0.68, 0.82))) / count for k in range(count)] + [[1.0]]) * TAU - math.pi
    lift = np.concatenate([np.tile((0.0, 0.0, 0.62, 1.0, 0.62, 0.0), count), [0.0]]) * 0.42
    r = radius + out
    ring = lambda height: np.stack([r * np.sin(turns), np.broadcast_to(height, turns.shape), r * np.cos(turns)], 1)
    level = m.place[1, 3]
    m.sheet([ring(y + lift), ring(top)], tile=np.stack([np.tile(turns * r, (2, 1)), np.stack([level + y + lift, np.full(len(turns), level + top)])], -1))
    m.lathe([(radius, y + 0.44), (r, y + 0.44)], sides)


def crown(m, r, y, sides):
    """Parapet and battlement of a round tower. The walkway behind them is at height y."""
    m.lathe([(r, y + 0.62), (r + 0.07, y + 0.66), (r + 0.07, y + 0.78), (r - 0.36, y + 0.78), (r - 0.36, y)], sides)
    count = max(9, round(TAU * r / 1.42))
    for k in range(count):
        with m.at(0, 0, 0, TAU * (k + 0.5) / count):
            with m.at(0, y + 0.78, r - 0.17):
                merlon(m, 0.78, 0.82, 0.38)


def cone(m, r, y, h, sides, vane=None, tip=1.0):
    """A slate roof with slightly flared eaves. Higher rows have fewer slates."""
    t = np.array((0.0, 0.045, 0.11, 0.19, 0.27, 0.38, 0.51, 0.65, 0.82, 1.0))
    width = np.interp(t, (0, 0.045, 0.11, 0.19, 0.27, 0.38, 0.51, 0.65, 0.82, 1.0), (1.02, 0.925, 0.84, 0.745, 0.66, 0.548, 0.427, 0.305, 0.163, 0.022))
    for low, high in ((0, 5), (5, 7), (7, 9)):
        m.lathe([(r * width[k], y + h * t[k]) for k in range(low, high + 1)], sides, 'slate', sharp=False)
    m.lathe([(r * 0.8, y - 0.16), (r * 1.02, y - 0.16), (r * 1.02, y)], sides, 'slate')
    finial(m, y + h * 0.985, tip, vane)


def lucarne(m, lights, w, h, deep, chance=0.5):
    """A small gabled window on a roof. Its front stands at the origin, the roof runs back from there."""
    glow = lights.at(m, chance)
    wall = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (0, h + w * 0.62), (-w / 2, h)]
    opening = arch(w * 0.5, h * 0.95, 0.6, 3, h * 0.14)
    m.plate(wall, [opening])
    m.sweep(opening, ((-0.03, -0.12), (0, 0)))
    pane(m, opening, -0.12, 'small', glow)
    for side in (-1, 1):
        with m.at(side * w / 2, 0, 0, side * math.pi / 2):
            m.plate([(0, 0), (deep, 0), (deep, h), (0, h)] if side > 0 else [(-deep, 0), (0, 0), (0, h), (-deep, h)])
    peak, eave = h + w * 0.62 + 0.10, h - 0.12
    a, b = w / 2 + 0.14, 0.12
    m.sheet([[(a, eave, b), (a, eave, -deep)], [(0, peak, b), (0, peak, -deep)]], 'slate')
    m.sheet([[(-a, eave, -deep), (-a, eave, b)], [(0, peak, -deep), (0, peak, b)]], 'slate')
    # The edge of its roof, and a bud on its tip.
    m.sweep([(-a, eave), (0, peak), (a, eave)], ((-0.12, b), (0.0, b)), 'slate', z=0.0)
    m.box(0.09, 0.5, 0.09, 0, peak - 0.1, b - 0.05, 'slate', 'lfrb', 0.2)


# Towers ---------------------------------------------------------------------

def shaft(m, R, H, sides, windows=()):
    """The wall of a round tower with a foot and two rings. The rings avoid the windows, given as (foot, head)."""
    batter = lambda y: R * (1.065 - 0.065 * y / H)
    rings = []
    for y in (H * 0.34, H * 0.66):
        free = [y + step * way for step in np.arange(0, 3, 0.1) for way in (1, -1) if not any(low - 0.75 < y + step * way < high + 0.45 for low, high in windows)]
        rings.append(free[0] if free else y)
    with m.within(m.part, 0.6):
        m.lathe([(R * 1.12, -15), (R * 1.17, -1.0)], sides)
    m.lathe([(R * 1.17, -1.0), (R * 1.17, 0.2), (R * 1.13, 0.55), (R * 1.13, 1.0), (batter(1.6), 1.55), (batter(rings[0]), rings[0] - 0.12)], sides)
    for low, high in ((rings[0], rings[1]), (rings[1], H + 0.5)):
        m.lathe([(batter(low), low - 0.12), (batter(low) + 0.13, low), (batter(low) + 0.13, low + 0.2), (batter(low), low + 0.42)], sides)
        m.lathe([(batter(low), low + 0.42), (batter(min(high, H)), high - (0.12 if high < H else 0))], sides)
    return batter, rings


def tower(m, lights, R, H, top, sides=28, vane=0.7, ribs=0, lucarnes=0, chance=0.0, rows=()):
    """A round tower at the current origin. `rows` lists its windows: the height of a row and their angles."""
    out, drop = 0.2 * R, min(1.5, 0.12 * H + 0.4)
    batter, rings = shaft(m, R, H, sides, [(y, y + 1.9) for y, _ in rows])
    # Flat stone ribs run up the shaft between the rings.
    for k in range(ribs):
        with m.at(0, 0, 0, TAU * (k + 0.5) / ribs):
            for low, high in ((1.2, rings[0] - 0.1), (rings[0] + 0.35, rings[1] - 0.1), (rings[1] + 0.35, H - drop * 0.6)):
                with m.at(0, low, R * 1.0):
                    m.box(0.9, high - low, 0.5, faces='lfr')
    corbelled(m, R, out, H, max(10, round(TAU * R / 1.15)), drop, sides, H + 1.05)
    crown(m, R + out, H + 0.42, sides)
    m.lathe([(R + out - 0.36, H + 0.42), (R * 0.93, H + 0.42)], sides)
    m.lathe([(R * 0.93, H + 0.42), (R * 0.93, H + 2.15), (R * 0.97, H + 2.22), (R * 1.0, H + 2.42), (R * 1.05, H + 2.5), (R * 1.05, H + 2.72)], sides)
    for k in range(12):
        with m.at(0, 0, 0, (k - 5) * 0.42 - 0.21):
            with m.at(0, H + 0.42, R * 0.925):
                m.box(0.26, 1.74, 0.3, faces='lfr')
        if k in range(2, 9):
            with m.at(0, 0, 0, (k - 5) * 0.42):
                with m.at(0, H + 1.35, R * 0.935):
                    window(m, lights, 0.5, 1.15, 'small', chance, hood=False)
    cone(m, R * 1.08, H + 2.7, top, sides, vane, 0.75 + 0.05 * R)
    for k in range(lucarnes):
        with m.at(0, 0, 0, TAU * (k + 0.5) / lucarnes):
            with m.at(0, H + 2.7 + top * 0.12, R * 1.08 * 0.9):
                lucarne(m, lights, 0.95, 1.05, R * 0.3)
    for y, turns in rows:
        for turn in turns:
            with m.at(0, 0, 0, turn):
                with m.at(0, y, batter(y) - 0.01):
                    window(m, lights, 0.66, 1.9, chance=1.0)


def round_tower(m, lights, x, y, z, r, h, roof, turret=0, chance=0.0, **more):
    """A tower of the picture, in its units: metres, y away and z up. `chance` lights a few more windows."""
    R, H, top = r * SCALE, h * SCALE, roof * SCALE
    with m.at(x * SCALE, (z - 5) * SCALE, -y * SCALE):
        rows, level = [], z + 6
        while level < z + h - 8:
            height, turns = (level - z) * SCALE, []
            for k in range(-3, 4):
                turn = k * 0.46 + (0.2 if int(level) % 2 else 0)
                with m.at(0, 0, 0, turn):
                    with m.at(0, height, R):
                        if abs(k) <= 2 and lights.at(m) or lights.luck.random() < chance:
                            turns.append(turn)
            rows.append((height, turns))
            level += 8.2
        tower(m, lights, R, H, top, chance=chance, rows=[row for row in rows if row[1]], **more)
        for k in range(turret):
            side = 1 if k == 0 else -1
            with m.at(side * R * 0.98, H * 0.62, R * 0.45):
                stair_turret(m, lights, R * 0.32, H * 0.5, top * 0.5, side)


def stair_turret(m, lights, r, h, roof, side=1):
    """A small round tower on the wall of a large one."""
    m.lathe([(0.12, -3.0), (r * 0.42, -2.3), (r * 0.42, -2.1), (r * 0.62, -1.75), (r * 0.62, -1.5), (r * 0.82, -1.1), (r * 0.82, -0.85), (r * 1.06, -0.4), (r * 1.06, -0.15), (r, 0.0)], 18)
    # The three windows of the picture are at these heights. A ring runs above each of them.
    sills = [1.5 + k * h * 0.3 for k in range(3)]
    low = 0.0
    for sill in sills:
        high = min(sill + h * 0.3 - 0.55, h - 0.3)
        m.lathe([(r, low), (r, high - 0.1), (r + 0.1, high), (r + 0.1, high + 0.12), (r, high + 0.24)], 18)
        low = high + 0.24
    m.lathe([(r, low), (r, h)], 18)
    m.lathe([(r, h), (r * 1.1, h + 0.12), (r * 1.1, h + 0.3), (r * 1.2, h + 0.42), (r * 1.2, h + 0.7), (r * 0.9, h + 0.7)], 18)
    for sill in sills:
        for turn in (0.0, -side * 1.15):
            with m.at(0, 0, 0, turn):
                with m.at(0, sill, r - 0.01):
                    window(m, lights, 0.45, 1.4, chance=0.25, hood=False)
    cone(m, r * 1.22, h + 0.7, roof, 18, 0.4, 0.62)


def square_tower(m, lights, x, y, z, w, h, turn, spire=0.0):
    W, H = w * SCALE, h * SCALE
    with m.at(x * SCALE, (z - 5) * SCALE, -y * SCALE, turn):
        rows = int(h / 13)
        for side in range(4):
            with m.at(0, 0, 0, side * math.pi / 2):
                holes, places = [], []
                if side != 2:
                    for row in range(rows):
                        for k in (-1, 0, 1):
                            places.append((k * W * 0.25, 2.5 + row * 6.5))
                holes = [arch(0.95, 3.75, 0.68, 4) + place for place in places]
                m.plate([(-W / 2, -1.0), (W / 2, -1.0), (W / 2, H), (-W / 2, H)], holes, z=W / 2)
                with m.within(m.part, 0.5):
                    m.plate([(-W / 2, -15), (W / 2, -15), (W / 2, -1.0), (-W / 2, -1.0)], z=W / 2)
                for place in places:
                    with m.at(*place, W / 2):
                        great_window(m, lights, 0.95, 3.75, 'pair', chance=0.35 if side else 0.0)
                for share in (0.3, 0.6, 0.86):
                    m.sweep([(-W / 2 - 0.3, H * share), (W / 2 + 0.3, H * share)], ((0.45, 0), (0.18, 0.26), (0.0, 0.26), (-0.1, 0))[::-1], z=W / 2)
                m.sweep([(-W / 2 - 0.55, H), (W / 2 + 0.55, H)], ((-0.5, 0), (0.0, 0.55), (1.0, 0.55), (1.0, 0.2), (0.3, 0.2))[::1], z=W / 2)
                count = int(W / 1.3)
                for k in range(count):
                    with m.at((k + 0.5 - count / 2) * W / count, H + 1.0, W / 2 + 0.37):
                        merlon(m, 0.72, 0.85, 0.36)
                with m.at(W / 2, 0, W / 2):
                    for low, high in ((-15, 0.3), (0.3, 0.6), (0.6, 0.86), (0.86, 1.06)):
                        a, b = (H * low if low > 0 else low), H * high
                        m.lathe([(1.05, a), (1.0, b - 0.1), (1.14, b), (1.14, b + 0.18), (1.0, b + 0.4)], 10)
                    m.lathe([(1.0, H * 1.06 + 0.4), (1.0, H + 2.2), (1.2, H + 2.4), (1.2, H + 2.7), (0.9, H + 2.7)], 10)
                    cone(m, 1.12, H + 2.7, 5.5, 10, None, 0.5)
        m.sheet([[(-W / 2 - 0.2, H + 0.3, W / 2 + 0.2), (W / 2 + 0.2, H + 0.3, W / 2 + 0.2)], [(-W / 2 - 0.2, H + 0.3, -W / 2 - 0.2), (W / 2 + 0.2, H + 0.3, -W / 2 - 0.2)]])
        if spire:
            r = w * 0.36 * SCALE
            m.lathe([(r, H + 0.3), (r, H + 5.0), (r * 1.12, H + 5.15), (r * 1.12, H + 5.4)], 8, start=-math.pi + math.pi / 8, end=math.pi + math.pi / 8)
            for k in range(8):
                with m.at(0, 0, 0, TAU * k / 8):
                    with m.at(0, H + 1.7, r * math.cos(math.pi / 8)):
                        window(m, lights, 0.75, 2.5)
            cone(m, w * 0.42 * SCALE, H + 5.4, spire * SCALE, 8, 0.6)


# Halls and walls --------------------------------------------------------------

def great_window(m, lights, w, h, kind='great', chance=0.0, deep=0.42):
    """A window in an opening of the wall, with a sill, stone bars and a moulding over its arch."""
    glow = lights.at(m, chance)
    line = arch(w, h, 0.68, 4)
    m.sweep(line, ((-0.16, -deep), (-0.10, -deep * 0.62), (0.0, -0.10), (0.0, 0.0)))
    m.sheet([[(-w / 2 - 0.1, -0.16, 0.12), (w / 2 + 0.1, -0.16, 0.12)], [(-w / 2 - 0.1, -0.05, 0.12), (w / 2 + 0.1, -0.05, 0.12)], [(-w / 2, 0.18, -deep), (w / 2, 0.18, -deep)]])
    over = arch(w + 0.28, h + 0.14, 0.68, 4)
    m.sweep(over[1:-1], ((0.0, 0.0), (0.0, 0.10), (0.06, 0.18), (0.16, 0.12), (0.20, 0.0)))
    for bar in ((0.0,) if w < 1.2 else (-w / 6, w / 6)):
        m.box(0.10, h * 0.66, 0.16, bar, 0.1, -deep + 0.08, faces='lfr')
    pane(m, line * (1 - 0.30 / w, 1) + (0, 0.0), -deep, kind, glow)
    return glow


def buttress(m, h, w, deep, top=True):
    """A buttress that steps back twice and ends in a pinnacle."""
    side = [(deep, -14), (deep, h * 0.42), (deep * 0.66, h * 0.50), (deep * 0.66, h * 0.80), (deep * 0.40, h * 0.87), (deep * 0.40, h)]
    m.sheet([[(-w / 2, y, z), (w / 2, y, z)] for z, y in side])
    for low, high, z in ((h * 0.40, h * 0.42, deep), (h * 0.78, h * 0.80, deep * 0.66)):
        m.box(w + 0.14, high - low, 0.1, 0, low, z + 0.02, faces='lfrt')
    for face in (1, -1):
        with m.at(face * w / 2, 0, 0, face * math.pi / 2):
            m.plate([(-face * z, y) for z, y in [(0, -14), *side, (0, h)]])
    if top:
        with m.at(0, h, deep * 0.2):
            pinnacle(m, w / 0.62)


def crest(m, a, b, y):
    """The ridge of a roof along x, with a row of small iron leaves."""
    m.sweep([(a, y), (b, y)], ((-0.14, 0.17), (0.02, 0.09), (0.02, -0.09), (-0.14, -0.17)), 'slate')
    count = int((b - a) / 0.62)
    step = (b - a) / count
    line = [(a, y)]
    for k in range(count):
        line += [(a + (k + 0.32) * step, y + 0.06), (a + (k + 0.5) * step, y + 0.5), (a + (k + 0.68) * step, y + 0.06)]
    for back in (False, True):
        m.plate([*line, (b, y), (b, y - 0.05), (a, y - 0.05)], z=0, kind='slate', back=back)


def dormer(m, lights, w, h, deep, chance=0.0):
    """A gabled window that stands on a roof."""
    glow = lights.at(m, chance)
    wall = [(-w / 2, -0.6), (w / 2, -0.6), (w / 2, h), (0, h + w * 0.95), (-w / 2, h)]
    opening = arch(w * 0.46, h * 0.92, 0.62, 3, h * 0.10)
    m.plate(wall, [opening])
    m.sweep(opening, ((-0.05, -0.2), (0, 0.0)))
    m.sweep(arch(w * 0.46 + 0.2, h * 0.92 + 0.1, 0.62, 3, h * 0.10)[1:-1], ((0, 0), (0, 0.08), (0.12, 0.08), (0.12, 0)))
    pane(m, opening, -0.2, 'small', glow)
    # Coping along the gable, a foot at either end and a bud on top.
    m.sweep([(-w / 2 - 0.12, h - 0.2), (0, h + w * 0.95 + 0.06), (w / 2 + 0.12, h - 0.2)], ((-0.12, 0.1), (0.1, 0.1), (0.1, -0.28)))
    m.box(0.16, 0.62, 0.16, 0, h + w * 0.95, -0.02, faces='lfrb', top=0.3)
    for side in (-1, 1):
        m.box(0.26, h + 0.5, 0.3, side * (w / 2 + 0.02), -0.6, -0.05, faces='lfr')
        m.box(0.26, 0.55, 0.26, side * (w / 2 + 0.02), h - 0.1, -0.05, faces='lfrb', top=0.1)
        with m.at(side * w / 2, 0, 0, side * math.pi / 2):
            m.plate([(0, -0.6), (deep, -0.6), (deep, h), (0, h)] if side > 0 else [(-deep, -0.6), (0, -0.6), (0, h), (-deep, h)])
    peak, eave, a = h + w * 0.95 - 0.08, h - 0.15, w / 2 + 0.12
    m.sheet([[(a, eave, -0.1), (a, eave, -deep)], [(0, peak, -0.1), (0, peak, -deep)]], 'slate')
    m.sheet([[(-a, eave, -deep), (-a, eave, -0.1)], [(0, peak, -deep), (0, peak, -0.1)]], 'slate')


def pitched(m, a, b, d, y, h, over=0.0):
    """Both slopes of a roof along x, from a to b, with depth d. The slate rows start at the eaves."""
    slope = math.hypot(d / 2, h)
    for side in (1, -1):
        left, right = (a, b) if side > 0 else (b, a)
        z = side * (d / 2 + over)
        low = y - over * h / (d / 2)
        m.sheet([[(left, low, z), (right, low, z)], [(left, y + h, 0), (right, y + h, 0)]], 'slate', tile=[[(left * side, 0), (right * side, 0)], [(left * side, slope + over), (right * side, slope + over)]])


def gable(m, w, h, y=0.0):
    """The end of a roof, across x: a triangle of stone with coping, higher than the roof behind it."""
    line = [(-w / 2, y), (w / 2, y), (w / 2, y + 0.5), (0, y + h + 0.55), (-w / 2, y + 0.5)]
    m.plate(line)
    m.sweep([(-w / 2 - 0.1, y + 0.4), (0, y + h + 0.66), (w / 2 + 0.1, y + 0.4)], ((-0.22, 0.14), (0.08, 0.16), (0.08, -0.42), (-0.4, -0.42)))
    for side in (-1, 1):
        with m.at(side * w / 2, y + 0.3, -0.1):
            pinnacle(m, 0.9)
    with m.at(0, y + h + 0.6, -0.1):
        m.box(0.24, 1.3, 0.24, faces='lfrb', top=0.3)
        m.box(0.8, 0.16, 0.14, 0, 0.7, faces='lfrbt')


def hall(m, lights, x, y, z, w, d, h, roof, turn=0.0, windows=8, tall=0.62):
    W, D, H, top = (n * SCALE for n in (w, d, h, roof))
    with m.at(x * SCALE, (z - 5) * SCALE, -y * SCALE, turn):
        wide, high = min(3.6, w / windows * 0.5) * SCALE, H * tall
        middles = [-W / 2 + W * (k + 0.5) / windows for k in range(windows)]
        holes = [arch(wide, high, 0.68, 4) + (a, H * 0.24) for a in middles]
        m.plate([(-W / 2, -1), (W / 2, -1), (W / 2, H), (-W / 2, H)], holes, z=D / 2)
        with m.within(m.part, 0.5):
            m.plate([(-W / 2, -14), (W / 2, -14), (W / 2, -1), (-W / 2, -1)], z=D / 2)
            for side in (-1, 1):
                with m.at(side * W / 2, 0, 0, side * math.pi / 2):
                    m.plate([(-D / 2, -14), (D / 2, -14), (D / 2, H), (-D / 2, H)])
            m.plate([(-W / 2, -14), (W / 2, -14), (W / 2, H), (-W / 2, H)], z=-D / 2, back=True)
        for a in middles:
            with m.at(a, H * 0.24, D / 2):
                great_window(m, lights, wide, high)
        bay = W / windows
        for k in range(windows + 1):
            with m.at(-W / 2 + k * bay, 0, D / 2):
                buttress(m, H * 0.9, 0.78, 1.45)
            if k < windows:
                a, b = -W / 2 + k * bay + 0.39, -W / 2 + (k + 1) * bay - 0.39
                m.sweep([(a, H * 0.24 - 0.55), (b, H * 0.24 - 0.55)], ((-0.12, 0), (0, 0.16), (0.12, 0.16), (0.3, 0)), z=D / 2)
                m.sweep([(a, 0), (b, 0)], ((0, 0.34), (0.5, 0.34), (0.75, 0)), z=D / 2)
        # A cornice, and a battlement that hides where the roof begins.
        edge = D / 2
        m.sweep([(-W / 2, H), (W / 2, H)], ((-0.5, 0), (-0.32, 0.12), (-0.2, 0.34), (0.62, 0.34), (0.62, 0.0), (0.0, 0.0)), z=edge)
        count = round(W / 1.25)
        for k in range(count):
            with m.at(-W / 2 + W * (k + 0.5) / count, H + 0.62, edge + 0.17):
                merlon(m, 0.7, 0.66, 0.32)
        pitched(m, -W / 2, W / 2, D - 0.2, H + 0.05, top)
        crest(m, -W / 2 + 0.3, W / 2 - 0.3, H + 0.05 + top)
        for side in (-1, 1):
            with m.at(side * W / 2, 0, 0, side * math.pi / 2):
                gable(m, D + 0.3, top, H)
                with m.at(0, H + top * 0.22, 0.02):
                    window(m, lights, 1.0, 2.6, 'pair', chance=0.6)
        for k, a in enumerate(middles):
            if k % 2:
                # On the slope of the roof, a little above its foot.
                with m.at(a, H + top * 0.16, D * 0.42 + 0.2):
                    dormer(m, lights, 1.5, top * 0.2, 2.6, 0.85)


def battlement(m, a, b, y, thick, h=0.85, pitch=1.25):
    """Merlons along x."""
    count = max(1, round((b - a) / pitch))
    for k in range(count):
        with m.at(a + (b - a) * (k + 0.5) / count, y, 0):
            merlon(m, 0.7, h, thick)


def wall(m, lights, points, z, h, land, windows=False):
    """A curtain wall from tower to tower. If z is None, it follows the land."""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        # Long enough to meet the next wall at the corner.
        long, turn = math.hypot(bx - ax, by - ay) * SCALE + 0.6, math.atan2(by - ay, bx - ax)
        base = z if z is not None else min(land(ax, ay), land(bx, by))
        H = h * SCALE
        with m.at((ax + bx) / 2 * SCALE, (base - 5) * SCALE, -(ay + by) / 2 * SCALE, turn):
            m.plate([(-long / 2, -13), (long / 2, -13), (long / 2, H), (-long / 2, H)], z=1.0)
            m.plate([(-long / 2, -13), (long / 2, -13), (long / 2, H), (-long / 2, H)], z=-1.0, back=True)
            m.sweep([(-long / 2, H - 0.75), (long / 2, H - 0.75)], ((0.0, 0.0), (0.12, 0.3), (0.62, 0.3), (0.62, -0.1), (0.12, -0.1), (0.12, -1.7), (0.62, -1.7), (0.62, -2.0)), z=1.0)
            with m.at(0, H - 0.13, 1.12):
                battlement(m, -long / 2, long / 2, 0, 0.36)
            # Shallow piers divide the wall.
            count = max(1, round(long / 6.5))
            for k in range(1, count):
                with m.at(-long / 2 + long * k / count, 0, 1.0):
                    m.sheet([[(-0.5, y, out), (0.5, y, out)] for y, out in ((-13, 0.75), (H * 0.45, 0.6), (H * 0.62, 0.0))])
                    for face in (1, -1):
                        with m.at(face * 0.5, 0, 0, face * math.pi / 2):
                            m.plate([(-face * out, y) for out, y in ((0, -13), (0.75, -13), (0.6, H * 0.45), (0, H * 0.62))])
            if windows:
                for k in range(int(long * 2 / 7)):
                    t = (k + 0.5) * 7 / (long * 2)
                    with m.at(-long / 2 + long * t, H - 4, 1.0):
                        if lights.at(m):
                            window(m, lights, 0.55, 1.45, hood=False)


def build(m, lights, land):
    x, y, z = 24.0, 620.0, 86.0
    at = lambda *a, **k: round_tower(m, lights, *a, **k)
    # The back row, which only shows above the roofs.
    at(x - 66, y + 26, z, 6.5, 58, 34, lucarnes=5)
    at(x - 26, y + 34, z, 8, 74, 40, 1, sides=32, lucarnes=6, vane=0.5, chance=0.12)
    at(x + 47, y + 24, z, 10.5, 92, 40, 2, sides=32, lucarnes=6)
    at(x + 104, y + 24, z, 6.5, 56, 32)
    square_tower(m, lights, x - 46, y + 14, z, 15, 52, 0.1, 26)
    # The keep.
    at(x + 10, y + 4, z, 17, 60, 44, 2, sides=40, ribs=14, lucarnes=9, vane=0.9, chance=0.10)
    hall(m, lights, x - 45, y - 20, z, 66, 24, 28, 24, 0.06, 9)
    at(x - 80, y - 22, z, 5.2, 44, 27)
    at(x - 11, y - 25, z, 5, 42, 25, sides=24, lucarnes=5, vane=0.3)
    hall(m, lights, x + 46, y - 16, z, 46, 22, 36, 20, -0.05, 6)
    square_tower(m, lights, x + 78, y - 10, z, 20, 66, -0.08)
    hall(m, lights, x + 108, y - 14, z - 3, 42, 18, 20, 15, -0.1, 6)
    at(x + 132, y - 18, z - 6, 8, 36, 29)
    wall(m, lights, [(x - 98, y - 30), (x - 62, y - 48), (x - 8, y - 56), (x + 48, y - 54), (x + 98, y - 44), (x + 142, y - 28)], z - 6, 15, land, True)
    at(x - 62, y - 48, z - 12, 5.5, 25, 15)
    at(x + 48, y - 54, z - 12, 6, 27, 16)
    # Outworks further down the slope.
    for tx, ty, r, h, roof in ((-122, -62, 7.5, 30, 24), (-168, -88, 5, 20, 18), (-30, -112, 5, 17, 14), (112, -96, 6, 22, 18), (178, -50, 7, 32, 25)):
        at(x + tx, y + ty, land(x + tx, y + ty), r, h, roof, lucarnes=4 if tx == -30 else 0)
    wall(m, lights, [(x - 122, y - 62), (x - 78, y - 92), (x - 30, y - 112)], None, 9, land)
    wall(m, lights, [(x + 40, y - 108), (x + 112, y - 96), (x + 178, y - 50)], None, 9, land)
