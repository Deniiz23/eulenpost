"""The rock of the castle: the land of the picture, broken into cliffs and ledges, and its trees."""
import math
from pathlib import Path

import numpy as np
from PIL import Image

from model import Patch, unit
from picture import SCALE, lean, place

#: The part of the land that the flight can see, in metres of the picture. The grid is finer than the mesh that is drawn.
X, Y = np.arange(-338, 628, 2.0), np.arange(372, 700, 2.0)
#: Where the boats land, in metres of the picture.
LANDING = (14.0, 389.0)
#: Towers and walls outside the curtain wall, in metres of the picture. The ground under them keeps its height.
OUTWORKS = [((-98, 558), (-54, 528)), ((-54, 528), (-6, 508)), ((64, 512), (136, 524)), ((136, 524), (202, 570)), ((-144, 532), (-144, 532))]


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def cloud(points, size, seed, octaves=4):
    """Noise from 0 to 1 in space. The largest clouds are `size` metres wide."""
    total, share, sums = 0.0, 1.0, 0.0
    for k in range(octaves):
        p = points / size * 2 ** k + seed * 17.3
        cell = np.floor(p).astype(np.int64)
        f = (p - cell).astype(np.float32)
        f = f * f * (3 - 2 * f)
        value = 0.0
        for corner in range(8):
            step = np.array([(corner >> axis) & 1 for axis in range(3)])
            c = cell + step
            lot = (c[..., 0] * 73856093 ^ c[..., 1] * 19349663 ^ c[..., 2] * 83492791 ^ (seed + k) * 2654435761) & 0xFFFFFFFF
            lot = (lot * 1103515245 + 12345 & 0x7FFFFFFF) / 0x7FFFFFFF
            value = value + lot * np.prod(np.where(step, f, 1 - f), -1)
        total, sums, share = total + value * share, sums + share, share * 0.5
    return (total / sums).astype(np.float32)


