"""Geometry of the great hall, in metres.

The doors stand at z = 0, the choir ends at z = -48. The path of the flight is in `src/scene/passage.ts`.
"""
import math

import numpy as np

import gate
from gate import PORTAL
from shapes import Frame, Shape, foils, pointed, ring, trefoil_arch

STONE, DRESSED, FLAGS, SLATE, OAK, IRON, GOLD, PEWTER, GLASS, LINEN, WAX, LIT, LEAVES = range(13)

BAY = 6.0
CUP = (0.0, 1.5, -38.0)
#: Where the camera comes to rest on a phone.
SEAT = (0.0, 1.75, -31.0)
#: The choir: five sides of a decagon, its corners seen from inside from the left to the right.
R, CENTRE = 7.0, -48 + 7 * math.sin(math.radians(72))
CORNERS = [(-R * math.cos(math.radians(a)), CENTRE - R * math.sin(math.radians(a))) for a in range(0, 181, 36)]
DAIS = 0.32

#: Everything that burns: the foot of the flame, its height in metres, its light in watts, and for a candle the length and the radius of the wax below.
flames = []


def burn(x, y, z, size, watts, wax=0.0, radius=0.0):
    flames.append((x, y, z, size, watts, wax, radius))


def stand(x, y, z, tall, radius, watts, size=0.05):
    """A candle of this length that stands at height y."""
    burn(x, y + tall, z, size, watts, tall, radius)


def wall_frame(a, b):
    """The wall between two corners, seen from inside from the left to the right."""
    (ax, az), (bx, bz) = a, b
    width = math.hypot(bx - ax, bz - az)
    return Frame((ax, 0, az), ((bx - ax) / width, 0, (bz - az) / width)), width


# Parts ----------------------------------------------------------------------

#: The jamb of a window: (away from the opening, out of the wall).
ROLL = [(0.0, -0.95), (0.0, -0.64), (0.035, -0.62), (0.05, -0.585), (0.035, -0.55), (0.06, -0.53), (0.16, -0.36), (0.18, -0.36), (0.215, -0.33), (0.225, -0.285), (0.205, -0.245),
        (0.235, -0.225), (0.34, -0.06), (0.36, -0.055), (0.39, -0.03), (0.40, 0.0), (0.40, 0.05), (0.43, 0.085), (0.47, 0.085), (0.50, 0.05), (0.505, 0.0)]


def bar(wide, deep, front):
    """The section of a mullion, with chamfered edges towards the hall."""
    w = wide / 2
    return [(-w, -front - deep), (-w, -front - 0.08), (-w * 0.35, -front), (w * 0.35, -front), (w, -front - 0.08), (w, -front - deep)]


def window(shape, frame, a, sill, spring, apex, lights, wall, splay=0.40):
    """An opening with moulded jambs, tracery and dark glass. Adds the hole it needs to `wall`."""
    shape.sweep(frame, pointed(a, spring, apex, sill - 0.34), ROLL, DRESSED)
    wall.append(pointed(a + splay, spring, apex + splay * 1.22, sill - 0.32))
    # The sill slopes down towards the hall.
    shape.grid([frame.at([(-a, sill), (a, sill)], 0.95), frame.at([(-a - 0.06, sill), (a + 0.06, sill)], 0.52), frame.at([(-a - splay, sill - 0.32), (a + splay, sill - 0.32)], 0.0)], DRESSED,
               np.array([(0, 0), (2 * a, 0), (0, 0.4), (2 * a, 0.4), (0, 1), (2 * a, 1)]))
    shape.sweep(frame, [(a + splay + 0.12, sill - 0.36), (-a - splay - 0.12, sill - 0.36)], [(-0.07, 0), (-0.05, 0.07), (0.0, 0.1), (0.04, 0.1), (0.05, 0.0)], DRESSED)
    shape.plate(frame, pointed(a + 0.04, spring, apex + 0.05, sill - 0.02), material=GLASS, d=0.74)
    # Texture coordinates start at the middle of the window. The nave windows are shifted by 10, so that both pictures fit into one material.
    points, faces, material, uv = shape.parts[-1]
    shape.parts[-1] = (points, faces, material, uv - (frame.o @ frame.u, 0) + (0 if lights == 3 else 10, 0))
    front, wide = 0.56, 0.105
    step = 2 * a / lights
    heads = spring + 0.05
    for k in range(1, lights):
        u = -a + k * step
        shape.sweep(frame, [(u, sill), (u, heads)], bar(wide, 0.3, front - 0.02), DRESSED)
    for k in range(lights):
        u = -a + (k + 0.5) * step
        top = heads + step * 1.02
        shape.sweep(frame, pointed(step / 2, heads, top) + (u, 0), bar(wide, 0.3, front), DRESSED)
        shape.sweep(frame, trefoil_arch(step / 2 - 0.03, heads - 0.05, top - 0.08) + (u, 0), bar(0.05, 0.2, front + 0.05), DRESSED)
        # Iron bars hold the glass.
        for y in np.arange(sill + 0.68, heads - 0.3, 0.68):
            shape.sweep(frame, [(u - step / 2, y), (u + step / 2, y)], [(-0.012, -0.7), (-0.012, -0.665), (0.012, -0.665), (0.012, -0.7)], IRON)
    for x, y, r, count in circles(a, spring, apex, lights):
        outer = ring(r, 40, x, y)
        shape.sweep(frame, np.concatenate([outer, outer[:1]]), bar(0.09, 0.3, front), DRESSED, closed=True)
        shape.sweep(frame, foils(count, r - 0.03, r * 0.46, 45 if count == 4 else 90) + (x, y), bar(0.045, 0.2, front + 0.05), DRESSED, closed=True)


def circles(a, spring, apex, lights):
    """The foiled circles in the head of a window: x, y, radius, foils."""
    rise = apex - spring
    if lights == 3:
        return [(-0.385 * a, spring + 0.475 * rise, 0.315 * a, 4), (0.385 * a, spring + 0.475 * rise, 0.315 * a, 4), (0, spring + 0.725 * rise, 0.27 * a, 4)]
    return [(0, spring + 0.6 * rise, 0.42 * a, 6)]


