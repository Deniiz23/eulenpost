"""The doors of the hall, carved: how high their boards, mouldings, foliage and iron stand, and how the wood has aged.

Lengths are centimetres. A leaf is drawn from the edge where the two doors meet (0) outwards to its hinge. The left leaf mirrors the right one, but every beast has a shield of its own.
"""
import numpy as np
from PIL import Image

from beasts import beast
from carving import Clay, Relief, berries, blur, flower, lobed_leaf, lock, rowan_leaf, smooth, spline, vine_leaf

#: The doorway in metres: half its width, where its arch begins and where it ends.
PORTAL = dict(a=2.2, spring=4.0, apex=7.6)
WIDE, SPRING, APEX = (100 * PORTAL[key] for key in ('a', 'spring', 'apex'))
#: The arch of the doorway is part of a circle. Its centre lies this far behind the edge where the doors meet.
BEHIND = ((APEX - SPRING) ** 2 - WIDE ** 2) / (2 * WIDE)
#: Where the panels lie: from the middle outwards, and from below. The last ones end under the arch.
COLUMNS = (11, 104), (113, 206)
ROWS = (20, 110), (142, 346), (380, 482), (513, None)
#: The straps of iron between them.
BANDS = (117, 135), (354, 372), (489, 506)
#: How far the arch stays wood before the last panels begin.
RAIL = 12
GROUND = -6.6
#: Metres by which the faces of the uprights stand before the sill, and how thick the leaves are.
FACE, THICK = 0.13, 0.14
#: What stands on the shields, from the middle outwards.
BEASTS = {'other door': ('badger', 'eagle'), 'door': ('lion', 'snake')}


def moulding(*parts):
    """The profile of a frame, from its edge inwards. Every part has a kind, a width and how far it goes down."""
    d, h = [0.0], [0.0]
    for kind, wide, drop in parts:
        t = np.linspace(0, 1, 13)[1:]
        way = {'line': t, 'round': 1 - np.sqrt(1 - t * t), 'hollow': np.sqrt(1 - (1 - t) ** 2), 'bead': -np.sqrt(np.maximum(1 - (2 * t - 1) ** 2, 0))}[kind]
        h.extend(h[-1] - drop * way)
        d.extend(d[-1] + wide * t)
    return np.array(d), np.array(h)


#: Few and broad steps, because fine lines look drawn from the distance of the camera.
FRAME = moulding(('line', 0.25, 0.5), ('line', 0.25, -0.5), ('bead', 2.0, 1.2), ('line', 0.2, 0.8), ('round', 1.7, 1.4), ('hollow', 2.0, 1.5), ('line', 0.7, 0.0), ('line', 0.2, 1.3), ('line', 1.5, 0.3))
#: The board with the carving stands up from the bottom of its frame.
EDGE = moulding(('round', 0.01, -1.9), ('line', 0.5, -0.2), ('bead', 1.3, 0.5), ('line', 0.1, 0.6), ('hollow', 0.6, 2.9))


def framed(r, inside):
    """Sinks a panel into the leaf and leaves a board with a raised rim in it. Returns how far every place lies within the board."""
    wide, deep = FRAME[0][-1], FRAME[1][-1]
    r.h = np.where(inside > 0, np.interp(inside, *FRAME), r.h)
    within = inside - wide
    r.h = np.where(within > 0, deep + np.interp(within, *EDGE), r.h)
    return within - EDGE[0][-1]


def arched(x, y, half, spring, rise):
    """How far inside a pointed arch a place lies."""
    behind = (rise ** 2 - half ** 2) / (2 * half)
    return np.where(y > spring, half + behind - np.hypot(np.abs(x) + behind, y - spring), half - np.abs(x))


def outline(r, points, reach):
    """How far inside a closed line places lie, for a window around it."""
    line = np.asarray(points, float)
    window = r.around(*(line.min(0) - reach), *(line.max(0) + reach))
    x, y = r.x[window][..., None], r.y[window][..., None]
    a, b = line, np.roll(line, -1, 0)
    way = b - a
    t = np.clip(((x - a[:, 0]) * way[:, 0] + (y - a[:, 1]) * way[:, 1]) / (way ** 2).sum(1), 0, 1)
    off = np.hypot(x - a[:, 0] - t * way[:, 0], y - a[:, 1] - t * way[:, 1]).min(-1)
    cross = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < a[:, 0] + (y - a[:, 1]) * way[:, 0] / np.where(way[:, 1] == 0, 1e-9, way[:, 1]))
    return window, np.where(cross.sum(-1) % 2 == 1, off, -off)


def ring(x, y, size, wide, phase, ups, base, lift=0.8):
    """A closed band that passes under its neighbours `ups` times."""
    a = np.linspace(0, 2 * np.pi, 49)
    return np.c_[x + size * np.cos(a), y + size * np.sin(a), np.full(49, wide), base + lift * np.sin(ups * a + phase)]


def circles(r, x, y):
    """Five interlaced rings with a flower in each."""
    for k, (dx, dy) in enumerate(((-17, 17), (17, 17), (17, -17), (-17, -17))):
        r.blade(ring(x + dx, y + dy, 14.8, 1.9, np.pi * (0.5 * k + 0.25), 4, GROUND + 1.4), 1.9, 'round')
        flower(r, x + dx, y + dy, 9.5, GROUND + 0.4, 4, 2.2, 45)
    r.blade(ring(x, y, 17.4, 1.9, 0, 8, GROUND + 1.6), 1.9, 'round')
    flower(r, x, y, 10.5, GROUND + 0.4, 6, 2.4)
    for turn in range(4):
        a = np.radians(90 * turn)
        vine_leaf(r, x + 24 * np.cos(a), y + 24 * np.sin(a), 90 * turn, 9.5, GROUND + 0.3, 1.6)
        a += np.pi / 4
        r.blade(lock(x + 42 * np.cos(a), y + 42 * np.sin(a), 45 + 90 * turn, 7, 2.2), 1.6, 'leaf', base=GROUND)


