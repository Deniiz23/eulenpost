"""The dragon that climbs the cup and becomes its handle.

The axis of the cup is z, the dragon sits in the plane y = 0 with its back towards +x. Units are metres.
"""
import math

import numpy as np

from clay import FAR, Clay, carve, cells, curve, smooth, unit
from mount import rest_on

# From the nape to the hips: place and radius. Behind them the tail winds around the stem.
BODY = [
    (0.380, 0, 1.578, 0.036),
    (0.455, 0, 1.562, 0.036),
    (0.522, 0, 1.490, 0.039),
    (0.552, 0, 1.382, 0.044),
    (0.546, 0, 1.262, 0.052),
    (0.508, 0, 1.150, 0.063),
    (0.448, 0, 1.040, 0.060),
    (0.374, 0, 0.942, 0.049),
    (0.292, 0, 0.866, 0.052),
    (0.205, 0, 0.812, 0.041),
]
TAIL_TURN = math.radians(300)
HEAD = dict(origin=(0.360, 0, 1.588), pitch=math.radians(15), size=0.222)
# In units of the head: place and radius.
EYE = (0.375, 0.130, 0.152, 0.066)


def tail():
    """Around the stem and down the slope of the foot."""
    for u in np.linspace(0, 1, 26):
        z, radius = 0.772 - 0.474 * u, 0.034 * (1 - u) + 0.009 * u
        turn = -math.radians(28) - u * TAIL_TURN
        reach = rest_on(turn, z, radius) + 0.022 * (1 - smooth(u, 0, 0.12))
        yield reach * math.cos(turn), reach * math.sin(turn), z, radius


