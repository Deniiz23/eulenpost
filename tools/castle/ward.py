"""The upper ward behind the towers, not visible from the lake: a court in front of the great hall.

Two wings with cloisters and a range at the lower end enclose it. Two rows of fires lead to the stairs. The front of the
hall, its doors and the stairs belong to the model of the hall, everything around them is built here.
"""
import math

import numpy as np

from castle import TAU, arch, battlement, buttress, cone, crest, dormer, finial, gable, great_window, pane, pitched, tower, window

#: Position of the doors of the hall at floor height. Must match HALL in src/scene/passage.ts. Everything here is measured from there.
HALL = (-7.5, 54.0, -400.0)
#: Height of the court floor.
COURT = -3.0
#: Half the width of the court, its length from the doors, and the width of the wings.
WIDE, LONG, WING = 14.0, 48.0, 10.0
#: The fires on both sides of the path to the stairs: distance from its middle, and from the doors.
FIRES = [(side * 4.3, z) for z in (19.0, 25.5, 32.0, 38.5, 45.0) for side in (-1, 1)]
#: Lamps in the cloisters, one in every other bay.
BAYS = 12
LAMPS = [(side * (WIDE + 1.6), COURT + 2.9, 0.6 + (LONG - 0.6) * (k + 0.5) / BAYS) for k in range(0, BAYS, 2) for side in (-1, 1)]


def chimney(m, x, y, z, h=2.6):
    with m.at(x, y, z):
        m.box(1.15, h, 0.7, faces='lfrb')
        m.box(1.35, 0.22, 0.9, 0, h - 0.5, faces='lfrbt')
        m.box(1.3, 0.2, 0.85, 0, h, faces='lfrbt')
        for k in (-0.32, 0.32):
            m.box(0.34, 0.62, 0.34, k, h + 0.2, faces='lfrbt', top=0.8)


def wing(m, lights, side):
    """One side of the court: a cloister, a row of windows above it and a steep roof. Built facing the viewer, then turned."""
    long = LONG - 0.6
    bay = long / BAYS
    with m.at(side * WIDE, COURT, 0.6 + long / 2, -side * math.pi / 2):
        a, b = -long / 2, long / 2
        middles = [a + bay * (k + 0.5) for k in range(BAYS)]
        open_ = [arch(2.75, 3.75, 0.52, 6) + (c, 0.12) for c in middles]
        above = [arch(1.35, 3.0, 0.62, 5) + (c, 5.55) for c in middles]
        m.plate([(a, 0), (b, 0), (b, 9.4), (a, 9.4)], open_ + above)
        for c in middles:
            with m.at(c, 0.12, 0):
                line = arch(2.75, 3.75, 0.52, 6)
                m.sweep(line, ((-0.16, -0.62), (-0.16, -0.40), (0.0, -0.22), (0.0, 0.0)))
                m.sweep(arch(3.0, 3.95, 0.52, 6)[1:-1], ((0, 0), (0, 0.09), (0.06, 0.16), (0.15, 0.1), (0.18, 0)))
            with m.at(c, 5.55, 0):
                great_window(m, lights, 1.35, 3.0, 'pair', chance=0.62, deep=0.34)
        # A vaulted walkway with lamps behind the arches.
        m.plate([(a, 0), (b, 0), (b, 4.6), (a, 4.6)], z=-3.2)
        m.sheet([[(a, 0.12, 0.0), (b, 0.12, 0.0)], [(a, 0.12, -3.2), (b, 0.12, -3.2)]], 'paving')
        m.sheet([[(a, 4.0, -3.2), (b, 4.0, -3.2)], [(a, 4.45, -1.9), (b, 4.45, -1.9)], [(a, 4.0, -0.6), (b, 4.0, -0.6)]])
        for k in range(0, BAYS, 3):
            with m.at(middles[k] + bay, 0.12, -3.18):
                pane(m, arch(1.3, 2.5, 0.6, 5), 0.02, 'door', 0.25)
                m.sweep(arch(1.3, 2.5, 0.6, 5), ((0, 0), (0, 0.14), (0.16, 0.14), (0.2, 0)))
        for k in range(BAYS + 1):
            with m.at(a + k * bay, 0, 0):
                buttress(m, 8.3, 0.62, 0.75, top=False)
                m.box(0.62, 1.4, 0.42, 0, 8.3, 0.1, faces='lfr')
        m.sweep([(a, 4.75), (b, 4.75)], ((-0.1, 0), (0, 0.14), (0.12, 0.14), (0.3, 0)))
        # Eaves on small consoles.
        m.sweep([(a, 9.4), (b, 9.4)], ((-0.55, 0), (-0.4, 0.1), (-0.25, 0.3), (0.05, 0.36), (0.05, 0.0)))
        with m.at(0, 0, -WING / 2):
            pitched(m, a, b, WING, 9.45, 7.4, over=0.55)
            crest(m, a + 0.3, b - 0.3, 9.45 + 7.4)
            for k in range(1, BAYS, 2):
                with m.at(middles[k] if k % 4 == 1 else middles[k], 9.45 + 1.5, WING / 2 - 0.95):
                    dormer(m, lights, 1.35, 1.7, 2.3, chance=0.6)
            for k in (2, 6, 9):
                chimney(m, middles[k], 9.45 + 5.9, -1.4)
        # The end facing the towers.
        end = side * long / 2
        with m.at(end if side > 0 else end, 0, -WING / 2, side * math.pi / 2):
            m.plate([(-WING / 2, 0), (WING / 2, 0), (WING / 2, 9.4), (-WING / 2, 9.4)])
            gable(m, WING + 0.3, 7.4, 9.4)
            for c in (-2.4, 0, 2.4):
                with m.at(c, 5.4, 0.0):
                    window(m, lights, 1.0, 2.7, 'pair', chance=0.7)
            with m.at(0, 11.0, 0.0):
                window(m, lights, 1.2, 2.8, 'pair', chance=1.0)