def grow(r, stem, leaves, draw, base, **more):
    """Leaves along a stem, each given as its place on it (0 to 1), its side, its size, and its angle to the stem in degrees."""
    line = spline(stem, 0.5)
    for t, side, size, lean in leaves:
        i = min(int(t * (len(line) - 1)), len(line) - 2)
        way = np.degrees(np.arctan2(*(line[min(i + 3, len(line) - 1)] - line[max(i - 3, 0)])[1::-1]))
        draw(r, line[i, 0], line[i, 1], way + side * lean, size, base, bend=-side * 0.4 * lean, **more)


def stems(r, x, y, *lines, base=GROUND + 0.9, lift=1.9):
    placed = [np.array(line, float) + (x, y, 0) for line in lines]
    for line in placed[::-1]:
        r.blade(np.c_[line, np.full(len(line), base)], lift, 'round')
    return placed


def oak_branch(r, x, y):
    """An oak branch that grows from below, with acorns."""
    main, left, right = stems(r, x, y, ((-24, -36, 2.3), (-10, -24, 2.1), (4, -10, 1.9), (10, 6, 1.6), (4, 18, 1.3), (-6, 25, 0.8)), ((-12, -25, 1.6), (-24, -14, 1.3), (-28, 2, 1.0), (-24, 14, 0.7)), ((6, -6, 1.5), (18, -14, 1.2), (28, -12, 0.9)))
    grow(r, left, ((0.45, 1, 17, 60), (0.55, -1, 22, 50), (0.98, 1, 24, 10)), lobed_leaf, GROUND + 0.4, lift=2.2)
    grow(r, right, ((0.4, -1, 24, 60), (0.55, 1, 19, 65), (0.98, 1, 16, 30)), lobed_leaf, GROUND + 0.5, lift=2.2)
    grow(r, main, ((0.12, -1, 24, 45), (0.42, 1, 23, 60), (0.60, -1, 27, 50), (0.76, 1, 24, 55), (0.88, -1, 24, 60), (0.99, 1, 19, 0)), lobed_leaf, GROUND + 0.6, lift=2.4)
    for dx, dy, heading in ((-24, -20, 215), (15, 22, 60), (24, -24, -50), (-6, 4, 150)):
        out = np.array((np.cos(np.radians(heading)), np.sin(np.radians(heading))))
        place = np.array((x + dx, y + dy))
        r.blade(np.array([(*(place + out * t), w, GROUND + 1.0) for t, w in ((1, 2.8), (4.5, 3.4), (8.6, 2.6), (11, 0.3))]), 3.2, 'round')
        r.bead(*(place + out), 3.9, GROUND + 1.2)


def vine(r, x, y):
    """One stem winding upwards, with grapes in its bends."""
    main, left, right = stems(r, x, y, ((16, -42, 2.4), (2, -32, 2.3), (-13, -20, 2.1), (-12, -3, 2.0), (6, 7, 1.8), (15, 21, 1.5), (4, 33, 1.2), (-12, 34, 0.9)), ((-13, -12, 1.4), (-24, -6, 1.1), (-29, -13, 0.8), (-24, -19, 0.6)), ((9, 9, 1.4), (22, 5, 1.1), (28, 12, 0.8), (23, 17, 0.6)))
    grow(r, left, ((0.5, -1, 19, 70),), vine_leaf, GROUND + 0.3, lift=2.2)
    grow(r, right, ((0.55, -1, 19, 80),), vine_leaf, GROUND + 0.3, lift=2.2)
    grow(r, main, ((0.03, -1, 22, 60), (0.17, 1, 24, 70), (0.36, 1, 24, 60), (0.52, 1, 20, 75), (0.70, -1, 23, 60), (0.80, 1, 22, 80), (0.99, 1, 24, 20)), vine_leaf, GROUND + 0.5, lift=2.4)
    for dx, dy, rows in ((3, -9, 4), (-2, 27, 4), (-26, -25, 3), (28, -9, 4), (-27, 14, 3)):
        berries(r, x + dx, y + dy, 2.7, GROUND + 0.8, rows)


def scroll(r, x, y):
    """One stem of acanthus that rolls up at both ends."""
    t = np.linspace(0, 1, 30)
    turn, far = np.radians(-57 + 440 * t), 24 - 17 * t ** 0.8
    half = np.c_[-13 + far * np.cos(turn), 20 + far * np.sin(turn), 2.5 - 1.5 * t]
    for side in (1, -1):
        line = half * (side, side, 1) + (x, y, 0)
        r.blade(np.c_[line, np.full(30, GROUND + 1.0)], 2.2, 'round')
        grow(r, line, ((0.66, -1, 13, 55), (0.52, -1, 17, 50), (0.40, -1, 20, 50), (0.28, -1, 22, 48), (0.17, -1, 23, 45), (0.06, -1, 22, 48), (0.10, 1, 17, 45), (0.30, 1, 13, 45)), lobed_leaf, GROUND + 0.4, lift=2.5, lobes=4, wide=0.36, sharp=1.0)
        flower(r, x - side * 13, y + side * 20, 8.5, GROUND + 1.2, 6, 2.4)


