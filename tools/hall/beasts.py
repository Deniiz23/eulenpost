"""The four beasts of the doors as height maps: lion, badger, snake and eagle. All of them original work.

Drawn in hundredths of the width of a shield: x to the right, y up, zero in the middle of a board 100 wide and 125 high. Every beast looks to the right and keeps inside a heater shield as wide as the board.
"""
import numpy as np
from PIL import Image, ImageDraw

WIDE, HIGH = 100.0, 125.0


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def curve(points, step=0.5, closed=False):
    """A smooth line through all points, with a point every `step`. The first two columns are the place, the others follow. A point given twice is a corner."""
    p = np.asarray(points, float)
    p = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        gap = np.hypot(*(c - b)[:2])
        if gap < 1e-9:
            continue
        ta, tb, tc = (np.sqrt(np.hypot(*(v - u)[:2])) + 1e-6 for u, v in ((a, b), (b, c), (c, d)))
        t = np.linspace(0, 1, max(2, int(np.ceil(gap / step))), endpoint=False)[:, None]
        # Tangents of a centripetal Catmull-Rom curve, which never overshoots into a loop.
        m1 = ((b - a) / ta - (c - a) / (ta + tb) + (c - b) / tb) * tb
        m2 = ((c - b) / tb - (d - b) / (tb + tc) + (d - c) / tc) * tb
        out.append((2 * t ** 3 - 3 * t ** 2 + 1) * b + (t ** 3 - 2 * t ** 2 + t) * m1 + (3 * t ** 2 - 2 * t ** 3) * c + (t ** 3 - t ** 2) * m2)
    if not closed:
        out.append(p[-2:-1])
    return np.concatenate(out)


def blur(a, sigma):
    """Gaussian blur. The picture is continued beyond its rim with the values at the rim."""
    pad = int(3 * sigma) + 1
    p = np.pad(a, pad, 'edge')
    fy, fx = np.fft.fftfreq(p.shape[0])[:, None], np.fft.rfftfreq(p.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(p) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy)), p.shape)[pad:-pad, pad:-pad].astype(np.float32)


def inside(soft, sigma):
    """How far inside its rim a place lies, read from the blurred cover. Exact for a straight rim."""
    x = np.clip(2 * soft - 1, -0.999, 0.999)
    l = np.log(1 - x * x)
    k = 2 / (np.pi * 0.147) + l / 2
    return np.sign(x) * np.sqrt(np.sqrt(k * k - l / 0.147) - k) * sigma * np.sqrt(2)


def drape(heights, x, y):
    """A surface through heights given as x, y, z, as flat between them as possible. A single number gives a level surface."""
    p = np.atleast_2d(np.asarray(heights, float))
    if p.shape[1] == 1:
        return np.full(x.shape, p[0, 0], np.float32)
    bend = lambda d: d * d * np.log(d + 1e-9)
    q, n = p[:, :2] / 50, len(p)
    a = np.zeros((n + 3, n + 3))
    a[:n, :n] = bend(np.hypot(q[:, None, 0] - q[None, :, 0], q[:, None, 1] - q[None, :, 1]))
    a[:n, n:] = np.c_[np.ones(n), q]
    a[n:, :n] = a[:n, n:].T
    w = np.linalg.lstsq(a, np.r_[p[:, 2], 0, 0, 0], rcond=None)[0]
    # Solved only on every other unit, which is enough for so smooth a surface. The drawing may lie turned on the board.
    corner, across, down = (np.array((x[i, j], y[i, j]), float) for i, j in ((0, 0), (0, -1), (-1, 0)))
    u, v = np.meshgrid(np.linspace(0, 1, int(np.hypot(*(across - corner)) / 2) + 2), np.linspace(0, 1, int(np.hypot(*(down - corner)) / 2) + 2))
    gx, gy = ((corner[k] + (across[k] - corner[k]) * u + (down[k] - corner[k]) * v) / 50 for k in (0, 1))
    z = w[n] + w[n + 1] * gx + w[n + 2] * gy
    for (px, py), k in zip(q, w[:n]):
        z += k * bend(np.hypot(gx - px, gy - py))
    return np.asarray(Image.fromarray(z.astype(np.float32)).resize(x.shape[::-1], Image.BICUBIC))


class Ribbon:
    """A limb: a line through stations given as x, y, width to the left of the path and width to the right."""

    def __init__(self, *stations, step=0.5):
        self.line = line = curve(stations, step)
        way = np.gradient(line[:, :2], axis=0)
        self.way = way / np.maximum(np.hypot(way[:, 0], way[:, 1]), 1e-9)[:, None]
        self.left = np.stack([-self.way[:, 1], self.way[:, 0]], 1)
        self.length = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]

    def at(self, part, across=0.0):
        """The place at a share `part` of the length. `across` runs from -1 at the right rim to 1 at the left."""
        i = np.interp(part, self.length / self.length[-1], np.arange(len(self.line)))
        k = np.minimum(np.asarray(i).astype(int), len(self.line) - 2)
        f = np.asarray(i - k)[..., None]
        line, left = self.line[k] * (1 - f) + self.line[k + 1] * f, self.left[k] * (1 - f) + self.left[k + 1] * f
        return line[..., :2] + left * (np.asarray(across) * np.where(np.asarray(across) > 0, line[..., 2], line[..., 3]))[..., None]

    def pieces(self):
        """Quads that together fill the limb, even where it bends more sharply than it is wide, and a round cap at each end."""
        a, b = self.line[:, :2] + self.left * self.line[:, 2:3], self.line[:, :2] - self.left * self.line[:, 3:4]
        turn = np.linspace(0, np.pi, 13)[:, None]
        ends = [(a[i] + b[i]) / 2 + (a[i] - b[i]) / 2 * np.cos(turn) + out * self.way[i] * np.hypot(*(a[i] - b[i])) * 0.4 * np.sin(turn) for i, out in ((0, -1), (-1, 1))]
        return [np.array((a[i], a[i + 1], b[i + 1], b[i])) for i in range(len(a) - 1)] + ends


