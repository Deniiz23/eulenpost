"""The silver mount: foot, calyx, windows and battlements. One side is modelled and repeated on all six.

The axis of the cup is z, the middle of the side looks towards +x, y runs along the side. Units are metres.
"""
import math

import numpy as np

from clay import Clay, curve, outline, smooth

SIDE = math.radians(60)
TAN = math.tan(SIDE / 2)
# Height and distance of the flat sides of the crystal from the axis.
BOWL = [(0.830, 0.128), (0.870, 0.166), (0.920, 0.194), (0.980, 0.215), (1.060, 0.236), (1.160, 0.256), (1.270, 0.275), (1.400, 0.297)]
RIM = 1.345


def side(p):
    """Folds all six sides onto the one at +x, and its two halves onto y >= 0."""
    turn = np.arctan2(p[:, 1], p[:, 0])
    turn = np.abs(turn - np.rint(turn / np.float32(SIDE)) * np.float32(SIDE))
    reach = np.hypot(p[:, 0], p[:, 1])
    return np.stack([reach * np.cos(turn), reach * np.sin(turn), p[:, 2]], 1).astype(np.float32)


_bowl = curve([(z, 0, 0, a) for z, a in BOWL], 200)[0]


def bowl(z):
    """Distance of the crystal from the axis."""
    return np.interp(z, _bowl[:, 0], _bowl[:, 3])


def on_glass(line, lift=0.0):
    """Places (y, z) on the glass."""
    return [(bowl(z) + lift, y, z) for y, z in line]


def ring(c, profile, soft=0.004, **how):
    """A moulding around all six sides from its section (distance from the axis, height)."""
    field = outline(profile)
    (left, low), (right, high) = np.min(profile, 0), np.max(profile, 0)
    c.add(lambda p: field(p[:, 0], p[:, 2]), (left, -0.1, low), (right, right, high), soft, **how)


def roll(c, distance, z, radius, soft=0.003):
    c.rod([(distance, -0.02, z), (distance, distance * TAN + radius, z)], [radius, radius], soft)


def arch(half, foot, high, count=14):
    """Half a pointed arch: from the springing up to the point, as (y, z)."""
    out = (high * high - half * half) / (2 * half)
    end = math.atan2(high, out)
    return [((half + out) * math.cos(a) - out, foot + (half + out) * math.sin(a)) for a in np.linspace(0, end, count)]


# The slope of the foot from the edge up to the collar, and the stem: distance of the sides from the axis, height.
SLOPE = curve([(0.300, 0, 0.208), (0.250, 0, 0.226), (0.200, 0, 0.258), (0.160, 0, 0.298), (0.128, 0, 0.345), (0.106, 0, 0.392), (0.096, 0, 0.430)], 60)[0][:, [0, 2]]
STEM = [(0.0570, 0.440), (0.0520, 0.520), (0.0505, 0.600), (0.0520, 0.680), (0.0570, 0.760)]


def rest_on(turn, z, radius):
    """Distance from the axis at which something round lies on foot, collar or stem."""
    table = np.array([*SLOPE[:-4], (0.110, 0.424), (0.098, 0.442), (0.086, 0.458), (0.060, 0.480), *STEM[1:]])
    step = 0.004
    a, up, down = (np.interp(h, table[:, 1], table[:, 0]) for h in (z, z + step, z - step))
    lean = math.hypot(1, (down - up) / (2 * step))
    return a * (1 + 0.1547 * (0.5 - 0.5 * math.cos(6 * turn))) + radius * min(lean, 1.9)


def foot(c, detail):
    ring(c, [(0, 0.160), (0.338, 0.160), (0.340, 0.166), (0.340, 0.182), (0.334, 0.189), (0.322, 0.191), (0.320, 0.200), (0.312, 0.206), *SLOPE, (0.090, 0.440), (0, 0.440)], soft=0.0)
    if detail:
        engraving(c, SLOPE)
    for distance, z, radius in ((0.331, 0.187, 0.0055), (0.303, 0.209, 0.0065), (0.098, 0.424, 0.010), (0.088, 0.442, 0.007), (0.076, 0.455, 0.009)):
        roll(c, distance, z, radius)
    ring(c, [(0, 0.430), (0.080, 0.430), (0.074, 0.462), (0, 0.462)])
    # Ribs along the corners, twisted like rope.
    edge = curve([(a, a * TAN, z) for a, z in SLOPE], 90)[0]
    c.rod(edge, np.linspace(0.0085, 0.0070, len(edge)), soft=0.004, rings=(44, 0.35) if detail else None)