def owl(onto, left, foot, size=1.4):
    """An owl that sits in the tree above the beasts and faces the viewer."""
    r = Relief(40, 48, onto.step / size, (0, 18))
    r.h[:] = GROUND
    x = y = 0
    c = Clay()
    c.add((x, y + 3, 0, 5), (x, y + 10, 1, 8), (x, y + 19, 1, 7.6), (x, y + 25, 2, 7.4), blend=5)
    c.add((x - 6, y + 28, 2, 2.6), (x - 7.4, y + 33.5, 1, 0.8), blend=3)
    c.add((x + 6, y + 28, 2, 2.6), (x + 7.4, y + 33.5, 1, 0.8), blend=3)
    r.body(c, flat=0.42, floor=2.0, sole=-7.0, base=GROUND)
    for row in range(5):
        for k in range(-2, 3):
            r.blade(lock(x + (k + 0.5 * (row % 2)) * 3.0, y + 4 + row * 3.1, -90, 5.4, 1.7), 0.8, 'ridge', above=0.1 * row)
    for side in (-1, 1):
        for k in range(4):
            r.blade(lock(x + side * (7.4 - 0.7 * k), y + 20 - 3.2 * k, -90 + side * (10 + 3 * k), 19 - 1.5 * k, 2.4, -side * 14, -side * 10), 1.3, 'leaf', above=1.0 - 0.15 * k)
        for a in np.radians(np.arange(0, 360, 40)):
            r.blade(lock(x + side * 3.7 + 1.6 * np.cos(a), y + 25.4 + 1.6 * np.sin(a), np.degrees(a), 3.4, 1.1), 0.7, 'ridge', above=0.2)
        r.bead(x + side * 3.7, y + 25.4, 1.9, r.h[r.around(x + side * 3.7 - 0.2, y + 25, x + side * 3.7 + 0.2, y + 25.8)].max() - 0.4)
        r.cut(((x + side * 3.5, y + 25.4, 0.8), (x + side * 3.9, y + 25.4, 0.8)), 2.0)
        for k in (-1, 0, 1):
            r.blade(((x + side * 3.6 + k * 1.5, y + 2.6, 0.9), (x + side * 3.6 + k * 1.7, y - 1.4, 0.9), (x + side * 3.6 + k * 1.7, y - 3.4, 0.2)), 1.6, 'round', base=GROUND + 3.2)
    r.blade(((x, y + 25, 1.3), (x, y + 22.6, 1.0), (x, y + 20.8, 0.1)), 1.7, 'ridge', above=0.6)
    row = round(float(onto.y[0, 0] - foot) / onto.step - 42 * size / onto.step)
    column = round(float(left - onto.x[0, 0]) / onto.step - 20 * size / onto.step)
    there = np.s_[row:row + r.h.shape[0], column:column + r.h.shape[1]]
    onto.h[there] = np.maximum(onto.h[there], GROUND + (r.h - GROUND) * size)


def tree(r, x, low):
    """A rowan with berries. In its crown sits the owl, under the moon."""
    trunk, left, right, _, down = stems(r, x, low, ((-3, -2, 4.4), (2, 14, 3.4), (-3, 32, 2.8), (1, 50, 2.4)), ((-1, 26, 2.2), (-14, 40, 1.8), (-25, 60, 1.4), (-22, 84, 1.0), (-26, 104, 0.6)),
                                         ((0, 36, 2.2), (15, 50, 1.8), (26, 74, 1.4), (22, 100, 1.0), (25, 124, 0.6)), ((-24, 62, 1.6), (-8, 66, 2.0), (10, 65, 2.0), (25, 70, 1.6)), ((1, 10, 2.0), (16, 18, 1.5), (27, 34, 0.9)))
    for line, leaves in ((down, ((0.45, -1, 21, 60), (0.60, 1, 20, 50), (0.99, 1, 22, 0))), (left, ((0.24, 1, 24, 60), (0.52, 1, 20, 65), (0.72, -1, 22, 50), (0.80, 1, 16, 55), (0.99, -1, 24, 0))),
                         (right, ((0.44, 1, 17, 60), (0.66, 1, 17, 50), (0.74, -1, 24, 50), (0.99, 1, 24, 0))), (trunk, ((0.10, 1, 26, 55),))):
        grow(r, line, leaves, rowan_leaf, GROUND + 0.4, lift=2.2)
    for dx, dy in ((-27, 27), (13, 38), (-13, 50), (27, 54), (-27, 112), (27, 90)):
        for ax, ay in ((0, 0), (4.4, 1.2), (-4.4, 1.0), (2.2, 4.6), (-2.2, 4.6), (2.2, -3.4), (-2.2, -3.4)):
            r.bead(x + dx + ax, low + dy + ay, 2.4, GROUND + 1.2)
    owl(r, x, low + 67)
    # A crescent moon and stars.
    window = r.around(x - 26, low + 122, x + 16, low + 156)
    px, py = r.x[window] - x + 8, r.y[window] - low - 139
    inside = np.minimum(12.5 - np.hypot(px, py), np.hypot(px - 6.0, py - 2.0) - 10.0)
    r.h[window] = np.where(inside > 0, np.maximum(r.h[window], GROUND + 1.0 + 1.6 * np.sqrt(np.clip(inside / 2.6, 0, 1))), r.h[window])
    for dx, dy, size in ((14, 135, 5.5), (5, 156, 4.4), (-20, 163, 5), (-14, 184, 4)):
        star(r, x + dx, low + dy, size)


def star(r, x, y, size):
    for k in range(8):
        r.blade(lock(x, y, 45 * k, size * (1 if k % 2 == 0 else 0.6), size * 0.24), 1.7, 'ridge', base=GROUND + 0.8)


