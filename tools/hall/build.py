"""Lays the pictures that `render.py` took onto the light model of the hall.

Usage: build.py CACHE OUT.glb
"""
import io
import json
import os
import struct
import sys

import bpy
import numpy as np
from PIL import Image

import charts
import gate
import hall
from carving import blur
from shapes import Shape, pointed

CACHE, OUT = sys.argv[1:3]
GUTTER = 8
#: Every atlas has three pictures: what the candles light, what the moon and the glass add, and, in one channel each, the light of the cup and daylight.
#: For each the value that becomes white, and the quality of the file.
SHEETS = {'warm': (0.62, 91), 'night': (0.055, 87), 'other': (1.0, 86)}
DAYLIGHT = 0.15
#: How brightly the glass glows against the moonlight on the stones.
GLASS = 0.004
#: Share of the moonlight in each picture. Outside there is more of it. On the chairs its beam would look like a splinter of the cup in front of them.
MOON = dict.fromkeys(charts.OUTSIDE, 2.0) | {'chairs': 0.15}
#: Parts that the camera comes close to. Their light model is finer.
CLOSE = 'front', 'dais', 'plinth', 'bowls', 'baskets', 'stairs', 'rails', 'lanterns', *[f'table {k}' for k in range(len(hall.TABLES))]


def read(name, group):
    path = os.path.join(CACHE, f'{name} {group}.npy')
    return np.load(path).astype(np.float32) if os.path.exists(path) else None