def beside_hall(m, lights, side):
    """The castle continues beside the hall, so that the front of the hall is the middle of a long range."""
    a, b = (8.2, 40.0) if side > 0 else (-40.0, -8.2)
    with m.at(0, COURT, -0.6):
        middles = [side * (25.6 + 4.0 * k) for k in range(4)]
        m.plate([(a, -2), (b, -2), (b, 11.5), (a, 11.5)], [arch(1.5, 5.0, 0.68, 5) + (c, 4.2) for c in middles])
        for c in middles:
            with m.at(c, 4.2, 0):
                great_window(m, lights, 1.5, 5.0, 'great', chance=0.75)
            with m.at(c - side * 2.0, 0, 0):
                buttress(m, 10.4, 0.7, 1.1)
        m.sweep([(a, 11.5), (b, 11.5)], ((-0.55, 0), (-0.4, 0.1), (-0.25, 0.3), (0.05, 0.36), (0.05, 0.0)))
        with m.at(0, 0, -6.7):
            pitched(m, a, b, 13.4, 11.55, 8.4, over=0.5)
            crest(m, a + 0.3, b - 0.3, 11.55 + 8.4)
        for c in middles[::2]:
            with m.at(c, 13.4, -0.9):
                dormer(m, lights, 1.4, 1.8, 2.4, chance=0.6)
        with m.at(side * 40.0, 0, -6.7, side * math.pi / 2):
            m.plate([(-6.7, -12), (6.7, -12), (6.7, 11.5), (-6.7, 11.5)])
            gable(m, 13.7, 8.4, 11.5)


def hall_towers(m, lights):
    """Two towers beside the front of the hall, with stairs inside and a chamber under the roof."""
    for side in (-1, 1):
        with m.at(side * 9.8, COURT, 2.0):
            # Small windows follow the stairs, and the chamber at the top has a ring of them.
            rows = [(3.0 + 3.1 * k, (side * (((k * 0.9 + 0.5) % 2.6) - 1.3),)) for k in range(5)] + [(19.6, tuple(np.arange(-3, 4) * 0.42))]
            tower(m, lights, 3.2, 26.0, 14.5, sides=30, vane=0.6 + 0.3 * side, lucarnes=6, chance=0.86, rows=rows)