def spray(r, x, low):
    """The foliage beside the tree, under the slope of the arch."""
    main, side = stems(r, x, low, ((-22, -2, 2.6), (-20, 22, 2.2), (-26, 48, 1.8), (-24, 76, 1.3), (-28, 104, 0.8)), ((-20, 16, 1.8), (-4, 26, 1.5), (8, 20, 1.1), (18, 10, 0.7)))
    grow(r, side, ((0.35, 1, 22, 55), (0.55, -1, 17, 60), (0.72, 1, 18, 60), (0.99, 1, 17, 0)), lobed_leaf, GROUND + 0.5, lift=2.3)
    grow(r, main, ((0.14, 1, 15, 60), (0.42, -1, 25, 60), (0.5, 1, 12, 50), (0.62, -1, 20, 55), (0.74, 1, 12, 50), (0.84, -1, 15, 45), (0.99, -1, 14, 0)), lobed_leaf, GROUND + 0.5, lift=2.3)
    for dx, dy in ((-6, 6), (2, 40), (-13, 62)):
        for ax, ay in ((0, 0), (4.4, 1.2), (-4.4, 1.0), (2.2, 4.6), (-2.2, 4.6), (2.2, -3.4), (-2.2, -3.4)):
            r.bead(x + dx + ax, low + dy + ay, 2.4, GROUND + 1.2)


def niches(r, left, right, low, high):
    """A row of four small pointed arches on slender shafts."""
    bay = (right - left) / 4
    for k in range(4):
        x = left + bay * (k + 0.5)
        window = r.around(x - bay / 2, low, x + bay / 2, high)
        px, py = r.x[window] - x, r.y[window]
        inside = arched(px, py, bay / 2 - 1.7, high - 14, 10.5)
        flat = GROUND + 3.4
        deep = flat - 4.6 * np.sqrt(np.clip(1 - (px / (bay / 2 - 1.7)) ** 2, 0, 1)) * smooth(0, 0.8, inside) - 0.8 * smooth(0, 0.3, inside)
        roll = flat + 0.9 * np.sqrt(np.clip(1 - ((inside + 0.9) / 0.9) ** 2, 0, 1))
        r.h[window] = np.where(py < low + 3, flat + 0.4, np.where(inside > 0, deep, roll))
    for k in range(1, 4):
        r.bead(left + bay * k, high - 4.8, 1.8, flat)
    for k in range(5):
        x = left + bay * k
        for y, size in ((low + 3.6, 1.9), (high - 14, 2.0)):
            r.blade(((x - size, y, 0.8, GROUND + 3.4), (x + size, y, 0.8, GROUND + 3.4)), 1.3, 'round')


SHIELD = ((0, 43), (9, 40.6), (22, 40.4), (30, 42.6), (35, 45), (34.2, 30), (34.4, 8), (33, -8), (27, -23), (16, -36), (6, -42), (0, -46.5))


def within(a, mask, size):
    """Blurs a beast without mixing in what lies around it."""
    return blur(a * mask, size) / np.maximum(blur(mask, size), 0.02)


def cuts(height, mask):
    """The tone of a beast: dark in its cuts, bright on its ridges. Fine and coarse cuts are equally strong, so that it can be read from afar."""
    deep = height - within(height, mask, 5)
    return mask * np.clip(deep / (np.sqrt(within(deep ** 2, mask, 12)) + 0.008), -2.5, 1)


def shield(r, x, y, name, base=GROUND + 2.6):
    right = np.concatenate([spline(SHIELD[:5], 1.5), spline(SHIELD[4:], 1.5)[1:]])
    line = np.concatenate([right, right[-2:0:-1] * (-1, 1)]) + (x, y)
    window, inside = outline(r, line, 4)
    px, py = r.x[window] - x, r.y[window] - y
    # The shield bulges in the middle.
    ground = base + 1.5 * np.sqrt(np.clip(1 - (px / 40) ** 2, 0, 1))
    rim = ground + np.interp(inside, *moulding(('round', 0.01, -1.2), ('line', 0.5, -0.2), ('bead', 1.4, 0.6), ('line', 0.2, 1.4)))
    r.h[window] = np.where(inside > 0, np.maximum(rim, r.h[window] - 99), r.h[window])
    # Mirrored, so that all of them look to where the doors meet.
    height, mask = (a[:, ::-1] for a in beast(name, 768))
    tall, wide = 82.0, 82.0 * height.shape[1] / height.shape[0]
    u, v = (px / wide + 0.5) * height.shape[1] - 0.5, (0.5 - (py + 0.6) / tall) * height.shape[0] - 0.5
    look = lambda a: sampled(a, u, v)
    there = look(mask)
    r.shield[window] = np.where(inside > 0.8, 1 + sum(BEASTS.values(), ()).index(name), r.shield[window])
    if name == 'badger':
        r.shield[window] = np.where(look(height) > 0.89, 5, r.shield[window])
    body = ground + 0.9 + 5.4 * look(height)
    r.h[window] = np.where(there > 0.5, np.maximum(r.h[window], body), r.h[window])
    r.gilt[window] = np.maximum(r.gilt[window], there)
    r.tone[window] += 0.8 * look(cuts(height, mask))


def sampled(a, u, v):
    """Samples a picture between its points, with 0 outside of it."""
    a = np.pad(a.astype(np.float32), 1)
    u, v = np.clip(u + 1, 0, a.shape[1] - 1.001), np.clip(v + 1, 0, a.shape[0] - 1.001)
    i, j = v.astype(int), u.astype(int)
    fu, fv = u - j, v - i
    return (a[i, j] * (1 - fu) + a[i, j + 1] * fu) * (1 - fv) + (a[i + 1, j] * (1 - fu) + a[i + 1, j + 1] * fu) * fv