def shaft(shape, x, z, r, foot, top, sides=16, rings=(), carved=False):
    """A slender column with a moulded base and a capital of leaves."""
    b = 0.55 + r
    low = [(r + 0.13, foot), (r + 0.13, foot + 0.1), (r + 0.11, foot + 0.12), (r + 0.115, foot + 0.17), (r + 0.09, foot + 0.215), (r + 0.045, foot + 0.225), (r + 0.03, foot + 0.255), (r + 0.05, foot + 0.285), (r + 0.03, foot + 0.32), (r, foot + 0.34)]
    high = [(r, top - b), (r + 0.03, top - b + 0.02), (r + 0.035, top - b + 0.05), (r + 0.005, top - b + 0.08)]
    body = []
    for y in rings:
        body += [(r, y - 0.07), (r + 0.03, y - 0.055), (r + 0.045, y), (r + 0.03, y + 0.055), (r, y + 0.07)]
    shape.lathe(x, z, low + body + high, DRESSED, sides)
    shape.lathe(x, z, [(r + 0.005, top - b + 0.08), (r + 0.01, top - b * 0.6), (r + 0.045, top - b * 0.36), (r + 0.12, top - 0.17), (r + 0.13, top - 0.15)], DRESSED, sides)
    shape.lathe(x, z, [(r + 0.12, top - 0.15), (r + 0.17, top - 0.13), (r + 0.18, top - 0.08), (r + 0.155, top - 0.055), (r + 0.19, top - 0.03), (r + 0.19, top), (0, top)], DRESSED, sides)
    if carved:
        height = gate.capital()
        if shape.rough:
            height = height[np.linspace(0, len(height) - 1, 13).astype(int)][:, ::10]
        height = np.c_[height, height[:, :1]]
        rows, columns = height.shape
        up, turn = np.linspace(1, 0, rows)[:, None], np.linspace(0, math.tau, columns)[None]
        far = r + 0.008 + 0.115 * up ** 2.2 + height * (0.75 + 0.25 * up)
        # The depth between the leaves goes into the texture coordinates. `scene.py` darkens the stone there.
        hollow = np.clip(90 * (gate.blur(height, columns / 32) - height), 0, 1)
        shape.add(np.stack([x + far * np.cos(turn), np.broadcast_to(top - b + 0.08 + up * (b - 0.22), far.shape), z + far * np.sin(turn)], -1).reshape(-1, 3),
                  [(i * columns + j, i * columns + j + 1, (i + 1) * columns + j + 1, (i + 1) * columns + j) for i in range(rows - 1) for j in range(columns - 1)], LEAVES, np.stack([hollow, hollow], -1).reshape(-1, 2))
        return
    leaves = max(5, round(math.tau * (r + 0.05) / 0.13))
    for tier, (y0, y1, reach) in enumerate(((top - b + 0.08, top - b * 0.42, 0.085), (top - b * 0.62, top - 0.15, 0.13))):
        for k in range(leaves):
            leaf(shape, x, z, r, (k + 0.5 * tier) * math.tau / leaves, y0, y1, reach, math.tau * (r + 0.03) / leaves * 0.86)


def leaf(shape, x, z, r, turn, y0, y1, reach, wide):
    """Grows up along the bell and curls outwards at its tip."""
    out, along = np.array((math.cos(turn), 0, math.sin(turn))), np.array((-math.sin(turn), 0, math.cos(turn)))
    rows = []
    for s in np.linspace(0, 1, 9):
        y = y0 + (y1 - y0) * (s if s < 0.82 else 0.82 - (s - 0.82) * 0.55)
        far = r + 0.012 + reach * s ** 2.4 + 0.03 * math.sin(max(s - 0.7, 0) / 0.3 * math.pi / 2)
        w = wide * (0.55 + 0.6 * math.sin(math.pi * min(s * 0.8 + 0.12, 1))) * (1 if s < 0.8 else 1 - (s - 0.8) * 3.4)
        middle = np.array((x, y, z)) + out * far
        rows.append([middle - along * w / 2 - out * 0.018, middle - along * w * 0.22 + out * 0.004, middle + out * 0.02, middle + along * w * 0.22 + out * 0.004, middle + along * w / 2 - out * 0.018])
    shape.grid(rows, DRESSED)


def arcade(shape, frame, u0, u1, count, foot, spring, apex, wall, deep=0.24):
    """Blind arches on little columns along the foot of a wall."""
    step = (u1 - u0) / count
    a = step / 2 - 0.045
    for k in range(count):
        here = frame.moved(u0 + (k + 0.5) * step)
        hole = pointed(a, spring, apex, foot)
        wall.append(hole + (u0 + (k + 0.5) * step, 0))
        shape.sweep(here, hole, [(0, -deep), (0, -0.09), (0.02, -0.075), (0.028, -0.05), (0.02, -0.025), (0.0, -0.015), (0.0, 0.0)], DRESSED)
        shape.plate(here, hole, material=STONE, d=deep)
        shape.grid([here.at([(-a, foot), (a, foot)], d) for d in (deep, 0.0)], DRESSED)
        # The cusps stand in the opening.
        shape.plate(here, pointed(a, spring, apex, spring - 0.1), [trefoil_arch(a - 0.02, spring - 0.02, apex - 0.05, spring - 0.1)], DRESSED, 0.11)
        shape.sweep(here, trefoil_arch(a - 0.02, spring - 0.02, apex - 0.05, foot)[1:-1], [(0, -0.17), (0, -0.115), (0.012, -0.1), (0.02, -0.1), (0.03, -0.11)], DRESSED)
    for k in range(count + 1):
        x, _, z = frame.at((u0 + k * step, 0), -0.03)[0]
        r = 0.042
        shape.lathe(x, z, [(0.095, foot), (0.095, foot + 0.05), (0.075, foot + 0.07), (0.08, foot + 0.1), (r + 0.01, foot + 0.12), (r, foot + 0.14), (r, spring - 0.21), (r + 0.016, spring - 0.2), (r + 0.004, spring - 0.18), (r + 0.012, spring - 0.12), (r + 0.045, spring - 0.05), (r + 0.06, spring - 0.045), (r + 0.06, spring), (0, spring)], DRESSED, 12)


def band(shape, frame, u0, u1, y, tall=0.16, out=0.12):
    """A string course: a horizontal moulding along the wall."""
    shape.sweep(frame, [(u0, y), (u1, y)], [(0, 0), (0.0, 0.02), (0.02, out * 0.5), (tall * 0.3, out * 0.62), (tall * 0.45, out), (tall * 0.75, out), (tall, out * 0.12), (tall, 0)], DRESSED)


# The choir --------------------------------------------------------------------

CHOIR_WINDOW = dict(a=1.28, sill=4.35, spring=7.7, apex=10.5, lights=3)
NAVE_WINDOW = dict(a=0.98, sill=4.3, spring=7.5, apex=9.7, lights=2)


def choir(shape):
    for k in range(5):
        frame, width = wall_frame(CORNERS[k], CORNERS[k + 1])
        middle = frame.moved(width / 2)
        holes = []
        window(shape, middle, **CHOIR_WINDOW, wall=holes)
        holes = [hole + (width / 2, 0) for hole in holes]
        arcade(shape, frame, 0.42, width - 0.42, 4, DAIS + 0.42, 2.15, 2.95, holes)
        shape.plate(frame, [(0, DAIS), (width, DAIS), (width, 12.6), (0, 12.6)], holes, STONE)
        band(shape, frame, 0.1, width - 0.1, DAIS, 0.42, 0.1)
        band(shape, frame, 0.1, width - 0.1, 3.36, 0.2, 0.15)
        # A row of roses between arcade and string course.
        for u in np.arange(0.62, width - 0.5, 0.4413):
            shape.sweep(frame.moved(u, 3.17), foils(4, 0.1, 0.05, 45, 5), [(0, 0), (0.012, 0.03), (0.026, 0.0)], DRESSED, closed=True)
        if k != 2:
            bench(shape, frame, width, k)
    for x, z in CORNERS[1:5]:
        # Three shafts in each corner, the middle one stands forward.
        inward = np.array((0 - x, CENTRE - z)) / math.hypot(x, CENTRE - z)
        side = np.array((-inward[1], inward[0]))
        for along, out, r in ((0, 0.24, 0.12), (-0.25, 0.1, 0.075), (0.25, 0.1, 0.075)):
            px, pz = np.array((x, z)) + side * along + inward * out
            shaft(shape, px, pz, r, DAIS, 8.0, 18 if r > 0.1 else 12, (3.46,))