def filled(pixels, known):
    """Fills the gaps from what is around them, so that no dark rim shows where the light model is a little larger."""
    if min(known.shape[:2]) < 2:
        return np.broadcast_to((pixels * known).sum((0, 1)) / max(known.sum(), 1e-6), pixels.shape)
    pad = [(0, n % 2) for n in known.shape[:2]] + [(0, 0)]
    halves = [np.pad(a, pad, 'edge') for a in (pixels * known, known)]
    halves = [(a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4 for a in halves]
    small = filled(halves[0] / np.maximum(halves[1], 1e-6), (halves[1] > 0.2).astype(np.float32))
    grown = small.repeat(2, 0).repeat(2, 1)[:known.shape[0], :known.shape[1]]
    return pixels * known + grown * (1 - known)


def pack(sizes, width):
    """Finds a place for every picture. Tries many orders and takes the one that needs the least height."""
    rng, best = np.random.default_rng(3), None
    for _ in range(3000):
        free, places, height = [(0, 0, width, 1 << 14)], {}, 0
        # Large ones first, but not always.
        for name in sorted(sizes, key=lambda name: rng.normal(0, 0.7) - np.log(sizes[name][0] * sizes[name][1])):
            w, h = sizes[name]
            end, x, y = min((fy + h, fx, fy) for fx, fy, fw, fh in free if fw >= w and fh >= h)
            places[name], height = (x, y), max(height, end)
            if best and height >= best[1]:
                break
            left = []
            for spot in free:
                fx, fy, fw, fh = spot
                if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                    left.append(spot)
                else:
                    left += [piece for piece in ((fx, fy, x - fx, fh), (x + w, fy, fx + fw - x - w, fh), (fx, fy, fw, y - fy), (fx, y + h, fw, fy + fh - y - h)) if min(piece[2:]) > 0]
            free = [a for k, a in enumerate(left) if not any(k != m and b[0] <= a[0] and b[1] <= a[1] and b[0] + b[2] >= a[0] + a[2] and b[1] + b[3] >= a[1] + a[3] and (a != b or k > m) for m, b in enumerate(left))]
        else:
            best = places, height
    return best[0], -(-best[1] // 16) * 16


class Atlas:
    def __init__(self, names, parts, night, width=4096):
        """`night` is how many times smaller its picture of the night is than that of the candles."""
        self.charts = {name: charts.CHARTS[name] for name in names}
        for chart in self.charts.values():
            chart.frame(parts)
        sizes = {name: (c.size[0] + 2 * GUTTER, c.size[1] + 2 * GUTTER) for name, c in self.charts.items()}
        self.width, self.night = min(width, -(-sum(w for w, _ in sizes.values()) // 16) * 16), night
        self.corner, self.height = pack(sizes, self.width)
        self.place = {}
        print('atlas', self.width, self.height)

    def uv(self, name, points):
        chart, (x, y) = self.charts[name], self.corner[name]
        left, right, low, high = chart.rect
        flat = (chart.flat(points) - (left, high)) * (chart.size[0] / (right - left), chart.size[1] / (low - high))
        return (flat + (x + GUTTER, y + GUTTER)) / (self.width, self.height)

    def seen(self, name, points):
        """Whether the picture shows these places, with nothing in front of them."""
        if name not in self.place:
            blender = read(name, 'place')[..., :3] - 100
            self.place[name] = blender[..., [0, 2, 1]] * (1, 1, -1)
        place = self.place[name]
        left, right, low, high = self.charts[name].rect
        flat = (self.charts[name].flat(points) - (left, high)) * (place.shape[1] / (right - left), place.shape[0] / (low - high))
        x, y = (np.nan_to_num(flat, nan=-9e6).clip(-9e6, 9e6) - 0.5).round().astype(int).T
        near = np.full(len(points), 9.0)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                inside = (x + dx >= 0) & (x + dx < place.shape[1]) & (y + dy >= 0) & (y + dy < place.shape[0])
                near[inside] = np.minimum(near[inside], np.linalg.norm(place[y[inside] + dy, x[inside] + dx] - points[inside], axis=1))
        # On a wide screen the last view is taken from further ahead and sees a little of what is hidden behind an edge.
        return near < (0.5 if name == 'end' else 0.12)

    def sheets(self):
        made = {name: np.zeros((self.height, self.width, 3), np.float32) for name in SHEETS}
        for name in self.charts:
            warm, moon, glass, cup, day = (read(name, group) for group in ('warm', 'moon', 'glass', 'cup', 'ambient'))
            known = np.clip(warm[..., 3:], 0, 1) > 0.99
            if name not in charts.OUTSIDE:
                # What lies under the dais gets no light at all. It would show as a line along the wall.
                dark = warm[..., :3].max(2, keepdims=True) < 1e-5
                known &= ~np.any([np.roll(dark, shift, axis) for shift in (-1, 0, 1) for axis in (0, 1)], 0)
            night = moon[..., :3] * MOON.get(name, 1) + (glass[..., :3] * GLASS if glass is not None else 0)
            grey = [light[..., :3].mean(2, keepdims=True) for light in (cup, day)]
            other = np.concatenate([grey[0], grey[1] / DAYLIGHT, grey[0] * 0], 2)
            x, y = self.corner[name]
            for sheet, pixels in (('warm', warm[..., :3]), ('night', night), ('other', other)):
                whole = np.pad(filled(pixels, known.astype(np.float32)), ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), 'edge')
                made[sheet][y:y + whole.shape[0], x:x + whole.shape[1]] = whole / SHEETS[sheet][0]
        out = []
        for (sheet, (_, quality)), smaller in zip(SHEETS.items(), (1, self.night, 2)):
            size = round(self.width / smaller), round(self.height / smaller)
            pixels = np.stack([np.asarray(Image.fromarray(made[sheet][..., k]).resize(size, Image.BOX)) for k in range(3)], -1).clip(0, 1)
            pixels = np.where(pixels < 0.0031308, pixels * 12.92, 1.055 * pixels ** (1 / 2.4) - 0.055)
            file = io.BytesIO()
            Image.fromarray((pixels * 255 + 0.5).astype(np.uint8)).save(file, 'WEBP', quality=quality, method=6)
            out.append(file.getvalue())
        return out


def grain(size=256):
    """The grain of stone from close by, lit from the upper left. It repeats without a seam."""
    rng = np.random.default_rng(5)
    f = np.hypot(*np.meshgrid(*[np.fft.fftfreq(size, 1 / size)] * 2))

    def noise(low, high, slope):
        out = np.fft.ifft2(np.fft.fft2(rng.normal(size=f.shape)) * ((f >= low) & (f <= high)) / f.clip(1) ** slope).real
        return out / out.std()

    height = noise(10, 128, 0.8) - 1.2 * (noise(14, 70, 0.6) - 1.3).clip(0)
    light = height - np.roll(height, (1, 1), (0, 1))
    file = io.BytesIO()
    Image.fromarray(((0.5 + 0.15 * light / light.std() + 0.05 * height).clip(0, 1) * 255).astype(np.uint8)).save(file, 'WEBP', quality=80, method=6)
    return file.getvalue()


def torch_home(points):
    """Moves every torch onto the one on the right wall at z = -18, because all share its picture."""
    anchors = [((side * (hall.R - 0.55), -hall.BAY * k), (-side, 0)) for k in range(1, 7) for side in (-1, 1)]
    for x, z in hall.CORNERS[4:]:
        d = np.array((-x, hall.CENTRE - z)) / np.hypot(x, hall.CENTRE - z)
        anchors += [((side * (x + d[0] * 0.38), z + d[1] * 0.38), (side * d[0], d[1])) for side in (-1, 1)]
    middle = points.reshape(-1, 3, 3)[..., [0, 2]].mean(1)
    k = np.argmin(np.linalg.norm(middle[:, None] - np.array([a for a, _ in anchors]), axis=2), 1).repeat(3)
    foot, inward = (np.array([a[i] for a in anchors])[k] for i in (0, 1))
    off = points[:, [0, 2]] - foot
    along, across = (off * inward).sum(1), off[:, 1] * inward[:, 0] - off[:, 0] * inward[:, 1]
    return np.stack([hall.R - 0.55 - along, points[:, 1], -3 * hall.BAY - across], 1)


def lantern_home(points):
    middle = right_side(points).reshape(-1, 3, 3).mean(1)
    k = np.argmin(np.linalg.norm(middle[:, None] - np.array(hall.LANTERNS), axis=2), 1).repeat(3)
    return right_side(points) - np.array(hall.LANTERNS)[k] + hall.LANTERNS[0]


def right_side(points, z=0.0):
    return points * (0, 1, 1) + np.abs(points[:, :1]) * (1, 0, 0) + (0, 0, z)


def homes():
    """For every part the picture that shows it, and a function that moves it to the place in that picture. Parts that stand in the hall several times share one picture."""
    out = {name: (name, lambda p: p) for name in ('right', 'left', 'steps', 'high table', 'chairs', 'plinth', 'ribs')}
    out['floor'] = 'floor', lambda p: p.clip((-hall.AISLE, -99, -99), (hall.AISLE, 99, 99))
    out |= {'stairs': ('stairs', right_side), 'rails': ('rail', right_side), 'baskets': ('basket', right_side)}
    out['torches'], out['lanterns'] = ('torch', torch_home), ('lantern', lantern_home)
    out['bowls'] = 'bowl', right_side
    for k, near in enumerate(hall.TABLES):
        out[f'table {k}'] = 'table', lambda p, z=hall.TABLES[1] - near: right_side(p, z)
    for k, z in enumerate(hall.TRUSSES):
        out[f'truss {k}'] = 'truss', lambda p, z=hall.TRUSSES[3] - z: right_side(p, z)
    return out


def shown(chart, points, home=lambda p: p, share=0.0):
    """Leaves out the triangles of which the picture shows no more than `share`. They are not visible from the flight either."""
    corners = points.reshape(-1, 3, 3)
    steps = 6
    weights = [(i / steps, j / steps, 1 - (i + j) / steps) for i in range(steps + 1) for j in range(steps + 1 - i)]
    seen = np.zeros(len(corners))
    for w in np.array(weights) * 0.94 + 0.02:
        spot = np.einsum('c,ncd->nd', w, corners)
        seen += sheet[chart].seen(chart, home(spot.repeat(3, 0))[::3])
    return corners[seen > share * len(weights)].reshape(-1, 3)


def loose(shape):
    """Its triangles without shared corners, and their materials."""
    points, faces, material, _ = shape.arrays()
    return points[faces.ravel()], material


def cut(points, axis=0, at=0.0):
    """Cuts the triangles that cross a plane, so that each lies in one picture. In the middle, one half has the picture and the other mirrors it."""
    corners = points.reshape(-1, 3, 3)
    across = (corners[..., axis].min(1) < at - 1e-4) & (corners[..., axis].max(1) > at + 1e-4)
    out = [corners[~across]]
    for corner in corners[across]:
        off = corner[:, axis] - at
        # Starts with the corner that is alone on its side.
        k = next(k for k in range(3) if off[k] and np.sign(off[k]) != np.sign(off[k - 1]) and np.sign(off[k]) != np.sign(off[k - 2]))
        a, b, c = np.roll(corner, -k, 0)
        ab, ac = (a + (p - a) * (off[k] / (a[axis] - p[axis])) for p in (b, c))
        out.append(np.array(((a, ab, ac), (ab, b, c), (ab, c, ac))))
    return np.concatenate(out).reshape(-1, 3)


def model(parts):
    """The meshes: name, corners, texture coordinates."""
    end, join, stone, roof, front = [], [], [], [], []
    for name, (chart, home) in homes().items():
        points, _ = loose(parts[name])
        points = cut(points) if name == 'stairs' else points
        # Table legs hidden behind the benches would get the picture of the benches.
        points = points if name in ('floor', 'stairs') else shown(chart, points, home, 0.5 if name.startswith('table') else 0.0)
        uv = far.uv(chart, home(points))
        if name in ('right', 'left'):
            last = (points.reshape(-1, 3, 3)[..., 2].mean(1) < -36.6).repeat(3)
            join.append((points[last], uv[last]))
            points, uv = points[~last], uv[~last]
        (roof if name == 'ribs' or name.startswith('truss') else front if name in ('stairs', 'rails', 'lanterns', 'baskets') else stone).append((points, uv))
    # The portal has a closer picture than the wall around it.
    points = loose(parts['front'])[0]
    for axis, at in ((0, 0.0), (0, 4.96), (0, -4.96), (1, 11.22)):
        points = cut(points, axis, at)
    middle = np.abs(points.reshape(-1, 3, 3).mean(1)).repeat(3, 0)
    above = middle[:, 1] > 11.22
    beside = ~above & (middle[:, 0] > 4.96)
    portal, gable, flank = points[~above & ~beside], shown('gable', points[above]), shown('flank', points[beside], right_side)
    # The rim of the closed doors casts a ragged shadow on the jamb, which would show when they are open. So the jamb takes the colour of its edge.
    edge = np.where((np.abs(portal[:, :1]) < 2.3) & (portal[:, 1:2] < 7.8), portal.clip((-99, -99, 0.26)), portal)
    front += [(portal, far.uv('portal', right_side(edge))), (gable, far.uv('gable', gable)), (flank, far.uv('flank', right_side(flank)))]
    # The four shields differ, so the row has a picture of its own. It lies 2 cm in front of the wall, whose picture is mirrored there.
    left, low, right, high = gate.ROW
    row = np.array([(x, y, hall.FRONT.o[2] + 0.02) for x, y in ((left, low), (right, low), (right, high), (left, low), (right, high), (left, high))])
    front.append((row, far.uv('shields', row)))
    points, material = loose(parts['dais'])
    flat = (material == hall.FLAGS).repeat(3)
    join.append((points[flat], far.uv('apron', points[flat])))
    end += [shown('end', points[~flat]), shown('end', loose(parts['choir'])[0])]
    joined = lambda list: [np.concatenate(column) for column in zip(*list)]
    return [('end', np.concatenate(end), None), ('join', *joined(join)), ('stone', *joined(stone)), ('roof', *joined(roof)), ('front', *joined(front))]


class Gate:
    """The two doors. Their pictures hold the colour of the wood, its direction and height, and the light of the fires to the left and to the right."""

    #: Centimetres below the face of the uprights that the picture calls 0, and how many it covers.
    DEEP, HIGH = 9.0, 16.0
    #: Triangles for one leaf without its beasts, and for the board of each.
    FINE = 3600, 1500

    def __init__(self):
        sizes = {}
        for name in charts.GATE:
            charts.GATE[name].frame({})
            sizes[name] = [n + 2 * GUTTER for n in charts.GATE[name].size]
        (w, h), (tw, th) = sizes['leaf'], sizes['lion']
        self.width, self.height = -(-(w + 2 * tw) // 16) * 16, -(-max(h, 2 * th) // 16) * 16
        self.corner = {'leaf': (0, 0)} | {name: (w + tw * (k % 2), th * (k // 2)) for k, name in enumerate(n for n in charts.GATE if n != 'leaf')}
        #: Where on the sheet the boards of the beasts begin, and how much of it a metre covers, on the leaf and on the boards.
        self.extras = [(w - GUTTER / 2) / self.width, *(charts.GATE[name].density / side for name in ('leaf', 'lion') for side in (self.width, self.height))]
        print('gate', self.width, self.height)

    def uv(self, name, points):
        """For places on the right leaf."""
        left, right, low, high = charts.GATE[name].rect
        x, y = self.corner[name]
        density = charts.GATE[name].density
        flat = np.stack([points[:, 0] - min(abs(left), abs(right)), high - points[:, 1]], -1) * density
        return (flat + (x + GUTTER, y + GUTTER)) / (self.width, self.height)

    def sheets(self):
        made = np.zeros((3, self.height, self.width, 3), np.float32)
        for name, (x, y) in self.corner.items():
            left, right = (read(name, group)[..., :3].mean(2) for group in ('left', 'right'))
            if name in gate.BEASTS['door']:
                # Everything is stored as it lies on the right leaf, so for the left leaf the two fires change places.
                left, right = right[:, ::-1], left[:, ::-1]
            relief = read(name, 'relief')
            wood = (read(name, 'wood')[..., None] > 0.99).astype(np.float32)
            layers = read(name, 'colour'), np.concatenate([relief[..., :2] * 0.5 + 0.5, (relief[..., 2:] + self.DEEP) / self.HIGH], 2), np.stack([left, (left + right) / 2, right], 2)
            for sheet, pixels in zip(made, layers):
                whole = np.pad(filled(pixels, wood), ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), 'edge')
                sheet[y:y + whole.shape[0], x:x + whole.shape[1]] = whole
        made[2] /= np.percentile(made[2], 99.8)
        out = []
        # WEBP stores colour more coarsely than brightness, so green holds the mean of both fires.
        # A direction needs all its channels sharp, so it becomes a JPEG without subsampling.
        for sheet, (kind, quality, curved) in enumerate((('WEBP', 84, True), ('JPEG', 77, False), ('WEBP', 87, True))):
            pixels = made[sheet].clip(0, 1)
            if curved:
                pixels = np.where(pixels < 0.0031308, pixels * 12.92, 1.055 * pixels ** (1 / 2.4) - 0.055)
            file = io.BytesIO()
            Image.fromarray((pixels * 255 + 0.5).astype(np.uint8)).save(file, kind, quality=quality, **({'method': 6} if kind == 'WEBP' else {'subsampling': 0, 'optimize': True}))
            out.append(file.getvalue())
        return out

    def surface(self, name, count, holes=()):
        """A part of the right leaf as triangles, with real mouldings, so that they shift against each other when the door turns."""
        # Blurred, so that no outline tears off its picture where a wall is steep.
        height = blur(read(name, 'relief')[..., 2], 0.01 * charts.GATE[name].density)
        left, right, low, high = charts.GATE[name].rect
        left, right = sorted((abs(left), abs(right)))
        rows, columns = (np.linspace(0, n - 1, round(n / 2)).astype(int) for n in height.shape)
        y, x = high - (rows + 0.5) / charts.GATE[name].density, left + (columns + 0.5) / charts.GATE[name].density
        x[[0, -1]], y[[0, -1]] = (left, right), (high, low)
        x, y = np.meshgrid(x, y)
        keep = np.ones(x.shape, bool)
        for a, b, c, d in holes:
            keep &= ~((x > a + 0.012) & (x < b - 0.012) & (y > c + 0.012) & (y < d - 0.012))
        k = np.arange(x.size).reshape(x.shape)
        quads = np.stack([k[1:, :-1], k[1:, 1:], k[:-1, 1:], k[:-1, :-1]], -1)[keep[1:, 1:] & keep[:-1, 1:] & keep[1:, :-1] & keep[:-1, :-1]]
        # Points beyond the arch move back onto its line.
        behind, spring = gate.BEHIND / 100, gate.PORTAL['spring']
        back = np.where(y > spring, (gate.PORTAL['a'] + behind) / np.hypot(x + behind, y - spring), 1).clip(max=1)
        quads = quads[(back.ravel()[quads] == 1).any(1)]
        x, y = (x + behind) * back - behind, spring + (y - spring) * back
        points = np.stack([x, y, gate.FACE + height[rows][:, columns] / 100], -1)
        points = fewer(points.reshape(-1, 3), quads, count)
        return points, self.uv(name, points)

    def edge(self):
        """The sides of a leaf, as deep as it is thick. They show the wood beside them, as if it were folded around the rim."""
        arch = np.array([p for p in pointed(*(hall.PORTAL[key] for key in ('a', 'spring', 'apex')), 0.0, 20) if p[0] > -1e-6])
        line = np.concatenate([arch[::-1], [(0.004, hall.PORTAL['apex'] - 0.02), (0.004, 0.0)]])
        away = np.where(line[:, 1:] > hall.PORTAL['spring'], line + (gate.BEHIND / 100, -hall.PORTAL['spring']), (1, 0))
        away[-2:] = -1, 0
        away /= np.linalg.norm(away, axis=1)[:, None]
        # Where the leaves meet, their faces lie deeper.
        strip = np.stack([np.stack([np.c_[line, gate.FACE - deep] for deep in (np.where(line[:, 0] < 0.01, 0.03, -0.001), np.full(len(line), gate.THICK))]),
                          np.stack([np.c_[line - away * far, np.zeros(len(line))] for far in (0.004, gate.THICK - 0.01)])])
        a, b, c, d = strip[:, 0, :-1], strip[:, 0, 1:], strip[:, 1, 1:], strip[:, 1, :-1]
        points, places = (np.stack([v[i] for v in (a, b, c, a, c, d)], 1).reshape(-1, 3) for i in (0, 1))
        return points, self.uv('leaf', places)

    def model(self):
        leaf = [self.surface('leaf', self.FINE[0], [gate.board(column) for column in (0, 1)]), self.edge()]
        out = []
        for name, (door, side) in {'door-left': ('door', -1), 'door-right': ('other door', 1)}.items():
            points, uv = (np.concatenate(column) for column in zip(*leaf, *(self.surface(beast, self.FINE[1]) for beast in gate.BEASTS[door])))
            out.append((name, points * (side, 1, 1), uv))
        return out


def fewer(points, quads, count):
    """Leaves out corners, the flattest places first. Returns the triangles without shared corners."""
    data = bpy.data.meshes.new('fewer')
    data.vertices.add(len(points))
    data.vertices.foreach_set('co', points.astype(np.float32).ravel())
    data.loops.add(quads.size)
    data.loops.foreach_set('vertex_index', quads.ravel())
    data.polygons.add(len(quads))
    data.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4))
    data.polygons.foreach_set('loop_total', np.full(len(quads), 4))
    data.update()
    data.validate()
    thing = bpy.data.objects.new('fewer', data)
    bpy.context.collection.objects.link(thing)
    change = thing.modifiers.new('fewer', 'DECIMATE')
    change.ratio = count / (2 * len(quads))
    made = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    made.calc_loop_triangles()
    corners, places = np.empty(len(made.loop_triangles) * 3, np.int32), np.empty(len(made.vertices) * 3, np.float32)
    made.loop_triangles.foreach_get('vertices', corners)
    made.vertices.foreach_get('co', places)
    bpy.data.objects.remove(thing)
    return places.reshape(-1, 3)[corners].astype(float)


class Glb:
    """A minimal GLB writer. Positions are stored as 16-bit integers, as shares of `REACH` metres around `MIDDLE`."""

    REACH = 34.0
    MIDDLE = (0.0, 8.0, -17.0)

    def __init__(self):
        self.chunks, self.views, self.accessors, self.meshes, self.nodes = [], [], [], [], []

    def view(self, data, **more):
        self.views.append({'buffer': 0, 'byteOffset': sum(map(len, self.chunks)), 'byteLength': len(data), **more})
        self.chunks.append(data + b'\0' * (-len(data) % 4))
        return len(self.views) - 1

    def accessor(self, array, kind, component, target=34962, **more):
        stride = {'byteStride': array.strides[0]} if target == 34962 else {}
        self.accessors.append({'bufferView': self.view(array.tobytes(), target=target, **stride), 'componentType': component, 'count': len(array), 'type': kind, **more})
        return len(self.accessors) - 1

    def mesh(self, name, points, uv, material=0):
        packed = np.zeros((len(points), 6), np.int16)
        places = (points - self.MIDDLE) / self.REACH
        assert np.abs(places).max() <= 1, f'{name} does not fit into a short'
        packed[:, :3] = np.round(places * 32767)
        if uv is not None:
            packed[:, 4:] = np.round(uv.clip(0, 1) * 65535).astype(np.uint16).view(np.int16)
        corners, order = np.unique(packed, axis=0, return_inverse=True)
        # Keeps the order in which the triangles were built, so that corners lie close to each other.
        first = np.full(len(corners), len(order))
        np.minimum.at(first, order, np.arange(len(order)))
        rank = np.empty_like(first)
        rank[np.argsort(first)] = np.arange(len(first))
        corners, faces = corners[np.argsort(first)], rank[order].reshape(-1, 3)
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        places = corners[:, :4].copy()
        attributes = {'POSITION': self.accessor(places, 'VEC3', 5122, normalized=True, min=(places[:, :3].min(0) / 32767).tolist(), max=(places[:, :3].max(0) / 32767).tolist())}
        if uv is not None:
            attributes['TEXCOORD_0'] = self.accessor(corners[:, 4:].copy().view(np.uint16), 'VEC2', 5123, normalized=True)
        wide = len(corners) > 65535
        indices = self.accessor(faces.ravel().astype(np.uint32 if wide else np.uint16), 'SCALAR', 5125 if wide else 5123, 34963)
        self.meshes.append({'name': name, 'primitives': [{'attributes': attributes, 'indices': indices, 'material': material}]})
        self.nodes.append({'name': name, 'mesh': len(self.meshes) - 1, 'scale': [self.REACH] * 3, 'translation': self.MIDDLE})
        print(name, len(faces), 'triangles', len(corners), 'corners')

    def dots(self, name, places, about):
        places, about = (np.ascontiguousarray(array, np.float32) for array in (places, about))
        attributes = {'POSITION': self.accessor(places, 'VEC3', 5126, min=places.min(0).tolist(), max=places.max(0).tolist()), '_ABOUT': self.accessor(about, 'VEC3', 5126)}
        self.meshes.append({'name': name, 'primitives': [{'attributes': attributes, 'mode': 0}]})
        self.nodes.append({'name': name, 'mesh': len(self.meshes) - 1})
        print(name, len(places))

    def write(self, path, pictures, extras):
        images = [{'bufferView': self.view(data), 'mimeType': 'image/webp' if data[:4] == b'RIFF' else 'image/jpeg'} for data in pictures]
        binary = b''.join(self.chunks)
        head = {'asset': {'version': '2.0', 'generator': 'tools/hall'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
                'scene': 0, 'scenes': [{'nodes': list(range(len(self.nodes))), 'extras': extras}], 'nodes': self.nodes, 'meshes': self.meshes,
                'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': k}, 'metallicRoughnessTexture': {'index': k + 2}}, 'emissiveTexture': {'index': k + 1}, 'occlusionTexture': {'index': 6}} for k in (0, 3, 7)],
                'textures': [{'source': k, 'sampler': int(k == 6)} for k in range(len(pictures))], 'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': wrap, 'wrapT': wrap} for wrap in (33071, 10497)],
                'images': images, 'accessors': self.accessors, 'bufferViews': self.views, 'buffers': [{'byteLength': len(binary)}]}
        text = json.dumps(head, separators=(',', ':')).encode()
        text += b' ' * (-len(text) % 4)
        with open(path, 'wb') as file:
            file.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(binary)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
        print(path, 'model', round((sum(map(len, self.chunks)) - sum(map(len, pictures))) / 1e3), 'kB, pictures', [round(len(p) / 1e3) for p in pictures], 'kB')