def tablet(r, left, right, low, high, name):
    """The board of a beast: its shield under a pointed arch, foliage around it, niches below."""
    x, half = (left + right) / 2, (right - left) / 2
    ledge = low + 42
    niches(r, left, right, low, ledge - 1.6)
    for y, wide in ((ledge, 1.5), (ledge + 2.6, 0.8)):
        r.blade(((left - 1, y, wide, GROUND + 3.2), (right + 1, y, wide, GROUND + 3.2)), 1.4, 'round')
    middle = ledge + 52.5
    spring = middle + 34
    window = r.around(left, ledge + 3.4, right, high)
    inside = arched(r.x[window] - x, r.y[window], half - 0.6, spring, high - spring - 1.2)
    r.h[window] = np.where(inside < 0, GROUND + 1.0, r.h[window])
    below = r.around(left, low, right, ledge + 3.4)
    kept = r.h[below].copy()
    # Leaves in the corners above the arch, behind the shield and over it.
    for side in (-1, 1):
        for dx, dy, heading, size in ((33, -7, 215, 19), (33.5, -20, 262, 17), (22, -5, 190, 15)):
            vine_leaf(r, x + side * dx, high + dy, 90 + side * (heading - 90) if side > 0 else 180 - heading, size, GROUND + 1.2, 1.9)
        flower(r, x + side * 31, high - 6.5, 6.6, GROUND + 1.4, 5, 2.0)
        for dy, heading, size in ((-51, 200, 22), (-40, 190, 21), (-30, 172, 18)):
            vine_leaf(r, x + side * 13 if dy < -45 else x + side * 22, middle + dy, heading if side < 0 else 180 - heading, size, GROUND + 0.4, 2.0)
    # A palmette above the shield.
    for turn, size, base in ((64, 40, 0.2), (31, 50, 0.7), (0, 58, 1.2)):
        for side in (-1, 1)[turn == 0:]:
            lobed_leaf(r, x + side * turn * 0.09, middle + 28, 90 - side * turn, size, GROUND + base, 2.9, bend=side * (0.45 * turn), wide=0.21, lobes=6, sharp=0.35)
    # The foliage must not cover the niches.
    r.h[below] = kept
    # The arch itself, two rolls and a hollow.
    band = np.interp(-np.abs(inside), *((-3.2, -2.9, -2.0, -1.2, -0.4, 0.0), (0, 1.0, 1.9, 1.3, 2.3, 2.5)))
    r.h[window] = np.where((np.abs(inside) < 2.9) & (GROUND + 2.2 + band > r.h[window]), GROUND + 2.2 + band, r.h[window])
    shield(r, x, middle, name)


def board(column):
    """The place of a beast's board on the leaf, in metres: left, right, low, high. Its edge runs along the bottom of the frame."""
    (left, right), (low, high), inset = COLUMNS[column], ROWS[1], FRAME[0][-1] - 0.8
    return (left + inset) / 100, (right - inset) / 100, (low + inset) / 100, (high - inset) / 100


def leaf(name, step=0.25):
    """One leaf, drawn as the right one. `wood` is False beyond the arch."""
    r = Relief(WIDE, APEX, step, (WIDE / 2, APEX / 2))
    r.gilt, r.iron, r.shield = (np.zeros_like(r.h) for _ in range(3))
    x, y = r.x, r.y
    arch = np.where(y > SPRING, WIDE + BEHIND - np.hypot(x + BEHIND, y - SPRING), WIDE - x)
    r.wood = arch > 0
    boards = []
    for column, (left, right) in enumerate(COLUMNS):
        for row, (low, high) in enumerate(ROWS):
            inside = np.minimum(np.minimum(x - left, right - x), y - low)
            inside = np.minimum(inside, high - y) if high else np.minimum(inside, arch - RAIL)
            within = framed(r, inside)
            boards.append((column, row, within))
    margin = FRAME[0][-1] + EDGE[0][-1]
    plain, field = r.h.copy(), np.max([within for *_, within in boards], 0)
    for column, row, within in boards:
        left, right = COLUMNS[column]
        low, high = ROWS[row]
        middle = (left + right) / 2
        if row == 1:
            tablet(r, left + margin, right - margin, low + margin, high - margin, BEASTS[name][column])
        elif row < 3:
            {(0, 0): circles, (0, 1): oak_branch, (2, 0): vine, (2, 1): scroll}[row, column](r, middle, (low + high) / 2)
        else:
            (tree, spray)[column](r, middle, low + margin)
    # Foliage that reaches beyond its panel is cut off.
    r.h = np.where(field > 0, r.h, plain)
    joinery(r, arch)
    iron(r)
    r.colour = aged(r)
    return r


def joinery(r, arch):
    """The frame of the leaf: a rope moulding where the doors meet, a row of pearls under the arch, oak pegs."""
    x, y = r.x, r.y
    u = (x - 4.4) / 2.7
    twist = np.abs(np.modf((y + 3.4 * u) / 7.0 + 200)[0] - 0.5) * 2
    rope = 2.2 * np.sqrt(np.clip(1 - u * u, 0, 1)) * (1 - 0.45 * twist ** 3)
    r.h = np.where(np.abs(u) < 1, np.maximum(r.h - 0.8, rope - 0.4), r.h)
    r.h = np.where(np.abs(np.abs(x - 4.4) - 3.2) < 0.5, r.h - 0.9, r.h)
    # A narrow gap between the two leaves.
    r.h = np.where(x < 0.5, -5.0, r.h)
    along = arch - 5.6
    r.h = np.where((y > ROWS[2][1] + 8) & (np.abs(along) < 2.4), r.h - 1.6 * np.sqrt(np.clip(1 - (along / 2.4) ** 2, 0, 1)), r.h)
    for a in np.arange(np.arccos(BEHIND / (WIDE + BEHIND)) - 0.016, 0.24, -0.0235):
        r.bead(-BEHIND + (WIDE + BEHIND - 5.6) * np.cos(a), SPRING + (WIDE + BEHIND - 5.6) * np.sin(a), 2.1, -1.5)
    middle = (COLUMNS[0][1] + COLUMNS[1][0]) / 2
    for low, high in ((0, ROWS[0][0]), (ROWS[0][1], ROWS[1][0]), (ROWS[1][1], ROWS[2][0]), (ROWS[2][1], ROWS[3][0])):
        for px, py in ((middle, low + 4), (middle, high - 4), (212.5, low + 4), (212.5, high - 4)):
            r.bead(px, py, 1.4, -0.7)
    # A cut along both sides of every upright.
    for px in (middle - 2.6, middle + 2.6, 211 - 3.4, 211 + 3.4):
        r.h = np.where((np.abs(x - px) < 0.5) & (y < ROWS[2][1]) & (arch > 4), r.h - 0.7 * (1 - np.abs(x - px) / 0.5), r.h)


