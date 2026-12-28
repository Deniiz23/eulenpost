"""Modelling clay: soft shapes as distance fields, and the mesh around them."""
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np

BLOCK = 32
FAR = 1.0


def unite(a, b, soft):
    if not soft:
        return np.minimum(a, b)
    return np.minimum(a, b) - np.maximum(soft - np.abs(a - b), 0) ** 2 / (4 * soft)


def carve(a, b, soft):
    return -unite(-a, b, soft)


def smooth(x, low, high):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def curve(points, count):
    """Samples a soft line through points of any dimension at even distances (measured in the first three)."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, len(p) - 3 - 1e-9, count * 8)
    i = t.astype(int)
    t = (t - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    line = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
    way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1))]
    even = np.linspace(0, way[-1], count)
    return np.stack([np.interp(even, way, column) for column in line.T], 1), even


def outline(points):
    """Distance to a closed line in a plane, negative inside."""
    a = np.float32(points)
    b = np.roll(a, -1, 0)

    def field(u, v):
        best, inside = np.full(len(u), FAR, np.float32), np.zeros(len(u), bool)
        for (au, av), (bu, bv) in zip(a, b):
            wu, wv = bu - au, bv - av
            t = np.clip(((u - au) * wu + (v - av) * wv) / max(wu * wu + wv * wv, 1e-12), 0, 1)
            best = np.minimum(best, (u - au - t * wu) ** 2 + (v - av - t * wv) ** 2)
            if av != bv:
                inside ^= ((av > v) != (bv > v)) & (u < wu * (v - av) / wv + au)
        return np.where(inside, -1, 1) * np.sqrt(best)

    return field


def cells(p, size, seed=0):
    """Irregular scales: 0 in the furrows between them, about 1 in the middle."""
    q = p / np.float32(size)
    home = np.floor(q)
    first, second = np.full(len(p), 9, np.float32), np.full(len(p), 9, np.float32)
    for step in np.ndindex(3, 3, 3):
        cell = home + np.float32(step) - 1
        lot = np.sin(cell @ np.float32([[127.1, 269.5, 113.5], [311.7, 183.3, 271.9], [74.7, 246.1, 124.6]]) + seed) * 43758.5453
        d = np.sqrt(((cell + 0.15 + 0.7 * (lot - np.floor(lot)) - q) ** 2).sum(1))
        second = np.minimum(second, np.maximum(first, d))
        first = np.minimum(first, d)
    return smooth(second - first, 0, 0.22)


class Clay:
    """Shapes in the order in which they are put on or cut away. Mirrored shapes exist on both sides of y = 0."""

    def __init__(self):
        self.shapes = []

    def add(self, field, low, high, soft=0.004, join=unite, mirrored=False):
        self.shapes.append((field, np.atleast_2d(low).astype(np.float32), np.atleast_2d(high).astype(np.float32), soft, join, mirrored))

    def __call__(self, p):
        d = np.full(len(p), FAR, np.float32)
        # A shape reaches as far as the softest joint that comes after it.
        margin = max(shape[3] for shape in self.shapes)
        q = None
        for field, low, high, soft, join, mirrored in self.shapes:
            if mirrored:
                if q is None:
                    q = p.copy()
                    q[:, 1] = np.abs(q[:, 1])
                    q_box = q.min(0), q.max(0)
                place, (first, last) = q, q_box
            else:
                place, first, last = p, p.min(0), p.max(0)
            if ((low - margin <= last) & (high + margin >= first)).all(1).any():
                d = join(d, field(place), soft)
        return d

    def boxes(self):
        for _, low, high, soft, join, mirrored in self.shapes:
            if join is unite:
                yield low - soft, high + soft
                if mirrored:
                    yield np.c_[low[:, 0], -high[:, 1], low[:, 2]] - soft, np.c_[high[:, 0], -low[:, 1], high[:, 2]] + soft

    # The usual shapes. Radii may differ at both ends.

    def ball(self, centre, radii, soft=0.004, axes=None, **how):
        centre, radii = np.float32(centre), np.broadcast_to(np.float32(radii), 3)
        turn = np.float32(np.eye(3) if axes is None else axes)
        reach = np.sqrt(((turn.T * radii) ** 2).sum(1))

        def field(p):
            q = (p - centre) @ turn.T / radii
            k = np.sqrt((q * q).sum(1))
            return k * (k - 1) / np.maximum(np.sqrt(((q / radii) ** 2).sum(1)), 1e-6)

        self.add(field, centre - reach, centre + reach, soft, **how)

    def rod(self, points, radii, soft=0.004, count=0, flat=None, rings=None, **how):
        """A line of round cones. `flat` = (direction, factor) makes it thinner in one direction, `rings` = (number, depth)."""
        line = np.c_[np.asarray(points, float), np.broadcast_to(radii, len(points))]
        if count:
            line = curve(line, count)[0]
        if rings:
            line[:, 3] *= 1 + rings[1] * (np.abs(np.sin(np.linspace(0, math.pi * rings[0], len(line)))) - 0.5)
        line = line.astype(np.float32)
        a, b, ra, rb = line[:-1, :3], line[1:, :3], line[:-1, 3], line[1:, 3]
        squash = None
        if flat:
            across = np.float32(unit(flat[0]))
            squash = np.eye(3, dtype=np.float32) + (flat[1] - 1) * np.outer(across, across)
            a2, b2 = a @ squash, b @ squash
        else:
            a2, b2 = a, b

        def field(p):
            q = p if squash is None else p @ squash
            best = np.full(len(p), FAR, np.float32)
            for i in np.flatnonzero(((low - 0.06 <= p.max(0)) & (high + 0.06 >= p.min(0))).all(1)):
                way = b2[i] - a2[i]
                t = np.clip(((q - a2[i]) @ way) / max(way @ way, 1e-12), 0, 1)
                d = np.sqrt(((q - a2[i] - t[:, None] * way) ** 2).sum(1)) - (ra[i] + (rb[i] - ra[i]) * t)
                best = np.minimum(best, d)
            return best

        reach = np.maximum(ra, rb)[:, None]
        low, high = np.minimum(a, b) - reach, np.maximum(a, b) + reach
        self.add(field, low, high, soft, **how)

    def relief(self, height, low, high):
        """Raises the surface that is there so far."""
        self.add(height, low, high, 0, lambda d, h, _: np.where(d < FAR, d - h, d))

    def part(self, clay, origin, axes, scale, soft=0.004, **how):
        """Another piece of clay, turned (rows of `axes` are its x, y, z), scaled and put in place."""
        origin, axes = np.float32(origin), np.float32(axes)
        low = np.vstack([box[0] for box in clay.boxes()]).min(0)
        high = np.vstack([box[1] for box in clay.boxes()]).max(0)
        corners = np.float32([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]) * scale @ axes + origin
        self.add(lambda p: clay((p - origin) @ axes.T / scale) * scale, corners.min(0), corners.max(0), soft, **how)


def skin(clay, voxel, keep=lambda low, high: True, workers=8):
    """Surface nets: one point per crossed cell, one quad per crossed edge. `keep` tells which blocks matter."""
    blocks = set()
    size = BLOCK * voxel
    for low, high in clay.boxes():
        for a, b in zip(np.floor((low - voxel) / size).astype(int), np.floor((high + voxel) / size).astype(int)):
            blocks.update((x, y, z) for x in range(a[0], b[0] + 1) for y in range(a[1], b[1] + 1) for z in range(a[2], b[2] + 1))
    blocks = np.array(sorted(b for b in blocks if keep(np.array(b) * size, (np.array(b) + 1) * size)))
    base = blocks.min(0) - 1
    span = (blocks.max(0) - base + 2) * BLOCK
    steps = np.stack(np.meshgrid(*[np.arange(BLOCK + 1)] * 3, indexing='ij'), -1).reshape(-1, 3)
    shape = (BLOCK + 1,) * 3
    key = np.array([span[1] * span[2], span[2], 1], np.int64)

    def work(block):
        first = (block - base) * BLOCK
        coarse = clay(np.float32((block * BLOCK + steps[::7]) * voxel))
        if coarse.min() > 12 * voxel or coarse.max() < -12 * voxel:
            return None
        d = clay(np.float32((block * BLOCK + steps) * voxel)).reshape(shape)
        inside = d < 0
        if inside.all() or not inside.any():
            return None
        total, count = np.zeros((BLOCK,) * 3 + (3,), np.float32), np.zeros((BLOCK,) * 3, np.float32)
        quads = []
        for axis in range(3):
            others = [k for k in range(3) if k != axis]
            ahead = np.roll(d, -1, axis)
            crossed = inside != np.roll(inside, -1, axis)
            crossed[tuple(slice(-1, None) if k == axis else slice(None) for k in range(3))] = False
            with np.errstate(divide='ignore', invalid='ignore'):
                t = np.where(crossed, d / (d - ahead), 0)
            for u in (0, 1):
                for v in (0, 1):
                    cut = [slice(0, BLOCK)] * 3
                    cut[others[0]], cut[others[1]] = slice(u, BLOCK + u), slice(v, BLOCK + v)
                    hit = crossed[tuple(cut)]
                    total[..., axis] += np.where(hit, t[tuple(cut)], 0)
                    total[..., others[0]] += hit * u
                    total[..., others[1]] += hit * v
                    count += hit
            at = np.argwhere(crossed[:BLOCK, :BLOCK, :BLOCK])
            if len(at):
                corners = []
                for u, v in ((1, 1), (0, 1), (0, 0), (1, 0)):
                    cell = at + first
                    cell[:, others[0]] -= u
                    cell[:, others[1]] -= v
                    corners.append(cell @ key)
                face = np.stack(corners, 1)
                turned = inside[tuple(at.T)] ^ (axis == 1)
                face[~turned] = face[~turned][:, ::-1]
                quads.append(face)
        cells = np.argwhere(count > 0)
        points = (cells + total[tuple(cells.T)] / count[tuple(cells.T)][:, None] + block * BLOCK) * voxel
        return (cells + first) @ key, points, np.vstack(quads) if quads else np.empty((0, 4), np.int64)

    with ThreadPoolExecutor(workers) as pool:
        parts = [part for part in pool.map(work, blocks) if part]
    names, points, quads = (np.concatenate([part[i] for part in parts]) for i in range(3))
    order = np.argsort(names)
    names, points = names[order], points[order]
    faces = np.minimum(np.searchsorted(names, quads), len(names) - 1)
    known = (names[faces] == quads).all(1)
    return points, faces[known]
