"""Carving tools for height maps: strokes, clay, leaves and berries. All of it original work.

Everything is drawn with strokes: lines with a width at every point.
"""
import numpy as np


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, size):
    """Approximates a Gaussian blur with three box blurs. `size` in points."""
    half = max(1, round(size * 0.87))
    for axis in (0, 1) * 3:
        a = np.moveaxis(np.cumsum(np.pad(np.moveaxis(a, axis, 0).astype(np.float64), [(half + 1, half)] + [(0, 0)] * (a.ndim - 1), 'edge'), 0), 0, axis)
        n = a.shape[axis]
        a = (np.take(a, range(2 * half + 1, n), axis) - np.take(a, range(0, n - 2 * half - 1), axis)) / (2 * half + 1)
    return a.astype(np.float32)


def spline(points, step=1.0, closed=False):
    """A smooth line through all points. The first two columns are its place, the others follow."""
    p = np.asarray(points, float)
    p = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        ta, tb, tc = (np.sqrt(np.hypot(*(v - u)[:2])) + 1e-6 for u, v in ((a, b), (b, c), (c, d)))
        t = np.linspace(0, 1, max(2, int(np.ceil(np.hypot(*(c - b)[:2]) / step))), endpoint=False)[:, None]
        # Tangents of a centripetal Catmull-Rom curve, which never overshoots into a loop.
        m1 = ((b - a) / ta - (c - a) / (ta + tb) + (c - b) / tb) * tb
        m2 = ((c - b) / tb - (d - b) / (tb + tc) + (d - c) / tc) * tb
        out.append((2 * t ** 3 - 3 * t ** 2 + 1) * b + (t ** 3 - 2 * t ** 2 + t) * m1 + (3 * t ** 2 - 2 * t ** 3) * c + (t ** 3 - t ** 2) * m2)
    if not closed:
        out.append(p[-2:-1])
    return np.concatenate(out)


class Clay:
    """Round bodies that grow into each other, seen from the front."""

    def __init__(self):
        self.strokes = []

    def add(self, *points, blend=2.0):
        """A limb through places given as x, y, depth, radius."""
        self.strokes.append((spline(points, 2.5).astype(np.float32), blend))
        return self

    def surface(self, x, y, bottom=-30.0):
        """Height of the surface at every place, or -inf beside it."""
        shape, x, y = x.shape, x.ravel().astype(np.float32), y.ravel().astype(np.float32)
        height = np.full(len(x), -np.inf, np.float32)
        near = np.zeros(len(x), bool)
        for line, blend in self.strokes:
            r = line[:, 3:] + blend + 0.5
            (left, low), (right, high) = (line[:, :2] - r).min(0), (line[:, :2] + r).max(0)
            near |= (x > left) & (x < right) & (y > low) & (y < high)
        todo = np.flatnonzero(near)
        z = np.full(len(todo), max((line[:, 2] + line[:, 3]).max() for line, _ in self.strokes) + 1, np.float32)
        for _ in range(60):
            far = self.distance(x[todo], y[todo], z)
            hit = far < 0.03
            height[todo[hit]] = z[hit]
            going = ~hit & (z > bottom)
            todo, z = todo[going], (z - np.maximum(far, 0.05) * 0.95)[going]
            if not len(todo):
                break
        return height.reshape(shape)

    def distance(self, x, y, z):
        total = np.full(len(x), 99.0, np.float32)
        for line, blend in self.strokes:
            r = line[:, 3:] + blend + 0.5
            (left, low), (right, high) = (line[:, :2] - r).min(0), (line[:, :2] + r).max(0)
            here = np.flatnonzero((x > left) & (x < right) & (y > low) & (y < high))
            if not len(here):
                continue
            px, py, pz = x[here, None] - line[None, :-1, 0], y[here, None] - line[None, :-1, 1], z[here, None] - line[None, :-1, 2]
            way = np.diff(line, axis=0)
            t = np.clip((px * way[:, 0] + py * way[:, 1] + pz * way[:, 2]) / np.maximum((way[:, :3] ** 2).sum(1), 1e-9), 0, 1)
            best = (np.sqrt((px - t * way[:, 0]) ** 2 + (py - t * way[:, 1]) ** 2 + (pz - t * way[:, 2]) ** 2) - line[:-1, 3] - t * way[:, 3]).min(1)
            # Two bodies closer than the blend flow into each other.
            old = total[here]
            h = np.maximum(blend - np.abs(old - best), 0) / blend
            total[here] = np.minimum(old, best) - h * h * h * blend / 6
        return total