def iron(r):
    """Three straps with square nails, and a door ring."""
    x, y = r.x, r.y
    rng = np.random.default_rng(4)
    for low, high in BANDS:
        half, middle = (high - low) / 2, (low + high) / 2
        across = half - np.abs(y - middle)
        inside = np.minimum(across, np.minimum(x - 0.9, WIDE - 4 - x))
        forged = (0.16 * dents(r, 4.2, rng) + 0.20 * dents(r, 13.0, rng)) * smooth(0.5, 2, inside)
        strap = np.interp(inside, (0, 0.05, 1.2), (0, 0.9, 1.9)) + forged
        r.h = np.where(inside > 0, strap, r.h)
        r.iron = np.where(inside > 0, 1.0, r.iron)
        for px in (15.5, 57.5, 108.5, 159.5, 204):
            # Each nail is turned by a few degrees.
            turn = np.radians(rng.normal(0, 4))
            u, v = x - px, y - middle
            d = np.maximum(np.abs(u * np.cos(turn) + v * np.sin(turn)), np.abs(v * np.cos(turn) - u * np.sin(turn))) / 4.3
            r.h = np.where(d < 1, 1.9 + 0.8 * smooth(1, 0.92, d) + 3.0 * np.maximum(1 - d, 0), r.h)
    window = r.around(0, 92, 40, 140)
    px, py = r.x[window] - 22.6, r.y[window]
    d = np.hypot(px, py - 126)
    boss = 2.4 + np.interp(d, (0, 3.0, 3.6, 4.4, 6.0, 7.2, 7.8), (3.4, 2.4, 0.6, 1.0, 1.4, 0.8, 0.0)) + 0.25 * np.cos(12 * np.arctan2(py - 126, px)) * smooth(4, 6, d)
    r.h[window] = np.where(d < 7.8, boss, r.h[window])
    d2 = np.abs(np.hypot(px, py - 113.5) - 12.2)
    hoop = 3.2 + 1.9 * np.sqrt(np.clip(1 - (d2 / 1.9) ** 2, 0, 1))
    r.h[window] = np.where((d2 < 1.9) & (hoop > r.h[window]), hoop, r.h[window])
    r.iron[window] = np.where((d < 7.8) | (d2 < 1.9), 1.0, r.iron[window])


def dents(r, size, rng):
    """Soft bumps, about `size` centimetres apart."""
    n = [int(m * r.step / size) + 3 for m in r.h.shape]
    return sampled(rng.normal(0, 1, n), (r.x - r.x[0, 0]) / size, (r.y[0, 0] - r.y) / size)


def noise(shape, stretch, rng, octaves=5, rough=0.55):
    """Clouds between -1 and 1, drawn out along the grain. `stretch` is the size of the largest ones in points, down and across."""
    out, share = np.zeros(shape, np.float32), 1.0
    for k in range(octaves):
        n = [int(m / max(s / 2 ** k, 1)) + 3 for m, s in zip(shape, stretch)]
        v, u = (np.linspace(0, m - 2.01, size) for m, size in zip(n, shape))
        out += share * sampled(rng.normal(0, 1, n), u[None, :].repeat(shape[0], 0), v[:, None].repeat(shape[1], 1))
        share *= rough
    return out / out.std()


def aged(r):
    """Ages the surface: joints, grain and rounded edges. Returns its colour."""
    rng = np.random.default_rng(12)
    x, y, step = r.x, r.y, r.step
    wood = 1 - r.iron
    # The boards of the frame: uprights run through, rails lie between them.
    column = np.digitize(x, (COLUMNS[0][0], COLUMNS[0][1], COLUMNS[1][0], COLUMNS[1][1]))
    edges = [ROWS[0][0], ROWS[0][1], ROWS[1][0], ROWS[1][1], ROWS[2][0], ROWS[2][1], ROWS[3][0]]
    row = np.digitize(y, edges)
    rail = (column % 2 == 1) & (row % 2 == 0)
    board = np.where(column % 2 == 1, 10 * column + row, 10 * column)
    lot = rng.random(60)
    upright, level = noise(r.h.shape, (240, 7), rng), noise(r.h.shape, (7, 240), rng)
    grain = np.where(rail, level, upright)
    # Joints show as a fine line.
    joint = np.zeros_like(r.h)
    for axis in (0, 1):
        joint = np.maximum(joint, (np.diff(board, axis=axis, prepend=np.take(board, [0], axis)) != 0) & (r.h > -1.2))
    r.h = r.h - 0.5 * blur(joint * wood, 1) - wood * 0.06 * smooth(0.8, 2.2, grain)
    r.h += wood * 0.05 * dents(r, 2.2, rng) + wood * 0.07 * dents(r, 7.0, rng)
    r.h = blur(r.h, 1)
    hollow = sum(share * np.clip((r.h - blur(r.h, size / step)) / size, -1.3, 1.0) for size, share in ((0.7, 0.55), (2.0, 0.60), (5.5, 0.45)))
    # Not every edge is worn alike.
    hollow = np.where(hollow > 0, hollow * np.clip(1 + 0.42 * noise(r.h.shape, (110, 110), rng), 0.25, 2.0), hollow)
    tone = 0.44 + 0.08 * (lot[board] - 0.5) + 0.022 * grain + 0.05 * noise(r.h.shape, (260, 260), rng) + 0.03 * noise(r.h.shape, (40, 40), rng) + 0.80 * hollow + 0.2 * r.tone
    tone += r.gilt * (0.55 * np.clip((r.h - within(r.h, r.gilt, 2.4 / step)) / 2.4, -1, 0.5) - 0.06)
    tone = np.clip(tone - 0.10 * smooth(130, 0, y), 0.02, 1.15)[..., None]
    oak = np.stack([0.012 + 0.40 * tone[..., 0] ** 1.7, 0.0065 + 0.235 * tone[..., 0] ** 1.85, 0.0030 + 0.072 * tone[..., 0] ** 2.0], -1)
    # Gold left on the beasts, worn off in patches.
    left = (r.gilt * smooth(-0.1, 0.9, noise(r.h.shape, (60, 60), rng) + 1.2) * smooth(0.25, 0.5, tone[..., 0]))[..., None]
    gold = np.stack([0.95 * tone[..., 0] ** 1.6, 0.53 * tone[..., 0] ** 1.8, 0.125 * tone[..., 0] ** 2.0], -1)
    worn = np.clip(0.30 + 1.3 * hollow + 0.10 * noise(r.h.shape, (30, 30), rng), 0.03, 1)[..., None]
    metal = np.array((0.026, 0.020, 0.016)) + worn ** 1.6 * np.array((0.30, 0.215, 0.130))
    colour = oak + 0.55 * left * (gold - oak)
    return (colour + r.iron[..., None] * (metal - colour)).astype(np.float32)