def sampled(grid, xs, ys, x, y):
    i = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1.001)
    j = np.clip((y - ys[0]) / (ys[1] - ys[0]), 0, len(ys) - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    return (grid[b, a] * (1 - u) + grid[b, a + 1] * u) * (1 - v) + (grid[b + 1, a] * (1 - u) + grid[b + 1, a + 1] * u) * v


def blurred(grid, reach):
    """Gaussian blur, `reach` in cells. The edges are padded."""
    kernel = np.exp(-0.5 * (np.arange(-3 * reach, 3 * reach + 1) / reach) ** 2)
    kernel /= kernel.sum()
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (3 * reach, 3 * reach)
        grid = np.apply_along_axis(np.convolve, axis, np.pad(grid, pad, 'edge'), kernel, 'valid')
    return grid


def eased(height, steepest, cells=60):
    """Limits the slope to `steepest` metres per metre by lowering what is steeper."""
    for _ in range(cells):
        padded = np.pad(height, 1, 'edge')
        around = [padded[1 + dj:padded.shape[0] - 1 + dj, 1 + di:padded.shape[1] - 1 + di] + steepest * 2 * math.hypot(di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]
        height = np.minimum(height, np.min(around, 0))
    return height


def beside(x, y, a, b):
    """Distance of places from the line between two points."""
    a, b = np.array(a, float), np.array(b, float)
    way = b - a
    t = np.clip(((x - a[0]) * way[0] + (y - a[1]) * way[1]) / max(way @ way, 1e-9), 0, 1)
    return np.hypot(x - a[0] - t * way[0], y - a[1] - t * way[1])


# Cliffs -----------------------------------------------------------------------

#: The scans: position of their wall, height, and overlap with the next one, all in their own metres.
SCANS = {'coast': ('coastal_cliff_04', -4.0, 9.6, 10.0), 'face': ('namaqualand_cliff_02', 0.5, 6.4, 3.5)}
#: Lines of cliffs from the water to the curtain wall: height of the even slope of the picture there, how far the cliff reaches below and above it,
#: which scan, where along the shore it begins and ends, and gaps.
LINES = [
    (1.5, 3.5, 9.5, 'coast', -205, 560, [(-6, 38)]),
    (31.0, 8.0, 8.5, 'coast', -175, 420, [(60, 92), (232, 268)]),
    (61.0, 13.0, 11.0, 'face', -8, 250, [(120, 142)]),
]


def scanned(sources, name, count):
    """A scan reduced to `count` triangles: points with the front towards -y, triangles, and the brightness of each point."""
    import bpy

    folder = Path(sources) / SCANS[name][0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder / f'{SCANS[name][0]}_2k.gltf'), merge_vertices=True)
    thing = next(thing for thing in bpy.context.scene.objects if thing.type == 'MESH')
    faces = len(thing.data.polygons)
    if count < faces:
        thing.modifiers.new('less', 'DECIMATE').ratio = count / faces
    data = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    data.calc_loop_triangles()
    points = np.empty(len(data.vertices) * 3)
    data.vertices.foreach_get('co', points)
    points = points.reshape(-1, 3) @ np.array(thing.matrix_world)[:3, :3].T + np.array(thing.matrix_world)[:3, 3]
    out = np.empty(len(data.loop_triangles) * 3, int)
    data.loop_triangles.foreach_get('vertices', out)
    uv, corner = np.empty(len(data.loops) * 2), np.empty(len(data.loops), int)
    data.uv_layers[0].data.foreach_get('uv', uv)
    data.loops.foreach_get('vertex_index', corner)
    at = np.zeros((len(points), 2))
    at[corner] = uv.reshape(-1, 2)
    picture = next((folder / 'textures').glob('*diff*'))
    light = np.asarray(Image.open(picture).convert('L').resize((1024, 1024), Image.LANCZOS), float) / 255
    tone = light[((1 - at[:, 1]) * 1024).astype(int) % 1024, (at[:, 0] * 1024).astype(int) % 1024] ** 2.2
    return points, out.reshape(-1, 3), tone / tone.mean()


def without_boulders(points, faces, tone):
    """Keeps only the largest piece of a scan. Loose boulders would float above a slope."""
    label = np.arange(len(points))
    while True:
        low = label[faces].min(1)
        after = label.copy()
        for k in range(3):
            np.minimum.at(after, faces[:, k], low)
        after = after[after]
        if (after == label).all():
            break
        label = after
    main = np.bincount(label).argmax()
    faces = faces[label[faces[:, 0]] == main]
    used, compact = np.unique(faces, return_inverse=True)
    return points[used], compact.reshape(-1, 3), tone[used]


def rooted(points, faces, tone, depth=4.0):
    """Extends the ragged lower edge of a scan straight down into the ground."""
    edges = faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    known = {(a, b) for a, b in edges}
    ends = np.array([(a, b) for a, b in edges if (b, a) not in known])
    # An edge is a lower one if its triangle lies above it.
    third = {(faces[k, i], faces[k, (i + 1) % 3]): faces[k, (i + 2) % 3] for k in range(len(faces)) for i in range(3)}
    above = points[[third[a, b] for a, b in ends], 2] - points[ends][:, :, 2].mean(1)
    level = points[ends][:, :, 2].mean(1) - points[:, 2].min()
    ends = ends[(above > 0) & (level < 0.45 * np.ptp(points[:, 2]))]
    used, compact = np.unique(ends, return_inverse=True)
    a, b = ends.T
    below = compact.reshape(-1, 2) + len(points)
    faces = np.concatenate([faces, np.stack([b, a, below[:, 0]], 1), np.stack([b, below[:, 0], below[:, 1]], 1)])
    return np.concatenate([points, points[used] - (0, 0, depth)]), faces, np.concatenate([tone, tone[used] * 0.8])


def shore_line(level, grid):
    """Where the land first reaches a height, seen from the lake, as points evenly spaced along that line."""
    y = np.array([Y[np.argmax(column > level)] - 2 * (column[np.argmax(column > level)] - level) / max(np.diff(column[max(np.argmax(column > level) - 1, 0):][:2])[0], 0.05) for column in grid.T])
    y = np.convolve(np.pad(y, 9, 'edge'), np.hanning(19) / np.hanning(19).sum(), 'valid')
    line = np.stack([X, y], 1)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    even = np.arange(0, along[-1], 2.0)
    return np.stack([np.interp(even, along, line[:, k]) for k in range(2)], 1), even


def bent(points, line, along, start, size, low, flip):
    """Bends a scan along a line on the land, with its front facing downhill."""
    s = start + points[:, 0] * size * (-1 if flip else 1)
    at = np.stack([np.interp(s, along, line[:, k]) for k in range(2)], 1)
    ahead = np.stack([np.interp(s + 5, along, line[:, k]) - np.interp(s - 5, along, line[:, k]) for k in range(2)], 1)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    out = at + np.stack([-ahead[:, 1], ahead[:, 0]], 1) * points[:, 1:2] * size
    return np.concatenate([out, low + points[:, 2:] * size], 1)


def normals_of(points, faces):
    out = np.zeros_like(points)
    a, b, c = (points[faces[:, k]] for k in range(3))
    across = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(out, faces[:, k], across)
    return unit(out)


def thinned(points, faces, count):
    """Reduces the land to `count` triangles, more of them where the flight passes close. That part is stretched during the reduction, so that its details weigh more."""
    import bpy

    xs = np.arange(-420, 720, 2.0)
    share = 0.25 + 0.75 * nearness(xs)
    wide = np.concatenate([[0], np.cumsum((share[1:] + share[:-1]))])
    size = np.interp(points[:, 0], xs, share)
    points = np.stack([np.interp(points[:, 0], xs, wide), points[:, 1] * size, points[:, 2] * size], 1)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = bpy.data.meshes.new('land')
    data.from_pydata(points.tolist(), [], faces.tolist())
    thing = bpy.data.objects.new('land', data)
    bpy.context.scene.collection.objects.link(thing)
    less = thing.modifiers.new('less', 'DECIMATE')
    less.ratio = count / len(faces)
    result = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    result.calc_loop_triangles()
    corners = np.empty(len(result.vertices) * 3)
    result.vertices.foreach_get('co', corners)
    out = np.empty(len(result.loop_triangles) * 3, int)
    result.loop_triangles.foreach_get('vertices', out)
    corners = corners.reshape(-1, 3)
    x = np.interp(corners[:, 0], wide, xs)
    size = np.interp(x, xs, share)
    return np.stack([x, corners[:, 1] / size, corners[:, 2] / size], 1), out.reshape(-1, 3)


def nearness(x):
    """1 where the flight passes close, falling towards the flanks, which are only seen from the lake."""
    return np.exp(-np.maximum(np.abs(x + 4) - 60, 0) / 90)


def work_out(data, sources):
    """Every piece of the land in two versions: a fine one for baking the light and a coarse one for drawing."""
    luck = np.random.default_rng(11)
    x, y = np.meshgrid(X, Y)
    p = np.stack([x, y, np.zeros_like(x)], -1)
    land = sampled(data['land'], data['x'], data['y'], x, y)
    even = blurred(land, 6)
    ground = np.min([beside(x, y, a, b) for a, b in OUTWORKS], 0)
    height = land.copy()
    scans = {name: scanned(sources, name, 130000) for name in SCANS}
    pieces = []
    for level, below, above, name, begin, end, gaps in LINES:
        line, along = shore_line(level, even)
        points, faces, tone = scans[name] if level < 5 else without_boulders(*scans[name])
        _, wall, tall, shared = SCANS[name]
        low, high = points[:, 0].min(), points[:, 0].max()
        stretch = [(begin, gaps[0][0]), *((a[1], b[0]) for a, b in zip(gaps, gaps[1:])), (gaps[-1][1], end)]
        for first, last in stretch:
            s, stop = (np.interp(at, line[:, 0], along) for at in (first, last))
            while s < stop:
                size = (below + above) / tall * luck.uniform(0.9, 1.15)
                flip = luck.random() < 0.5
                middle = s + (high if flip else -low) * size
                own = bent(points - (0, wall, 0), line, along, middle, size, level - below - 0.4 * size, flip)
                near = float(nearness(own[:, 0]).max())
                pieces.append({'points': own, 'faces': faces[:, ::-1] if flip else faces, 'tone': tone, 'count': int(300 + 1900 * near), 'kind': name, 'ashore': level > 5})
                s += (high - low - shared * luck.uniform(0.8, 1.6)) * size
        # Behind a cliff the land is as high as its top, in front of it as low as its foot.
        covered = np.zeros_like(x)
        for first, last in stretch:
            covered = np.maximum(covered, smooth(first - 4, first + 14, x) * (1 - smooth(last - 14, last + 4, x)))
        front = np.interp(x, line[:, 0], line[:, 1])
        behind = y - front
        up = np.maximum(height, level + above * 0.92) * (behind > 3) + np.minimum(height, level - below * 0.75) * (behind <= 3)
        reach = np.where(behind > 0, 1 - smooth(2 * above, 5 * above, behind), 1 - smooth(1.2 * below, 4 * below, -behind))
        keep = smooth(4, 16, ground)
        height = height + (up - height) * reach * covered * keep
    # Under a cliff the ground lies just below it, or it would show in front of the wall.
    under, top = np.full(x.shape, np.inf), np.full(x.shape, -np.inf)
    for piece in pieces:
        i, j = (np.round((piece['points'][:, k] - axis[0]) / 2).astype(int) for k, axis in enumerate((X, Y)))
        inside = (i >= 0) & (i < len(X)) & (j >= 0) & (j < len(Y))
        np.minimum.at(under, (j[inside], i[inside]), piece['points'][inside, 2])
        np.maximum.at(top, (j[inside], i[inside]), piece['points'][inside, 2])
    # Behind a cliff the ground continues from its upper edge, in front of it the ground reaches up to its foot.
    height = np.minimum(eased(height, 1.2), eased(np.where(np.isfinite(top), top + 0.4, np.inf), 0.75))
    height = np.maximum(height, -eased(np.where(np.isfinite(under) & (under > 3), -under - 0.8, np.inf), 0.95))
    # Smooth the ground between the scans, or their edges would show as folds on the slope.
    even = blurred(np.where(np.isfinite(under), np.minimum(height, top), height), 2)
    height = np.where(np.isfinite(under), height, even)
    height = np.minimum(height, under - 1.2)
    landing = np.hypot(x - LANDING[0], (y - LANDING[1] - 6) * 1.4)
    height = np.where((landing < 40) & (land > -3), height + (np.minimum(height, 1.4 + 0.10 * landing) - height) * (1 - smooth(13, 36, landing)), height)
    height = height + (5.0 * (cloud(p, 26, 31, 4) - 0.5) + 2.4 * (cloud(p, 7, 33, 2) - 0.5)) * smooth(0.5, 6, height) * smooth(0, 10, ground) * np.isinf(under)
    stand = np.maximum(height, np.where(np.isfinite(top), top, -99))
    trees = planted(data, stand, ground, luck)
    points = np.stack([x, y, height], -1).reshape(-1, 3)
    n = len(X)
    first = (np.arange((len(Y) - 1) * n).reshape(-1, n)[:, :-1]).ravel()
    faces = np.concatenate([np.stack([first, first + 1, first + n + 1], 1), np.stack([first, first + n + 1, first + n], 1)])
    faces = faces[(points[faces][:, :, 2] > -4).any(1)]
    used, compact = np.unique(faces, return_inverse=True)
    points, faces = points[used], compact.reshape(-1, 3)
    pieces.append({'points': points, 'faces': faces, 'tone': np.full(len(points), 0.62), 'count': 15000, 'kind': 'ground', 'ashore': False})
    for piece in pieces:
        if piece['ashore']:
            piece['points'], piece['faces'], piece['tone'] = rooted(piece['points'], piece['faces'], piece['tone'])
        piece['low'], piece['low faces'] = thinned(piece['points'], piece['faces'], piece['count'])
    return pieces, stand, trees


def planted(data, stand, ground, luck):
    """Trees on everything that is not too steep, those of the picture first: position in its metres, height, index of the tree picture, mirrored or not."""
    slope = np.hypot(*np.gradient(blurred(stand, 1), 2.0))
    known = data['trees']
    spots = np.stack([known[:, 0] / SCALE, -known[:, 2] / SCALE, known[:, 3] / SCALE], 1)
    more = np.stack([luck.uniform(-190, 480, 9000), luck.uniform(390, 566, 9000), luck.uniform(7, 13, 9000)], 1)
    spots = np.concatenate([spots, more])
    x, y, size = spots.T
    i, j = np.clip(((x - X[0]) / 2).round().astype(int), 0, len(X) - 1), np.clip(((y - Y[0]) / 2).round().astype(int), 0, len(Y) - 1)
    height = sampled(stand, X, Y, x, y)
    wood = cloud(np.stack([x, y, 0 * x], 1), 44, 41, 3)
    # Above the landing, where the flight passes close, they grow in groups between the rocks.
    wood += 0.35 * np.exp(-((x + 2) / 42) ** 2 - ((y - 430) / 20) ** 2) * smooth(0.40, 0.56, cloud(np.stack([x, y, 0 * x], 1), 13, 47, 2))
    # Without these the slope below the middle cliff would be bare and smooth.
    middle = np.exp(-((x + 14) / 26) ** 2 - ((y - 442) / 13) ** 2)
    wood += 0.16 * middle
    # Only a few on steep slopes, so that the rock shows between them.
    fits = (slope[j, i] < np.where(cloud(np.stack([x, y, 0 * x], 1), 17, 43, 2) > 0.47 - 0.12 * middle, 1.7 + 0.8 * middle, 0.85)) & (height > 3.0) & (y < 640) & (x > -330) & (x < 620)
    fits &= wood > np.where(np.arange(len(spots)) < len(known), 0.33, 0.44)
    fits &= np.hypot(x - LANDING[0], (y - LANDING[1] - 4) * 1.2) > 30
    # Keep the view of the castle and the walls below it clear.
    fits &= (((x - 38) / 128) ** 2 + ((y - 616) / 70) ** 2 > 1) & (ground[j, i] > 5)
    taken, kept = {}, []
    for k in np.flatnonzero(fits):
        cell = int(x[k] // 9), int(y[k] // 9)
        near = [other for a in (-1, 0, 1) for b in (-1, 0, 1) for other in taken.get((cell[0] + a, cell[1] + b), ())]
        if all(math.hypot(x[k] - x[o], y[k] - y[o]) > 0.19 * (size[k] + size[o]) for o in near):
            taken.setdefault(cell, []).append(k)
            kept.append(k)
    kept = np.array(kept)
    # Pines stand alone and on the edges.
    alone = wood[kept] < 0.46
    look = np.where(luck.random(len(kept)) < np.where(alone, 0.4, 0.05), 3, luck.integers(0, 3, len(kept)))
    tall = size[kept] * luck.uniform(0.95, 1.35, len(kept)) * np.where(look == 3, 1.15, 1.0)
    return np.stack([x[kept], y[kept], height[kept] - 0.05 * tall, tall, look, luck.integers(0, 2, len(kept))], 1)


def load(data, cache, sources):
    """Computing the land takes a while, so the result is cached."""
    path = Path(cache) / 'land.npz'
    if not path.exists():
        pieces, stand, trees = work_out(data, sources)
        np.savez(path, stand=stand, trees=trees, **{f'{k} {name}': np.asarray(value) for k, piece in enumerate(pieces) for name, value in piece.items()})
    kept = np.load(path)
    count = max(int(name.split()[0]) for name in kept.files if name[0].isdigit()) + 1
    return [{name: kept[f'{k} {name}'] for name in ('points', 'faces', 'tone', 'low', 'low faces', 'kind')} for k in range(count)], kept['stand'], kept['trees']


def scene(points):
    return lean(place(*points.T))


def build(m, pieces, trees):
    """Adds the trees, and gives every piece of the land its place in the light picture, projected from the front."""
    # Position of the foot, height, index of the tree picture, mirrored or not.
    m.trees = np.concatenate([scene(trees[:, :3]), trees[:, 3:4] * SCALE, trees[:, 4:]], 1)
    m.pieces = []
    for number, piece in enumerate(pieces):
        points, fine = scene(piece['low']), scene(piece['points'])
        faces, fine_faces = piece['low faces'], piece['faces']
        # From this direction hardly any part hides another.
        normals = normals_of(points, faces)
        towards = np.array((0.0, 0.72, 0.69)) if piece['kind'] == 'ground' else unit(normals.mean(0) * (1, 0, 1)) * 0.86 + (0, 0.5, 0)
        right = unit(np.cross((0, 1, 0), towards))
        basis = np.stack([right, unit(np.cross(towards, right))])
        flat = points @ basis.T
        cells = np.floor(flat[faces].mean(1) / (15 if piece['kind'] == 'ground' else 22)).astype(int)
        for cell in np.unique(cells, axis=0):
            own = faces[(cells == cell).all(1)]
            used, compact = np.unique(own, return_inverse=True)
            patch = Patch(points[used], compact.reshape(-1, 3), normals[used], flat[used], flat[used], 'rock', 'land', 1.0, 1.0)
            patch.piece = number
            m.patches.append(patch)
        flat = fine @ basis.T
        m.pieces.append({'points': fine, 'faces': fine_faces, 'normals': normals_of(fine, fine_faces), 'flat': flat, 'low flat': flat[fine_faces].min(1), 'high flat': flat[fine_faces].max(1), 'tone': piece['tone']})