def bench(shape, frame, width, seed):
    """Candles at the foot of the side walls light them from below. The wall behind the cup stays dark."""
    top = DAIS + 0.42
    shape.sweep(frame, [(0.3, top), (width - 0.3, top)], [(-0.42, 0.3), (-0.08, 0.3), (-0.07, 0.34), (-0.01, 0.35), (0.0, 0.34), (0.0, 0.0)], DRESSED)
    rng = np.random.default_rng(40 + seed)
    for u in np.sort(rng.uniform(0.55, width - 0.55, 15)):
        x, _, z = frame.at((u, 0), -rng.uniform(0.14, 0.29))[0]
        # Too short to show above the table in the last view.
        stand(x, top, z, rng.uniform(0.06, 0.15), 0.03, 3.0)


def ribs(shape):
    """Oak ribs that rise from the corners of the choir and meet in the middle. There is no vault between them."""
    for x, z in CORNERS[1:5]:
        inward = np.array((0 - x, 0, CENTRE - z)) / math.hypot(x, CENTRE - z)
        side = np.array((-inward[2], 0, inward[0]))
        foot = np.array((x, 8.0, z)) + inward * 0.24
        t = np.linspace(0, 1, 26)[:, None]
        bow = foot + (np.array((0, 16.8, CENTRE)) - foot) * np.concatenate([1 - np.cos(t * math.pi / 2), np.sin(t * math.pi / 2), 1 - np.cos(t * math.pi / 2)], 1)
        shape.tube(bow, 0.15, OAK, 10)
        for shift in (-0.17, 0.17):
            shape.tube(bow + side * shift - (0, 0.1, 0), 0.085, OAK, 8)


def torch(shape, x, y, z, reach, watts):
    """An iron basket on an arm that reaches out of a pier. `reach` is (x, z) from the wall."""
    way = np.array((reach[0], 0, reach[1]))
    foot = np.array((x, y, z))
    shape.tube([foot + (0, -0.35, 0), foot + way * 0.5 + (0, -0.32, 0), foot + way * 0.9 + (0, -0.18, 0), foot + way], 0.018, IRON, 6)
    bx, _, bz = foot + way
    shape.lathe(bx, bz, [(0.02, y - 0.05), (0.07, y), (0.12, y + 0.1), (0.15, y + 0.2), (0.14, y + 0.2), (0.06, y + 0.02)], IRON, 14)
    burn(bx, y + 0.12, bz, 0.42, watts)


def high_table(shape):
    top, z = DAIS + 0.8, -45.3
    shape.box((-4.7, top - 0.07, z - 0.47), (4.7, top, z + 0.47), OAK)
    front = Frame((0, 0, z + 0.36), (1, 0, 0), d=(0, 0, -1))
    shape.plate(front, [(-4.6, DAIS), (4.6, DAIS), (4.6, top), (-4.6, top)], material=OAK)
    for k in range(26):
        u = -4.615 + 0.355 * k
        shape.sweep(front, trefoil_arch(0.14, top - 0.34, top - 0.17, DAIS + 0.14) + (u + 0.1775, 0), [(-0.018, -0.01), (-0.01, 0.03), (0.01, 0.03), (0.018, -0.01)], OAK)
        shape.sweep(front, [(u, DAIS), (u, top)], [(-0.03, 0), (-0.02, 0.06), (0.02, 0.06), (0.03, 0)], OAK)
    shape.sweep(front, [(-4.6, DAIS), (4.6, DAIS)], [(0, 0), (0, 0.09), (0.08, 0.09), (0.12, 0.04), (0.12, 0)], OAK)
    # A cloth hangs in folds over the edge.
    u = np.linspace(-4.65, 4.65, 420)
    rows = []
    for s in np.linspace(0, 1, 9):
        fold = 0.03 * s ** 0.8 * (np.sin(u * 9.1 + 1.3 * np.sin(u * 1.7)) + 0.5 * np.sin(u * 21.3 + 2 * np.sin(u * 2.9)))
        rows.append(np.stack([u, np.full_like(u, top + 0.012 - 0.24 * s), z + 0.482 + 0.02 * s + fold], 1))
    shape.grid([rows[0] - (0, 0, 0.94)] + rows, LINEN)
    # No candles behind the cup and the names beside it.
    for x in (-4.3, 4.3):
        candelabrum(shape, x, top + 0.012, z)
    # Candles on the floor in front of the table. They light its carving, and in the last view they show below the names.
    rng = np.random.default_rng(16)
    for side in (-1, 1):
        for x in np.arange(0.98, 4.3, 0.52):
            for k in range(rng.integers(1, 4)):
                stand(side * (x + 0.105 * k + rng.uniform(-0.07, 0.07)), DAIS, z + 0.76 + rng.uniform(-0.14, 0.14), rng.uniform(0.08, 0.36), rng.uniform(0.024, 0.034), 1.6)
    rng = np.random.default_rng(3)
    for x in np.arange(-3.85, 3.86, 0.55):
        goblet(shape, x + rng.uniform(-0.05, 0.05), top + 0.012, z + 0.2 + rng.uniform(-0.05, 0.05), 1.0)
        shape.lathe(x + 0.2, z + 0.22, [(0, top + 0.02), (0.09, top + 0.02), (0.14, top + 0.04)], GOLD, 20)


def chairs(shape):
    for k in range(-4, 5):
        chair(shape, k * 0.82, -46.25, *((1.62, 0.54) if k else (2.05, 0.68)))


def chair(shape, x, z, back, wide):
    """A tall gothic chair with a pierced gable."""
    foot, w = DAIS, wide / 2
    seat = foot + 0.48
    crown = seat + back
    shoulder = crown - w * 2.3
    inner = w - 0.045
    for d in (0.0, 0.045):
        holes = [trefoil_arch(inner / 2 - 0.03, shoulder - 0.05, shoulder + 0.09, seat + 0.5) + (side * inner / 2, 0) for side in (-1, 1)]
        holes.append(foils(4, w * 0.36, w * 0.17, 45, 5)[:-1] + (0, shoulder + w * 0.86))
        shape.plate(Frame((x, 0, z - d), (1, 0, 0), d=(0, 0, -1)), pointed(w, shoulder, crown, seat - 0.05), [hole[:-1] if np.allclose(hole[0], hole[-1]) else hole for hole in holes], OAK)
    frame = Frame((x, 0, z), (1, 0, 0), d=(0, 0, -1))
    for hole in holes:
        shape.sweep(frame, np.concatenate([hole, hole[:1]]), [(0.0, -0.045), (0.0, 0.0), (0.008, 0.012), (0.02, 0.0)], OAK)
    shape.sweep(frame, pointed(w, shoulder, crown, foot), [(-0.03, -0.055), (-0.03, 0.025), (-0.012, 0.04), (0.02, 0.04), (0.035, 0.02), (0.035, -0.055), (-0.03, -0.055)], OAK)
    shape.sweep(frame, [(-w, seat + 0.42), (w, seat + 0.42)], [(-0.03, 0), (-0.02, 0.022), (0.02, 0.022), (0.03, 0)], OAK)
    shape.box((x - w, seat - 0.07, z), (x + w, seat, z + 0.5), OAK)
    # Crockets climb the gable.
    gable = pointed(w + 0.03, shoulder, crown + 0.03)
    for px, py in gable[[3, 6, 9, 12, 16, 19, 22, 25]]:
        shape.lathe(x + px, z - 0.02, [(0, py - 0.035), (0.026, py - 0.01), (0.03, py + 0.012), (0, py + 0.034)], OAK, 6)
    for side in (-1, 1):
        shape.box((x + side * w - 0.035, foot, z + 0.42), (x + side * w + 0.035, seat + 0.24, z + 0.5), OAK)
        shape.box((x + side * w - 0.035, seat + 0.2, z), (x + side * w + 0.035, seat + 0.26, z + 0.52), OAK)
        shape.lathe(x + side * w, z - 0.02, [(0.04, shoulder - 0.05), (0.045, shoulder + 0.03), (0.02, shoulder + 0.07), (0.034, shoulder + 0.12), (0.012, shoulder + 0.18), (0, shoulder + 0.32)], OAK, 8)
    shape.lathe(x, z - 0.02, [(0.03, crown), (0.045, crown + 0.05), (0.018, crown + 0.08), (0.042, crown + 0.13), (0.014, crown + 0.17), (0, crown + 0.28)], OAK, 8)


