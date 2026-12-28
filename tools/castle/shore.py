"""The structures between the lake and the castle: the landing with its boathouse, the path with its lanterns, and the fires that light the walls."""
import math

import numpy as np

from castle import arch, crest, gable, pane, pitched, window
from land import LANDING, X, Y, sampled
from picture import SCALE, place

#: The fires at the foot of the walls, as in the picture: distance from the middle of the castle, and brightness.
FLOODS = [(-78, 1.0), (-40, 1.3), (6, 1.5), (52, 1.3), (92, 1.0), (128, 0.7)]


def lantern(m, light=30.0):
    """An iron post with a lantern."""
    m.box(0.09, 1.75, 0.09, kind='slate', faces='lfrb')
    m.box(0.36, 0.07, 0.36, 0, 1.72, kind='slate')
    for k in range(4):
        with m.at(0, 1.79, 0, k * math.pi / 2):
            pane(m, [(-0.13, 0), (0.13, 0), (0.15, 0.36), (-0.15, 0.36)], 0.14, 'small', 1.3)
    m.box(0.42, 0.24, 0.42, 0, 2.15, kind='slate', faces='lfrb', top=0.1)
    m.lamp(0, 1.97, 0, light, 0.10, 'lamp')


def boathouse(m, lights):
    """The boathouse. Boats enter through an arch at water level."""
    w, d, h, roof = 6.6, 9.0, 3.5, 4.3
    door = arch(4.0, 3.9, 0.42, 7, -1.4)
    m.plate([(-w / 2, -2.5), (w / 2, -2.5), (w / 2, h), (-w / 2, h)], [door], z=0)
    m.sweep(door, ((-0.05, -0.7), (0.0, -0.25), (0.0, 0.0)))
    m.sweep(arch(4.4, 4.2, 0.42, 7, -1.4)[1:-1], ((0, 0), (0, 0.12), (0.12, 0.2), (0.3, 0.12), (0.34, 0)))
    with m.at(0, h - 0.05, 0):
        gable(m, w + 0.3, roof)
        with m.at(0, 0.95, 0.02):
            window(m, lights, 1.0, 2.1, 'pair', chance=1.0)
    # The room inside, seen through the arch.
    with m.at(0, 0, -0.7):
        m.plate([(w / 2 - 0.4, -2.5), (-w / 2 + 0.4, -2.5), (-w / 2 + 0.4, h), (w / 2 - 0.4, h)], [door[::-1] * (-1, 1)], z=0, back=True)
    m.plate([(-w / 2, -2.5), (w / 2, -2.5), (w / 2, h), (-w / 2, h)], z=-d + 0.4)
    for side in (-1, 1):
        with m.at(side * (w / 2 - 0.4), 0, -d / 2, -side * math.pi / 2):
            m.plate([(-d / 2, -2.5), (d / 2, -2.5), (d / 2, h), (-d / 2, h)])
        with m.at(side * w / 2, 0, -d / 2, side * math.pi / 2):
            m.plate([(-d / 2, -2.5), (d / 2, -2.5), (d / 2, h), (-d / 2, h)])
            for z in (-2.2, 0.8):
                with m.at(z, 0.6, 0):
                    window(m, lights, 0.62, 1.7, chance=1.0)
        m.box(0.7, h + 1.6, 0.8, side * (w / 2 - 0.1), -2.5, 0.25, faces='lfrt', top=0.8)
    with m.at(0, 0, -d / 2, math.pi / 2):
        pitched(m, -d / 2, d / 2 - 0.1, w, h, roof, over=0.45)
        crest(m, -d / 2 + 0.3, d / 2 - 0.4, h + roof)
    m.lamp(0, 2.2, -4.2, 260, 0.2, 'lamp')


def jetty(m):
    """Planks on piles, with three lanterns."""
    long = 11.0
    with m.tinted(0.8):
        m.box(1.7, 0.16, long, 0, 0.42, -long / 2 + 1.5, 'slate')
        for z in np.arange(1.0, -long + 1.6, -1.9):
            for side in (-1, 1):
                m.box(0.2, 2.6, 0.2, side * 0.8, -1.9, z, 'slate', 'lfrbt')
    for k, z in enumerate((0.9, -3.0, -7.0)):
        with m.at(0.72 * (-1 if k % 2 else 1), 0.58, z):
            lantern(m)


def build(m, lights, stand):
    """`stand` is the ground height on the grid of the land."""
    ground = lambda x, y: float(sampled(stand, X, Y, np.float64(x), np.float64(y)))
    at = lambda x, y, high, turn=0.0: m.at(x * SCALE, (high - 5) * SCALE, -y * SCALE, turn)
    # The boats land between the boathouse and the jetty.
    with at(LANDING[0] + 14, 384.0, 0.0, -0.10):
        boathouse(m, lights)
    with at(LANDING[0] - 9, 379.0, 0.0, 0.14):
        jetty(m)
    # The path winds as in the picture.
    for t in np.linspace(0, 1, 20):
        x, y = 24 - 150 + 210 * t + 16 * math.sin(t * 9), 620 - 185 + 105 * t + 15 * math.sin(t * 14)
        # In the picture the path starts in the lake, so skip that part.
        if ground(x, y) > 1:
            with at(x, y, ground(x, y) - 0.3):
                lantern(m, 60.0)
    # The flight looks down into the ward between the keep and the curtain wall.
    for x, y in ((23, 597), (39, 599), (57, 595)):
        with at(x, y, ground(x, y) - 0.3):
            lantern(m, 60.0)
    for x, share in FLOODS:
        m.floods.append((*place(24 + x, 573, 96), *place(24 + x * 0.92, 620, 130), 800 * share, 96))
        # On the left the fire stands behind the wall of the outworks, or it would overexpose a spot on it.
        m.floods.append((*place(24 + x + 12, 520 if x > -60 else 540, 66), *place(24 + x, 570, 94), 900 * share, 88))