parts = hall.build()
near, far = Atlas(['end'], parts, 1.4), Atlas([name for name in charts.CHARTS if name != 'end' and name not in charts.GATE], parts, 2)
sheet = {name: near if name == 'end' else far for name in charts.CHARTS}
flames = np.array(sorted(hall.flames, key=lambda flame: flame[2]))
Shape.rough = 0.03
parts = hall.build()
for rough, names in ((0.012, ('high table', 'chairs')), (0.008, CLOSE)):
    Shape.rough = rough
    finer = hall.build()
    parts |= {name: finer[name] for name in names}
glb = Glb()
for name, points, uv in model(parts):
    glb.mesh(name, points, uv, int(name == 'end'))
doors = Gate()
for name, points, uv in doors.model():
    glb.mesh(name, points, uv, 2)
# From far to near, so that they can be drawn over each other.
wax = flames[:, 5] > 0
glb.dots('candles', flames[wax, :3], np.stack([flames[wax, 5], flames[wax, 6], flames[wax, 4] == 0], 1))
glb.dots('fires', flames[~wax, :3], flames[~wax][:, [3, 3, 3]])
# Scale and offset that turn a direction from the seat into a place in the picture `end`.
origin, one = near.uv('end', np.array(hall.SEAT) + ((0, 0, -1), (1, 1, -1)))
glb.write(OUT, far.sheets() + near.sheets() + [grain()] + doors.sheets(), {'seat': hall.SEAT, 'end': [*(one - origin), *origin], 'gate': doors.extras})