def candelabrum(shape, x, y, z, tall=0.5, wide=0.24):
    shape.lathe(x, z, [(0.12, y), (0.115, y + 0.02), (0.05, y + 0.05), (0.022, y + 0.09), (0.035, y + 0.13), (0.018, y + 0.17), (0.016, y + tall * 0.62), (0.036, y + tall * 0.68), (0.016, y + tall * 0.75), (0.016, y + tall), (0.04, y + tall + 0.02), (0.03, y + tall + 0.035)], GOLD, 14)
    stand(x, y + tall + 0.03, z, 0.2, 0.016, 2.4)
    for side in (-1, 1):
        for reach in (wide * 0.5, wide):
            t = np.linspace(0, 1, 9)
            line = np.stack([x + side * reach * np.sin(t * math.pi / 2), y + tall * 0.68 - 0.09 * np.sin(t * math.pi) + (0.02 + 0.10 * (1 - reach / wide)) * t, np.full(9, z)], 1)
            shape.tube(line, 0.01, GOLD, 6)
            top = line[-1, 1]
            shape.lathe(x + side * reach, z, [(0.01, top - 0.02), (0.035, top + 0.01), (0.036, top + 0.02), (0.018, top + 0.03)], GOLD, 10)
            stand(x + side * reach, top + 0.025, z, 0.17, 0.016, 2.0)


def goblet(shape, x, y, z, s):
    shape.lathe(x, z, [(0.042 * s, y), (0.038 * s, y + 0.008), (0.012 * s, y + 0.02), (0.009 * s, y + 0.06 * s), (0.017 * s, y + 0.07 * s), (0.01 * s, y + 0.08 * s), (0.028 * s, y + 0.1 * s), (0.042 * s, y + 0.13 * s), (0.044 * s, y + 0.18 * s), (0.04 * s, y + 0.18 * s), (0.03 * s, y + 0.12 * s)], GOLD, 14)


#: The front edges of the two broad steps across the hall, and the radii of the two round ones.
BROAD, ROUND = (-32.4, -33.0), (2.5, 1.8)


def steps(shape):
    """Two broad steps across the hall."""
    for k, z in enumerate(BROAD):
        y = 0.16 * k
        line = np.linspace(-7, 7, 29)
        rows = [np.stack([line, np.full(29, y + dy), np.full(29, z + dz)], 1) for dy, dz in ((0, 0), (0.115, 0), (0.125, 0.018), (0.15, 0.02), (0.16, 0.005), (0.16, BROAD[1] - z))]
        uv = [np.stack([line, np.full(29, v)], 1) for v in (0, 0.115, 0.13, 0.155, 0.17, 0.77)]
        shape.grid(rows, DRESSED, np.concatenate(uv))


def dais(shape):
    """The floor of the choir with two round steps of dark stone for the plinth of the cup."""
    x, _, z = CUP
    shape.plate(Frame((0, DAIS, 0), (1, 0, 0), (0, 0, -1), (0, -1, 0)), [(-7, 33.0), (7, 33.0), (7, 48), (-7, 48)], [ring(2.45, 64, 0, -z)], FLAGS, mesh=0.4)
    for r, y in zip(ROUND, (DAIS, DAIS + 0.16)):
        shape.lathe(x, z, [(r, y), (r, y + 0.115), (r + 0.018, y + 0.125), (r + 0.02, y + 0.148), (r + 0.005, y + 0.16), (r - 0.75, y + 0.16)], SLATE, 96)
    shape.lathe(x, z, [(1.06, DAIS + 0.32), (0, DAIS + 0.32)], SLATE, 48)


#: The plinth as (distance of its six sides from the axis, height above its foot, or below its top when negative).
PLINTH = [(0.98, 0.0), (0.98, 0.075), (0.955, 0.1), (0.90, 0.105), (0.885, 0.13), (0.82, 0.155), (0.72, 0.17), (0.7, 0.18), (0.69, 0.23), (0.66, 0.25), (0.56, 0.27), (0.5, 0.3), (0.455, 0.345), (0.435, 0.355),
          (0.36, -0.2), (0.375, -0.19), (0.385, -0.165), (0.37, -0.15), (0.39, -0.11), (0.43, -0.08), (0.44, -0.075), (0.448, -0.06), (0.448, -0.022), (0.43, -1e-6)]


def plinth(shape):
    """Dark polished stone. Its foot spreads and its top slopes, so that they catch the light of the cup."""
    x, top, z = CUP
    foot = DAIS + 0.32
    height = lambda h: foot + h if h >= 0 else top + h
    k = 1 / math.cos(math.pi / 6)
    shape.lathe(x, z, [(r * k, height(h)) for r, h in PLINTH] + [(0, top)], SLATE, 6)
    low, high = foot + 0.40, top - 0.235
    for n in range(6):
        t = n * math.pi / 3
        out = np.array((math.sin(t), 0, math.cos(t)))
        across = np.array((math.cos(t), 0, -math.sin(t)))
        frame = Frame(np.array((x, 0, z)) + out * 0.398, across, d=-out)
        side = 0.39 * math.tan(math.pi / 6)
        for shift in (-side * 0.5, side * 0.5):
            shape.sweep(frame, trefoil_arch(side / 2 - 0.03, high - 0.12, high, low) + (shift, 0), [(-0.014, -0.02), (-0.011, 0.014), (0.0, 0.022), (0.011, 0.014), (0.014, -0.02)], SLATE)
        shape.sweep(frame, foils(4, 0.034, 0.017, 45, 5) + (0, high - 0.018), [(0, -0.01), (0.005, 0.016), (0.011, -0.01)], SLATE, closed=True)
        edge = np.array((x, 0, z)) + out * 0.392 + across * side
        shape.lathe(edge[0], edge[2], [(0.05, foot + 0.33), (0.034, foot + 0.36), (0.026, foot + 0.38), (0.024, top - 0.25), (0.034, top - 0.22), (0.038, top - 0.185)], SLATE, 10)