def hall_roof(m):
    """The hall behind its front, only seen from outside: walls, a steep roof, and a slender spire on its ridge."""
    with m.within('shell', 0.6):
        with m.at(0, 0, -25.5):
            for side in (-1, 1):
                with m.at(side * 7.7, 0, 0, side * math.pi / 2):
                    m.plate([(-25, -16), (25, -16), (25, 12), (-25, 12)])
            with m.at(0, 0, 0, math.pi / 2):
                pitched(m, -25, 24.4, 15.6, 11.9, 7.6, over=0.5)
                crest(m, -24.7, 24.2, 11.9 + 7.6)
        with m.at(0, 18.4, -14.0):
            m.box(2.2, 2.4, 2.2, faces='lfrb', kind='slate')
            for side in range(4):
                with m.at(0, 0, 0, side * math.pi / 2):
                    with m.at(0, 2.4, 0):
                        for x in (-0.75, 0.75):
                            m.box(0.22, 2.2, 0.22, x, 0, 0.75, 'slate', 'lfr')
                    with m.at(0, 2.4, 0.45):
                        pane(m, arch(1.1, 2.0, 0.6, 4), 0.0, 'small', 0.61)
            m.box(2.1, 0.3, 2.1, 0, 4.6, kind='slate')
            m.box(1.9, 9.5, 1.9, 0, 4.9, kind='slate', faces='lfrb', top=0.03)
            finial(m, 14.2, 0.8, 0.4)


def lower_range(m, lights):
    """Closes the court towards the towers. The flight passes over its roof."""
    with m.at(0, COURT, LONG + 6.0):
        a, b = -31.0, 31.0
        for back in (False, True):
            with m.at(0, 0, 0, math.pi if back else 0.0):
                m.plate([(a, -6), (b, -6), (b, 6.2), (a, 6.2)], z=5.4)
                m.sweep([(a, 6.2), (b, 6.2)], ((-0.55, 0), (-0.4, 0.1), (-0.25, 0.3), (0.05, 0.36), (0.05, 0.0)), z=5.4)
                for c in np.arange(-28, 29, 4.0):
                    if abs(c) > 5:
                        with m.at(c, 1.6, 5.4):
                            window(m, lights, 1.0, 2.6, 'pair', chance=0.55)
                for c in np.arange(-26, 27, 6.5):
                    if abs(c) > 7:
                        with m.at(c, 7.6, 4.4):
                            dormer(m, lights, 1.3, 1.5, 2.2, chance=0.6)
        pitched(m, a, b, 10.8, 6.25, 6.6, over=0.5)
        for low, high in ((a + 0.3, -5.2), (5.2, b - 0.3)):
            crest(m, low, high, 6.25 + 6.6)
        for c in (-21.0, -12.0, 11.0, 23.5):
            chimney(m, c, 11.4, -1.3)
        for side in (-1, 1):
            with m.at(side * 31.0, 0, 0, side * math.pi / 2):
                m.plate([(-5.4, -6), (5.4, -6), (5.4, 6.2), (-5.4, 6.2)])
                gable(m, 11.1, 6.6, 6.2)
        # The gate in its middle, between two turrets.
        for back in (False, True):
            with m.at(0, 0, 0, math.pi if back else 0.0):
                gate = arch(3.2, 4.4, 0.5, 6)
                m.plate([(-5.0, 0), (5.0, 0), (5.0, 8.6), (-5.0, 8.6)], [gate], z=6.4)
                with m.at(0, 0, 6.4):
                    m.sweep(gate, ((-0.3, -1.6), (-0.3, -0.7), (0.0, -0.35), (0.0, 0.0)))
                    m.sweep(arch(3.6, 4.7, 0.5, 6)[1:-1], ((0, 0), (0, 0.12), (0.1, 0.2), (0.25, 0.12), (0.28, 0)))
                    m.sweep([(-5.0, 8.6), (5.0, 8.6)], ((-0.4, 0), (-0.25, 0.25), (0.5, 0.25), (0.5, -0.1)))
                    with m.at(0, 9.1, 0.07):
                        battlement(m, -4.6, 4.6, 0, 0.34)
                    with m.at(0, 5.6, 0):
                        window(m, lights, 1.1, 2.0, 'pair', chance=1.0)
        m.sheet([[(-5.0, 8.8, 6.4), (5.0, 8.8, 6.4)], [(-5.0, 8.8, -6.4), (5.0, 8.8, -6.4)]])
        for side in (-1, 1):
            with m.at(side * 5.6, 0, 0):
                for z in (-6.0, 6.0):
                    with m.at(0, 0, z):
                        m.lathe([(1.25, 0), (1.25, 0.6), (1.1, 0.9), (1.1, 8.4), (1.3, 8.7), (1.3, 9.0), (1.1, 9.2), (1.1, 9.9), (1.32, 10.1), (1.32, 10.3)], 14)
                        cone(m, 1.38, 10.3, 3.6, 14, None, 0.5)