#: Enamel on the stone shields: ground and beast, in the order of the beasts. Last the white in the face of the badger.
ENAMEL = np.array((((0.52, 0.20, 0.018), (0.020, 0.017, 0.015)), ((0.016, 0.05, 0.17), (0.36, 0.28, 0.17)), ((0.27, 0.014, 0.010), (0.52, 0.30, 0.06)), ((0.010, 0.085, 0.038), (0.34, 0.34, 0.31)), ((0.52, 0.20, 0.018), (0.44, 0.41, 0.35))))


def weathered(r, seed):
    """Rounds the edges of carved stone. Returns its colour: pale where it is exposed, dark in the hollows."""
    rng = np.random.default_rng(seed)
    r.h += 0.10 * dents(r, 3.0, rng) + 0.16 * dents(r, 11.0, rng)
    r.h = blur(r.h, 1)
    hollow = sum(share * np.clip((r.h - blur(r.h, size / r.step)) / size, -1.2, 0.9) for size, share in ((1.6, 0.5), (4.0, 0.5), (10.0, 0.5)))
    tone = np.clip(0.52 + 0.85 * hollow + 0.2 * r.tone + 0.07 * noise(r.h.shape, (90, 90), rng) + 0.05 * noise(r.h.shape, (12, 12), rng), 0.05, 1.1)[..., None]
    stone = tone ** 1.35 * np.array((0.315, 0.268, 0.212))
    if not hasattr(r, 'shield'):
        return stone.astype(np.float32)
    # The enamel has come off the edges.
    which = r.shield.astype(int)
    ground, beast = (ENAMEL[np.maximum(which - 1, 0), k] * (0.35 + 1.1 * tone) for k in (0, 1))
    edge = (r.h - blur(r.h, 1.4 / r.step)) / 1.4
    left = smooth(0.34, 0.16, edge + 0.05 * noise(r.h.shape, (24, 24), rng))[..., None] * 0.94 * (which > 0)[..., None]
    enamel = ground + (beast - ground) * smooth(0.4, 0.6, r.gilt)[..., None]
    return (stone + left * (enamel - stone)).astype(np.float32)


def bar(r, points, wide=3.6, top=0.0, deep=10.0):
    """A bar of tracery: a flat edge between two hollows. A closed line has its first point at its end too."""
    r.blade(np.c_[points, np.full(len(points), wide), np.full(len(points), top - deep)], deep, 'round', soft=1.2)
    r.blade(np.c_[points, np.full(len(points), wide * 0.42), np.full(len(points), top - 1.6)], 1.6, 'round', soft=0.4)


def cusped(count, size, share, turn):
    """The outline of a few circles that touch a larger one from within. `share` is how far out their middles lie."""
    step, out, far = np.pi / count, size * share, size * (1 - share)
    half = step + np.arcsin(min(1, out * np.sin(step) / far))
    arcs = [np.stack([out * np.cos(m) + far * np.cos(t), out * np.sin(m) + far * np.sin(t)], 1)[:-1] for m in np.radians(turn) + 2 * step * np.arange(count) for t in [np.linspace(m - half, m + half, 13)]]
    return np.concatenate([*arcs, arcs[0][:1]])


def wheel(x, y, size):
    a = np.linspace(0, 2 * np.pi, 41)
    return np.c_[x + size * np.cos(a), y + size * np.sin(a)]


#: The corners above the arch, on the right: left, low, right and high in metres, the arch they lie on, and how deep they are cut.
CORNER, SUNK = (0.12, 4.42, 4.52, 9.42), 9.5