def fire_bowl(shape, x, z, foot, tall=1.5, r=0.42, watts=45.0):
    """A bowl of fire on three iron legs."""
    y = foot + tall
    shape.lathe(x, z, [(0.02, y - 0.2), (0.16, y - 0.17), (0.3, y - 0.09), (r - 0.03, y), (r, y + 0.03), (r - 0.02, y + 0.03), (0.28, y - 0.06), (0, y - 0.1)], IRON, 28)
    shape.lathe(x, z, [(r + 0.012, y + 0.01), (r + 0.025, y + 0.02), (r + 0.012, y + 0.035)], IRON, 28)
    for k in range(3):
        t = k * math.tau / 3 + 0.5
        out = np.array((math.cos(t), 0, math.sin(t)))
        line = [np.array((x, 0, z)) + out * a + (0, foot + b, 0) for a, b in ((0.42, 0.0), (0.36, 0.05), (0.2, tall * 0.35), (0.12, tall * 0.62), (0.17, tall * 0.8), (0.3, tall * 0.93), (r + 0.03, tall + 0.0), (r + 0.07, tall + 0.09))]
        shape.tube(line, 0.016, IRON, 6)
    shape.lathe(x, z, [(0.13, foot + tall * 0.6), (0.14, foot + tall * 0.62), (0.13, foot + tall * 0.64)], IRON, 20)
    burn(x, y - 0.05, z, 0.75, watts)


# The nave ---------------------------------------------------------------------

def nave(shape):
    """The right side. The left one mirrors it."""
    right = Frame((R, 0, 0), (0, 0, 1))
    length = -CORNERS[-1][1]
    for bay in range(7):
        far, near = -min(BAY * (bay + 1), length), -BAY * bay
        middle = -(BAY * bay + BAY / 2)
        here = right.moved(middle)
        a, b = far - middle, near - middle
        holes = []
        window(shape, here, **NAVE_WINDOW, wall=holes)
        shape.plate(here, [(a, 0), (b, 0), (b, 11.2), (a, 11.2)], holes, STONE)
        band(shape, here, a, b, 10.55, 0.34, 0.26)
        band(shape, here, a, b, 3.42, 0.18, 0.13)
        panels(shape, here, a + 0.5, b - 0.5)
        # A ledge with candles runs along the panels.
        shape.box((R - 0.3, 2.62, middle + a), (R, 2.7, middle + b), OAK)
    for k in range(1, 7):
        pier(shape, -BAY * k)
    pier(shape, CORNERS[-1][1])


def panels(shape, frame, a, b):
    """Oak panels with pointed arches."""
    shape.plate(frame, [(a, 0), (b, 0), (b, 2.62), (a, 2.62)], material=OAK, d=-0.05)
    count = max(3, round((b - a) / 0.62))
    step = (b - a) / count
    for k in range(count + 1):
        u = a + k * step
        shape.sweep(frame, [(u, 0.0), (u, 2.5)], [(-0.045, 0.05), (-0.03, 0.1), (0.03, 0.1), (0.045, 0.05)], OAK)
    for k in range(count):
        u = a + (k + 0.5) * step
        shape.sweep(frame, trefoil_arch(step / 2 - 0.045, 1.95, 2.35, 0.95) + (u, 0), [(-0.02, 0.05), (-0.01, 0.08), (0.01, 0.08), (0.02, 0.05)], OAK)
    for y, tall in ((0.0, 0.2), (0.82, 0.1), (2.44, 0.18)):
        shape.sweep(frame, [(a, y), (b, y)], [(0, 0.05), (0, 0.11), (tall, 0.11), (tall, 0.05)], OAK)


def pier(shape, z):
    """A bundle of shafts that carries a truss."""
    shape.box((R - 0.26, 0, z - 0.48), (R + 0.1, 10.6, z + 0.48), STONE)
    for along, out, r in ((0, 0.42, 0.15), (-0.27, 0.32, 0.085), (0.27, 0.32, 0.085), (-0.45, 0.2, 0.06), (0.45, 0.2, 0.06)):
        shaft(shape, R - out, z + along, r, 0, 7.3, 18 if r > 0.1 else 12, (3.5,))
    shape.lathe(R - 0.3, z, [(0.62, 0), (0.62, 0.3), (0.56, 0.36), (0.5, 0.38), (0, 0.38)], DRESSED, 8, math.pi / 8)


def beam(shape, plane, path, wide, deep):
    """Oak with moulded edges, `wide` in the plane of the truss and `deep` along the hall."""
    w, d = wide / 2, deep / 2
    shape.sweep(plane, path, [(-w, -d), (-w, d - 0.07), (-w + 0.03, d - 0.05), (-w + 0.045, d - 0.015), (-w + 0.08, d), (w - 0.08, d), (w - 0.045, d - 0.015), (w - 0.03, d - 0.05), (w, d - 0.07), (w, -d), (-w, -d)], OAK)


#: The great arch of a truss, from its foot on the pier to the ridge.
ARCH = pointed(6.3, 7.3, 15.6, None, 30)[30:]


def truss(shape, z):
    """The right half of a truss: heavy oak beams that rise from the piers."""
    plane = Frame((0, 0, z), (1, 0, 0), d=(0, 0, -1))
    beam(shape, plane, [(7.2, 10.8), (0.0, 18.4)], 0.42, 0.34)
    beam(shape, plane, [(6.82, 7.35), (6.82, 11.3)], 0.34, 0.36)
    for u, low, high in ((5.9, 9.05, 12.0), (5.0, 10.95, 13.0), (3.9, 12.6, 14.1), (2.6, 14.0, 15.5), (1.2, 15.0, 17.0)):
        beam(shape, plane, [(u, low), (u, high)], 0.2, 0.2)
    beam(shape, plane, [(7.0, 10.15), (4.55, 10.15)], 0.42, 0.44)
    beam(shape, plane, ARCH, 0.52, 0.42)
    # A second, slimmer arch lies on the great one.
    beam(shape, plane, ARCH, 0.2, 0.56)
    # A carved pendant under the end of the hammer beam.
    shape.lathe(4.6, z, [(0.0, 9.05), (0.06, 9.1), (0.12, 9.25), (0.06, 9.36), (0.17, 9.47), (0.21, 9.62), (0.14, 9.72), (0.24, 9.84), (0.24, 9.98)], OAK, 10)
    # Purlins lead from truss to truss.
    for u, y in ((5.35, 12.75), (3.2, 15.02)):
        shape.sweep(Frame((u, y, z), (0, 0, -1), (0, 1, 0), (1, 0, 0)), [(0, 0), (BAY, 0)], [(-0.13, 0.12), (-0.13, -0.12), (0.13, -0.12), (0.13, 0.12), (-0.13, 0.12)], OAK)


#: Where the near ends of the tables stand.
TABLES = -5.4, -14.2, -23.0


def table(shape, near):
    """A long table with its benches, on the right side."""
    rng, far = np.random.default_rng(11), near - 7.8
    shape.box((3.1, 0.8, far), (4.3, 0.88, near), OAK)
    shape.box((3.16, 0.7, far + 0.1), (4.24, 0.8, near - 0.1), OAK)
    for z in np.linspace(near - 0.7, far + 0.7, 4):
        shape.lathe(3.7, z, [(0.28, 0.0), (0.26, 0.06), (0.1, 0.12), (0.08, 0.2), (0.15, 0.4), (0.08, 0.56), (0.12, 0.64), (0.26, 0.7)], OAK, 10)
    for x in (2.72, 4.68):
        shape.box((x - 0.16, 0.42, far), (x + 0.16, 0.48, near), OAK)
        for z in np.linspace(near - 0.5, far + 0.5, 4):
            shape.box((x - 0.12, 0, z - 0.035), (x + 0.12, 0.42, z + 0.035), OAK)
    for z in np.arange(near - 0.45, far + 0.3, -0.8):
        for x, inner in ((3.32, 1), (4.08, -1)):
            shape.lathe(x, z, [(0, 0.888), (0.09, 0.888), (0.135, 0.905)], PEWTER, 20)
            goblet(shape, x + inner * 0.16, 0.88, z - 0.16 + rng.uniform(-0.03, 0.03), 1.05)
    for z in np.linspace(near - 1.3, far + 1.3, 3):
        candelabrum(shape, 3.7, 0.88, z, 0.42, 0.22)


