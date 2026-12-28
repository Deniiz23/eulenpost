"""Surfaces of the castle as plain arrays.

One unit is a metre of the scene: x to the right, y up, and the castle lies towards -z. Every surface has two sets of
texture coordinates: one in a repeating tile of stone or slate, and one on its own island in the light picture.
"""
import math
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent / 'hall'))
from shapes import pointed, triangulate  # noqa: E402

UP = np.array((0.0, 1.0, 0.0))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def lengths(lines):
    """Distance of each corner along a line. Of several lines the longest counts."""
    steps = np.linalg.norm(np.diff(lines, axis=1), axis=2)
    longest = steps[steps.sum(1).argmax()]
    return np.concatenate([[0], np.cumsum(longest)])


class Patch:
    def __init__(self, points, faces, normals, tile, isle, kind, part, tone, dull):
        self.points, self.faces, self.normals, self.tile, self.isle = points, faces, normals, tile, isle
        self.kind, self.part, self.tone, self.dull = kind, part, tone, dull

    @property
    def size(self):
        return self.isle.max(0)


class Model:
    def __init__(self):
        self.patches = []
        #: Fires and lamps: position, power, size of the flame, kind.
        self.lamps = []
        #: Fires that light a wall from its foot: position, target, power, angle in degrees.
        self.floods = []
        self.place = np.eye(4)
        self.part, self.tone, self.dull = 'front', 1.0, 1.0

    @contextmanager
    def at(self, x=0.0, y=0.0, z=0.0, turn=0.0):
        """Moves the origin for everything inside. The front turns to the right by `turn`, seen from above."""
        before = self.place
        c, s = math.cos(turn), math.sin(turn)
        self.place = before @ np.array(((c, 0, s, x), (0, 1, 0, y), (-s, 0, c, z), (0, 0, 0, 1)))
        yield
        self.place = before

    @contextmanager
    def tinted(self, tone):
        """Makes everything inside lighter or darker than its material by this factor."""
        before, self.tone = self.tone, self.tone * tone
        yield
        self.tone = before

    @contextmanager
    def within(self, part, dull=1.0):
        """Assigns everything inside to this part. `dull` scales the resolution of its light."""
        before = self.part, self.dull
        self.part, self.dull = part, self.dull * dull
        yield
        self.part, self.dull = before

    def lamp(self, x, y, z, light, size, kind):
        self.lamps.append((*(self.place @ (x, y, z, 1))[:3], light, size, kind))

    def add(self, points, faces, normals, tile, isle, kind):
        points = np.asarray(points, float).reshape(-1, 3) @ self.place[:3, :3].T + self.place[:3, 3]
        normals = np.asarray(normals, float).reshape(-1, 3) @ self.place[:3, :3].T
        self.patches.append(Patch(points, np.asarray(faces), unit(normals), np.asarray(tile, float), np.asarray(isle, float), kind, self.part, self.tone, self.dull))

    def sheet(self, rows, kind='stone', sharp=True, tile=None, wide=None):
        """
        Quads between lines with the same number of corners, ordered from left to right and from bottom to top as seen from
        the front. Shading is smooth along a line. From line to line there is an edge, unless `sharp` is false.
        """
        rows = np.asarray(rows, float)
        n, m = rows.shape[:2]
        across, up = lengths(rows), lengths(rows.swapaxes(0, 1))
        closed = np.allclose(rows[:, 0], rows[:, -1], atol=1e-6)
        ahead, behind = np.roll(rows, -1, 1), np.roll(rows, 1, 1)
        if closed:
            ahead[:, -1], behind[:, 0] = rows[:, 1], rows[:, -2]
        else:
            ahead[:, -1], behind[:, 0] = rows[:, -1], rows[:, 0]
        along = ahead - behind
        # The tip of a spire has no width, so it takes the direction of its neighbour.
        for k in range(1, n):
            along[k] = np.where(np.linalg.norm(along[k], axis=1, keepdims=True) < 1e-4, along[k - 1], along[k])
        for k in range(n - 2, -1, -1):
            along[k] = np.where(np.linalg.norm(along[k], axis=1, keepdims=True) < 1e-4, along[k + 1], along[k])
        # Courses of stone continue from wall to wall, so they follow the height in the scene.
        height = (rows[0] @ self.place[1, :3]).mean() + self.place[1, 3]
        if tile is None:
            shift = (len(self.patches) * 0.618) % 1 * 7
            tile = np.stack(np.broadcast_arrays(across[None] * (wide or 1) + shift, height + up[:, None]), -1)
        tile = np.asarray(tile, float)
        isle = np.stack(np.broadcast_arrays(across[None], up[:, None]), -1)
        rise = np.diff(rows, axis=0)
        if sharp:
            pick = np.stack([np.arange(n - 1), np.arange(1, n)], 1).ravel()
            normals = np.repeat(unit(np.cross(along[:-1] + along[1:], rise)), 2, 0)
            starts = np.arange(n - 1) * 2
        else:
            pick = np.arange(n)
            slope = np.concatenate([rise[:1], (rise[1:] + rise[:-1]) / 2, rise[-1:]])
            normals = unit(np.cross(along, slope))
            starts = np.arange(n - 1)
        corner = (starts[:, None] * m + np.arange(m - 1)).ravel()
        faces = np.concatenate([np.stack([corner, corner + 1, corner + m + 1], 1), np.stack([corner, corner + m + 1, corner + m], 1)])
        self.add(rows[pick], faces, normals, tile[pick].reshape(-1, 2), isle[pick].reshape(-1, 2), kind)

    def strip(self, line, kind='stone', **more):
        """Upright quads through pairs of corners: a list of (low, high)."""
        line = np.asarray(line, float)
        self.sheet([line[:, 0], line[:, 1]], kind, **more)

    def lathe(self, profile, sides, kind='stone', start=-math.pi, end=math.pi, sharp=True, wide=None):
        """Turns a profile of (radius, height), listed from bottom to top, around an upright axis. Angle 0 is the front, a quarter turn is the right side."""
        angles = np.linspace(start, end, sides + 1)
        self.sheet([np.stack([r * np.sin(angles), np.full(sides + 1, y), r * np.cos(angles)], 1) for r, y in profile], kind, sharp, wide=wide)

    def plate(self, outline, holes=(), z=0.0, kind='stone', back=False, tile=None):
        """A flat face with openings, upright, its front towards +z."""
        flat, faces = triangulate(np.asarray(outline, float), holes)
        a, b, c = (flat[faces[:, k]] for k in range(3))
        turned = (b - a)[:, 0] * (c - a)[:, 1] < (b - a)[:, 1] * (c - a)[:, 0]
        faces = np.where(turned[:, None], faces[:, ::-1], faces)
        if back:
            faces = faces[:, ::-1]
        points = np.concatenate([flat, np.full((len(flat), 1), z)], 1)
        height = (points @ self.place[1, :3]) + self.place[1, 3]
        shift = (len(self.patches) * 0.618) % 1 * 7
        self.add(points, faces, np.broadcast_to((0, 0, -1 if back else 1), points.shape), np.stack([flat[:, 0] + shift, height], 1) if tile is None else tile(flat), flat - flat.min(0), kind)

    def box(self, w, h, d, x=0.0, y=0.0, z=0.0, kind='stone', faces='lfrbt', top=None):
        """A block that stands at height y, centred on x and z. All its sides share one island. `top` is the share of its width and depth that is left at the top."""
        k = 1 if top is None else top
        ring = np.array(((-1, 1), (1, 1), (1, -1), (-1, -1))) / 2 * (w, d)
        sides = {'f': (0, 1), 'r': (1, 2), 'b': (2, 3), 'l': (3, 0)}
        points, tris, normals, tile, isle, right = [], [], [], [], [], 0.0
        height = self.place[1, 3] + y
        shift = (len(self.patches) * 0.618) % 1 * 7
        for side in 'lfrb':
            if side not in faces:
                continue
            a, b = (ring[i] for i in sides[side])
            wide, first = np.linalg.norm(b - a), len(points)
            quad = np.array(((a[0], 0, a[1]), (b[0], 0, b[1]), (b[0] * k, h, b[1] * k), (a[0] * k, h, a[1] * k)))
            points += list(quad + (x, y, z))
            tris += [(first, first + 1, first + 2), (first, first + 2, first + 3)]
            normals += [np.cross(quad[1] - quad[0], quad[3] - quad[0])] * 4
            tile += [(shift + right, height), (shift + right + wide, height), (shift + right + wide, height + h), (shift + right, height + h)]
            isle += [(right, 0), (right + wide, 0), (right + wide, h), (right, h)]
            right += wide
        if 't' in faces and k > 0:
            first, low = len(points), h if right else 0.0
            quad = np.array([(p[0] * k, h, p[1] * k) for p in ring])
            points += list(quad + (x, y, z))
            tris += [(first, first + 1, first + 2), (first, first + 2, first + 3)]
            normals += [UP] * 4
            flat = np.array(((0, 0), (w, 0), (w, d), (0, d))) * k
            tile += list(flat + (shift, 0))
            isle += list(flat + (0, low))
        self.add(points, tris, normals, tile, isle, kind)

    def sweep(self, path, profile, kind='stone', closed=False, z=0.0):
        """A moulding along a line on the face of a wall, mitred at its corners. The profile is a list of (distance to the left of the line, distance out of the wall)."""
        path = np.asarray(path, float)
        steps = unit(np.diff(path, axis=0))
        before, after = (np.concatenate([steps[-1:], steps]), np.concatenate([steps, steps[:1]])) if closed else (np.concatenate([steps[:1], steps]), np.concatenate([steps, steps[-1:]]))
        middle = unit(before + after)
        left = np.stack([-middle[:, 1], middle[:, 0]], 1) / np.clip((middle * after).sum(1), 0.35, 1)[:, None]
        rows = [np.concatenate([path + left * aside, np.full((len(path), 1), z + out)], 1) for aside, out in profile]
        self.sheet(rows, kind)

    def sides(self, low, high, kind='stone'):
        """Flat quads side by side between two lines, all of them on one island."""
        low, high = np.asarray(low, float), np.asarray(high, float)
        n = len(low) - 1
        across = np.maximum(lengths(low[None]), lengths(high[None]))
        up = np.linalg.norm(high - low, axis=1).max()
        i = np.arange(n)
        points = np.stack([low[i], low[i + 1], high[i + 1], high[i]], 1)
        normals = np.repeat(unit(np.cross(points[:, 1] - points[:, 0] + points[:, 2] - points[:, 3], points[:, 3] - points[:, 0] + points[:, 2] - points[:, 1]))[:, None], 4, 1)
        isle = np.stack([np.stack([across[i], 0 * i], 1), np.stack([across[i + 1], 0 * i], 1), np.stack([across[i + 1], 0 * i + up], 1), np.stack([across[i], 0 * i + up], 1)], 1)
        shift = (len(self.patches) * 0.618) % 1 * 7
        height = (points.reshape(-1, 3) @ self.place[1, :3]) + self.place[1, 3]
        # Upright faces keep the courses of the wall, horizontal ones have their own.
        lies = np.abs(normals.reshape(-1, 3) @ np.linalg.inv(self.place[:3, :3]) @ UP) > 0.8
        flat = isle.reshape(-1, 2)
        tile = np.stack([flat[:, 0] + shift, np.where(lies, flat[:, 1], height)], 1)
        k = i * 4
        self.add(points, np.concatenate([np.stack([k, k + 1, k + 2], 1), np.stack([k, k + 2, k + 3], 1)]), normals, tile, flat, kind)


def arch(w, h, share=0.68, n=5, sill=0.0):
    """A pointed opening of this width and height, from its left foot over the top to its right foot. Its sides are straight up to `share` of the height."""
    return pointed(w / 2, sill + h * share, sill + h, sill, n)