class Stroke:
    """The part of a picture that a line with a width covers, and for every point there its place along and across the line."""

    def __init__(self, relief, points, step=0.6, window=None):
        line = spline(points, step)
        r = line[:, 2].max() + 1
        self.window = window or relief.around(*(line[:, :2].min(0) - r), *(line[:, :2].max(0) + r))
        x, y = relief.x[self.window], relief.y[self.window]
        self.line, way = line, np.diff(line, axis=0)
        self.length = np.r_[0, np.cumsum(np.hypot(way[:, 0], way[:, 1]))]
        px, py = x[..., None] - line[:-1, 0], y[..., None] - line[:-1, 1]
        t = np.clip((px * way[:, 0] + py * way[:, 1]) / np.maximum((way[:, :2] ** 2).sum(1), 1e-9), 0, 1)
        dx, dy, wide = px - t * way[:, 0], py - t * way[:, 1], line[:-1, 2] + t * way[:, 2]
        off = np.hypot(dx, dy)
        i = np.argmin(off - wide, -1)[..., None]
        at = lambda a: np.take_along_axis(a, i, -1)[..., 0]
        self.wide, off, t = np.maximum(at(wide), 1e-3), at(off), at(t)
        self.across = np.sign(way[i[..., 0], 0] * at(dy) - way[i[..., 0], 1] * at(dx)) * off / self.wide
        self.along = self.length[i[..., 0]] + t * np.diff(self.length)[i[..., 0]]
        self.inside = np.abs(self.across) < 1
        self.part = self.along / self.length[-1]


class Relief:
    """Heights over a board, and the tone of its surface: below zero stained, above zero rubbed bright."""

    def __init__(self, width, height, step, middle=(0, 0)):
        self.step = step
        self.x, self.y = np.meshgrid(np.arange(-width / 2 + step / 2, width / 2, step) + middle[0], np.arange(height / 2 - step / 2, -height / 2, -step) + middle[1])
        self.x, self.y = self.x.astype(np.float32), self.y.astype(np.float32)
        self.h = np.zeros(self.x.shape, np.float32)
        self.skin = self.h
        self.tone = np.zeros_like(self.h)

    def around(self, left, low, right, high):
        """The part of the picture between two corners."""
        return np.s_[slice(*np.searchsorted(-self.y[:, 0], (-high, -low))), slice(*np.searchsorted(self.x[0], (left, right)))]

    def under(self, line, reach=9):
        """The height of the body along a line. Where the line leaves it, the height falls off slowly."""
        i = np.clip(((self.y[0, 0] - line[:, 1]) / self.step).astype(int), 0, len(self.h) - 1)
        j = np.clip(((line[:, 0] - self.x[0, 0]) / self.step).astype(int), 0, self.h.shape[1] - 1)
        h = np.pad(self.skin[i, j], reach, 'edge')
        return np.convolve(h, np.ones(2 * reach + 1) / (2 * reach + 1), 'valid')

    def lay(self, stroke, height):
        """Puts a shape on the picture. What lies higher covers what lies lower."""
        self.h[stroke.window] = np.where(stroke.inside, np.maximum(height, self.h[stroke.window]), self.h[stroke.window])

    def blade(self, points, lift, shape='ridge', base=None, above=0.0, soft=0.9):
        """A twig, a leaf or a feather."""
        s = Stroke(self, points)
        base = s.line[:, 3] if s.line.shape[1] > 3 else self.under(s.line) + above if base is None else np.full(len(s.line), base)
        a = np.abs(s.across)
        form = {'ridge': 1 - 0.8 * a, 'round': np.sqrt(np.maximum(1 - a * a, 0)), 'gouge': 0.45 + 0.55 * a ** 1.6, 'leaf': 0.62 + 0.38 * np.cos(2 * np.pi * a)}[shape]
        swell = np.sqrt(np.clip(s.wide / s.line[:, 2].max(), 0, 1))
        edge = np.minimum((1 - a) * s.wide / soft, 1)
        self.lay(s, np.interp(s.along, s.length, base) + lift * swell * form * np.maximum(edge, 0))

    def cut(self, points, depth):
        """A cut with the gouge, stained dark."""
        s = Stroke(self, points)
        v = np.maximum(1 - np.abs(s.across), 0)
        self.h[s.window] -= depth * v
        self.tone[s.window] -= (1 + self.tone[s.window]) * np.minimum(v * 2, 1)

    def bead(self, x, y, size, base):
        """A berry or an eye."""
        window = self.around(x - size, y - size, x + size, y + size)
        d = np.hypot(self.x[window] - x, self.y[window] - y) / size
        self.h[window] = np.where(d < 1, np.maximum(base + size * 0.9 * np.sqrt(np.maximum(1 - d * d, 0)), self.h[window]), self.h[window])

    def body(self, clay, flat=0.36, floor=2.4, sole=-9.0, base=0.0):
        """Puts clay on the board. Heights count from `sole` and are scaled by `flat`, but the edge is at least `floor` high."""
        h = clay.surface(self.x, self.y)
        mine = np.isfinite(h)
        h = base + np.where(mine, np.maximum((h - sole) * flat, floor), 0)
        self.h = np.where(mine & (h > self.h), h, self.h)
        self.skin = self.h.copy()


def lock(x, y, heading, length, width, bend=0.0, hook=0.0):
    """The line of a lock of hair: it swells, thins out, and its tip curls. Angles in degrees."""
    t = np.linspace(0, 1, 8)
    way = np.radians(heading + bend * t + hook * t ** 3)
    places = np.cumsum(np.stack([np.cos(way), np.sin(way)], 1) * length / 7, 0)
    places -= places[0]
    wide = width * np.interp(t, (0, 0.15, 0.4, 0.7, 0.9, 1), (0.6, 0.85, 1, 0.72, 0.34, 0.05))
    return np.c_[places + (x, y), wide]