def ledge_candles(_):
    """Candles of different lengths on the ledge above the panels."""
    rng = np.random.default_rng(21)
    for bay in range(7):
        middle = -(BAY * bay + BAY / 2)
        for z in middle + np.concatenate([rng.normal(-1.15, 0.33, 6), rng.normal(1.15, 0.33, 6)]):
            stand(R - 0.15 + rng.uniform(-0.07, 0.07), 2.7, z, rng.uniform(0.07, 0.34), 0.026, 1.5)


def in_the_way(x, y, z):
    """Whether something at this place would cover the heading, the hourglasses or the cup in the last view."""
    ahead = SEAT[2] - z
    if ahead <= 0.3:
        return False
    across, up = abs(x) / ahead, (y - SEAT[1]) / ahead
    if ahead < 4.5:
        return across < 1.0
    return across < (0.47 if up > 0.34 else 0.24)


def floating(seed=8):
    """The floating candles: the top of each, and its length."""
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < 520:
        x, z = rng.uniform(-6.1, 6.1), -1.5 - 44 * rng.uniform() ** 1.2
        y = 4.3 + 5.6 * rng.beta(1.5, 1.9) + 0.12 * abs(x)
        tall = rng.uniform(0.12, 0.42)
        # Keeps the path of the flight free, and the view from the doors to the cup and the window behind it.
        if abs(x) < 0.4 - 0.045 * z and y < 4 - 0.16 * z or in_the_way(x, y + 0.1, z) or in_the_way(x, y - tall, z):
            continue
        if any((x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2 < 0.16 for a, b, c, _ in out):
            continue
        out.append((x, y, z, tall))
    # Some far back show in the last view between the cup and the hourglasses, and beside them.
    for x, y, z in ((1.86, 5.12, -45.4), (1.98, 4.72, -44.5), (1.66, 4.02, -45.0), (1.92, 3.30, -45.6), (3.95, 5.15, -44.2), (3.70, 4.10, -43.6), (3.98, 3.15, -44.6)):
        out += [(side * x + rng.uniform(-0.08, 0.08), y + rng.uniform(-0.2, 0.2), z, rng.uniform(0.14, 0.3)) for side in (-1, 1)]
    # A few hang low beside the path of the flight and pass close to the camera.
    for k, z in enumerate(np.linspace(-5, -27, 11)):
        out.append(((-1) ** k * rng.uniform(0.5, 1.15), 2.95 + rng.uniform(-0.2, 1.3), z + rng.uniform(-0.8, 0.8), rng.uniform(0.2, 0.42)))
    return np.array(out)


def both(make):
    """Something and its mirror image, with the flames of both."""
    half, first = Shape(), len(flames)
    make(half)
    for x, *rest in flames[first:]:
        burn(-x, *rest)
    half.join(half.mirrored())
    return half


# Outside ---------------------------------------------------------------------

#: The wall of the front, facing the court. Its outer face stands 1.4 m in front of the doors.
FRONT = Frame((0, 0, 1.4), (1, 0, 0), (0, 1, 0), (0, 0, -1))
#: The stairs down to the court: where they begin in front of the doors, number of steps, tread, riser, and how far they reach to each side.
#: The last step must meet the paving at y = -3, COURT in `tools/castle/ward.py`.
LANDING, STEPS, TREAD, RISER, WIDE = 9.0, 16, 0.375, 0.2, 5.0
ROSE = 0.0, 14.0, 1.5


def crockets(shape, frame, a, b, count, size=0.13):
    """Buds of stone that climb the edge of a gable."""
    for s in (np.arange(count) + 0.5) / count:
        x, y, z = frame.at((a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s), -0.1)[0]
        leafy(shape, x, y, z, size, [(0, -0.9), (0.55, -0.6), (0.45, 0), (1, 0.45), (0.95, 0.8), (0.5, 1.15), (0, 1.2)])


def finial(shape, x, y, z, s):
    shape.lathe(x, z, [(0.09 * s, y), (0.07 * s, y + 0.3 * s), (0.15 * s, y + 0.38 * s), (0.07 * s, y + 0.46 * s), (0.06 * s, y + 0.66 * s)], DRESSED, 12)
    leafy(shape, x, y + 0.6 * s, z, s, [(0.05, 0), (0.17, 0.05), (0.27, 0.18), (0.26, 0.27), (0.15, 0.34), (0.07, 0.36), (0.10, 0.44), (0.12, 0.53), (0.07, 0.68), (0, 0.85)])


def leafy(shape, x, y, z, size, profile, lobes=4):
    """A closed bud of stone leaves."""
    turn = np.linspace(0, math.tau, (9 if size < 0.2 else 13) if shape.rough else 73)
    ribs = np.ones(len(turn)) if shape.rough else 1 - 0.20 * np.abs(np.sin(lobes * turn)) ** 3 + 0.05 * np.cos(2 * lobes * turn)
    shape.grid([[(x + r * f * math.cos(a), y + up, z + r * f * math.sin(a)) for a, f in zip(turn, ribs)] for r, up in gate.spline(np.array(profile) * size, 0.03 * size)], DRESSED)


#: One order of the portal from its inner edge outwards: a roll at the corner, a hollow for the shaft, and a sharp edge.
ORDER = [(0.0, -0.13), (0.0, -0.07), (0.012, -0.03), (0.04, -0.006), (0.075, -0.01), (0.1, -0.035), (0.108, -0.07), (0.13, -0.12), (0.17, -0.145), (0.22, -0.15), (0.28, -0.13), (0.315, -0.08), (0.325, -0.03), (0.325, 0.0), (0.36, 0.0)]


def portal(shape):
    """Four orders of shafts and rolls that lead inwards to the doors, in a square frame under a cornice. `gate.py` carves what lies between."""
    a, spring, apex = PORTAL['a'], PORTAL['spring'], PORTAL['apex']
    step, deep, outer = 0.36, 0.32, 1.44
    grow = lambda e: pointed(a + e, spring, apex + e * 1.18, 0.0, 22)
    orders = [(0.0, -1.42)]
    for k in range(4):
        orders += [(k * step + e, -1.4 + (k + 1) * deep + d) for e, d in ORDER]
    shape.sweep(FRONT, grow(0), orders + [(outer, 0.0), (outer + 0.02, 0.05), (outer + 0.07, 0.09), (outer + 0.12, 0.09), (outer + 0.15, 0.04), (outer + 0.17, -0.02)], DRESSED)
    roll = [(0.075 * math.cos(t), 0.075 * math.sin(t)) for t in np.linspace(-0.6, math.pi + 0.6, 9)]
    for k in range(4):
        e, d = k * step + 0.25, 1.4 - (k + 1) * deep - 0.10
        arch = pointed(a + e, spring, apex + e * 1.18, None, 22)
        shape.sweep(FRONT, arch, [(out, up - d) for out, up in roll], DRESSED)
        for side in (-1, 1):
            shaft(shape, side * (a + e), FRONT.o[2] - d, 0.075, 0.0, spring + 0.06, 14, (1.9,), True)
        if k % 2 == 0 and not shape.rough:
            # Flowers in every other hollow, all the way up.
            line = pointed(a + k * step + 0.165, spring, apex + (k * step + 0.165) * 1.18, 0.6, 40)
            far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
            for s in np.linspace(0, far[-1], round(far[-1] / 0.34) + 1):
                if abs(s - far[-1] / 2) > 0.1:
                    bud(shape, FRONT.at([(np.interp(s, far, line[:, 0]), np.interp(s, far, line[:, 1]))], 1.4 - (k + 1) * deep + 0.13)[0], 0.075)
    left, right, top = -4.62, 4.62, 9.5
    hood = [(0.0, 0.0), (0.0, 0.07), (-0.03, 0.10), (-0.05, 0.16), (-0.11, 0.19), (-0.16, 0.17), (-0.18, 0.10), (-0.20, 0.0)]
    shape.sweep(FRONT, [(left, 4.32), (left, top), (0, top), (right, top), (right, 4.32)], hood, DRESSED)
    for side in (-1, 1):
        finial(shape, side * 4.71, 4.05, FRONT.o[2] + 0.09, 0.28)
    shape.sweep(FRONT, [(-4.72, 10.9), (0, 10.9), (4.72, 10.9)], [(0, 0), (0.0, 0.06), (0.05, 0.08), (0.08, 0.18), (0.14, 0.26), (0.20, 0.27), (0.23, 0.22), (0.30, 0.20), (0.30, 0.0)], DRESSED)
    crockets(shape, FRONT, (-4.72, 11.27), (4.72, 11.27), 18, 0.12)


def bud(shape, place, size):
    """A flower of four petals around a berry, for the hollows of an arch."""
    for turn in np.radians((45, 135, 225, 315)):
        out, along = np.array((math.cos(turn), math.sin(turn), 0)), np.array((-math.sin(turn), math.cos(turn), 0))
        rows = []
        for s in np.linspace(0, 1, 7):
            middle = place + out * size * (0.2 + s) + (0, 0, size * (0.55 + 0.35 * math.sin(math.pi * s)))
            w = size * (0.22 + 0.50 * math.sin(math.pi * min(s * 0.85 + 0.12, 1)))
            rows.append([middle - along * w - (0, 0, size * 0.3), middle - along * w * 0.5 + (0, 0, size * 0.08), middle - (0, 0, size * 0.08), middle + along * w * 0.5 + (0, 0, size * 0.08), middle + along * w - (0, 0, size * 0.3)])
        shape.grid(rows, DRESSED)
    t = np.linspace(0, math.tau, 13)
    shape.grid([[place + size * np.array((0.38 * math.cos(p) * math.cos(a), 0.38 * math.cos(p) * math.sin(a), 0.62 + 0.38 * math.sin(p))) for a in t] for p in np.linspace(0, math.pi / 2, 5)], DRESSED)


def rose(shape):
    """The rose window over the doors, lit from inside."""
    x, y, r = ROSE
    # Clockwise, so that the moulding lies outside.
    circle = ring(r, 64, x, y)[::-1]
    closed = np.concatenate([circle, circle[:1]])
    shape.sweep(FRONT, closed, [(0, -0.8), (0, -0.46), (0.05, -0.44), (0.07, -0.40), (0.05, -0.36), (0.18, -0.2), (0.22, -0.2), (0.27, -0.16), (0.28, -0.1), (0.34, 0.0), (0.36, 0.07), (0.42, 0.09), (0.47, 0.05), (0.48, 0.0)], DRESSED, closed=True)
    shape.plate(FRONT, ring(r + 0.02, 48, x, y), material=LIT, d=0.68)
    front = 0.48
    for k in range(8):
        t = (k + 0.5) * math.tau / 8
        way, side = np.array((math.cos(t), math.sin(t))), np.array((-math.sin(t), math.cos(t)))
        middle = np.array((x, y)) + way * (r - 0.36)
        petal = ring(0.36, 24, *middle)
        shape.sweep(FRONT, np.concatenate([petal, petal[:1]]), bar(0.075, 0.2, front), DRESSED, closed=True)
        shape.sweep(FRONT, foils(5, 0.33, 0.16, math.degrees(t), 5) + middle, bar(0.035, 0.14, front + 0.04), DRESSED, closed=True)
        t += math.tau / 16
        way = np.array((math.cos(t), math.sin(t)))
        shape.sweep(FRONT, [np.array((x, y)) + way * 0.34, np.array((x, y)) + way * (r - 0.2)], bar(0.07, 0.2, front + 0.01), DRESSED)
    hub = ring(0.34, 24, x, y)
    shape.sweep(FRONT, np.concatenate([hub, hub[:1]]), bar(0.08, 0.2, front), DRESSED, closed=True)
    shape.sweep(FRONT, foils(6, 0.31, 0.16, 90, 5) + (x, y), bar(0.035, 0.14, front + 0.04), DRESSED, closed=True)


def slit(shape, frame, y, tall, wide=0.17):
    """A narrow window with light behind it."""
    hole = pointed(wide, y + tall, y + tall + wide * 1.7, y, 6)
    shape.sweep(frame, hole, [(0, -0.3), (0, 0.0), (0.05, 0.05), (0.10, 0.05), (0.12, 0.0)], DRESSED)
    shape.plate(frame, hole, material=LIT, d=0.28)


def front(shape):
    portal(shape)
    rose(shape)
    x, y, r = ROSE
    arch = pointed(PORTAL['a'] + 1.44, PORTAL['spring'], PORTAL['apex'] + 1.44 * 1.18, -0.01, 22)
    holes = [arch, ring(r + 0.46, 48, x, y)]
    niches = []
    for side in (-1, 1):
        arcade(shape, FRONT, side * 4.46 - 0.5, side * 4.46 + 0.5, 2, 0.9, 3.0, 3.75, niches)
    if not shape.rough:
        # Openings for the carving that `scene.py` puts here.
        left, low, right, high = gate.CORNER
        line = pointed(PORTAL['a'] + 1.61, PORTAL['spring'], PORTAL['apex'] + 1.44 * 1.18 + 0.17, None, 40)
        line = line[(line[:, 0] > left) & (line[:, 1] > low)]
        place = np.concatenate([line, [(right, low), (right, high), (left, high)]])
        holes += [place, place * (-1, 1)]
        left, low, right, high = gate.ROW
        holes.append([(left, low), (right, low), (right, high), (left, high)])
    shape.plate(FRONT, [(-6.9, -4), (-6.9, 12.2), (0, 19.0), (6.9, 12.2), (6.9, -4)], holes + niches, STONE)
    for a, b in ((-6.9, -3.66), (3.66, 6.9)):
        band(shape, FRONT, a, b, 0.0, 0.5, 0.14)
    shape.sweep(FRONT, [(-6.95, 12.1), (0, 18.98), (6.95, 12.1)], [(-0.05, 0.0), (0.0, 0.14), (0.10, 0.22), (0.22, 0.22), (0.30, 0.12), (0.30, -0.6)], DRESSED)
    for side in (-1, 1):
        crockets(shape, FRONT, (side * 6.75, 12.75), (side * 0.35, 19.1), 10, 0.16)
        # Buttresses in two stages, with a pinnacle.
        for low, high, deep in ((-4, 5.2, 0.85), (5.75, 9.4, 0.5)):
            shape.box((side * 5.0, low, 1.4), (side * 6.0, high, 1.4 + deep), DRESSED)
            rows = [[(side * 4.94, high, 1.4 + deep + 0.07), (side * 6.06, high, 1.4 + deep + 0.07)], [(side * 4.94, high + 0.12, 1.4 + deep + 0.07), (side * 6.06, high + 0.12, 1.4 + deep + 0.07)], [(side * 5.0, high + 0.62, 1.4 + deep - 0.36), (side * 6.0, high + 0.62, 1.4 + deep - 0.36)]]
            shape.grid(rows, DRESSED)
        shape.lathe(side * 5.5, 1.62, [(0.42, 9.9), (0.42, 11.2), (0.52, 11.3), (0.52, 11.45), (0.36, 11.5), (0.06, 14.0)], DRESSED, 4, math.pi / 4)
        finial(shape, side * 5.5, 13.9, 1.62, 0.6)
    finial(shape, 0, 19.3, 1.4, 1.5)


def stairs(shape):
    """The landing in front of the doors, and the steps that lead down to the court."""
    shape.plate(Frame((0, 0, 0), (1, 0, 0), (0, 0, -1), (0, -1, 0)), [(-WIDE, -LANDING - 0.02), (0, -LANDING - 0.02), (WIDE, -LANDING - 0.02), (WIDE, 0), (0, 0), (-WIDE, 0)], material=FLAGS)
    x = np.linspace(-WIDE, WIDE, 3)
    for k in range(STEPS):
        z, y = LANDING + TREAD * k, -RISER * k
        # The nosing overhangs a little and is worn.
        line = [(y, z - 0.35 if k == 0 else z - TREAD), (y, z - 0.03), (y - 0.012, z), (y - 0.05, z + 0.012), (y - 0.065, z - 0.02), (y - RISER, z - 0.02)]
        lengths = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        rows = [np.stack([x, np.full(3, h), np.full(3, d)], 1) for h, d in line[1:]]
        shape.grid(rows, FLAGS, np.stack(np.broadcast_arrays(x[None] + 0.77 * k, lengths[1:, None] + 0.61 * k), -1).reshape(-1, 2))
        if k:
            shape.grid([[(-WIDE, y, z - TREAD - 0.02), (WIDE, y, z - TREAD - 0.02)], [(-WIDE, y, z - 0.03), (WIDE, y, z - 0.03)]], FLAGS, [(-WIDE + 1.3 * k, 0.4 * k), (WIDE + 1.3 * k, 0.4 * k), (-WIDE + 1.3 * k, 0.4 * k + 0.35), (WIDE + 1.3 * k, 0.4 * k + 0.35)])


def rail(shape):
    """The right side of the stairs: a low wall with lanterns that light the steps."""
    top = lambda z: -max(z - LANDING, 0) / TREAD * RISER + 0.62
    line = [(z, top(z)) for z in (2.3, LANDING, LANDING + TREAD * STEPS + 0.4)]
    for x in (WIDE - 0.02, WIDE + 0.36):
        shape.plate(Frame((x, 0, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0)), [*line, (LANDING + TREAD * STEPS + 0.4, -4.4), (2.3, -4.4)], material=STONE)
    shape.grid([[(x, y + up, z) for z, y in line] for x, up in ((WIDE - 0.08, -0.06), (WIDE - 0.08, 0.04), (WIDE, 0.10), (WIDE + 0.34, 0.10), (WIDE + 0.42, 0.04), (WIDE + 0.42, -0.06))], DRESSED)


#: The lanterns on the right side of the steps. The left side mirrors them.
LANTERNS = [(2.15, -RISER * k, LANDING + TREAD * (k - 0.55)) for k in (1, 4, 7, 10, 13)]


def lanterns(shape):
    for x, y, z in LANTERNS:
        shape.lathe(x, z, [(0.17, y), (0.17, y + 0.03), (0.15, y + 0.05), (0, y + 0.05)], IRON, 6)
        for k in range(6):
            a, b = (np.array((x + 0.14 * math.cos(t), y, z + 0.14 * math.sin(t))) for t in (k * math.tau / 6, (k + 1) * math.tau / 6))
            shape.tube([a, a + (0, 0.44, 0)], 0.010, IRON, 5)
            shape.tube([a + (0, 0.30, 0), (a + b) / 2 + (0, 0.42, 0), b + (0, 0.30, 0)], 0.007, IRON, 4)
        shape.lathe(x, z, [(0.19, y + 0.43), (0.18, y + 0.46), (0.07, y + 0.59), (0.05, y + 0.61), (0.05, y + 0.66), (0, y + 0.67)], IRON, 6)
        shape.tube([(x - 0.07, y + 0.66, z), (x - 0.05, y + 0.76, z), (x, y + 0.80, z), (x + 0.05, y + 0.76, z), (x + 0.07, y + 0.66, z)], 0.008, IRON, 5)
        burn(x, y + 0.08, z, 0.22, 16.0)


#: Where a truss stands, from the far end to the near one, so that they can be drawn one over the other.
TRUSSES = [CORNERS[-1][1]] + [-BAY * k for k in range(6, 0, -1)]


def torches(half):
    for k in range(1, 7):
        torch(half, R - 0.55, 3.75, -BAY * k, (-0.4, 0), 42)
    for x, z in CORNERS[4:]:
        inward = np.array((0 - x, CENTRE - z)) / math.hypot(x, CENTRE - z)
        torch(half, x + inward[0] * 0.38, 3.75, z + inward[1] * 0.38, inward * 0.4, 42)


#: Half the width of the floor that shows between the tables. The floor beyond takes the colour of its edge.
AISLE = 3.2


def floor(shape):
    for a, b in ((-7, -AISLE), (-AISLE, AISLE), (AISLE, 7)):
        shape.plate(Frame((0, 0, 0), (1, 0, 0), (0, 0, -1), (0, -1, 0)), [(a, 0), (b, 0), (b, 32.4), (a, 32.4)], material=FLAGS)


def build():
    """All parts of the hall by name. Also fills `flames`."""
    flames.clear()
    out = {}
    for name, make in (('right', nave), ('choir', choir), ('floor', floor), ('steps', steps), ('dais', dais), ('high table', high_table), ('chairs', chairs), ('plinth', plinth)):
        out[name] = Shape()
        make(out[name])
    out['left'] = out['right'].mirrored(GLASS)
    out['torches'] = both(torches)
    out['bowls'] = both(lambda half: fire_bowl(half, 4.4, -41.6, DAIS))
    for k, near in enumerate(TABLES):
        out['table %d' % k] = both(lambda half: table(half, near))
    both(ledge_candles)
    for k, z in enumerate(TRUSSES):
        out['truss %d' % k] = both(lambda half: truss(half, z))
    out['ribs'] = Shape()
    ribs(out['ribs'])
    for name, make in (('front', front), ('stairs', stairs)):
        out[name] = Shape()
        make(out[name])
    out['rails'] = both(rail)
    out['lanterns'] = both(lanterns)
    out['baskets'] = both(lambda half: fire_bowl(half, 3.6, 3.0, 0.0, 1.95, 0.5, 130.0))
    for x, y, z, tall in floating():
        burn(x, y, z, 0.05, 0.0, tall, 0.026)
    return out