def basket(m):
    """An iron fire basket on a stone foot. The scene adds the flames."""
    m.lamp(0, 2.15, 0, 64, 0.4, 'fire')
    m.box(0.85, 0.2, 0.85, faces='lfrbt')
    m.box(0.6, 0.85, 0.6, 0, 0.2, faces='lfrb', top=0.8)
    m.box(0.72, 0.16, 0.72, 0, 1.05, faces='lfrbt')
    with m.tinted(0.35):
        for k in range(8):
            with m.at(0, 1.2, 0, TAU * k / 8):
                m.sheet([[(-0.035, y, r), (0.035, y, r)] for r, y in ((0.12, 0.0), (0.27, 0.14), (0.36, 0.42), (0.42, 0.62))], 'slate')
        m.lathe([(0.0, 1.27), (0.24, 1.33)], 8, 'slate')
        m.lathe([(0.36, 1.62), (0.40, 1.62), (0.40, 1.68)], 10, 'slate')


def court(m):
    """Wet paving with a path of larger stones from the gate to the stairs."""
    way = 2.9
    for a, b in ((-WIDE, -way), (way, WIDE)):
        m.sheet([[(a, COURT, LONG + 2), (b, COURT, LONG + 2)], [(a, COURT, -1.0), (b, COURT, -1.0)]], 'paving', tile=[[(a, 0), (b, 0)], [(a, LONG + 3), (b, LONG + 3)]])
    m.sheet([[(-way, COURT, LONG + 2), (way, COURT, LONG + 2)], [(-way, COURT, 11.0), (way, COURT, 11.0)]], 'paving', tile=[[(0, 0), (0, 5.8)], [(LONG - 9, 0), (LONG - 9, 5.8)]])
    for side in (-1, 1):
        m.box(0.3, 0.07, LONG - 12, side * (way + 0.1), COURT, 32.0, faces='lfrt')
    for x, z in FIRES:
        with m.at(x, COURT, z):
            basket(m)


def terrace(m):
    """Masonry at the back of the rock that carries court and hall."""
    a, b, near, far = -42.0, 42.0, 62.0, -62.0
    with m.within(m.part, 0.3):
        for (x0, z0), (x1, z1) in zip(((a, near), (b, near), (b, far), (a, far)), ((b, near), (b, far), (a, far), (a, near))):
            m.sheet([[(x0, -56, z0), (x1, -56, z1)], [(x0, COURT - 0.02, z0), (x1, COURT - 0.02, z1)]])
        m.sheet([[(a, COURT - 0.02, near), (b, COURT - 0.02, near)], [(a, COURT - 0.02, far), (b, COURT - 0.02, far)]], 'paving')


def build(m, lights):
    with m.within('court'):
        with m.at(*HALL):
            court(m)
            terrace(m)
            for side in (-1, 1):
                wing(m, lights, side)
                beside_hall(m, lights, side)
            hall_towers(m, lights)
            for x, y, z in LAMPS:
                m.lamp(x, y, z, 40, 0.12, 'lamp')
            hall_roof(m)
            lower_range(m, lights)