class Stroke:
    """Where a line with a width lies on the board: for every place near it how far along and how far across."""

    def __init__(self, board, points, step=0.5):
        line = curve(points, step)
        line[:, 2] = np.maximum(line[:, 2], 0)
        r = line[:, 2].max() + 1.5 / board.scale
        self.win = board.window(line[:, :2].min(0) - r, line[:, :2].max(0) + r)
        shape = board.x[self.win].shape
        x, y = board.x[self.win].ravel(), board.y[self.win].ravel()
        a, way = line[:-1].astype(np.float32), np.diff(line, axis=0).astype(np.float32)
        span = np.maximum((way[:, :2] ** 2).sum(1), 1e-12)
        self.line, self.length = line, np.r_[0, np.cumsum(np.sqrt(span))]
        off, wide, along = (np.empty(len(x), np.float32) for _ in range(3))
        many = max(1, 1_500_000 // len(a))
        for k in range(0, len(x), many):
            px, py = x[k:k + many, None] - a[:, 0], y[k:k + many, None] - a[:, 1]
            t = np.clip((px * way[:, 0] + py * way[:, 1]) / span, 0, 1)
            dx, dy = px - t * way[:, 0], py - t * way[:, 1]
            far, w = np.hypot(dx, dy), a[:, 2] + t * way[:, 2]
            i = np.argmin(far, 1)[:, None]
            at = lambda v: np.take_along_axis(v, i, 1)[:, 0]
            # Positive to the left of the path.
            off[k:k + many] = at(far) * np.where(way[i[:, 0], 0] * at(dy) - way[i[:, 0], 1] * at(dx) < 0, -1, 1)
            wide[k:k + many], along[k:k + many] = at(w), self.length[i[:, 0]] + at(t) * np.sqrt(span)[i[:, 0]]
        self.off, self.wide, self.along = off.reshape(shape), np.maximum(wide.reshape(shape), 1e-4), along.reshape(shape)
        self.across, self.part = self.off / self.wide, self.along / self.length[-1]
        self.cover = np.clip((self.wide - np.abs(self.off)) * board.scale + 0.5, 0, 1) * (wide.reshape(shape) > 0)
        self.swell = np.sqrt(np.clip(self.wide / line[:, 2].max(), 0, 1))


class Board:
    """Heights of a carving, from 0 at the ground to 1, on a board with this many rows of points."""

    def __init__(self, rows, grow=1.0, right=0.0, up=0.0, turn=0.0):
        """Places the drawing on the board without a change to its coordinates.

        `grow` enlarges it, `right` and `up` move it in units of the board, and `turn` then turns it about the middle of the board, in degrees counterclockwise.
        """
        self.rows, self.cols, self.scale = rows, round(rows * WIDE / HIGH), rows / HIGH * grow
        self.cos, self.sin = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        self.left, self.top = self.cols / 2 + (right * self.cos - up * self.sin) * rows / HIGH, rows / 2 - (right * self.sin + up * self.cos) * rows / HIGH
        east, north = np.meshgrid(((np.arange(self.cols) + 0.5 - self.left) / self.scale).astype(np.float32), ((self.top - np.arange(rows) - 0.5) / self.scale).astype(np.float32))
        self.x, self.y = (east * self.cos + north * self.sin).astype(np.float32), (north * self.cos - east * self.sin).astype(np.float32)
        self.h, self.cover = np.zeros(self.x.shape, np.float32), np.zeros(self.x.shape, np.float32)
        self.skin = self.h
        self.fine = 4 if rows > 1100 else 8

    def spot(self, x, y):
        """The column and the row of a place of the drawing."""
        return self.left + self.scale * (x * self.cos - y * self.sin), self.top - self.scale * (x * self.sin + y * self.cos)

    def window(self, low, high):
        """The part of the board that holds everything between two corners of the drawing."""
        col, row = self.spot(np.array((low[0], high[0], low[0], high[0])), np.array((low[1], low[1], high[1], high[1])))
        c = np.clip(np.array((np.floor(col.min()), np.ceil(col.max()) + 1)), 0, self.cols).astype(int)
        r = np.clip(np.array((np.floor(row.min()), np.ceil(row.max()) + 1)), 0, self.rows).astype(int)
        return np.s_[r[0]:max(r[1], r[0] + 1), c[0]:max(c[1], c[0] + 1)]

    def fill(self, shapes, pad):
        """How much of every point the shapes cover, in a window around them."""
        win = self.window(np.min([s.min(0) for s in shapes], 0) - pad, np.max([s.max(0) for s in shapes], 0) + pad)
        n, top, left = self.fine, win[0].start, win[1].start
        picture = Image.new('L', ((win[1].stop - left) * n, (win[0].stop - top) * n))
        draw = ImageDraw.Draw(picture)
        for s in shapes:
            col, row = self.spot(s[:, 0], s[:, 1])
            px, py = (col - left) * n, (row - top) * n
            draw.polygon(list(zip(np.round(px).tolist(), np.round(py).tolist())), fill=255)
        return win, np.asarray(picture.reduce(n), np.float32) / 255

    def lay(self, win, cover, height, cut=False):
        """What lies higher covers what lies lower. With `cut` the form replaces what lay there."""
        self.h[win] += cover * (height - self.h[win] if cut else np.maximum(height - self.h[win], 0))
        self.cover[win] = np.maximum(self.cover[win], cover)

    def keep(self):
        """From now on locks and feathers follow the carving as it is at this moment, not each other."""
        self.skin = self.h.copy()

    def mass(self, shape, z, edge=1.0, drop=0.12, dome=0.0, wide=3.0, trench=0.0, flat=False):
        """A body with an upright rim and a rounded shoulder. Returns a mask of where it lies.

        `z` is its level, or a list of heights it passes through as x, y, z.
        `edge` is the width of the shoulder, `drop` how far it falls at the rim.
        `dome` is how far the body rises towards its middle, `wide` how far from the rim.
        `trench` is the depth of the cut around it where it lies on another form.
        `flat` makes the shoulder a flat chamfer with a sharp edge.
        """
        shapes = shape.pieces() if isinstance(shape, Ribbon) else [curve(shape, 0.4, closed=True)[:, :2]]
        win, cover = self.fill(shapes, 3 * max(edge, wide if dome else 0) + 1)
        level = drape(z, self.x[win], self.y[win])
        soft = blur(cover, edge * self.scale)
        height = level - drop * (1 - np.clip(inside(soft, edge) / (1.6 * edge), 0, 1) if flat else (1 - np.clip(2 * soft - 1, 0, 1)) ** 2)
        if dome:
            height -= dome * (1 - np.clip(2 * blur(cover, wide * self.scale) - 1, 0, 1)) ** 2
        if trench:
            # The stop cut around a form that lies on another.
            self.h[win] -= trench * np.clip(2 * soft, 0, 1) ** 2 * (1 - cover) * np.clip((level - self.h[win]) * 20, 0, 1) * self.cover[win]
        self.lay(win, cover, height)
        whole = np.zeros_like(self.h)
        whole[win] = cover
        return whole

    def sink(self, shape, z, edge=0.5):
        """A hollow down to a level: a mouth, the eye of a loop."""
        win, cover = self.fill([curve(shape, 0.4, closed=True)[:, :2]], 3 * edge + 1)
        self.h[win] -= np.clip(2 * blur(cover, edge * self.scale) - 0.5, 0, 1) * np.maximum(self.h[win] - z, 0)

    def at(self, x, y):
        """The height of the carving at a place."""
        col, row = self.spot(x, y)
        return float(self.h[np.clip(int(row), 0, self.rows - 1), np.clip(int(col), 0, self.cols - 1)])

    def under(self, line, hold=0.02):
        """The height of the carving along a line, as of the last `keep`, smoothed. Where the line leaves a body, the height falls by at most `hold` per unit."""
        col, row = self.spot(line[:, 0], line[:, 1])
        i, j = np.clip(row.astype(int), 0, self.rows - 1), np.clip(col.astype(int), 0, self.cols - 1)
        h = self.skin[i, j].astype(float)
        step = np.r_[0, np.hypot(*np.diff(line[:, :2], axis=0).T)]
        for k in range(1, len(h)):
            h[k] = max(h[k], h[k - 1] - hold * step[k])
        n = min(len(h) // 2, 4)
        return np.convolve(np.pad(h, n, 'edge'), np.ones(2 * n + 1) / (2 * n + 1), 'valid')

    def blade(self, points, lift, form='ridge', lean=0.0, base=None, above=0.0, dip=0.0, veins=(), barbs=None, hold=0.02, hollow=1.0, on=None):
        """A raised line: a lock, a feather, a claw, a bone.

        `points` are x, y, half the width and, optionally, the level the line lies on. Without that level it is `base`, or else the carving below plus `above`.
        `form` is 'ridge' for two planes that meet in an edge, 'round' for half a rod, or a number above 1 for a flat top with flanks that many times steeper.
        `lean` moves the ridge to the left of the path, `hollow` above 1 scoops out the flanks.
        `dip` sinks the rims into what lies below, and the line then replaces what it crosses.
        `veins` are cuts along the line: across, depth and, if not narrow, half the width.
        `barbs` are slanting cuts from the ridge to the rims: spacing and depth.
        `hold` is passed to `under`, `on` is a mask that keeps the line within a body.
        """
        s = Stroke(self, points)
        base = s.line[:, 3] if s.line.shape[1] > 3 else self.under(s.line, hold) + above if base is None else np.full(len(s.line), base, float)
        u, a = s.across, np.abs(s.across)
        if form == 'round':
            shape = np.sqrt(np.maximum(1 - u * u, 0))
        else:
            flank = np.clip(1 - np.where(u > lean, (u - lean) / (1 - lean), (lean - u) / (1 + lean)), 0, 1)
            shape = np.minimum(flank * (1 if form == 'ridge' else form), 1) ** hollow
        for across, depth, *wide in veins:
            cut = np.maximum(1 - np.abs(u - across) / (wide[0] if wide else 0.2), 0)
            shape = shape - depth * (cut * (2 - cut) if wide else cut) * smooth(0, 0.2, s.part) * smooth(1, 0.7, s.part)
        if barbs:
            comb = (s.along - np.abs(s.off - lean * s.wide) * 1.3) / barbs[0] % 1
            shape = shape - barbs[1] * np.abs(2 * comb - 1) * smooth(0.04, 0.3, np.abs(u - lean)) * smooth(1, 0.8, a)
        self.lay(s.win, s.cover if on is None else s.cover * on[s.win], np.interp(s.along, s.length, base).astype(np.float32) - dip + (lift + dip) * s.swell * np.clip(shape, 0, 1), cut=dip > 0)
        return s

    def groove(self, points, depth, form='v', on=None):
        """A cut along a line. `form` is 'v' for a sharp cut or 'u' for a round one. A depth below zero raises a rib instead."""
        s = Stroke(self, points)
        a = np.clip(np.abs(s.across), 0, 1)
        shape = 1 - a if form == 'v' else (1 - a * a) ** 2
        self.h[s.win] -= depth * shape * s.swell ** 2 * (self.cover if on is None else on)[s.win]

    def ledge(self, points, depth, on=None):
        """A step: to the left of the path the wood stays, to the right it falls away and comes back up within the width."""
        s = Stroke(self, points)
        fall = np.clip(-s.off * self.scale + 0.5, 0, 1) * np.clip(1 + s.across, 0, 1) ** 2 * (np.abs(s.across) < 1)
        self.h[s.win] -= depth * fall * s.swell ** 2 * (self.cover if on is None else on)[s.win]

    def tip(self, x, y, heading, long, half, depth, on=None):
        """The pointed end of a lock that lies over what is behind it: a step cut around the point."""
        a = np.radians(heading)
        ahead, aside, end = np.array((np.cos(a), np.sin(a))) * long, np.array((-np.sin(a), np.cos(a))) * half, np.array((x, y))
        self.ledge(np.c_[[end - ahead - aside, end - ahead * 0.5 - aside * 0.62, end, end - ahead * 0.5 + aside * 0.62, end - ahead + aside], (0.3, 1.0, 1.4, 1.0, 0.3)], depth, on)


def lock(x, y, heading, length, width, bend=0.0, hook=0.0, wave=0.0):
    """The line of a lock of hair: it comes out broad from under the others, sways, thins out, and its tip curls. Angles in degrees."""
    t = np.linspace(0, 1, 9)
    way = np.radians(heading + bend * t + hook * t ** 3 + wave * np.sin(2 * np.pi * t))
    places = np.r_[[(0, 0)], np.cumsum(np.stack([np.cos(way), np.sin(way)], 1)[:-1] * length / 8, 0)]
    return np.c_[places + (x, y), width * np.interp(t, (0, 0.2, 0.6, 0.88, 1), (0.9, 1, 0.74, 0.36, 0.03))]


def eye(b, x, y, size, heading=0.0, slit=False, deep=0.1):
    """An eye: a deep almond, the ball in it, the pupil drilled or slit."""
    a = np.radians(heading)
    way, up, c = np.array((np.cos(a), np.sin(a))) * size, np.array((-np.sin(a), np.cos(a))) * size, np.array((x, y))
    bed = b.at(x, y) - deep
    b.sink([c + way, c + way, c + way * 0.25 + up * 0.6, c - way * 0.55 + up * 0.5, c - way, c - way, c - way * 0.35 - up * 0.5, c + way * 0.4 - up * 0.45], bed, edge=0.15)
    b.blade(np.c_[[c - way * 0.72, c, c + way * 0.72], np.array((0.2, 0.44, 0.2)) * size], deep * 0.85, 'round', base=bed)
    b.groove(np.c_[[c + way * 0.08 + up * 0.3, c + way * 0.08 - up * 0.3] if slit else [c + way * 0.05, c + way * 0.15], np.full(2, (0.14 if slit else 0.22) * size)], deep, 'u')


def quill(x, y, heading, length, width, bend=0.0, sharp=False):
    """The line of a feather: narrow at its root, broad towards its tip. The tip is round, or with `sharp` drawn out to a point."""
    t = np.linspace(0, 1, 7)
    way = np.radians(heading + bend * t)
    places = np.r_[[(0, 0)], np.cumsum(np.stack([np.cos(way), np.sin(way)], 1)[:-1] * length / 6, 0)]
    return np.c_[places + (x, y), width * np.interp(t, (0, 0.3, 0.6, 0.86, 1) if sharp else (0, 0.3, 0.75, 0.93, 1), (0.5, 0.9, 1, 0.6, 0.1) if sharp else (0.5, 0.85, 1, 0.72, 0.2))]


def along(path, count):
    """Places spread evenly along a line, and where the line points at each, in degrees."""
    line = curve(path, 0.25)
    length = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    i = np.searchsorted(length, np.linspace(0, length[-1], count)).clip(1, len(line) - 1)
    return line[i], np.degrees(np.arctan2(*(line[i] - line[i - 1]).T[::-1]))


def turn(heading, to, share):
    """A heading turned a share of the way to another, the short way round."""
    return heading + ((to - heading + 180) % 360 - 180) * share


def shift(points, grow=1.0, right=0.0, up=0.0, turn=0.0, about=(0.0, 0.0)):
    """Points enlarged and turned (degrees) around a place, then moved. `grow` may differ across and up. Further columns, a width or a height, stay as they are."""
    p, a, (wider, higher) = np.array(points, float), np.radians(turn), np.broadcast_to(grow, 2)
    x, y = (p[:, 0] - about[0]) * wider, (p[:, 1] - about[1]) * higher
    p[:, 0], p[:, 1] = about[0] + right + x * np.cos(a) - y * np.sin(a), about[1] + up + x * np.sin(a) + y * np.cos(a)
    return p


def paw(b, x, y, heading, size=1.0, toes=4, spread=21, base=0.5, claw=1.0, curl=1.0):
    """A pad and toes with their claws, fanned around a heading. The claws curl to the right of it."""
    ahead = np.array((np.cos(np.radians(heading)), np.sin(np.radians(heading)))) * size
    b.blade(np.c_[[np.array((x, y)) - ahead * 2.6, np.array((x, y)) + ahead * 1.6], (3.6 * size, 3.9 * size)], 0.06, 'round', base=base)
    for k in np.argsort(-np.abs(np.arange(toes) - (toes - 1) / 2 - 0.3)):
        a = np.radians(heading + (k - (toes - 1) / 2) * spread)
        toe = np.array((np.cos(a), np.sin(a))) * size
        root, tip = np.array((x, y)) + toe * 0.8, np.array((x, y)) + toe * 5.6
        b.blade(np.c_[[root, root * 0.45 + tip * 0.55, tip], np.array((1.5, 2.15, 1.5)) * size], 0.11 * size, 'round', base=base + 0.02, dip=0.05)
        c1, c2 = (np.array((np.cos(a - t * curl), np.sin(a - t * curl))) * size * claw for t in (0.45, 1.3))
        b.blade(np.c_[[tip - toe * 0.9, tip + c1 * 1.8, tip + c1 * 1.8 + c2 * 2.3], (1.2 * size, 0.9 * size, 0.03)], 0.11 * size, 'ridge', base=base + 0.05)


def lion(b):
    rng = np.random.default_rng(3)

    # The tail, behind everything: thick at the croup, thin before its tuft of three locks.
    b.blade([(-13, -5, 4.2), (-21, -10.5, 3.7), (-29, -12.5, 3.1), (-36.5, -6, 2.5), (-37.5, 5, 1.9), (-32, 16, 1.5), (-28.5, 27, 1.3), (-31, 33.5, 1.5)], 0.12, lean=0.25, base=0.24, hollow=0.75)
    for args in ((-32.4, 34.2, 128, 11.5, 2.9, -8, 30, 4), (-30.6, 34.4, 72, 10.5, 2.8, 8, -30, -4), (-31.5, 35, 100, 16.5, 3.4, 0, 0, 8)):
        b.blade(lock(*args), 0.14, lean=0.3, base=0.3, dip=0.04, veins=((-0.4, 0.3), (0.05, 0.25), (0.45, 0.3)), hollow=1.5)
    # The far legs, one blade for each bone. The far hind leg is lifted and comes forward from under the belly.
    b.blade([(-3, -13, 7, 0.34), (5, -15.5, 6.4, 0.34), (12.5, -17.8, 4.8, 0.34)], 0.1, lean=0.2, hollow=0.7)
    b.blade([(12.5, -17.8, 4.4, 0.33), (13.4, -23, 3.4, 0.32), (12.6, -28, 2.6, 0.32)], 0.1, lean=0.3)
    b.blade([(12.4, -27.8, 2.8, 0.32), (14.4, -30.6, 2.5, 0.32), (16.4, -32, 2.7, 0.32)], 0.1, lean=0.3)
    paw(b, 17.6, -32.2, -14, 0.9, base=0.36)
    b.blade([(12, 13, 6, 0.36), (17, 7, 5.6, 0.36), (20.8, 2.6, 4.6, 0.36)], 0.1, lean=0.2, hollow=0.7)
    b.blade([(20.8, 2.6, 4.4, 0.35), (25.5, 1.4, 3.7, 0.34), (29.8, 2.0, 3.0, 0.34), (31.6, 1.8, 3.2, 0.34)], 0.1, lean=0.3)
    paw(b, 33.2, 1.2, -24, 0.92, base=0.38)
    # The body: a deep chest, a narrow loin, a hollow back.
    # Cuts between the ribs, a hollow behind the shoulder and one in the flank.
    torso = [(-1, 28), (-6.5, 20), (-9.4, 10), (-12.7, 0), (-17, -9), (-20.5, -17), (-20, -24), (-14, -28), (-6, -26), (1, -20), (-1.4, -14.5), (-3.6, -8.8), (-0.6, -3.6), (5, 0), (11, 2), (16.4, 4.2), (20.2, 8.6), (22, 15.5), (19, 24), (12, 30), (5, 32)]
    body = b.mass(torso, [(8, 10, 0.70), (0, 14, 0.64), (-8, 14, 0.56), (-11, -4, 0.58), (1, -1.5, 0.6), (-7, -8, 0.58), (-16, -18, 0.58), (-4, -22, 0.54), (17, 14, 0.66), (0, 26, 0.62)], edge=1.0, drop=0.1, dome=0.14, wide=3.2, trench=0.05)
    for k, long in enumerate((1, 0.85, 0.68)):
        x, y = 2.4 - 3.2 * k, 7.6 - 3.6 * k
        b.groove([(x - 6.2 * long, y + 3.2 * long, 1.2), (x - 1, y + 1.4, 2.5), (x + 4.4 * long, y - 2.6 * long, 2.4), (x + 6.6 * long, y - 6.4 * long, 1.0)], -0.06, 'u', on=body)
        b.groove([(x - 1.6 - 6.2 * long, y + 1.4 + 3.2 * long, 0.4), (x - 2.6, y - 0.4, 0.9), (x - 1.6 + 4.4 * long, y - 1.8 - 2.6 * long, 0.9), (x - 1.6 + 6.6 * long, y - 1.8 - 6.4 * long, 0.4)], 0.03, 'v', on=body)
    b.ledge([(-11.5, 0.8, 1.5), (-8, -2.4, 3.0), (-4.8, -5.2, 3.0), (-2.4, -7.4, 1.5)], 0.04, on=body)
    b.groove([(-9, 15, 1.5), (-5.5, 9.5, 3.2), (-2, 6.5, 1.5)], 0.035, 'u', on=body)
    # The near hind leg: first the foot, then thigh and gaskin over it as one mass, with a hollow between the front and back muscles.
    # The leg bends backward at the hock. The heel bone stands out behind the joint, and the tendon runs up from it.
    b.blade([(-11.2, -39.4, 3.0, 0.6), (-10.4, -43.4, 2.5, 0.58), (-8.2, -47.2, 2.5, 0.57), (-5.4, -50, 2.9, 0.56)], 0.12, lean=0.3)
    b.groove([(-12.4, -41.4, 0.4), (-11.4, -44.6, 0.7), (-9.2, -47.8, 0.4)], 0.03, 'u')
    paw(b, -3.2, -50.6, -2, 1.05, base=0.58, claw=1.15)
    haunch = [(-15, -7.5), (-8, -9), (-1, -15), (4.8, -22), (7.6, -26.6), (7.4, -30), (3.4, -34.2), (-2.4, -37.4), (-6.6, -39.8), (-9.4, -41.6), (-12.4, -41.6), (-13.8, -39.6), (-12.6, -36.4), (-12.4, -32.4), (-14.2, -28), (-18, -23.4), (-20.4, -15.5), (-17.6, -9.5)]
    thigh = b.mass(haunch, [(-9, -21, 0.82), (-17.6, -9.5, 0.56), (-15, -7.5, 0.57), (-8, -9, 0.58), (-12.5, -12, 0.6), (-5.5, -14, 0.62), (-1, -15, 0.58), (4.5, -27, 0.76), (-17, -21, 0.7), (-2, -33.5, 0.64), (-10.6, -38.8, 0.6)], edge=0.9, drop=0.1, dome=0.1, wide=3.0, trench=0.06)
    b.groove([(-12, -13, 1.2), (-6.5, -21, 2.2), (-2.5, -28.5, 2.0), (-5.5, -35, 1.2)], 0.05, 'u', on=thigh)
    b.groove([(-15.6, -25, 0.8), (-11.2, -30.8, 1.5), (-10, -36.8, 0.8)], 0.04, 'u', on=thigh)
    b.blade([(-11.7, -34.6, 0.4, 0.55), (-12.3, -36.6, 1.1, 0.59), (-12.8, -38.8, 1.9, 0.61), (-11.9, -41.4, 2.3, 0.6), (-10.6, -43.8, 1.6, 0.58)], 0.09, lean=-0.2)
    # The near foreleg, raised to strike: one line from the mane to the paw, so that its ridge turns at the elbow.
    b.blade([(0, 27, 5, 0.5), (6, 19.5, 8, 0.68), (13, 12.5, 7.2, 0.72), (19.6, 7.4, 5.2, 0.72), (19.6, 7.4, 5.2, 0.72), (24, 11, 4.3, 0.68), (28.5, 15.6, 3.5, 0.66), (31.6, 20, 3.1, 0.64), (32.8, 21.8, 3.4, 0.64)], 0.12, lean=0.25, hollow=0.8)
    b.groove([(22.5, 8.4, 0.5), (26.6, 12.2, 0.9), (30.4, 17.2, 0.5)], 0.03, 'u')
    paw(b, 34.8, 23.6, 24, 1.05, base=0.66, claw=1.15)
    # The mane on neck and breast: a mass, then strands from the rim to the face, each over the last and no two alike.
    mane = [(12, 54), (4, 56), (-3, 52.5), (-7, 46), (-8, 38), (-6, 30.5), (-1.5, 25.5), (4.5, 23), (10.5, 22.5), (15, 24.5), (17, 28.5), (15, 32.5), (11, 37), (8.5, 44), (10, 51)]
    b.mass(mane, [(-6.5, 38, 0.6), (-2, 27, 0.62), (8, 23.5, 0.66), (16, 28, 0.7), (4, 34, 0.74), (2, 52, 0.66), (8, 44, 0.78), (12, 34, 0.76)], edge=1.6, drop=0.16, trench=0.06)
    b.keep()
    tiers = (([(7, 55.5), (-2.5, 51.5), (-7, 44), (-7.5, 36), (-5, 29.5), (-0.5, 25), (5.5, 23), (11.5, 23), (16, 26), (17, 30)], 13, 12.5, 3.0), ([(9.5, 54), (2, 50), (-2, 43.5), (-2.5, 36.5), (0.5, 30.5), (5.5, 27.5), (11, 27), (14.5, 30)], 10, 12, 2.9), ([(11, 52.5), (6.5, 48), (4.5, 42), (5.5, 36), (8.5, 32), (12.5, 31)], 8, 10, 2.7))
    for k, (path, count, length, width) in enumerate(tiers):
        places, _ = along(path, count)
        for i, (x, y) in enumerate(places):
            away, curl = np.degrees(np.arctan2(y - 43, x - 12)), 1 if (i + k) // 2 % 2 else -1
            b.blade(lock(x, y, turn(away, 255, 0.45) + rng.uniform(-8, 8), length * rng.uniform(0.75, 1.3), width * rng.uniform(0.7, 1.05), -14 * curl * rng.uniform(0.5, 1.5), 60 * curl * rng.uniform(0.4, 1.4), 12 * curl * rng.uniform(0, 1.5)), 0.1, lean=0.35 * curl, above=0.03 * k, dip=0.05, veins=((-0.5 * curl, 0.3), (-0.1 * curl, 0.25), (0.4 * curl, 0.3)), hold=0.008, hollow=1.5)
    # The head: the open mouth, jaw, tongue and teeth, then skull and muzzle over them.
    place = lambda points: shift(points, 1.1, about=(14, 44))
    b.sink(place([(16.5, 37.6), (30, 37.6), (31, 34), (27, 29.5), (22, 31.5)]), 0.3)
    b.mass(place([(16.1, 37.7), (20, 34.4), (24.6, 32.1), (26.5, 30.6), (26, 29.2), (21.5, 28.6), (16.5, 30), (12.5, 32.6), (11.1, 35.3)]), place([(14, 34, 0.86), (24, 30.5, 0.9)]), edge=0.7, drop=0.1, trench=0.05)
    b.blade(place([(18, 36.2, 1.5), (22.5, 34.6, 2.0), (26.5, 33.8, 1.8), (29.6, 34.4, 1.2), (31, 35.4, 0.3)]), 0.08, 'round', base=0.7)
    b.blade(place([(25.2, 31.4, 1.1), (25.7, 33.4, 0.8), (26, 35.4, 0.05)]), 0.07, base=0.9)
    face = b.mass(place([(7.2, 51.5), (12.8, 52.3), (17.6, 51), (21.8, 48.6), (25.8, 47), (30.2, 45.2), (31.2, 43.2), (30.4, 41.8), (31, 39.8), (30, 36.8), (23, 36.9), (17.4, 38), (13.9, 34.7), (10, 35.8), (7.2, 39.8), (6, 45.4)]), place([(12, 49, 0.9), (19, 49, 0.98), (26, 45.8, 0.95), (28, 40.5, 1.0), (15, 41, 0.97), (8, 43, 0.88), (14, 36.5, 0.92), (22.5, 43, 0.9)]), edge=0.7, drop=0.1, trench=0.06)
    b.blade(place([(28.4, 37.6, 1.3), (28.2, 35.4, 0.9), (27.8, 33, 0.05)]), 0.07, base=0.9)
    # A heavy brow over a deep eye, the bone of the cheek, the furrow that parts muzzle and cheek.
    b.groove(place([(13.5, 50.6, 1.3), (18.6, 49.6, 2.4), (22.8, 47.4, 1.5)]), -0.05, 'u', on=face)
    b.ledge(place([(14.6, 49.6, 1.5), (19, 48, 2.9), (23, 46.2, 1.5)]), 0.09, on=face)
    eye(b, *place([(19.5, 46.2)])[0], 2.3, -20)
    b.groove(place([(22, 44.2, 1.4), (15.5, 43, 2.4), (10.5, 44.6, 1.8)]), -0.04, 'u', on=face)
    b.ledge(place([(10.5, 42.6, 2.0), (15.5, 41.2, 3.4), (21.5, 42.6, 2.0)]), 0.06, on=face)
    b.ledge(place([(22.5, 46.4, 1.0), (26, 45.4, 1.6), (29.6, 44.3, 1.0)]), 0.04, on=face)
    b.groove(place([(23.2, 45.2, 0.5), (22.8, 42, 1.6), (19.4, 38.6, 0.6)]), 0.07, 'v', on=face)
    # The nose with its nostril, the wrinkles of a snarl, the pad of the whiskers.
    b.groove(place([(27.6, 46.4, 0.4), (29.2, 44.2, 1.1), (31, 42.6, 0.4)]), 0.07, 'v', on=face)
    b.sink(place([(29.6, 43.9), (30.6, 43.5), (30.9, 42.9), (29.9, 43)]), 0.84, edge=0.12)
    for x in (24.4, 26):
        b.groove(place([(x, 47.2 - 0.4 * (x - 24), 0.3), (x + 0.7, 45.4 - 0.4 * (x - 24), 0.75), (x + 0.4, 43.6 - 0.3 * (x - 24), 0.3)]), 0.045, 'v', on=face)
    b.groove(place([(24.8, 41.4, 1.7), (27.6, 40.6, 2.6), (30, 40, 1.5)]), -0.05, 'u', on=face)
    for y in (41.8, 40.3, 38.8):
        b.groove(place([(24.8, y, 0.25), (27.2, y - 0.1, 0.75), (30, y - 0.5, 0.25)]), 0.045, 'v', on=face)
    # The ear, and the ruff between head and mane.
    b.blade(place([(9.6, 50.6, 2.6), (8.6, 52.6, 3.2), (8.4, 54.4, 2.6)]), 0.08, 'round', base=0.9)
    b.groove(place([(9.2, 51.6, 0.9), (8.7, 53, 1.5), (8.6, 54.2, 0.9)]), 0.06, 'u')
    for (x, y), heading in zip(place([(8, 48), (6.6, 43.6), (7.4, 39.4), (9, 36), (12, 32.4)]), (196, 218, 236, 250, 264)):
        b.blade(lock(x, y, heading, 10, 3.0, 12, -60), 0.1, lean=-0.4, base=0.84, dip=0.04, veins=((0.4, 0.35, 0.35),), hollow=1.5)


def badger(b):
    rng = np.random.default_rng(7)

    def fur(where, one, other, rows, slant=0.0, long=(6, 12)):
        """Coarse hair between two lines, in short strokes that run along them.

        `rows` is the number of rows, no two of them in step. Where the lines run close, every other row is left out.
        `slant` lets the strokes drift from the first line towards the other.
        `long` is the range of their length. About a third are longer and deeper and part the coat.
        A stroke deepens towards its end and stops short, so that the hair above lies over the hair below.
        """
        (one, _), (other, _) = along(one, 80), along(other, 80)
        gap = np.hypot(*(other - one).T) / max(rows, 1)
        for k, share in enumerate(np.linspace(0.03 - 0.1 * slant, 0.97, rows)):
            step = max(np.hypot(*np.diff(one + (other - one) * share, axis=0).T).mean(), 1e-3)
            at = -rng.uniform(0, 0.4 * long[0]) / step
            while at < 79:
                parts = rng.random() < 0.3
                n = rng.uniform(*long) * (1.4 if parts else 0.8) / step
                i = np.arange(max(int(at), 0), min(int(at + n), 79) + 1)
                at += n * rng.uniform(1.05, 1.3)
                if (len(i) - 1) * step < 0.6 * long[0] or gap[i[len(i) // 2]] < 0.7 and k % 2 == 0:
                    continue
                i = i[::max(len(i) // 8, 1)]
                across = share + slant * (i - i[0]) / 80 + (rng.uniform(-0.3, 0.3) + 0.35 * np.sin(np.linspace(0, rng.uniform(1.5, 3), len(i)))) / rows
                b.groove(np.c_[one[i] + (other[i] - one[i]) * across[:, None], (1.05 if parts else 0.55) * np.interp(np.linspace(0, 1, len(i)), (0, 0.55, 0.9, 1), (0.12, 0.8, 1, 0.45))], rng.uniform(0.07, 0.09) if parts else rng.uniform(0.035, 0.055), 'v', on=where)

    def bone(points, lift=0.12, hairs=9):
        """One bone of a leg: two planes with the ridge to the front, covered with short hair."""
        s, p, where = b.blade(points, lift, lean=0.3, hollow=0.8), np.asarray(points, float), np.zeros_like(b.h)
        where[s.win] = s.cover
        aside = np.gradient(p[:, :2], axis=0)[:, ::-1] * (-1, 1)
        aside *= (0.8 * p[:, 2] / np.hypot(*aside.T))[:, None]
        fur(where, p[:, :2] + aside, p[:, :2] - aside, hairs, long=(5, 9))

    def swell(shape, z, edge=1.0, drop=0.1, trench=0.05):
        """A limb that rises out of the trunk. Returns where it shows."""
        below = b.h.copy()
        b.mass(shape, z, edge=edge, drop=drop, trench=trench)
        return np.clip((b.h - below) * 40, 0, 1)

    # The short bushy tail, then the far legs: the hind leg lifted a little under the belly, the forelegs reaching forward, one high and one low.
    for aside, long, wide in ((-16, 9, 2.6), (16, 9, 2.6), (0, 12, 3.4)):
        b.blade(lock(-26, -23, 128 + aside, long, wide, 4), 0.1, lean=0.2, base=0.34, hollow=1.3, veins=((-0.35, 0.3), (0.2, 0.3)))
    bone([(0, -26, 7.0, 0.36), (4.5, -28.6, 6.2, 0.36), (8.6, -30.6, 5.6, 0.35)], 0.1, 6)
    bone([(8.6, -31, 5.4, 0.34), (9.8, -34, 5.0, 0.34), (10.6, -36.2, 5.0, 0.34)], 0.1, 4)
    paw(b, 12.2, -37.6, -12, 1.08, base=0.34, claw=0.8, curl=0.7)
    bone([(13, -2, 6.4, 0.4), (17.4, -4.4, 6.0, 0.4), (21.3, -6.8, 5.6, 0.39)], 0.1, 6)
    paw(b, 23.3, -8.1, -28, 1.12, toes=4, spread=15, base=0.38, claw=1.2, curl=0.8)
    # The trunk: narrow at the shoulders, heavy behind. Points of hair break its outline on the back and at the belly.
    trunk = [(9, 36), (3, 34.5), (-3, 30.5), (-8.5, 23), (-10.5, 20), (-13.5, 18.1), (-13.5, 18.1), (-11.7, 18.05), (-13.5, 15), (-16, 11), (-18.9, 9), (-18.9, 9), (-17.2, 9), (-19.5, 5), (-22, 0.5), (-24.7, -1.8), (-24.7, -1.8), (-23, -1.6), (-25, -7), (-26.2, -12.5), (-28.3, -15.3), (-28.3, -15.3), (-26.7, -14.75), (-27.5, -19), (-25.5, -28.5), (-20, -34), (-11.5, -36), (-3, -33), (4, -27), (6.6, -23.2), (7, -26), (7, -26), (8.3, -20.5), (10.6, -16.4), (11, -19.2), (11, -19.2), (12.3, -13.7), (13.9, -8.3), (14.3, -11.1), (14.3, -11.1), (15.6, -5.6), (16.5, 0.5), (18.5, 10), (19.5, 19), (19.5, 27), (16.5, 33)]
    coat = b.mass(trunk, [(-19, -24, 0.56), (-10, -9, 0.6), (0, 6, 0.6), (8, 20, 0.58), (-17, -2, 0.54), (7, -14, 0.56), (13, 2, 0.56)], edge=1.0, drop=0.1, dome=0.14, wide=3.6, trench=0.05)
    # The near hind leg, which carries the weight: shank and foot as one line that turns at the heel, then the thigh over it.
    # The hair spreads from the hip like a fan, down to points that lie over the leg.
    bare = b.h.copy()
    leg = b.blade([(-1.5, -29, 7.2, 0.6), (-5, -35, 6.4, 0.6), (-8.4, -39.6, 5.0, 0.59), (-9.6, -42, 4.6, 0.58), (-8.8, -43.6, 4.6, 0.58), (-5, -45.6, 4.5, 0.58), (-1.2, -46.6, 4.4, 0.59)], 0.12, lean=0.3, hollow=0.8)
    for part, one, other, rows, long in ((leg.part < 0.6, [(-6.4, -25.9), (-9.4, -32.3), (-11.8, -37.5)], [(3.4, -32), (-0.6, -37.7), (-5, -41.7)], 7, (5, 9)), (leg.part > 0.74, [(-5.4, -41.4), (-2.6, -42.6), (0.1, -43.3)], [(-8, -48.1), (-5.2, -49.3), (-2.5, -50)], 4, (3.5, 6))):
        where = np.zeros_like(b.h)
        where[leg.win] = leg.cover * part
        fur(where, one, other, rows, long=long)
    paw(b, 1, -47, -10, 1.2, base=0.62, claw=0.85, curl=0.7)
    coat *= 1 - np.clip((b.h - bare) * 40, 0, 1)
    thigh = swell([(-22, -8), (-13, -8.5), (-6, -13), (-1, -20), (0.5, -26), (0.6, -30.5), (-0.4, -33.6), (-0.4, -33.6), (-2.4, -33.4), (-5, -37.6), (-5, -37.6), (-7.2, -35.8), (-10.6, -38.8), (-10.6, -38.8), (-13, -37), (-18, -37.4), (-22, -34.6), (-25.2, -30), (-27, -25), (-27.5, -17), (-25.5, -11)],
                  [(-22, -8, 0.48), (-13, -8.5, 0.55), (-6, -13, 0.6), (-1, -20, 0.64), (0.5, -26, 0.68), (-13, -22, 0.84), (-24, -22, 0.72), (-12, -35, 0.72), (-2, -32, 0.74)], edge=2.0, trench=0.03)
    for one, other in zip(([(-19, -8), (-24, -14), (-27.5, -21)], [(-15.5, -9), (-15, -24), (-14, -39)]), ([(-15.5, -9), (-15, -24), (-14, -39)], [(-12.5, -9), (-5, -20), (0.5, -29)])):
        fur(thigh, one, other, 9, long=(6, 14))
    fur(coat * (1 - thigh), [(11, 36.5), (4, 34.5), (-3, 30), (-11, 18), (-18.5, 6), (-23.5, -6), (-26.5, -18), (-27, -27), (-25.5, -33), (-22, -38)], [(19, 33), (19.5, 25), (19.5, 17), (18, 8), (15.5, -1), (12.5, -10.5), (8.5, -20), (3.5, -27.5), (1, -33), (-2, -37.5)], 30, slant=0.7, long=(6, 15))
    # The shoulder: a swelling without a rim, so that the back of the head can merge into it. Its hair runs down towards the elbow.
    shoulder = swell([(12, 37), (4.5, 34), (-1.5, 28.5), (-3, 21), (-1.5, 13), (2, 6.5), (7, 2.5), (13, 2.5), (17.5, 6.5), (19, 13.5), (19.5, 20), (20, 28), (17, 35.5)],
                     [(-1.5, 28.5, 0.54), (-3, 21, 0.56), (-1.5, 13, 0.58), (2, 6.5, 0.6), (7, 2.5, 0.6), (13, 2.5, 0.6), (9, 18, 0.8), (17, 16, 0.78), (12, 32, 0.83), (17, 26, 0.83)], edge=2.0, drop=0.04, trench=0)
    fur(shoulder, [(4.5, 34), (-1.5, 28.5), (-3, 21), (-1.5, 13), (2, 6.5), (6, 2.5)], [(17, 35.5), (20, 28), (19.5, 20), (19, 13.5), (17.5, 6.5), (13.5, 2.5)], 12)
    # The near foreleg: upper arm and forearm as one line, with long claws for digging.
    # The turn at the elbow is spread over two points, each less than a right angle.
    arm = b.blade([(14, 19, 5.4, 0.7), (12.5, 12, 6.6, 0.72), (10.5, 4.5, 6.6, 0.72), (9.7, -1.3, 6.2, 0.71), (10.6, -2, 6.2, 0.71), (14.2, -0.2, 6.1, 0.7), (18.2, 1.9, 5.9, 0.7), (21.8, 3.7, 5.6, 0.7)], 0.12, lean=0.3, hollow=0.8)
    for part, one, other in ((arm.part < 0.59, [(8.7, 20.1), (6.2, 13.3), (4.4, 5.7), (4.2, -1.4)], [(19.3, 17.9), (18.8, 10.7), (16.6, 3.3), (14.8, -3.6)]), (arm.part > 0.63, [(8.4, 2.3), (12, 4.1), (16, 6.2), (19.6, 8)], [(12.8, -6.3), (16.4, -4.5), (20.4, -2.4), (24, -0.6)])):
        where = np.zeros_like(b.h)
        where[arm.win] = arm.cover * part
        fur(where, one, other, 7, long=(5, 9))
    paw(b, 24.2, 4.9, 12, 1.3, toes=4, spread=15, base=0.68, claw=1.25, curl=0.75)
    # The head, turned a little to the front, so that both dark bands show beside the blaze.
    place = lambda points: shift(points, (0.86, 1.0), 14, 28, 5)

    def ear(shape, level):
        """A small ear: a tab with a raised rim behind and above, its hollow open towards the eye."""
        shape = np.array(shape, float)
        b.mass(place(shape), level, edge=0.5, drop=0.08, trench=0.05)
        b.sink(place(shape.mean(0) + (1.1, -0.5) + (shape - shape.mean(0)) * 0.62), level - 0.07, edge=0.3)

    ear([(6.1, 9.6), (5.7, 11.8), (4, 12.9), (2.2, 12.1), (1.8, 9.6)], 0.86)
    # The skull: a long wedge, wide behind. The lower jaw is closed and a little shorter than the snout.
    face = b.mass(place([(-3.5, 2), (-1, 7.5), (4, 10.4), (10, 10.6), (17, 8.6), (24, 5.8), (30, 3.6), (33.2, 2.8), (34.4, 0.8), (33.8, -2), (32.4, -3.6), (30.8, -5.6), (27, -7), (21, -8.7), (15, -10.5), (10, -11.7), (4, -11.6), (-1, -9.4), (-3.6, -4)]),
                  place([(30, 1, 0.97), (16, 3, 0.96), (5, 5, 0.9), (9, -6, 0.93), (22, -3, 0.94), (10, 10, 0.84), (24, 5.4, 0.9), (-2.5, 1, 0.8), (0, -7, 0.8), (14, -9.8, 0.9), (26, -6.4, 0.91)]), edge=0.7, drop=0.1, dome=0.06, wide=2.4, trench=0.07)
    b.ledge(place([(11, -9.2, 0.8), (15, -8, 1.3), (21, -6, 1.4), (27, -4.4, 1.3), (32, -3.3, 0.7)]), 0.07, on=face)
    # The mask: two dark bands from the nose over the eyes to the ears, sunk and hatched. The blaze between them stands as a ridge.
    near = ((-2, 3, 10, 17, 25, 31), (0.5, -2.2, -3.4, -2.6, -0.9, -0.4), (4.6, 4.6, 3.4, 2.2, 1.5, 0.9))
    far = ((1, 4, 10, 17, 25, 31), (7.6, 7.4, 7.3, 5.8, 3.4, 2.0), (9.0, 9.6, 9.7, 8.0, 5.0, 3.0))
    for along_it, low, high in (near, far):
        b.sink(place(list(zip(along_it, high))[::-1] + list(zip(along_it, low))), 0.77, edge=0.25)
        for x in np.arange(along_it[0] + 1.5, 30, 1.6):
            bed, top = (lambda at: (np.interp(at, along_it, low), np.interp(at, along_it, high)))(np.array((x - 1.7, x, x + 1.7)))
            for share in ((0.2, 0.5, 0.8) if top[1] - bed[1] > 4.5 else (0.3, 0.7) if top[1] - bed[1] > 2 else (0.5,)):
                y = bed + (top - bed) * share + rng.uniform(-0.2, 0.2)
                b.groove(place(np.c_[(x - 1.7, x, x + 1.7), y, (0.1, 0.45, 0.1)]), 0.05, 'v', on=face)
    b.groove(place([(23, -2.8, 0.8), (15, -4.8, 1.6), (6, -6.2, 1.2)]), -0.03, 'u', on=face)
    b.keep()
    b.blade(place([(31, 1.45, 0.5), (25, 2.45, 0.9), (17, 4.0, 1.7), (10, 5.35, 1.9), (3, 6.0, 1.3), (-2, 6.2, 0.9)]), 0.06, hollow=0.9, on=face)
    # Eyes, the near ear, the nose with its nostril and the cleft of the lip, whiskers, the hair of the cheek.
    b.blade(place([(15.9, -0.5, 0.7), (17.6, -0.3, 1.4), (19.3, -0.3, 0.7)]), 0.11, 'round', base=0.77)
    b.groove(place([(17.7, -0.25, 0.5), (18.2, -0.25, 0.5)]), 0.1, 'u')
    b.blade(place([(17.2, 6.9, 0.45), (18.2, 6.8, 0.85), (19.2, 6.5, 0.45)]), 0.08, 'round', base=0.77)
    ear([(2.6, 2.6), (3.2, 5.4), (2, 8.2), (0, 9.4), (-1.6, 7.6), (-1.6, 4.4), (0.2, 2.2)], 0.99)
    b.mass(place([(31.2, 3.4), (33.8, 3.7), (33.8, 3.7), (35.6, 1.8), (35.5, -1.2), (35.5, -1.2), (33.4, -2.9), (31, -2.3), (30.4, 0.6)]), 0.87, edge=0.45, drop=0.09, trench=0.06, flat=True)
    b.groove(place([(33.2, 1.5, 0.3), (34.2, 1.2, 0.55), (34.9, 0.3, 0.55), (34.6, -0.5, 0.3)]), 0.1, 'u')
    b.groove(place([(34.9, -0.8, 0.3), (34.3, -2.0, 0.45), (33.4, -2.9, 0.3)]), 0.05, 'v')
    for y in (-1.3, -2.2):
        b.groove(place([(30, y, 0.2), (27.4, y - 0.6, 0.5), (24.6, y - 1.6, 0.2)]), 0.04, 'v', on=face)
    for k in range(5):
        b.groove(place([(7 - k, -5.6 - 0.7 * k, 0.2), (3.4 - k, -6.6 - 0.6 * k, 0.6), (-0.6 - 0.6 * k, -6.4 - 0.5 * k, 0.2)]), 0.04, 'v', on=face)
    for (x, y), heading in zip(place([(0.2, -3.6), (2.4, -7.6)]), (176, 186)):
        b.tip(x, y, heading, 5.5, 2.2, 0.06, face)


def snake(b):
    def scales(a, v):
        """Pointed scales with a keel that overlap towards the tail, low at the root and high at the tip. `a` counts them along the body, `v` across it."""
        skin, done = np.zeros_like(a), np.zeros(a.shape, bool)
        for k in (np.floor(a), np.floor(a) + 1):
            da, dv = a - k, (v - 0.5 * (k % 2) + 0.5) % 1 - 0.5
            here = ~done & (da * da + (dv / 0.56) ** 2 < 1)
            skin, done = np.where(here, 0.25 + 0.5 * da + 0.25 * (1 - 2 * np.abs(dv)), skin), done | here
        return skin

    # From the neck through two loops to the tip of the tail. Where it crosses itself, one part dips and the other rises.
    way = [(11, 47.6), (3, 47.6), (-6, 45.5), (-14.5, 41.5), (-20.5, 32.5), (-19.5, 23), (-12, 16.5), (-2, 11.2), (5.3, 5.5), (14.1, 3.6), (22.4, 7.5), (25.7, 15.2), (21.8, 22.3), (13.6, 24), (5.3, 19.6), (-0.8, 11.3), (-3.5, 3), (-6.5, -5), (-9.5, -12), (-14, -19.5),
           (-21, -22), (-27.5, -16.5), (-27, -8), (-20, -3.5), (-12.5, -7), (-7, -12.5), (-1, -19), (5, -26), (8.5, -34), (7.5, -41), (4.5, -46.5), (2, -50)]
    line = curve(way, 0.5)
    length = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    part = length / length[-1]
    # A thin neck, the body thickest before its middle, then a long taper. Where a crossing hides the body, its girth changes little.
    girth = np.interp(part, (0, 0.04, 0.12, 0.2, 0.3, 0.42, 0.55, 0.66, 0.76, 0.9, 1), (2.3, 2.6, 4.4, 5.9, 6.2, 6.7, 6.0, 4.9, 4.5, 2.2, 0.5))
    level = np.full(len(line), 0.52)
    for (x, y), (under, over) in zip(((-0.5, 11.3), (-8.5, -9.5)), ((0.25, 0.5), (0.72, 0.56))):
        for share, rise, reach in ((under, -0.24, 9), (over, 0.16, 6.5)):
            near = np.where(np.abs(part - share) < 0.1, np.hypot(line[:, 0] - x, line[:, 1] - y), 99).argmin()
            level += rise * np.exp(-((length - length[near]) / reach) ** 2)
    line = np.c_[line, girth, level]
    # The scales shrink less than the body does, so the thin tail has fewer rows of them. They are counted along the body.
    count = np.r_[0, np.cumsum(np.diff(length) / (0.44 * np.sqrt(6.7 * (girth[1:] + girth[:-1]) / 2)))]
    marks = [0] + [int(np.argmin(np.hypot(line[:, 0] - x, line[:, 1] - y))) for x, y in ((25.7, 15.2), (-27.5, -16.5))] + [len(line) - 1]
    for first, last in zip(marks, marks[1:]):
        s = Stroke(b, line[max(first - 6, 0):last + 7:2], 1.0)
        along_it = s.along + length[max(first - 6, 0)]
        height = np.interp(along_it, length, level).astype(np.float32)
        a, u = np.interp(along_it, length, count).astype(np.float32), s.across
        # Not a round tube: steep sides, and a back of two planes that meet in a crest.
        away = np.where(u > -0.15, (u + 0.15) / 1.15, (-0.15 - u) / 0.85)
        body = (1 - 0.45 * np.clip(away, 0, 1)) * np.clip(4 * (1 - np.abs(u)), 0, 1) ** 0.5 + 0.12 * np.clip(1 - away / 0.12, 0, 1)
        skin = scales(a, 4.6 * np.sqrt(s.wide / 6.7) * np.arcsin(np.clip(u, -1, 1)) * 2 / np.pi) - 0.5
        cover = s.cover * (s.part > 0.0005) * (s.part < 0.9995)
        out = np.abs(s.off) - s.wide
        b.h[s.win] -= 0.1 * np.clip(1 - out / 1.1, 0, 1) * (out > 0) * (height > b.h[s.win] - 0.05) * b.cover[s.win] * (s.part > 0.0005) * (s.part < 0.9995)
        b.lay(s.win, cover, height + 0.25 * body + 0.07 * skin * smooth(0, 0.3, 1 - np.abs(u)) * np.minimum(s.wide / 3, 1))
    # The head: first the inside of the mouth, the forked tongue and the lower jaw.
    # `gape` opens the mouth: it turns the jaw down about its hinge, and the tongue half as far.
    gape = lambda points, share=1.0: shift(points, turn=-8 * share, about=(11.5, 43.2))
    b.mass([(11.5, 43.2), (20, 43.5), (26, 43), (26.4, 37.3), (20, 39.2), (14, 41.3)], 0.5, edge=0.4, drop=0.06)
    b.blade(gape([(21, 42, 1.0, 0.5), (27, 41.2, 1.1, 0.48), (32, 40.5, 1.1, 0.43), (35, 40.8, 1.0, 0.38)], 0.5), 0.07, 'round')
    for points in ([(34.6, 40.8, 0.9, 0.38), (37, 42.1, 0.7, 0.35), (38.8, 43.8, 0.1, 0.32)], [(34.6, 40.8, 0.9, 0.38), (37.4, 40, 0.7, 0.35), (39.2, 38.6, 0.1, 0.32)]):
        b.blade(gape(points, 0.5), 0.07, 'round')
    chin = b.mass(gape([(12, 43), (18, 41.7), (24, 40.6), (29.5, 40), (31.8, 40.3), (32.6, 39.6), (31, 38), (25, 36.9), (18.5, 36.9), (12.5, 37.8), (8.6, 39.6), (7.8, 42)]), gape([(11, 41, 0.8), (18, 40.2, 0.86), (29, 38.4, 0.86)]), edge=0.5, drop=0.1)
    b.blade(gape([(10.5, 40.4, 1.6), (18, 39.4, 1.6), (25, 38.4, 1.2), (31, 37.9, 0.6)]), 0.05, lean=-0.3, on=chin)
    b.groove(gape([(12.5, 41.9, 0.3), (19, 41, 0.6), (25, 39.8, 0.6), (30.8, 38.6, 0.3)]), 0.05, 'v', on=chin)
    for x in np.arange(14, 30, 2.7):
        b.groove(gape([(x, 42.7 - 0.2 * (x - 13), 0.25), (x - 0.15, 42.2 - 0.2 * (x - 13), 0.45), (x - 0.25, 41.7 - 0.2 * (x - 13), 0.25)]), 0.045, 'v', on=chin)
    for points in ([(29.4, 44.6, 1.1), (29.6, 42.4, 0.8), (29, 40.2, 0.45), (27.8, 38.6, 0.04)], [(25.5, 44.2, 0.8), (25.6, 42.6, 0.58), (25.2, 41.2, 0.32), (24.3, 40.2, 0.03)]):
        b.blade(points, 0.07, base=0.84)
    skull = b.mass([(-1.2, 47.6), (0.5, 50.6), (4.5, 52.6), (9.5, 53.6), (15.5, 54), (21.5, 53.4), (27.2, 51.2), (32, 48.6), (34.6, 46.4), (34.2, 44.6), (30, 44), (24, 43.8), (17, 43.4), (11.5, 43.2), (11.5, 43.2), (9, 40.8), (5.2, 40.6), (1.6, 42.8), (-0.4, 45.2)],
                   [(0, 47.6, 0.78), (8, 48, 0.88), (16, 49.6, 0.93), (24, 49, 0.94), (31, 46.8, 0.91), (12, 44.4, 0.89), (22, 45, 0.92), (6, 42, 0.84)], edge=0.6, drop=0.1)
    # The muscle of the jaw swells behind the corner of the mouth.
    b.groove([(2.5, 45.4, 2.2), (8, 46.2, 3.4), (13.5, 46.8, 2.2)], -0.05, 'u', on=skull)
    # Small scales where the neck begins, like those of the body.
    win = b.window((-3, 39), (12, 55))
    b.h[win] += 0.07 * (scales((7 - b.x[win]) / 1.5, (b.y[win] - 47) / 1.6) - 0.5) * skull[win] * smooth(7, 4, b.x[win])
    # Behind the eye they grow into the plates of the temple.
    win = b.window((3, 43), (19, 51))
    b.h[win] += 0.06 * (scales((18.5 - b.x[win]) / 2.7, (b.y[win] - 47.2) / 2.5) - 0.5) * skull[win] * smooth(4, 7, b.x[win]) * smooth(18.5, 15.5, b.x[win]) * smooth(50.2, 49.2, b.y[win]) * smooth(44.6, 45.6, b.y[win])
    # The brow bone runs from the nape to the snout and is the highest part of the head.
    # The side of the head below it is hollow, and the eye lies in that hollow. Plates of the lip line the mouth.
    b.groove([(11, 47.9, 1.2), (17, 48.4, 2.2), (24, 48, 2.2), (30, 46.9, 1.1)], 0.05, 'u', on=skull)
    b.groove([(8.5, 50.4, 1.0), (15, 51.3, 1.5), (21.5, 51.5, 1.7), (27, 50.4, 1.4), (31.5, 48.8, 0.8)], -0.045, 'u', on=skull)
    b.ledge([(8.5, 49.8, 1.2), (15, 50.8, 2.2), (21.5, 51, 2.6), (27, 49.9, 2.2), (31.5, 48.4, 1.2)], 0.09, on=skull)
    eye(b, 21.5, 48.3, 2.4, -8, slit=True, deep=0.12)
    b.groove([(32.4, 46.9, 0.5), (33.1, 46.6, 0.5)], 0.06, 'v', on=skull)
    b.groove([(34, 45.6, 0.35), (27, 45.4, 0.9), (19, 45, 0.9), (12.5, 44.2, 0.35)], 0.055, 'v', on=skull)
    for x in np.arange(14.5, 32, 3.2):
        b.groove([(x, 45.4, 0.25), (x + 0.5, 44.6, 0.5), (x + 0.9, 43.9, 0.25)], 0.045, 'v', on=skull)
    for points in ([(27.6, 49.8), (26.2, 51.6)], [(18.6, 51), (16.6, 53.8)], [(30.6, 48.6), (31, 45.8)]):
        b.groove(np.c_[np.linspace(*points, 3), (0.3, 0.55, 0.3)], 0.05, 'v', on=skull)


def eagle(b):
    def feather(x, y, heading, length, width, side, base, lift=0.1, bend=0.0, barbs=None, form='ridge', veins=(), lean=0.25, sharp=False):
        """A feather. `side` is 1 to the right of the body and -1 to the left, where it is mirrored.

        A flight feather has a sharp shaft between scooped flanks, a small one is flat with a cut for its shaft.
        """
        b.blade(quill(side * x, y, heading if side > 0 else 180 - heading, length, width, bend * side, sharp), lift, form, lean=lean * side if form == 'ridge' else 0.0, base=base, dip=0.04, barbs=barbs, veins=veins, hollow=1.4 if form == 'ridge' else 1.0)

    shoulder, elbow, wrist, tip = np.array(((8, 28), (21.5, 30.5), (34, 43.5), (41.5, 54)), float)
    for side in (1, -1):
        # A seed for each side, so that the two wings are not mirror images.
        rng = np.random.default_rng(5 + side)
        # The arm leaves the shoulder low, rises beside the head and ends in the upper corner of the shield. The feathers hang down from it.
        arm = curve([tip, wrist, elbow, shoulder], 0.25)[::-1]
        hang = lambda step, drop: [(x, np.interp(x, arm[:, 0], arm[:, 1]) - drop) for x in np.arange(tip[0], 11, -step)]
        # The long feathers: seven of the hand, then six of the arm that end higher.
        # They open like a fan, and each lies over its outer neighbour.
        for k, ((x, y), low) in enumerate(zip(hang(2.45, 1.5), (16, 11, 7, 4, 2.5, 2, 3, 8.5, 9, 9.5, 10.5, 11.5, 13))):
            feather(x, y, -88.5 - 2 * k + rng.uniform(-1.5, 1.5) * (k > 0), (y - low) * rng.uniform(0.92, 1.03), 2.7 * (1 + rng.uniform(-0.12, 0.12) * (k > 0)), side, 0.28 + 0.012 * k, bend=-3, barbs=(1.7, 0.22), lean=0.5, sharp=True)
        # Coverts over the roots, a long row and a shorter one above it: flat feathers with round tips.
        for drop, step, length, width, base in ((4.5, 2.6, 13, 3.0, 0.46), (1.2, 2.25, 9, 2.6, 0.52)):
            for x, y in hang(step, drop):
                feather(x, y, -88 + rng.uniform(-1.5, 1.5), length * rng.uniform(0.9, 1.1), width, side, base, 0.07, form=2.5, veins=((0, 0.3),))
        # The arm itself, and small feathers that lap over it in three rows.
        b.mass(Ribbon(*((side * x, y, w, w) for (x, y), w in zip((shoulder, elbow, wrist, tip), (4.2, 3.7, 3.4, 1.9)))), 0.58, edge=0.9, drop=0.14, trench=0.04)
        for lower, step in ((2.4, 2.3), (-0.2, 2.0), (-2.7, 2.2)):
            for x, y in hang(step, lower):
                feather(x, y, -86 + rng.uniform(-5, 5), 5 * rng.uniform(0.85, 1.15), 1.9, side, 0.58, 0.06, form=2.5, veins=((0, 0.3),))
        # Legs: feathered thighs, scaled shanks, three toes ahead and one behind, each with its knuckles and a talon.
        thigh = Ribbon((side * 5, -7, 5.6, 5.6), (side * 10, -15, 5.2, 5.2), (side * 13.4, -21.5, 3.6, 3.6))
        b.mass(thigh, 0.5, edge=0.9, drop=0.12)
        for i in range(4, -1, -1):
            for j in (-1, 0, 1):
                x, y = thigh.at(0.08 + 0.2 * i, 0.6 * j * side)
                feather(side * x, y, -62 + 8 * j + rng.uniform(-5, 5), 7 * rng.uniform(0.85, 1.15), 2.0, side, 0.5, 0.06)
        b.blade([(side * 13, -21, 3.2), (side * 14.6, -25, 2.8), (side * 15.5, -28, 3.0)], 0.1, lean=0.3 * side, base=0.4, hollow=0.8)
        for y in (-22.6, -24.4, -26.2):
            b.groove([(side * (11.2 - (y + 22.6) * 0.45), y + 1, 0.4), (side * (16 - (y + 22.6) * 0.45), y - 1, 0.4)], 0.035)
        ankle = np.array((side * 15.5, -28.4))
        for heading, length in ((-28, 6), (-62, 7.5), (-100, 6.5), (150, 4.5)):
            a, curl = np.radians(heading), np.radians(heading + (63 if heading > 0 else -63))
            toe, across, hook = np.array((side * np.cos(a), np.sin(a))), np.array((-np.sin(a), side * np.cos(a))), np.array((side * np.cos(curl), np.sin(curl)))
            b.blade(np.c_[[ankle + toe * length * share for share in (0, 0.3, 0.5, 0.75, 1)], (2.2, 1.8, 2.3, 1.7, 2.0)], 0.1, 'round', base=0.42, dip=0.03)
            for share in (0.38, 0.86):
                b.groove(np.c_[[ankle + toe * length * share - across * 2, ankle + toe * length * share + across * 2], (0.4, 0.4)], 0.03)
            end = ankle + toe * length
            b.blade(np.c_[[end - toe * 0.6, end + toe * 1.9 + hook * 1.1, end + toe * 2.1 + hook * 4.5], (1.9, 1.4, 0.04)], 0.12, base=0.46, hollow=0.8)
    # The tail: a fan, the middle feather over the others.
    for spread in (30, 20, 10, 0):
        for side in ((1, -1) if spread else (1,)):
            feather(0, -12, -90 + spread, 35 - 0.3 * spread, 3.4, side, 0.3 + 0.012 * (30 - spread), 0.1, barbs=(1.7, 0.22))
    # The body: a broad breast with a keel down its middle, under pointed feathers.
    # The lower rows come first, and the feathers grow smaller towards the throat.
    rng = np.random.default_rng(5)
    wide = lambda y: np.interp(y, (-17.5, -8, 2, 13, 24, 32, 36), (0, 9, 13, 15, 13.5, 8.5, 0))
    flank = [point for y in np.arange(30, -8, -5.2) for point in ((wide(y), y), (wide(y - 3.6) + 1.3, y - 4.4), (wide(y - 3.6) + 1.3, y - 4.4), (wide(y - 4.6) - 0.3, y - 4.3))]
    body = [(0, 36), (5.5, 33.8)] + flank + [(4, -15.5), (0, -17.5), (-4, -15.5)] + [(-x, y) for x, y in flank[::-1]] + [(-5.5, 33.8)]
    breast = b.mass(body, [(0, 12, 0.74), (0, 30, 0.72), (0, -14, 0.62), (10, 10, 0.64), (-10, 10, 0.64)], edge=1.0, drop=0.1, dome=0.14, wide=3.4, trench=0.05)
    b.blade([(0, 34, 7), (0, 14, 14.5), (0, -8, 9.5), (0, -17, 3)], 0.07, on=breast)
    b.keep()
    y, row = -14.0, 0
    while y < 33:
        long = np.interp(y, (-14, 33), (10, 4))
        half = wide(y) - 0.5
        for x in np.arange(-half + (0.32 * long if row % 2 else 0), half + 0.1, 0.64 * long) if half > 0 else ():
            b.blade(lock(x + rng.uniform(-0.7, 0.7), y + rng.uniform(-0.4, 0.4), -90 + 1.8 * x + rng.uniform(-9, 9), long * rng.uniform(0.8, 1.35), 0.29 * long * rng.uniform(0.85, 1.15)), 0.06, dip=0.04, veins=((0, 0.3),), hollow=1.3, on=breast)
        y, row = y + 0.42 * long, row + 1
    # A strong neck with pointed hackles, then the head, held high and turned to the right.
    neck = Ribbon((0, 30, 7.6, 7.6), (1.5, 35, 6.8, 6.8), (3.2, 40, 6.2, 6.2), (4, 43, 5.8, 5.8))
    b.mass(neck, [(0, 31, 0.76), (4, 44, 0.84)], edge=1.0, drop=0.12, trench=0.04)
    b.keep()
    for row, part in enumerate((0.0, 0.17, 0.34, 0.51, 0.68, 0.85)):
        for across in ((-0.8, -0.27, 0.27, 0.8) if row % 2 else (-0.55, 0, 0.55)):
            x, y = neck.at(part, across)
            b.blade(lock(x, y, -98 - 14 * across + rng.uniform(-4, 4), 7.5 * rng.uniform(0.9, 1.15), 1.9, 0, 0), 0.07, dip=0.04, veins=((0, 0.3),), hollow=1.3)
    place = lambda points: shift(points, 1.1, 0, 2, about=(5, 42))
    for (x, y), heading in zip(place([(-0.4, 47.6), (-0.8, 44.6), (-0.2, 41.6)]), (224, 238, 250)):
        b.blade(lock(x, y, heading, 6.5, 2.3, 10, -30), 0.08, base=0.82, dip=0.03, hollow=1.3)
    skull = b.mass(place([(-0.5, 40.5), (-0.6, 46.5), (3, 50.4), (8.5, 50.9), (13, 49.8), (15.2, 46.4), (14.4, 43), (11.5, 40.6), (8, 38.4), (4, 37.6), (1, 38.4)]), place([(4, 45, 0.92), (10, 47.5, 1.0), (8, 40, 0.9)]), edge=0.8, drop=0.1, trench=0.05)
    # Small feathers lie back over the crown and the cheek.
    for x, y in ((2.6, 48.2), (5.4, 49.2), (1.6, 45.4), (4.4, 46.4), (7.2, 43.6), (2.6, 42.4), (5.4, 41), (4.2, 43.6), (8.4, 41.4)):
        b.groove(place([(x + 1.5, y + 0.5, 0.2), (x, y, 0.8), (x - 1.6, y - 0.9, 0.2)]), 0.05, 'v', on=skull)
    # The beak: straight along its ridge, hooked only at the tip, shorter than the skull. The cere with its nostril, the gape that runs back under the eye.
    b.mass(place([(12.6, 44.1), (17.6, 43.4), (20.6, 42.6), (18.4, 41.5), (13, 41.4), (10.8, 42)]), 0.86, edge=0.5, drop=0.08, trench=0.04)
    beak = b.mass(place([(13.2, 49.2), (17, 49.2), (20.4, 48.4), (22.8, 46.6), (23.8, 44.2), (23.4, 42.2), (23.4, 42.2), (22.4, 43.6), (20.4, 44.2), (13.4, 44.6), (12.8, 47)]), place([(14, 47.2, 0.96), (21.5, 46, 1.0)]), edge=0.7, drop=0.12, trench=0.05, flat=True)
    b.groove(place([(16, 49.4, 0.5), (16.8, 47.2, 1.1), (15.8, 44.8, 0.5)]), 0.06, 'v', on=beak)
    b.sink(place([(14.2, 48), (15.2, 48.1), (15.4, 47.3), (14.4, 47.1)]), 0.86, edge=0.12)
    b.groove(place([(13.6, 44.8, 0.4), (10.6, 43.7, 1.0), (7.6, 44, 0.4)]), 0.06, 'v', on=skull)
    # The bone of the brow hangs over a deep-set eye.
    b.groove(place([(5.4, 48.6, 1.0), (9.6, 49.6, 1.8), (13.6, 49.2, 1.2)]), -0.06, 'u', on=skull)
    b.ledge(place([(4.8, 47.9, 1.2), (9.4, 48.7, 2.6), (13.8, 48, 1.2)]), 0.1, on=skull)
    eye(b, *place([(10.2, 46.5)])[0], 1.7, -14)
    b.blade(place([(5.2, 48.2, 1.0), (9.8, 48.6, 1.5), (14, 47.6, 1.0)]), 0.07, lean=0.5, base=0.93)



#: For each beast its function and how `Board` places it: scale, moved to the right, moved up, turned in degrees counterclockwise.
#: The badger leans forward as it rears, long and low, so that it does not look like a bear.
BEASTS = {'lion': (lion, 0.96, 0, 0, 0), 'badger': (badger, 1.0, -8.5, 13.5, -12), 'snake': (snake, 1.06, 2, -1, 0), 'eagle': (eagle, 1.0, 0, 0, 0)}


def beast(name, size):
    """The height and the mask of a beast, both from 0 to 1, as pictures `size` points high and 0.8 times as wide. It looks to the right."""
    carve, *place = BEASTS[name]
    b = Board(size, *place)
    carve(b)
    return np.clip(b.h, 0, 1), b.cover


if __name__ == '__main__':
    y, x = np.mgrid[:250, :200]
    x, y = (x - 99.5) / 2, (124.5 - y) / 2
    # How far inside a heater shield as wide as the board every place lies.
    shield = np.minimum(np.where(y < 24.1, 100 - np.hypot(np.abs(x) + 50, y - 24.1), 50 - np.abs(x)), 62.5 - y)
    for name in BEASTS:
        height, mask = beast(name, 250)
        assert height.shape == mask.shape == (250, 200) and height.min() >= 0 and 0.9 < height.max() <= 1 and mask.max() == 1, name
        assert not height[mask == 0].any() and height[mask == 1].min() > 0.15 and 0.15 < mask.mean() < 0.5, name
        assert shield[mask > 0.5].min() > 3.5, name
        print(name, 'covers', round(float(mask.mean()), 2), 'of the board and keeps', round(float(shield[mask > 0.5].min()), 1), 'from the rim of its shield')