def engraving(c, sweep):
    """Three blind windows on every side of the foot."""
    way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(sweep, axis=0), axis=1))]

    def field(p):
        t = np.interp(p[:, 2], sweep[:, 1], way)
        share = p[:, 1] / (p[:, 0] * TAN)
        lines = np.zeros(len(p), np.float32)
        for middle, half, low, high in ((0.0, 0.24, 0.022, 0.215), (0.58, 0.25, 0.022, 0.170)):
            s = (share - middle) / half
            top = high - 0.050 * np.abs(s) ** 1.6
            inside = np.minimum((1 - np.abs(s)) * half * p[:, 0] * TAN, np.minimum(t - low, (top - t) * 0.7))
            lines = np.maximum(lines, smooth(inside, -0.0008, 0.0012))
            # A lance in the middle of each window, and a bud above it.
            lines -= 0.8 * smooth(0.0030 - np.abs(s) * half * p[:, 0] * TAN, -0.001, 0.001) * smooth(t, low + 0.012, low + 0.016) * smooth(top - t, 0.028, 0.034)
            lines -= 0.8 * smooth(0.0075 - np.hypot(s * half * p[:, 0] * TAN, t - (high - 0.030)), -0.0008, 0.0008)
        return -0.0042 * np.clip(lines, 0, 1)

    c.relief(field, (0.09, -0.01, 0.21), (0.31, 0.2, 0.42))


def calyx(c, detail):
    ring(c, [(0, 0.735), (0.062, 0.735), (0.080, 0.742), (0.070, 0.756), (0.070, 0.790), (0.096, 0.806), (0.110, 0.812), (0.10, 0.83), (0, 0.83)], soft=0.0)
    for distance, z, radius in ((0.074, 0.744, 0.0095), (0.071, 0.762, 0.0055), (0.076, 0.788, 0.0055), (0.104, 0.808, 0.0095)):
        roll(c, distance, z, radius)

    def shell(p):
        # Leaves that hold the glass: three on each side, the highest at the corners.
        share = p[:, 1] / (p[:, 0] * TAN)
        leaf = np.abs((share * 1.5 + 0.5) % 1 - 0.5) * 2
        top = 0.918 + 0.030 * share**2 + 0.030 * (1 - leaf) ** 0.8
        glass = bowl(p[:, 2]).astype(np.float32)
        thick = 0.0085 + (0.0040 * (1 - leaf**2) + 0.0028 * np.exp(-((leaf / 0.12) ** 2)) if detail else 0.0035)
        return np.maximum(np.maximum(p[:, 0] - glass - thick, glass - 0.012 - p[:, 0]) * 0.85, np.maximum(p[:, 2] - top, 0.812 - p[:, 2]) * 0.75)

    c.add(shell, (0.09, -0.1, 0.812), (0.23, 0.2, 0.98), 0.004)


def windows(c, detail):
    """A pointed arch on every side of the glass, ribs with crockets on the corners."""
    corner = [(bowl(z) + 0.0035, (bowl(z) + 0.0035) * TAN, z) for z in np.linspace(0.86, 1.36, 26)]
    c.rod(corner, np.linspace(0.0125, 0.0105, 26), soft=0.004)
    outward = np.array((math.cos(SIDE / 2), math.sin(SIDE / 2), 0))
    for z in (1.055, 1.120, 1.185, 1.300):
        root = np.array((bowl(z), bowl(z) * TAN, z)) + outward * 0.008
        c.rod([root, root + outward * 0.012 + (0, 0, 0.010), root + outward * 0.022 + (0, 0, 0.008), root + outward * 0.021 - (0, 0, 0.002)], [0.0085, 0.0070, 0.0060, 0.0040], soft=0.004, count=8)
    springing, high = 1.085, 0.222
    line = arch(bowl(springing) * TAN + 0.006, springing, high)
    c.rod(on_glass(line, 0.003), [0.0098] * len(line), soft=0.004)
    c.rod(on_glass([(y - 0.013 * (1 - i / len(line)) - 0.002, z - 0.012) for i, (y, z) in enumerate(line)], 0.002), [0.0050] * len(line), soft=0.003)
    # Cusps that divide the arch into three leaves, each with a bud.
    y, z = line[6]
    c.rod(on_glass([(y, z - 0.004), (y - 0.020, z - 0.012), (y - 0.036, z - 0.026)], 0.003), [0.0085, 0.0060, 0.0030], soft=0.006, count=8)
    c.ball(on_glass([(y - 0.038, z - 0.028)], 0.004)[0], 0.0075, soft=0.002)
    # Rings in the corners above the arch.
    middle, reach = (0.108, 1.283), 0.0225
    c.rod(on_glass([(middle[0] + reach * math.cos(a), middle[1] + reach * math.sin(a)) for a in np.linspace(0, math.tau, 17)], 0.003), [0.0052] * 17, soft=0.003)
    c.ball(on_glass([middle], 0.004)[0], 0.0085, soft=0.002)