def corner(step=0.5):
    """Tracery between the arch and its square frame: a great wheel with a flower in it, and small ones where it gets narrow."""
    left, low, right, high = (100 * v for v in CORNER)
    r = Relief(right - left, high - low, step, ((left + right) / 2, (low + high) / 2))
    a, rise = WIDE + 144 + 17, APEX - SPRING + 144 * 1.18 + 17
    behind = (rise ** 2 - a ** 2) / (2 * a)
    r.wood = np.hypot(r.x + behind, r.y - SPRING) > a + behind
    inside = np.minimum(np.minimum(np.hypot(r.x + behind, r.y - SPRING) - a - behind, right - r.x), high - r.y)
    r.h = np.interp(inside, *moulding(('line', 1.5, 0.0), ('hollow', 3.0, 5.0), ('line', 0.8, 0.0), ('round', 2.2, SUNK - 5)))
    for x, y, size, count, turn in ((341, 831, 98, 6, 0), (400, 665, 47, 4, 45), (409, 560, 38, 3, 90), (409, 474, 36, 3, 270), (181, 897, 34, 3, 30)):
        bar(r, wheel(x, y, size), 4.2 if size > 60 else 3.2)
        bar(r, cusped(count, size - 3, 0.62 if count > 4 else 0.52, turn) + (x, y), 2.6 if size > 60 else 2.0, -2.2, SUNK - 2.2)
        if size > 60:
            for k in range(6):
                b = np.radians(60 * k)
                lobed_leaf(r, x + 26 * np.cos(b), y + 26 * np.sin(b), 60 * k, 48, 2.0 - SUNK, 5.0, bend=24, wide=0.36)
            flower(r, x, y, 27, 3.4 - SUNK, 6, 4.5, 30)
        else:
            flower(r, x, y, size * 0.4, 1.0 - SUNK, count, 3.6, turn)
    # What is left between the wheels and the frame.
    for x, y, heading, size in ((441, 932, 45, 24), (434, 735, 20, 26), (301, 725, 200, 24), (240, 922, 150, 30), (238, 838, 235, 22), (372, 612, 190, 17), (447, 616, 0, 14), (383, 517, 180, 14), (446, 519, 0, 12), (136, 927, 178, 25), (84, 936, 184, 13)):
        vine_leaf(r, x, y, heading, size, 0.6 - SUNK, 4.0)
    r.colour = weathered(r, 21)
    return r


#: The row of shields above the arch: left, low, right and high in metres.
ROW = (-4.5, 9.72, 4.5, 10.86)


def shields(step=0.5):
    """The four beasts again, in colour, for the row above the portal."""
    left, low, right, high = (100 * v for v in ROW)
    r = Relief(right - left, high - low, step, (0, (low + high) / 2))
    r.gilt, r.shield, r.wood = np.zeros_like(r.h), np.zeros_like(r.h), np.ones_like(r.h, bool)
    middle = (low + high) / 2
    bays = [(x, 47.0) for x in (-232, -78, 78, 232)] + [(x, w) for x, w in ((-155, 12.5), (0, 12.5), (155, 12.5), (-309, 12.5), (309, 12.5), (-343, 12.5), (343, 12.5), (-377, 12.5), (377, 12.5), (-411, 12.5), (411, 12.5))]
    for x, half in bays:
        inside = np.minimum(arched(r.x - x, r.y, half, middle + (6 if half > 20 else 22), 44 if half > 20 else 24), r.y - low - 6)
        r.h = np.where(inside > 0, np.interp(inside, *moulding(('hollow', 2.4, 4.0), ('line', 0.6, 0.0), ('round', 1.4, SUNK - 4))), r.h)
        if half < 20:
            bar(r, np.array([(x, low + 4), (x, middle + 20)]), 1.6, -3.0, SUNK - 3)
    for x in (-155, 0, 155):
        flower(r, x, high - 11, 9, 0.2, 4, 3.0, 45)
    for x, name in zip((-232, -78, 78, 232), ('snake', 'lion', 'badger', 'eagle')):
        flower(r, x, middle + 43, 7.5, 1.0 - SUNK, 3, 4.0)
        turned = name in BEASTS['door']
        if turned:
            # `shield` draws beasts that look to the left. These two look to the right, so the relief is mirrored before and after.
            for part in (r.h, r.gilt, r.shield, r.tone):
                part[:] = part[:, ::-1].copy()
        shield(r, -x if turned else x, middle - 5, name, 2.0 - SUNK)
        if turned:
            for part in (r.h, r.gilt, r.shield, r.tone):
                part[:] = part[:, ::-1].copy()
    r.colour = weathered(r, 22)
    return r


def capital(step=0.4):
    """Leaves around the head of a shaft, unrolled. Returns heights in metres; the picture closes from left to right."""
    r = Relief(80, 60, step, (40, 30))
    for k in range(-1, 6):
        # One of them faces the court, a quarter of the way around.
        x = 16 * k + 4
        lobed_leaf(r, x + 8, 20, 90, 34, 0.0, 2.4, wide=0.15, lobes=2)
        lobed_leaf(r, x, -2, 90, 52, 0.6, 4.4, wide=0.138, lobes=3)
        # Its tip curls over.
        r.blade(((x - 6.4, 47.5, 1.6, 2.0), (x - 3, 50.4, 3.4, 3.0), (x, 51, 4.0, 3.4), (x + 3, 50.4, 3.4, 3.0), (x + 6.4, 47.5, 1.6, 2.0)), 4.6, 'round')
    return blur(r.h, 1) / 100


def pictures(r, across, up, size):
    """A part of a leaf for `build.py`, in metres: its colour, the direction it faces (across, up) and its height in centimetres."""
    (left, right), (low, high) = np.sort(across) * 100, np.sort(up) * 100
    box = (left / r.step, (r.y[0, 0] + r.step / 2 - high) / r.step, right / r.step, (r.y[0, 0] + r.step / 2 - low) / r.step)
    # What lies beyond the arch takes the colour of its edge.
    small = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize(size, Image.BOX if (right - left) / r.step > size[0] else Image.BILINEAR, box))
    layers = lambda a: np.stack([small(a[..., k]) for k in range(a.shape[-1])], -1)
    return {'colour': layers(r.colour), 'relief': layers(np.concatenate([slopes(r)[..., :2], r.h[..., None]], -1)), 'wood': small(r.wood)}


def slopes(r):
    """The direction every place faces, across and up."""
    up, across = np.gradient(r.h, -r.step, r.step)
    long = np.sqrt(1 + up ** 2 + across ** 2)
    return np.stack([-across / long, -up / long, 1 / long], -1)