class Limb:
    """A soft tube with scales. Its line runs from the head or the shoulder outwards, as the scales point."""

    def __init__(self, points, count, backs, around, belly=0.0, stretch=1.0):
        line, self.way = curve(points, count)
        self.at, self.radius = line[:, :3], line[:, 3]
        self.along = unit(np.gradient(self.at, axis=0))
        self.around, self.belly, self.stretch = around, belly, stretch
        back = backs(self)
        self.back = unit(back - (back * self.along).sum(1)[:, None] * self.along)
        self.side = np.cross(self.along, self.back)
        # How all this changes along the line. Without it every point of the line would leave a step.
        self.bend, self.turn, self.roll = (np.gradient(v, axis=0) / self.way[1] for v in (self.along, self.back, self.side))
        self.slope = np.gradient(self.radius) / self.way[1]
        # Counts the rows of scales: they shrink with the body.
        self.rows = np.r_[0, np.cumsum(np.diff(self.way) / self.row(self.radius[1:]))]

    def row(self, radius):
        return 5.1 / self.around * self.stretch * (radius + 0.006)

    def relief(self, row, angle):
        """Shingles on back and flanks, broad plates on the belly. Heights as a share of the radius."""
        height = np.zeros(len(row), np.float32)
        for k in range(3):
            first = np.floor(row) - k
            v = (row - first) / 2.1
            u = angle / math.tau * self.around + 0.5 * (first % 2)
            u = np.abs(u - np.rint(u))
            half = 0.60 * np.sqrt(np.clip(1 - np.clip((v - 0.35) / 0.62, 0, 1) ** 2, 0, 1))
            dome = 1 - 0.45 * (u / np.maximum(half, 1e-3)) ** 2 + 0.25 * np.exp(-((u / 0.07) ** 2))
            height = np.maximum(height, smooth(half - u, 0, 0.07) * (0.05 + 0.15 * v) * dome)
        if not self.belly:
            return height * 0.75
        saw = (row * 0.8) % 1
        plates = 0.03 + 0.10 * saw * smooth(1 - saw, 0, 0.1)
        under = smooth(np.abs(angle), self.belly, self.belly + 0.2)
        return height * (1 - under) + plates * under

    def field(self, detail):
        at, along, back, side, radius, rows = (np.float32(v) for v in (self.at, self.along, self.back, self.side, self.radius, self.rows))
        bend, turn, roll, slope = (np.float32(v) for v in (self.bend, self.turn, self.roll, self.slope))
        step = self.way[1]

        def field(p):
            low, high = p.min(0) - 0.09, p.max(0) + 0.09
            near = np.flatnonzero(((at >= low) & (at <= high)).all(1))
            if not len(near):
                return np.full(len(p), FAR, np.float32)
            best, which = np.full(len(p), FAR, np.float32), np.zeros(len(p), int)
            for i in near[::3]:
                d = ((p - at[i]) ** 2).sum(1)
                closer = d < best
                best[closer], which[closer] = d[closer], i
            # The nearest of all points lies close to the nearest of every third.
            for move in (1, -1, 1, -1):
                other = np.clip(which + move, 0, len(at) - 1)
                d = ((p - at[other]) ** 2).sum(1)
                closer = d < best
                best[closer], which[closer] = d[closer], other[closer]
            q = p - at[which]
            rest = (q * along[which]).sum(1)
            q, r = q - bend[which] * (rest * rest / 2)[:, None], radius[which] + slope[which] * rest
            up, over = ((q * (v[which] + change[which] * rest[:, None])).sum(1) for v, change in ((back, turn), (side, roll)))
            angle = np.arctan2(over, up)
            shape = 1 + 0.10 * np.exp(-((angle / 0.3) ** 2)) - 0.05 * np.abs(np.sin(angle))
            relief = self.relief(rows[which] + rest / self.row(r), angle) if detail else 0.10
            d = np.sqrt(up * up + over * over) - r * shape - relief * (r + 0.006)
            beyond = np.maximum(np.abs(rest) - step, 0)
            return np.sqrt(np.maximum(d, 0) ** 2 + beyond**2) + np.minimum(d, 0)

        return field

    def boxes(self):
        pieces = np.array_split(np.arange(len(self.at)), max(len(self.at) // 12, 1))
        low = [(self.at[i] - self.radius[i][:, None] * 1.4).min(0) for i in pieces]
        high = [(self.at[i] + self.radius[i][:, None] * 1.4).max(0) for i in pieces]
        return np.array(low), np.array(high)

    def put_on(self, c, detail, soft, **how):
        c.add(self.field(detail), *self.boxes(), soft=soft, **how)


def spine():
    """Body and tail. The scales of the tail are fewer, otherwise they would be too small to see."""
    def backs(limb):
        # The back points away from the cup, on the tail away from the stem.
        share = smooth(limb.way, 0.18, 0.30)[:, None] if limb.around == 8 else 0
        return unit(np.cross(limb.along, (0, 1, 0))) * (1 - share) + unit(limb.at * (1, 1, 0)) * share

    return Limb(BODY, 320, backs, 11, belly=2.1), Limb([*BODY[-3:], *tail()], 420, backs, 8, belly=2.2)


def loft(stations, exponent, taper):
    """A body between a top line, a bottom line and a width, all along x."""
    table = np.float32(curve([(x, 0, 0, top, bottom, width) for x, top, bottom, width in stations], 200)[0])[:, [0, 3, 4, 5]]

    def field(p):
        x = np.clip(p[:, 0], table[0, 0], table[-1, 0])
        top, bottom, width = (np.interp(x, table[:, 0], table[:, k]).astype(np.float32) for k in (1, 2, 3))
        middle, high = (top + bottom) / 2, np.maximum((top - bottom) / 2, 1e-3)
        lift = (p[:, 2] - middle) / high
        width = np.maximum(width * (1 - taper * np.clip(lift, -1, 1)), 1e-3)
        k = (np.abs(p[:, 1] / width) ** exponent + np.abs(lift) ** exponent) ** (1 / exponent)
        d = (k - 1) * np.minimum(width, high)
        return np.sqrt(np.maximum(d, 0) ** 2 + (p[:, 0] - x) ** 2) + np.minimum(d, 0)

    reach = table[:, 3].max() * (1 + abs(taper))
    return field, (table[:, 0].min(), -reach, table[:, 2].min()), (table[:, 0].max(), reach, table[:, 1].max())


def at_station(stations, x, column):
    return np.interp(x, [s[0] for s in stations], [s[column] for s in stations])


UPPER = [(-0.12, 0.17, -0.10, 0.13), (0.0, 0.235, -0.12, 0.185), (0.12, 0.27, -0.10, 0.20), (0.25, 0.28, -0.06, 0.19), (0.36, 0.26, -0.035, 0.165), (0.48, 0.205, -0.02, 0.135), (0.60, 0.168, -0.03, 0.118), (0.72, 0.15, -0.045, 0.108), (0.84, 0.150, -0.03, 0.108), (0.93, 0.135, -0.035, 0.10), (1.0, 0.085, -0.075, 0.07), (1.035, 0.01, -0.06, 0.02)]
LOWER = [(-0.05, 0.06, -0.09, 0.11), (0.08, 0.055, -0.13, 0.158), (0.22, 0.02, -0.12, 0.15), (0.40, 0.0, -0.09, 0.122), (0.58, 0.0, -0.08, 0.104), (0.72, 0.012, -0.088, 0.10), (0.82, 0.035, -0.07, 0.075), (0.875, 0.02, -0.02, 0.02)]
JAW = dict(hinge=(0.05, 0, -0.05), open=math.radians(30))


def hide(c, detail, low, high):
    """Scales on the head: small ones along the lips, larger ones on brow and cheeks."""
    if detail:
        c.relief(lambda p: 0.007 * (cells(p * np.float32((0.7, 1, 1)), 0.085) * smooth(p[:, 0], 0.62, 0.30) + cells(p, 0.05, 3) * smooth(p[:, 0], 0.30, 0.62)) - 0.004, low, high)


def head(detail):
    """One unit from the nape to the lips. x points forward, z up."""
    c = Clay()
    c.add(*loft(UPPER, 2.4, 0.22), soft=0.03)
    c.ball((0.10, 0.135, -0.03), (0.15, 0.085, 0.13), soft=0.05, mirrored=True)
    c.rod([(0.50, 0.13, 0.07), (0.32, 0.185, 0.055), (0.14, 0.215, 0.07)], [0.02, 0.034, 0.03], soft=0.04, count=10, mirrored=True)
    c.rod([(0.45, 0.05, 0.20), (0.62, 0.04, 0.165), (0.80, 0.045, 0.145)], [0.022, 0.02, 0.012], soft=0.03, count=8, mirrored=True)
    # The lower jaw has a frame of its own.
    jaw = Clay()
    jaw.add(*loft(LOWER, 2.6, -0.12), soft=0.02)
    hide(jaw, detail, (-0.1, -0.2, -0.2), (0.75, 0.2, 0.1))
    jaw.rod([(0.18, 0, 0.05), (0.45, 0, 0.035), (0.74, 0, 0.05)], [0.075, 0.07, 0.05], soft=0.02, join=carve)
    jaw.rod([(0.70, 0, -0.06), (0.73, 0, -0.14), (0.70, 0, -0.24)], [0.045, 0.028, 0.004], soft=0.03, count=8)
    jaw.rod([(0.50, 0.05, -0.05), (0.49, 0.075, -0.12), (0.44, 0.085, -0.19)], [0.035, 0.022, 0.004], soft=0.03, count=8, mirrored=True)
    for x, long in ((0.80, 0.14), (0.70, 0.05), (0.61, 0.065), (0.52, 0.05), (0.43, 0.045)):
        width = at_station(LOWER, x, 3) * 0.84
        jaw.rod([(x, width, 0.0), (x + 0.012, width * 0.98, 0.03 + long * 0.55), (x - 0.012, width * 0.92, 0.03 + long)], [0.023, 0.017, 0.002], soft=0.006, count=5, mirrored=True)
    turn, lean = math.cos(JAW['open']), math.sin(JAW['open'])
    c.part(jaw, JAW['hinge'], [(turn, 0, -lean), (0, 1, 0), (lean, 0, turn)], 1, soft=0.05)
    # The skin between the jaws, then palate and tongue.
    c.ball((0.12, 0.115, -0.115), (0.105, 0.05, 0.10), soft=0.05, mirrored=True)
    c.rod([(0.24, 0, -0.12), (0.55, 0, -0.07), (0.88, 0, -0.07)], [0.09, 0.07, 0.045], soft=0.02, join=carve)
    hide(c, detail, (-0.2, -0.3, -0.05), (0.98, 0.3, 0.4))
    c.rod([(0.12, 0, -0.13), (0.42, 0, -0.17), (0.70, 0, -0.215), (0.93, 0, -0.20), (1.06, 0, -0.11), (1.10, 0, -0.02)], [0.07, 0.055, 0.045, 0.034, 0.02, 0.005], soft=0.02, count=22, flat=((0, 0, 1), 1.5))
    for x, long in ((0.93, 0.15), (0.82, 0.055), (0.73, 0.075), (0.64, 0.055), (0.55, 0.06), (0.46, 0.045), (0.38, 0.04)):
        width, z = at_station(UPPER, x, 3) * 0.98, at_station(UPPER, x, 2)
        c.rod([(x, width, z + 0.03), (x + 0.014, width * 1.02, z - long * 0.5), (x - 0.01, width * 0.95, z - long)], [0.024, 0.018, 0.002], soft=0.006, count=5, mirrored=True)
    c.rod([(0.22, 0.175, -0.03), (0.46, 0.145, 0.0), (0.70, 0.122, -0.022), (0.86, 0.118, -0.005), (0.97, 0.085, -0.045)], [0.02, 0.022, 0.022, 0.024, 0.02], soft=0.02, count=16, mirrored=True)
    # Nostrils and the horn on the nose.
    c.rod([(0.965, 0.055, 0.085), (0.92, 0.075, 0.135), (0.84, 0.065, 0.145)], [0.022, 0.030, 0.018], soft=0.03, count=8, mirrored=True)
    c.rod([(0.955, 0.098, 0.085), (0.905, 0.108, 0.125)], [0.013, 0.008], soft=0.012, join=carve, mirrored=True)
    c.rod([(0.82, 0, 0.12), (0.84, 0, 0.22), (0.78, 0, 0.33)], [0.045, 0.028, 0.004], soft=0.03, count=8)
    # Eyes under heavy brows that run out into spikes.
    c.ball((0.385, 0.185, 0.150), (0.095, 0.06, 0.066), soft=0.03, join=carve, mirrored=True)
    c.ball(EYE[:3], EYE[3], soft=0.003, mirrored=True)
    c.rod([(0.485, 0.150, 0.115), (0.375, 0.19, 0.082), (0.265, 0.195, 0.125)], [0.017, 0.02, 0.018], soft=0.02, count=10, mirrored=True)
    c.rod([(0.55, 0.10, 0.185), (0.44, 0.160, 0.228), (0.30, 0.205, 0.272), (0.17, 0.235, 0.33), (0.05, 0.255, 0.42)], [0.022, 0.034, 0.042, 0.032, 0.004], soft=0.02, count=18, mirrored=True)
    # Horns sweep back over the neck.
    c.rod([(0.06, 0.115, 0.21), (-0.10, 0.17, 0.33), (-0.30, 0.225, 0.41), (-0.52, 0.255, 0.44), (-0.74, 0.25, 0.51), (-0.88, 0.22, 0.63)], [0.086, 0.074, 0.060, 0.044, 0.025, 0.004], soft=0.04, count=120 if detail else 30, rings=(16, 0.10) if detail else None, mirrored=True)
    for points, radii in (
        ([(0.02, 0.18, 0.10), (-0.16, 0.27, 0.15), (-0.36, 0.32, 0.17), (-0.50, 0.33, 0.24)], [0.05, 0.036, 0.02, 0.003]),
        ([(0.03, 0.18, -0.03), (-0.12, 0.27, -0.03), (-0.28, 0.32, -0.05), (-0.38, 0.33, -0.02)], [0.045, 0.03, 0.017, 0.003]),
        ([(0.06, 0.16, -0.14), (-0.04, 0.23, -0.18), (-0.16, 0.26, -0.22), (-0.24, 0.26, -0.21)], [0.038, 0.025, 0.014, 0.003]),
    ):
        c.rod(points, radii, soft=0.03, count=14, mirrored=True)
    return c


def talon(c, wrist, ahead, away, size):
    """Three toes and a fourth against them. `away` points from what they hold to the wrist."""
    wrist, ahead = np.asarray(wrist, float), unit(ahead)
    away = unit(np.asarray(away, float) - np.dot(away, ahead) * ahead)
    across = np.cross(away, ahead)
    c.ball(wrist + ahead * 0.10 * size, np.array((0.27, 0.24, 0.18)) * size, soft=0.010, axes=[ahead, across, away], mirrored=True)
    for degrees, long in ((-34, 0.92), (0, 1.08), (34, 0.94), (165, 0.62)):
        turn = math.radians(degrees)
        way = ahead * math.cos(turn) + across * math.sin(turn)
        root = wrist + way * 0.14 * size
        knuckle = root + way * 0.34 * size * long + away * 0.10 * size
        tip = knuckle + way * 0.30 * size * long - away * 0.13 * size
        c.rod([root, knuckle, tip], np.array((0.135, 0.105, 0.085)) * size, soft=0.006, mirrored=True)
        for joint, thick in ((knuckle, 0.135), (tip, 0.110)):
            c.ball(joint, thick * size, soft=0.005, mirrored=True)
        claw = [tip + away * 0.05 * size, tip + way * 0.22 * size + away * 0.05 * size, tip + way * 0.38 * size - away * 0.10 * size, tip + way * 0.42 * size - away * 0.30 * size]
        c.rod(claw, np.array((0.085, 0.075, 0.045, 0.004)) * size, soft=0.002, count=9, mirrored=True)


def legs(c, detail):
    out = lambda limb: limb.at * (1, 1, 0) - (0.25, 0, 0)
    for flesh, line, grip in (
        (
            ((0.490, 0.042, 1.160), (0.040, 0.036, 0.064), [(0.9, 0, -0.42), (0, 1, 0), (0.42, 0, 0.9)]),
            [(0.492, 0.045, 1.158, 0.036), (0.468, 0.100, 1.160, 0.031), (0.438, 0.138, 1.178, 0.025), (0.390, 0.146, 1.212, 0.026), (0.338, 0.136, 1.238, 0.016)],
            ((0.330, 0.133, 1.240), (-0.42, 0.86, 0.10), (0.87, 0.5, -0.1), 0.082),
        ),
        (
            ((0.314, 0.040, 0.890), (0.056, 0.038, 0.050), [(0.75, 0.2, 0.6), (-0.2, 1, 0), (-0.6, 0, 0.75)]),
            [(0.314, 0.050, 0.892, 0.044), (0.352, 0.104, 0.938, 0.037), (0.362, 0.146, 0.985, 0.026), (0.318, 0.150, 0.985, 0.024), (0.270, 0.128, 0.965, 0.016)],
            ((0.262, 0.124, 0.966), (-0.42, 0.86, 0.14), (0.87, 0.5, -0.2), 0.090),
        ),
    ):
        c.ball(flesh[0], flesh[1], soft=0.03, axes=flesh[2], mirrored=True)
        Limb(line, 90, out, 7, stretch=0.8).put_on(c, detail, 0.012, mirrored=True)
        elbow, toward = np.array(line[2][:3]), unit(np.array(line[2][:3]) - (np.array(line[1][:3]) + np.array(line[3][:3])) / 2)
        c.rod([elbow, elbow + toward * 0.036, elbow + toward * 0.058 - (0, 0, 0.014)], [0.016, 0.010, 0.001], soft=0.008, count=6, mirrored=True)
        talon(c, *grip)


def crest(c, body, start, end, sizes):
    """Spikes along the back."""
    at = start
    while at < body.way[-1] * end:
        i = int(np.searchsorted(body.way, at))
        r, back, lean = body.radius[i], body.back[i], body.along[i]
        high = (0.030 + 0.35 * r) * np.interp(at / body.way[-1], np.linspace(0, 1, len(sizes)), sizes)
        foot = body.at[i] + back * r * 0.92
        c.rod([foot - lean * high * 0.12, foot + back * high * 0.55 + lean * high * 0.18, foot + back * high + lean * high * 0.62], [high * 0.40, high * 0.24, high * 0.02], soft=0.004, count=6, flat=(body.side[i], 2.6))
        at += high * 0.92


def dragon(detail=True):
    c = Clay()
    body, end = spine()
    body.put_on(c, detail, 0.01)
    end.put_on(c, detail, 0.008)
    legs(c, detail)
    crest(c, body, 0.030, 0.90, (0.8, 1.2, 1.3, 1.25, 1.1, 0.95))
    crest(c, end, 0.135, 0.93, (0.95, 0.75, 0.55, 0.45))
    pitch = HEAD['pitch']
    axes = [(-math.cos(pitch), 0, -math.sin(pitch)), (0, -1, 0), (-math.sin(pitch), 0, math.cos(pitch))]
    c.part(head(detail), HEAD['origin'], axes, HEAD['size'], soft=0.014)
    # The spade at the end of the tail.
    tip, way = end.at[-1], end.along[-1]
    c.rod([tip - way * 0.012, tip + way * 0.012, tip + way * 0.07], [0.008, 0.026, 0.002], soft=0.006, count=8, flat=(end.back[-1], 2.6))
    return c


# The wing: shoulder, elbow and wrist, then the tips of the fingers and the place where the skin meets the flank.
ARM = [(0.548, 0.034, 1.195), (0.608, 0.074, 1.172), (0.652, 0.098, 1.400)]
TIPS = [(0.716, 0.140, 1.738), (0.822, 0.172, 1.628), (0.876, 0.178, 1.456), (0.856, 0.158, 1.276)]
FLANK = (0.468, 0.050, 1.020)


def fingers():
    wrist = np.array(ARM[2])
    middle = np.array((0.58, 0.09, 1.25))
    lines = []
    for tip in TIPS:
        way = np.array(tip) - wrist
        bow = unit(np.array(tip) - middle) * np.linalg.norm(way) * 0.10 + np.array((0, 0.014, 0))
        lines.append(lambda t, v=way, b=bow: wrist + v * t[..., None] + b * (4 * t * (1 - t))[..., None])
    low = curve([wrist, ARM[1], (0.548, 0.062, 1.110), FLANK], 60)[0]
    lines.append(lambda t: np.stack([np.interp(t, np.linspace(0, 1, len(low)), low[:, k]) for k in range(3)], -1))
    return lines


def membrane(across, along):
    """Skin between the fingers as grids of points, one per panel: [panel][finger to finger][wrist to edge]."""
    lines = fingers()
    panels = []
    for a, b in zip(lines, lines[1:]):
        u, t = np.meshgrid(np.linspace(0, 1, across + 1), np.linspace(0, 1, along + 1), indexing='ij')
        s = t * (1 - 0.30 * (4 * u * (1 - u)) ** 0.8)
        p = a(s) * (1 - u)[..., None] + b(s) * u[..., None]
        normal = unit(np.cross(a(np.array(0.9)) - a(np.array(0.0)), b(np.array(0.9)) - b(np.array(0.0))))
        panels.append(p + normal * (0.10 * np.linalg.norm(a(s) - b(s), axis=-1) * np.sin(math.pi * u))[..., None])
    return panels


def membrane_relief(panel, u, t):
    """Veins that branch from the fingers, and folds where the skin hangs loose. In metres."""
    veins = 0
    for k, (start, lean) in enumerate(((0.22, 0.9), (0.42, 0.7), (0.62, 0.6), (0.82, 0.5))):
        for from_low in (True, False):
            across = u if from_low else 1 - u
            path = start + lean * 0.35 * across + 0.03 * np.sin(across * 9 + k * 2 + panel)
            veins = veins + np.exp(-(((t - path) / 0.012) ** 2)) * smooth(across, 0.62, 0.05)
    folds = np.sin((u * 7 + 0.6 * np.sin(t * 5 + panel)) * math.pi) * smooth(t, 0.35, 1.0)
    hem = smooth(t, 0.955, 0.985)
    return 0.0011 * np.clip(veins, 0, 1) + 0.0008 * folds + 0.0016 * hem


def bones(c):
    t = np.linspace(0, 1, 9)
    c.rod(ARM, [0.030, 0.021, 0.016], soft=0.016, count=12, mirrored=True)
    for line in fingers()[:4]:
        c.rod(line(t * 1.04), np.interp(t, [0, 0.5, 1], [0.0115, 0.0078, 0.0015]), soft=0.005, mirrored=True)
    wrist = np.array(ARM[2])
    c.rod([wrist, wrist + (-0.012, 0, 0.035), wrist + (-0.034, -0.004, 0.062)], [0.013, 0.010, 0.001], soft=0.004, count=7, mirrored=True)
