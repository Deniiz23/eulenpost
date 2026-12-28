"""Shapes of stone and timber as plain numbers: arches, mouldings, shafts, tracery.

One unit is one metre: x to the right, y up, the hall runs towards -z.
"""
import math

import bpy  # brings mathutils along
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


def smooth(low, high, x):
    t = np.clip((np.asarray(x, float) - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def thinned(line, tolerance):
    """Which corners of a line to keep, so that it moves by no more than the tolerance (Douglas and Peucker)."""
    line = np.asarray(line, float)
    keep = np.zeros(len(line), bool)
    keep[[0, -1]] = True
    todo = [(0, len(line) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        chord, off = line[b] - line[a], line[a + 1:b] - line[a]
        length = np.linalg.norm(chord)
        if length > 1e-9:
            off = off - (off @ chord)[:, None] * chord / length ** 2
        far = np.linalg.norm(off, axis=1)
        k = a + 1 + far.argmax()
        if far.max() > tolerance:
            keep[k] = True
            todo += [(a, k), (k, b)]
    return keep


def arc(centre, radius, start, end, n=12):
    """Angles in degrees."""
    t = np.radians(np.linspace(start, end, n + 1))
    return np.stack([centre[0] + radius * np.cos(t), centre[1] + radius * np.sin(t)], 1)


def ring(radius, n, x=0.0, y=0.0, turn=0.0):
    t = turn + np.linspace(0, math.tau, n, endpoint=False)
    return np.stack([x + radius * np.cos(t), y + radius * np.sin(t)], 1)


def pointed(a, spring, apex, foot=None, n=14):
    """A pointed arch from left to right, with straight legs down to the foot."""
    rise = apex - spring
    c = (rise * rise - a * a) / (2 * a)
    t = np.linspace(0, math.acos(c / (c + a)), n + 1)
    right = np.stack([-c + (c + a) * np.cos(t), spring + (c + a) * np.sin(t)], 1)
    if foot is not None and foot < spring:
        right = np.concatenate([[(a, foot)], right])
    return np.concatenate([right * (-1, 1), right[-2::-1]])


def foils(count, radius, inner, turn=90.0, n=8):
    """The outline of a foiled opening: arcs that meet in cusps. A closed line."""
    out = []
    step = 360 / count
    # Each foil is a circle that touches the outer one from within.
    r = radius - inner
    half = math.degrees(math.pi - math.asin(min(1.0, inner * math.sin(math.radians(step / 2)) / r)) - math.radians(step / 2))
    for k in range(count):
        middle = turn + k * step
        centre = inner * np.array((math.cos(math.radians(middle)), math.sin(math.radians(middle))))
        out.append(arc(centre, r, middle - half, middle + half, n)[:-1])
    out = np.concatenate(out)
    return np.concatenate([out, out[:1]])


def trefoil_arch(a, spring, apex, foot=None, n=8):
    """The head of a light: three foils under a pointed arch."""
    rise = apex - spring
    lower = arc((-a * 0.42, spring + rise * 0.10), a * 0.58, 180, 18, n)
    upper_left = arc((-a * 0.10, spring + rise * 0.52), a * 0.46, 205, 100, n)
    left = np.concatenate([lower, upper_left, [(0, apex - rise * 0.07)]])
    keep = left[:, 0] <= 1e-6
    left = left[keep]
    if foot is not None:
        left = np.concatenate([[(-a, foot)], left])
    return np.concatenate([left, (left * (-1, 1))[-2::-1]])


class Frame:
    """A wall: u and v lie in its face, d leads into the stone."""

    def __init__(self, origin, u, v=(0, 1, 0), d=None):
        self.o, self.u, self.v = (np.array(p, float) for p in (origin, u, v))
        self.d = np.cross(self.v, self.u) if d is None else np.array(d, float)

    def at(self, uv, d=0.0):
        uv = np.asarray(uv, float).reshape(-1, 2)
        return self.o + uv[:, :1] * self.u + uv[:, 1:] * self.v + np.asarray(d, float).reshape(-1, 1) * self.d

    def moved(self, u, v=0.0, d=0.0):
        return Frame(self.at((u, v), d)[0], self.u, self.v, self.d)


def inside(points, loop):
    x, y = points[:, 0, None], points[:, 1, None]
    ax, ay = loop[:, 0], loop[:, 1]
    bx, by = np.roll(ax, -1), np.roll(ay, -1)
    with np.errstate(divide='ignore', invalid='ignore'):
        crosses = ((ay > y) != (by > y)) & (x < ax + (y - ay) * (bx - ax) / (by - ay))
    return crosses.sum(1) % 2 == 1


def triangulate(outline, holes=(), mesh=0.0):
    """Triangles for a flat face with openings. `mesh` adds points inside at that spacing, so that the triangles stay small."""
    loops = [np.asarray(loop, float) for loop in (outline, *holes)]
    border = np.concatenate(loops)
    if mesh:
        x, y = (np.arange(a + mesh / 2, b, mesh) for a, b in zip(border.min(0), border.max(0)))
        between = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2)
        border = np.concatenate([border, between[inside(between, loops[0]) & ~np.any([inside(between, hole) for hole in loops[1:]] + [np.zeros(len(between), bool)], 0)]])
    edges, start = [], 0
    for loop in loops:
        edges += [(start + i, start + (i + 1) % len(loop)) for i in range(len(loop))]
        start += len(loop)
    points, _, faces, *_ = delaunay_2d_cdt([Vector(p) for p in border], edges, [], 0, 1e-6)
    points = np.array([tuple(p) for p in points])
    faces = np.array([f for f in faces if len(f) == 3])
    middle = points[faces].mean(1)
    keep = inside(middle, loops[0])
    for hole in loops[1:]:
        keep &= ~inside(middle, hole)
    return points, faces[keep]


class Shape:
    """Patches that share no corners with each other, so every edge between them stays sharp."""

    #: Metres by which corners may move. 0 builds the full model for the pictures, anything above it the light one for the phone, without small parts.
    rough = 0.0

    def __init__(self):
        self.parts = []

    def add(self, points, faces, material, uv=None):
        points, faces = np.asarray(points, float), np.asarray(faces)
        if faces.shape[1] == 4:
            faces = np.concatenate([faces[:, :3], faces[:, [0, 2, 3]]])
        self.parts.append((points, faces, material, np.zeros((len(points), 2)) if uv is None else np.asarray(uv, float)))

    def grid(self, rows, material, uv=None, thin=False):
        """Quads between lines with the same number of points."""
        rows = np.asarray(rows, float)
        if self.rough:
            # Narrow parts are left out, unless they are marked as `thin`.
            if np.sort(np.ptp(rows.reshape(-1, 3), axis=0))[2 if thin else 1] < 5 * self.rough:
                return
            length = lambda lines: np.linalg.norm(np.diff(lines, axis=1), axis=2).sum(1).argmax()
            across = thinned(rows[length(rows)], self.rough)
            down = thinned(rows[:, length(rows.swapaxes(0, 1))], self.rough)
            rows, uv = rows[down][:, across], None
        n, m = rows.shape[:2]
        k = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel()
        self.add(rows.reshape(-1, 3), np.stack([k, k + 1, k + m + 1, k + m], 1), material, uv)

    def plate(self, frame, outline, holes=(), material=0, d=0.0, mesh=0.0):
        if self.rough:
            loops = [np.concatenate([loop, loop[:1]]) for loop in (np.asarray(outline, float), *(np.asarray(hole, float) for hole in holes if np.ptp(hole, axis=0).max() > 12 * self.rough))]
            outline, *holes = (loop[thinned(loop, self.rough / 2)][:-1] for loop in loops)
            # The openings are cut a little too small, so that no gap shows between a wall and the mouldings in it.
            middles = [(hole.min(0) + hole.max(0)) / 2 for hole in holes]
            holes = [middle + (hole - middle) * (1 - 2 * self.rough / np.ptp(hole, axis=0)) for hole, middle in zip(holes, middles)]
        points, faces = triangulate(outline, holes, mesh)
        points = frame.at(points, d)
        # Laid out by the place in the hall and not in the frame, so that the masonry continues from bay to bay.
        self.add(points, faces, material, np.stack([points @ frame.u, points @ frame.v], 1))

    def box(self, a, b, material):
        low, high = np.minimum(a, b), np.maximum(a, b)
        for i in range(3):
            j, k = (n for n in range(3) if n != i)
            for level in (low[i], high[i]):
                corners = np.zeros((4, 3))
                corners[:, i] = level
                corners[:, j] = (low[j], high[j], high[j], low[j])
                corners[:, k] = (low[k], low[k], high[k], high[k])
                # Grain runs along the longer side.
                self.add(corners, [(0, 1, 2, 3)], material, corners[:, [j, k] if high[j] - low[j] > high[k] - low[k] else [k, j]])

    def sweep(self, frame, path, profile, material, closed=False):
        """A moulding along a line in the face of a frame.

        The profile is a list of (to the left of the path, out of the wall).
        """
        path = np.asarray(path, float)
        steps = np.diff(path, axis=0)
        steps /= np.linalg.norm(steps, axis=1)[:, None]
        if closed:
            before, after = np.concatenate([steps[-1:], steps]), np.concatenate([steps, steps[:1]])
        else:
            before, after = np.concatenate([steps[:1], steps]), np.concatenate([steps, steps[-1:]])
        middle = before + after
        middle /= np.linalg.norm(middle, axis=1)[:, None]
        # Mitred, so the moulding keeps its width around a corner.
        mitre = 1 / np.clip((middle * after).sum(1), 0.35, 1)
        left = np.stack([-middle[:, 1], middle[:, 0]], 1) * mitre[:, None]
        profile = np.asarray(profile, float)
        rows = [frame.at(path + left * out, -np.full(len(path), up)) for out, up in profile]
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        across = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))])
        uv = np.stack(np.broadcast_arrays(along[None], across[:, None]), -1).reshape(-1, 2)
        self.grid(rows, material, uv)

    def lathe(self, x, z, profile, material, sides=16, turn=0.0, wide=1.0):
        """Turns a profile of (radius, height) around an upright axis."""
        profile = np.asarray(profile, float)
        t = turn + np.linspace(0, math.tau, sides + 1)
        rows = [np.stack([x + r * np.cos(t) * wide, np.full(len(t), y), z + r * np.sin(t)], 1) for r, y in profile]
        up = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))])
        uv = np.stack(np.broadcast_arrays(up[:, None] + profile[0, 1], t[None] * profile[:, 0].max()), -1).reshape(-1, 2)
        self.grid(rows, material, uv)

    def tube(self, points, radius, material, sides=8):
        """A round bar along a line in space."""
        points = np.asarray(points, float)
        radius = np.broadcast_to(np.asarray(radius, float), len(points))
        way = np.gradient(points, axis=0)
        way /= np.linalg.norm(way, axis=1)[:, None]
        side = np.cross(way, (0.13, 0.31, 0.94))
        side /= np.linalg.norm(side, axis=1)[:, None]
        up = np.cross(side, way)
        t = np.linspace(0, math.tau, sides + 1)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        uv = np.stack(np.broadcast_arrays(along[None], t[:, None] * radius.max()), -1).reshape(-1, 2)
        self.grid([points + (side * math.cos(a) + up * math.sin(a)) * radius[:, None] for a in t], material, uv, thin=True)

    def join(self, other, move=(0, 0, 0), turn=0.0, scale=1.0):
        """Another shape, turned around the upright axis and moved."""
        c, s = math.cos(turn), math.sin(turn)
        matrix = np.array(((c, 0, s), (0, 1, 0), (-s, 0, c))) * scale
        for points, faces, material, uv in other.parts:
            self.parts.append((points @ matrix.T + move, faces, material, uv))

    def mirrored(self, still=None):
        """The mirror image. Its texture is shifted, so that the masonry on both sides differs, except for the material `still`."""
        out = Shape()
        out.parts = [(points * (-1, 1, 1), faces[:, ::-1], material, uv + (0 if material == still else (5.3, 2.9))) for points, faces, material, uv in self.parts]
        return out

    def arrays(self):
        """Corners, triangles, materials of the triangles and texture coordinates."""
        starts = np.cumsum([0] + [len(p[0]) for p in self.parts[:-1]])
        return (np.concatenate([p[0] for p in self.parts]), np.concatenate([p[1] + s for p, s in zip(self.parts, starts)]),
                np.concatenate([np.full(len(p[1]), p[2]) for p in self.parts]), np.concatenate([p[3] for p in self.parts]))