def vine_leaf(r, x, y, heading, size, base, lift=1.7, bend=0.0):
    """Five lobes from one stalk, hollowed between their ribs."""
    window = r.around(x - size * 1.3, y - size * 1.3, x + size * 1.3, y + size * 1.3)
    near, rib, far = 9.0, 0.0, 0.0
    for turn, part in ((-128, 0.52), (128, 0.52), (-64, 0.82), (64, 0.82), (0, 1.0)):
        line = lock(x, y, heading + turn, size * part, 1.0, bend - turn * 0.2, bend)
        t = np.linspace(0, 1, len(line))
        line[:, 2] = size * (0.13 + 0.12 * part) * np.interp(t, (0, 0.25, 0.45, 0.6, 0.72, 0.9, 1), (0.75, 1, 0.98, 0.62, 0.66, 0.26, 0.03))
        s = Stroke(r, line, window=window)
        a = np.abs(s.across)
        near, far = np.minimum(near, a), np.maximum(far, s.part * (a < 1))
        rib = np.maximum(rib, np.exp(-(a * s.wide / 0.55) ** 2) * (s.part < 0.97))
    s.inside = near < 1
    edge = np.clip((1 - near) * size * 0.2 / 0.5, 0, 1)
    r.lay(s, base + lift * (0.5 + 0.5 * near ** 1.6 + 0.38 * rib) * edge * (1.08 - 0.35 * far))


def lobed_leaf(r, x, y, heading, size, base, lift=1.7, bend=0.0, lobes=4, wide=0.34, sharp=0.0):
    """An oak leaf. With sharp lobes that point forward, an acanthus leaf."""
    t = np.linspace(0, 1, 25)
    way = np.radians(heading + bend * t)
    places = np.cumsum(np.stack([np.cos(way), np.sin(way)], 1), 0) * size / 24
    s = Stroke(r, np.c_[places + (x, y), size * wide * np.interp(t, (0, 0.12, 0.35, 0.7, 0.92, 1), (0.16, 0.42, 0.8, 1.0, 0.72, 0.25))])
    a = np.abs(s.across)
    beat = (s.part - (0.16 + 0.14 * sharp) * a) * lobes + 0.35
    beat = np.abs(beat - np.round(beat)) * 2
    reach = 1 - (0.62 * beat if sharp else 0.42 * smooth(0.25, 1.0, beat))
    b = a / np.where(s.part > 0.93, 1, reach)
    form = 0.55 + 0.45 * b ** 1.5 + 0.35 * np.exp(-(a / 0.09) ** 2) + 0.22 * np.exp(-(beat / 0.22) ** 2) * smooth(0.0, 0.2, a)
    edge = np.clip((1 - b) * s.wide / 0.5, 0, 1)
    s.inside = s.inside & (b < 1)
    r.lay(s, base + lift * form * edge * (0.7 + 0.3 * np.sin(np.pi * s.part)))


def rowan_leaf(r, x, y, heading, size, base, lift=1.7, bend=0.0, pairs=5):
    """Leaflets in pairs along a rib, and one at its end."""
    t = np.linspace(0, 1, 2 * pairs + 3)
    way = heading + bend * t
    places = np.cumsum(np.stack([np.cos(np.radians(way)), np.sin(np.radians(way))], 1), 0) * size * 0.76 / len(t)
    r.blade(np.c_[places + (x, y), np.linspace(0.07, 0.035, len(t)) * size], 0.7 * lift, 'round', base=base + 0.3)
    for k in range(pairs):
        i, part = 2 * k + 2, np.sin(np.pi * (0.25 + 0.6 * k / pairs))
        for side in (-1, 1):
            r.blade(lock(*(places[i] + (x, y)), way[i] + side * 58, size * 0.40 * part, size * 0.115 * (0.6 + 0.4 * part), -side * 26), lift, 'leaf', base=base)
    r.blade(lock(*(places[-1] + (x, y)), way[-1], size * 0.32, size * 0.10), lift, 'leaf', base=base)


def berries(r, x, y, size, base, rows=4):
    """A bunch that hangs from its stalk."""
    for k in range(rows):
        for aside in np.arange(rows - k) - (rows - k - 1) / 2:
            r.bead(x + 1.85 * size * aside, y - 1.55 * size * k, size, base + 0.5 * size * (1 - abs(aside) / rows))


def flower(r, x, y, size, base, petals=5, lift=1.6, turn=90.0):
    for i in range(petals):
        way = np.radians(turn + 360 * i / petals)
        out = np.array((np.cos(way), np.sin(way)))
        r.blade(np.array([(*(np.array((x, y)) + out * size * t), size * w, base + lift * z) for t, w, z in ((0.15, 0.16, 0), (0.55, 0.40, 0.25), (0.85, 0.36, 0.15), (1.0, 0.10, 0))]), lift, 'gouge', soft=0.5)
    r.bead(x, y, size * 0.27, base + 0.5 * lift)