def crown(c, detail):
    lean = 0.17
    a = float(bowl(RIM))
    ring(c, [(a - 0.022, RIM - 0.010), (a + 0.006, RIM - 0.010), (a + 0.018, RIM), (a + 0.026, RIM + 0.050), (a + 0.030, RIM + 0.058), (a - 0.010, RIM + 0.058), (a - 0.022, RIM + 0.040)], soft=0.0)
    if detail:
        # A frieze of flowers with four leaves.
        def frieze(p):
            u = (p[:, 1] / (p[:, 0] * TAN) * 4.5 + 0.5) % 1 - 0.5
            v = (p[:, 2] - (RIM + 0.028)) / (p[:, 0] * TAN) * 4.5
            leaves = np.minimum(np.hypot(np.abs(u) - 0.17, v), np.hypot(u, np.abs(v) - 0.17)) - 0.17
            hollow = smooth(-leaves, -0.02, 0.05) - smooth(0.075 - np.hypot(u, v), -0.02, 0.02)
            return -0.0045 * hollow * smooth(p[:, 0], a + 0.004, a + 0.010)

        c.relief(frieze, (a, -0.01, RIM + 0.008), (a + 0.05, 0.2, RIM + 0.048))
    roll(c, a + 0.017, RIM + 0.001, 0.0085)
    roll(c, a + 0.029, RIM + 0.056, 0.0070)
    # Drops that hang over the glass.
    half = (a + 0.01) * TAN
    count = 7
    for i in range(count):
        y = half * (2 * i + 1) / count - half / count
        if y <= half:
            c.rod([(a + 0.008, y, RIM - 0.004), (bowl(RIM - 0.020) + 0.005, y, RIM - 0.020), (bowl(RIM - 0.034) + 0.004, y, RIM - 0.034)], [0.0105, 0.0085, 0.0018], soft=0.004, count=5)
    # Merlons with a pointed top and a narrow window.
    base, half = RIM + 0.054, (a + 0.022) * TAN
    for i in range(3):
        y = half * 2 * i / 5
        shape = outline([(-0.0205, 0), (0.0205, 0), (0.0205, 0.040), (0.0165, 0.050), (0.009, 0.062), (0, 0.074), (-0.009, 0.062), (-0.0165, 0.050), (-0.0205, 0.040)])
        slit = outline([(-0.0052, 0.012), (0.0052, 0.012), (0.0052, 0.036), (0, 0.046), (-0.0052, 0.036)])

        def merlon(p, y=y, shape=shape, slit=slit):
            u, v = p[:, 1] - y, p[:, 2] - base
            flat = np.maximum(shape(u, v), -slit(u, v))
            deep = np.abs(p[:, 0] - (a + 0.0145 + lean * v)) - 0.0080
            # Chamfers the edges.
            return np.maximum(np.maximum(flat, deep), (flat + deep) * 0.7071 + 0.0022)

        c.add(merlon, (a, y - 0.022, base - 0.004), (a + 0.04, y + 0.022, base + 0.076), 0.003)
    # Pinnacles on the corners.
    outward = np.array((math.cos(SIDE / 2), math.sin(SIDE / 2), 0))
    post = np.array((a + 0.016, (a + 0.016) * TAN, 0))
    c.rod([post + (0, 0, RIM), post + outward * 0.004 + (0, 0, base + 0.030), post + outward * 0.010 + (0, 0, base + 0.112)], [0.0165, 0.0145, 0.0020], soft=0.004)
    c.ball(post + outward * 0.0085 + (0, 0, base + 0.093), (0.0105, 0.0105, 0.0085), soft=0.003)
    for z in (0.046, 0.068):
        c.ball(post + outward * (0.004 + z * 0.06) + (0, 0, base + z), (0.0165 - z * 0.06, 0.0165 - z * 0.06, 0.0050), soft=0.004)


def mount(detail=True):
    one = Clay()
    foot(one, detail)
    calyx(one, detail)
    windows(one, detail)
    crown(one, detail)
    whole = Clay()
    low, high = np.array([(box[0].min(0), box[1].max(0)) for box in one.boxes()]).transpose(1, 0, 2)
    boxes = []
    for a, b in zip(low, high):
        # Around the axis each piece fills a ring. Cutting it into sectors saves empty blocks.
        inner, outer = max(a[0], 0), math.hypot(b[0], b[0] * TAN + 0.03)
        for k in range(24):
            t = np.linspace(k, k + 1, 5) * math.tau / 24
            ring_x, ring_y = np.outer((inner, outer), np.cos(t)), np.outer((inner, outer), np.sin(t))
            boxes.append(((ring_x.min(), ring_y.min(), a[2]), (ring_x.max(), ring_y.max(), b[2])))
    whole.add(lambda p: one(side(p)), *np.array(boxes).transpose(1, 0, 2), soft=0.0)
    return whole
