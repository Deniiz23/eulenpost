"""Builds the cup: sculpts dragon and mount, makes a light model of both and bakes the details into its textures.

Usage: build.py OUTPUT.glb

One sixth of the cup is modelled: half a dragon and the silver from its middle to the middle of the next side. The file
repeats it, turned and mirrored. Only the tails, which wind around the stem, are whole.
"""
import heapq
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import bpy  # first: it brings the other two
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from clay import skin, smooth, unit
from dragon import BODY, EYE, HEAD, bones, dragon, membrane, membrane_relief
from mount import RIM, STEM, TAN, bowl, mount

HEIGHT = 1.7
TEXTURE = 1024
# Triangles left of each part, most of them for the head.
BUDGET = dict(half=5200, tail=1500, mount=2900)
# Squares in the skin between two fingers of a wing, across and along.
SKIN = (5, 6)
# In Blender the viewer stands at -y. The dragons sit left and right of the side that faces the viewer, and behind it.
TURNS = (90, -30, 210)
CUT = np.array(BODY[-1][:3]) + (0.030, 0, 0.018)
CUT_NORMAL = unit(np.subtract(BODY[-1][:3], BODY[-2][:3]))
# From z up, as in Blender, to y up, as in the file.
UPRIGHT = np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def add(name, points, faces):
    mesh = bpy.data.meshes.new(name)
    faces = np.asarray(faces, np.int32)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set('co', np.asarray(points, np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index', faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start', np.arange(len(faces)) * faces.shape[1])
    mesh.update(calc_edges=True)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def arrays(thing):
    """Points and triangles."""
    mesh = thing.data
    mesh.calc_loop_triangles()
    points, faces = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.vertices.foreach_get('co', points)
    mesh.loop_triangles.foreach_get('vertices', faces)
    return points.reshape(-1, 3), faces.reshape(-1, 3)


def cut(thing, *planes):
    """Keeps what lies in front of all planes (place, normal)."""
    b = bmesh.new()
    b.from_mesh(thing.data)
    for place, normal in planes:
        bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], plane_co=place, plane_no=normal, clear_inner=True, dist=1e-5)
    b.to_mesh(thing.data)
    b.free()


def thin(thing, triangles, weight=None):
    bpy.context.view_layer.objects.active = thing
    points, faces = arrays(thing)
    modifier = thing.modifiers.new('thin', 'DECIMATE')
    modifier.ratio = triangles / len(faces)
    modifier.use_collapse_triangulate = True
    if weight is not None:
        group = thing.vertex_groups.new(name='keep')
        for level in np.unique(np.round(weight(points), 1)):
            group.add(np.flatnonzero(np.round(weight(points), 1) == level).tolist(), float(level), 'REPLACE')
        modifier.vertex_group, modifier.invert_vertex_group, modifier.vertex_group_factor = 'keep', True, 0.06
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def turned(points, degrees, mirrored=False):
    a = math.radians(degrees)
    p = points * (1, -1, 1) if mirrored else points
    return p @ np.array(((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))


def tree(meshes):
    points, faces, count = [], [], 0
    for p, f in meshes:
        points.append(p)
        faces.append(f + count)
        count += len(p)
    return BVHTree.FromPolygons(np.vstack(points).tolist(), np.vstack(faces).tolist(), all_triangles=True)


def drop_hidden(thing, around):
    """Deletes what cannot be seen from outside at any angle."""
    points, faces = arrays(thing)
    corners = points[faces]
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    views = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for e in np.radians((-22, 0, 22, 45, 70)) for a in np.linspace(0, math.tau, 20, endpoint=False) + e]
    seen = np.zeros(len(points), bool)
    for face, middle, n in zip(faces, corners.mean(1), normal):
        start = Vector(middle + n * 0.0006)
        if any(v.dot(n) > 0 and around.ray_cast(start, v)[0] is None for v in views):
            seen[face] = True
    b = bmesh.new()
    b.from_mesh(thing.data)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not seen[v.index]], context='VERTS')
    b.to_mesh(thing.data)
    b.free()


def crystal():
    """Bowl with a lid, and stem. Flat sides with normals of their own."""
    points, normals, faces = [], [], []

    def sides(line):
        slope = np.gradient([a for a, _ in line], [z for _, z in line])
        for k in range(6):
            t = math.radians(60 * k)
            out, along = np.array((math.cos(t), math.sin(t), 0)), np.array((-math.sin(t), math.cos(t), 0))
            first = len(points)
            for (a, z), rise in zip(line, slope):
                for s in (-1, 1):
                    points.append(out * a + along * a * TAN * s + (0, 0, z))
                    normals.append(unit(out - (0, 0, rise)))
            faces.extend(face for i in range(first, len(points) - 2, 2) for face in ((i, i + 1, i + 3), (i, i + 3, i + 2)))

    top = RIM + 0.030
    sides([(float(bowl(z)), z) for z in np.linspace(0.835, top, 12)])
    sides(STEM)
    first = len(points)
    a = float(bowl(top)) / math.cos(math.pi / 6)
    points.extend((a * math.cos(t), a * math.sin(t), top) for t in np.radians(np.arange(30, 390, 60)))
    normals.extend([(0, 0, 1)] * 6)
    faces.extend((first, first + i, first + i + 1) for i in range(1, 5))
    return np.array(points), np.array(normals), np.array(faces)


def plinth():
    """Steps of stone. The colour of a corner is the light that reaches it."""
    steps = [(0.4060, 0.0, 0.3), (0.4120, 0.006, 1), (0.4120, 0.068, 1), (0.4050, 0.075, 1), (0.3800, 0.0755, 0.3), (0.3800, 0.116, 1), (0.3735, 0.1225, 1), (0.3520, 0.123, 0.3), (0.3520, 0.154, 1), (0.3460, 0.160, 1), (0.3250, 0.1605, 0.2)]
    points, normals, light, faces = [], [], [], []
    for (a, z, bright), (b, up, brighter) in zip(steps, steps[1:]):
        n = unit((up - z, 0, a - b))
        for k in range(6):
            t = math.radians(60 * k)
            out, along = np.array((math.cos(t), math.sin(t), 0)), np.array((-math.sin(t), math.cos(t), 0))
            first = len(points)
            for reach, height, level in ((a, z, bright), (b, up, brighter)):
                for s in (-1, 0, 1):
                    points.append(out * reach + along * reach * TAN * s + (0, 0, height))
                    normals.append(out * n[0] + (0, 0, n[2]))
                    light.append(level)
            faces.extend(face for i in (first, first + 1) for face in ((i, i + 1, i + 4), (i, i + 4, i + 3)))
    return np.array(points), np.array(normals), np.array(light), np.array(faces)


def light_model():
    """The parts of one sixth and one tail, thin enough for a phone."""
    voxel = 0.0017
    figure = dragon(False)
    bones(figure)
    whole = add('half', *skin(figure, voxel, lambda low, high: high[1] > -0.004 or low[0] < 0.27 and low[2] < 0.86))
    tail = bpy.data.objects.new('tail', whole.data.copy())
    bpy.context.scene.collection.objects.link(tail)
    cut(whole, ((0, 0, 0), (0, 1, 0)), (CUT, -CUT_NORMAL))
    cut(tail, (CUT - CUT_NORMAL * 0.003, CUT_NORMAL), ((0, 0, 0.93), (0, 0, -1)))
    silver = add('mount', *skin(mount(False), voxel, lambda low, high: high[1] > -0.004 and high[1] > low[0] * -0.6 and low[1] < high[0] * 1.75 + 0.01))
    sixty = math.radians(60)
    cut(silver, ((0, 0, 0), (0, 1, 0)), ((0, 0, 0), (math.sin(sixty), -math.cos(sixty), 0)))
    parts = dict(half=whole, tail=tail, mount=silver)
    for thing in parts.values():
        thin(thing, 60000 if thing is not tail else 20000)
    around = [(turned(p, turn, mirrored), f[:, ::-1] if mirrored else f) for name in ('half', 'mount') for p, f in [arrays(parts[name])] for turn in (0, 120, 240) for mirrored in (False, True)]
    around += [(turned(p, turn), f) for p, f in [arrays(tail)] for turn in (0, 120, 240)]
    glass, stone = crystal(), plinth()
    floor = np.array([(x, y, 0) for x in (-2, 2) for y in (-2, 2)]), np.array([(0, 1, 2), (1, 3, 2)])
    around += [(glass[0], glass[2]), (stone[0], stone[3]), floor]
    around = tree(around)
    origin = np.array(HEAD['origin'])
    weights = dict(half=lambda p: np.where(np.linalg.norm(p - origin + (0.09, 0, 0.02), axis=1) < 0.17, 0.9, 0.1), tail=None, mount=None)
    for name, thing in parts.items():
        drop_hidden(thing, around)
        thin(thing, BUDGET[name], weights[name])
        if name != 'tail':
            # Points on the mirror plane stay exactly on it, so that no gap opens.
            points, _ = arrays(thing)
            points[np.abs(points[:, 1]) < 0.0006, 1] = 0
            thing.data.vertices.foreach_set('co', points.ravel())
    return parts, glass, stone


def charts(points, faces, angle):
    """Cuts a mesh into few pieces that can be seen from one side each: merges neighbours, the cheapest pair first."""
    corners = points[faces]
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    area = np.linalg.norm(normal, axis=1)
    facing = normal / np.maximum(area, 1e-14)[:, None]
    edges = np.sort(np.stack([faces, np.roll(faces, -1, 1)], -1).reshape(-1, 2), 1)
    order = np.lexsort(edges.T)
    same = np.flatnonzero((edges[order][1:] == edges[order][:-1]).all(1))
    members, total, around = [[i] for i in range(len(faces))], list(normal), [set() for _ in faces]
    size, version, heap = area.tolist(), [0] * len(faces), []

    def offer(a, b):
        together = total[a] + total[b]
        length = float(np.linalg.norm(together))
        spread = size[a] + size[b] - length
        heapq.heappush(heap, (spread - (size[a] - np.linalg.norm(total[a])) - (size[b] - np.linalg.norm(total[b])), a, b, version[a], version[b]))

    for i in same:
        a, b = order[i] // 3, order[i + 1] // 3
        if a != b and b not in around[a]:
            around[a].add(b)
            around[b].add(a)
            offer(a, b)
    limit = math.cos(angle)
    while heap:
        _, a, b, at_a, at_b = heapq.heappop(heap)
        if members[a] is None or members[b] is None or version[a] != at_a or version[b] != at_b:
            continue
        axis = total[a] + total[b]
        axis = axis / max(float(np.linalg.norm(axis)), 1e-14)
        if (facing[members[a] + members[b]] @ axis).min() < limit:
            continue
        members[a] += members[b]
        total[a], size[a], members[b] = total[a] + total[b], size[a] + size[b], None
        version[a] += 1
        around[a] = (around[a] | around[b]) - {a, b}
        for c in around[a]:
            around[c].discard(b)
            around[c].add(a)
            offer(a, c)
    for piece, axis in zip(members, total):
        if piece is None:
            continue
        axis = unit(axis if np.linalg.norm(axis) > 1e-12 else (0, 0, 1))
        across = unit(np.cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0)))
        flat = corners[piece] @ np.stack([across, np.cross(axis, across)], 1)
        # A piece that would overlap itself in this view is cut into smaller ones.
        if angle > 0.3 and overlaps(flat):
            for inner, place in charts(points, faces[piece], angle * 0.75):
                yield [piece[i] for i in inner], place
        else:
            yield piece, flat


def overlaps(flat):
    grid = (flat - flat.reshape(-1, 2).min(0)) * 1200
    taken = np.zeros(np.ceil(grid.reshape(-1, 2).max(0)).astype(int)[::-1] + 1, np.int8)
    for a, b, c in grid:
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if area < 0.5:
            continue
        low, high = np.floor(np.min((a, b, c), 0)).astype(int), np.ceil(np.max((a, b, c), 0)).astype(int)
        x, y = np.meshgrid(np.arange(low[0], high[0] + 1), np.arange(low[1], high[1] + 1))
        depth = np.min([((r[0] - q[0]) * (y - q[1]) - (r[1] - q[1]) * (x - q[0])) / max(np.linalg.norm(r - q), 1e-6) for q, r in ((a, b), (b, c), (c, a))], 0)
        taken[low[1]:high[1] + 1, low[0]:high[0] + 1] += depth > 0.3
    return (taken > 1).sum() > 3


def unwrap(parts, skins):
    """Puts everything into one mesh and one picture. Returns points, faces, the place of each corner in the picture, and the part of each face."""
    points, faces, owner, uv, count, random = [], [], [], [], 0, np.random.default_rng(3)
    for index, (p, f) in enumerate([arrays(parts[name]) for name in ('half', 'mount', 'tail')]):
        place = np.zeros((len(f), 3, 2))
        for piece, flat in charts(p, f, math.radians(80)):
            # The head gets more of the picture than the rest.
            near = np.linalg.norm(p[f[piece]].mean((0, 1)) - np.array(HEAD['origin']) + (0.09, 0, 0.02)) < 0.17
            place[piece] = flat * (1.3 if index == 0 and near else 1) + len(uv) * 5 + random.random(2) * 3
        points.append(p)
        faces.append(f + count)
        owner.append(np.full(len(f), index))
        uv.append(place)
        count += len(p)
    for p, f, flat in skins:
        points.append(p)
        faces.append(f + count)
        owner.append(np.full(len(f), 3))
        uv.append(flat[f] * 0.75)
        count += len(p)
    points, faces, owner, uv = np.vstack(points), np.vstack(faces), np.concatenate(owner), np.float32(np.vstack(uv))
    for thing in parts.values():
        bpy.data.objects.remove(thing)
    thing = add('atlas', points, faces)
    thing.data.uv_layers.new(name='place').data.foreach_set('uv', uv.ravel())
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=2.5 / TEXTURE, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(faces) * 6, np.float32)
    thing.data.uv_layers.active.data.foreach_get('uv', uv)
    return thing, points, faces, uv.reshape(-1, 3, 2), owner


def raster(uv, size):
    """The triangle under each texel, and where in it."""
    owner, inside = np.full((size, size), -1, np.int32), np.full((size, size), -9.0, np.float32)
    share = np.zeros((size, size, 3), np.float32)
    for index, corner in enumerate(uv * size - 0.5):
        (x0, y0), (x1, y1) = np.floor(corner.min(0)).astype(int) - 1, np.ceil(corner.max(0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        a, b, c = corner
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        weight = np.stack([((q[0] - x) * (r[1] - y) - (q[1] - y) * (r[0] - x)) / area for q, r in ((b, c), (c, a), (a, b))], -1)
        # Distance to the nearest edge in texels, so the borders of islands are covered as well.
        depth = (weight * abs(area) / np.array([np.linalg.norm(c - b), np.linalg.norm(a - c), np.linalg.norm(b - a)]).clip(1e-6)).min(-1)
        depth = np.minimum(depth, 0)
        better = (depth > -1.3) & (depth > inside[y0:y1 + 1, x0:x1 + 1])
        inside[y0:y1 + 1, x0:x1 + 1][better] = depth[better]
        owner[y0:y1 + 1, x0:x1 + 1][better] = index
        share[y0:y1 + 1, x0:x1 + 1][better] = weight[better]
    return owner, share


def shapes(clay, p, n):
    """Moves points of the light model onto the sculpture. Returns the place, its normal, and how much it bends (edges > 0 > furrows)."""
    start = p
    for _ in range(7):
        p = p - n * np.clip(clay(p), -0.002, 0.002)[:, None]
    p = np.where((np.linalg.norm(p - start, axis=1) < 0.009)[:, None], p, start)
    axes = np.eye(3, dtype=np.float32)
    normal = np.stack([clay(p + e * 0.0007) - clay(p - e * 0.0007) for e in axes], 1)
    bend = sum(clay(p + e * 0.003) + clay(p - e * 0.003) for e in axes) / 0.018 - clay(p) / 0.003
    return p, normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9), bend


def bake_shapes(points, faces, uv, owner):
    which, share = raster(uv, TEXTURE)
    texels = np.argwhere(which >= 0)
    face, weight = which[which >= 0], share[which >= 0]
    corners = points[faces]
    flat = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    smooth_normals = np.zeros_like(points)
    for k in range(3):
        np.add.at(smooth_normals, faces[:, k], flat)
    smooth_normals = unit(np.where(np.linalg.norm(smooth_normals, axis=1, keepdims=True) > 1e-14, smooth_normals, (0, 0, 1)))
    place = np.float32((corners[face] * weight[..., None]).sum(1))
    facing = np.float32(unit((smooth_normals[faces[face]] * weight[..., None]).sum(1)))
    normal, bend = facing.copy(), np.zeros(len(place), np.float32)
    figure = dragon(True)
    bones(figure)
    clays = {0: figure, 1: mount(True), 2: figure}
    jobs = []
    for part, clay in clays.items():
        mine = np.flatnonzero(owner[face] == part)
        # Neighbours in space share a job, then most shapes can be skipped.
        cell = np.floor(place[mine] / 0.03).astype(np.int64)
        mine = mine[np.lexsort(cell.T)]
        cell = np.floor(place[mine] / 0.03).astype(np.int64)
        starts = np.flatnonzero(np.any(np.diff(cell, axis=0, prepend=cell[:1] - 1), axis=1))
        jobs.extend((clay, group) for group in np.split(mine, starts[1:]))

    def work(job):
        clay, group = job
        place[group], normal[group], bend[group] = shapes(clay, place[group], facing[group])

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, jobs))
    # The skin of the wings is a sheet, not clay: its veins come from a finer sheet.
    fine = 128
    u, t = np.meshgrid(*[np.linspace(0, 1, fine + 1)] * 2, indexing='ij')
    first, each = np.flatnonzero(owner == 3)[0], SKIN[0] * SKIN[1] * 2

    def across_sheet(sheet):
        normal = np.cross(np.gradient(sheet, axis=0), np.gradient(sheet, axis=1))
        # At the wrist all fingers start in one point.
        normal[:, 0] = normal[:, 1]
        return unit(normal)

    for index, panel in enumerate(membrane(fine, fine)):
        mine = np.flatnonzero((face >= first + index * each) & (face < first + (index + 1) * each))
        relief = membrane_relief(index, u, t)
        sheet = across_sheet(panel + across_sheet(panel) * relief[..., None])
        across, along = np.divmod(faces[face[mine]] - faces[first + index * each].min(), SKIN[1] + 1)
        at = [np.clip(np.rint((side * weight[mine]).sum(1) / n * fine).astype(int), 0, fine) for side, n in ((across, SKIN[0]), (along, SKIN[1]))]
        normal[mine], bend[mine] = sheet[tuple(at)], ((relief - 0.0004) * 90)[tuple(at)]
    return texels, face, place, normal, bend


def bake_shade(thing, points, faces, owner, glass, stone):
    """Ambient occlusion with the whole cup in the way, as a picture as wide as the texture."""
    turning = np.isin(owner, (0, 1, 3))
    for turn in (0, 120, 240):
        for mirrored in (False, True):
            if turn or mirrored:
                f = faces[turning]
                add('shade', turned(points, turn, mirrored), f[:, ::-1] if mirrored else f)
        if turn:
            add('shade', turned(points, turn), faces[owner == 2])
    add('shade', glass[0], glass[2])
    add('shade', stone[0], stone[3])
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    preferences = bpy.context.preferences.addons['cycles'].preferences
    preferences.compute_device_type = 'METAL'
    preferences.get_devices()
    for device in preferences.devices:
        device.use = True
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 256
    world = scene.world = bpy.data.worlds.new('hall')
    world.light_settings.distance = 0.35
    picture = bpy.data.images.new('shade', TEXTURE, TEXTURE, float_buffer=True)
    material = bpy.data.materials.new('atlas')
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = picture
    material.node_tree.nodes.active = node
    thing.data.materials.append(material)
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.bake(type='AO', margin=4, margin_type='EXTEND')
    values = np.empty(TEXTURE * TEXTURE * 4, np.float32)
    picture.pixels.foreach_get(values)
    return values.reshape(TEXTURE, TEXTURE, 4)[..., 0]


def spread(picture, known):
    """Fills the gaps between the islands from their borders, so nothing dark bleeds in when the texture shrinks."""
    levels = [(picture * known[..., None], known.astype(np.float32))]
    while levels[-1][1].shape[0] > 1:
        colour, weight = levels[-1]
        n = weight.shape[0] // 2
        colour = colour.reshape(n, 2, n, 2, -1).sum((1, 3))
        weight = weight.reshape(n, 2, n, 2).sum((1, 3))
        levels.append((colour / np.maximum(weight, 1)[..., None], np.minimum(weight, 1)))
    result = levels[-1][0]
    for colour, weight in levels[-2::-1]:
        result = result.repeat(2, 0).repeat(2, 1)
        result = np.where(weight[..., None] > 0, colour / np.maximum(weight, 1e-6)[..., None], result)
    return result


def webp(picture, quality):
    from PIL import Image

    with tempfile.TemporaryDirectory() as folder:
        source, target = os.path.join(folder, 'a.png'), os.path.join(folder, 'a.webp')
        # Pictures in the file start at the top, as the coordinates do.
        Image.fromarray(np.uint8(np.clip(picture, 0, 1) * 255 + 0.5)).save(source)
        subprocess.run(['cwebp', '-quiet', '-m', '6', '-sharp_yuv', '-q', str(quality), source, '-o', target], check=True)
        with open(target, 'rb') as file:
            return file.read()


class File:
    """A GLB with small numbers: places as 16 bits, normals as 8 bits."""

    # Places count from half the height, as shares of this length.
    REACH = 0.9

    def __init__(self):
        needs = ['KHR_mesh_quantization', 'EXT_texture_webp']
        self.data = b''
        self.json = dict(asset=dict(version='2.0'), extensionsUsed=needs, extensionsRequired=needs, scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name='cup', children=[])], samplers=[dict(magFilter=9729, minFilter=9987)])
        self.json |= {kind: [] for kind in ('meshes', 'materials', 'textures', 'images', 'accessors', 'bufferViews')}

    def view(self, data, **more):
        self.data += b'\0' * (-len(self.data) % 4)
        self.json['bufferViews'].append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(data), **more))
        self.data += data
        return len(self.json['bufferViews']) - 1

    def accessor(self, rows, view, **more):
        code = {np.int8: 5120, np.uint8: 5121, np.int16: 5122, np.uint16: 5123}[rows.dtype.type]
        shape = {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3'}[rows.shape[1]]
        self.json['accessors'].append(dict(bufferView=view, componentType=code, count=len(rows), type=shape, min=rows.min(0).tolist(), max=rows.max(0).tolist(), **more))
        return len(self.json['accessors']) - 1

    def shares(self, values, kind):
        """Numbers between -1 and 1, a row for each point. Rows start on a multiple of four bytes."""
        rows = np.rint(values * np.iinfo(kind).max).astype(kind)
        padded = np.pad(rows, ((0, 0), (0, -rows.shape[1] * rows.itemsize % 4 // rows.itemsize)))
        return self.accessor(rows, self.view(padded.tobytes(), target=34962, byteStride=padded.shape[1] * rows.itemsize), normalized=True)

    def picture(self, data):
        self.json['images'].append(dict(mimeType='image/webp', bufferView=self.view(data)))
        self.json['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(self.json['images']) - 1))))
        return len(self.json['textures']) - 1

    def part(self, points, faces, material, uv=None, normals=None, light=None):
        attributes = dict(POSITION=self.shares((points @ UPRIGHT - (0, HEIGHT / 2, 0)) / self.REACH, np.int16))
        if uv is not None:
            attributes['TEXCOORD_0'] = self.shares(uv, np.uint16)
        if normals is not None:
            attributes['NORMAL'] = self.shares(normals @ UPRIGHT, np.int8)
        if light is not None:
            attributes['COLOR_0'] = self.shares(np.repeat(light[:, None], 3, 1), np.uint8)
        order = faces.reshape(-1, 1).astype(np.uint16)
        return dict(attributes=attributes, indices=self.accessor(order, self.view(order.tobytes(), target=34963)), material=material)

    def node(self, mesh, turn=0, mirrored=False):
        half = math.radians(turn) / 2
        self.json['nodes'].append(dict(mesh=mesh, translation=[0, HEIGHT / 2, 0], rotation=[0, math.sin(half), 0, math.cos(half)], scale=[self.REACH, self.REACH, -self.REACH if mirrored else self.REACH]))
        self.json['nodes'][0]['children'].append(len(self.json['nodes']) - 1)

    def save(self, path):
        self.data += b'\0' * (-len(self.data) % 4)
        self.json['buffers'] = [dict(byteLength=len(self.data))]
        text = json.dumps(self.json, separators=(',', ':')).encode()
        text += b' ' * (-len(text) % 4)
        with open(path, 'wb') as file:
            file.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(self.data), len(text), 0x4E4F534A) + text + struct.pack('<II', len(self.data), 0x004E4942) + self.data)


def corners(points, faces, uv):
    """Splits points where the picture has a seam."""
    keys = np.concatenate([faces.reshape(-1, 1), np.rint(uv.reshape(-1, 2) * 65535).astype(np.int64)], 1)
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    return points[unique[:, 0]], unique[:, 1:] / 65535, index.reshape(-1, 3)


def clouds(p, size):
    """Soft noise in space, from 0 to 1."""
    q = p / size
    home = np.floor(q).astype(np.int64)
    t = q - home
    t = t * t * (3 - 2 * t)
    lots = np.random.default_rng(7).random((64, 64, 64))
    total = 0
    for x, y, z in np.ndindex(2, 2, 2):
        weight = np.prod(np.where((x, y, z), t, 1 - t), 1)
        total = total + weight * lots[tuple(((home + (x, y, z)) % 64).T)]
    return total


def save(target, points, faces, uv, owner, texels, face, place, normal, bend, shade, glass, stone):
    known = np.zeros((TEXTURE, TEXTURE), bool)
    known[tuple(texels.T)] = True

    def picture(values):
        full = np.zeros((TEXTURE, TEXTURE, values.shape[1]), np.float32)
        full[tuple(texels.T)] = values
        # Rows in the file start at the top.
        return spread(full, known)[::-1]

    # 0 is tarnished, in the furrows and in patches, 1 is polished, on the edges.
    wear = smooth(bend, -0.26, 0.24) * (0.72 + 0.28 * clouds(place, 0.05)) + 0.10 * (clouds(place, 0.012) - 0.5)
    light = shade[tuple(texels.T)] * (0.5 + 0.5 * smooth(bend, -0.40, 0.02))
    pitch, size = HEAD['pitch'], HEAD['size']
    ahead, above = np.array((-math.cos(pitch), 0, -math.sin(pitch))), np.array((-math.sin(pitch), 0, math.cos(pitch)))
    centre = np.array(HEAD['origin']) + (ahead * EYE[0] + above * EYE[2]) * size + (0, EYE[1] * size, 0)
    from_eye = (place - centre) / (EYE[3] * size)
    across, up = from_eye @ ahead + 0.10, from_eye @ above - 0.12
    slit = np.abs(across) / np.maximum(0.14 * (1 - (up / 0.75) ** 2), 0.01)
    iris = (0.45 + 0.55 * np.exp(-(across**2 + up**2) * 4)) * (1 - 0.7 * smooth(np.hypot(across, up), 0.55, 0.80))
    eye = (owner[face] == 0) & (np.linalg.norm(from_eye, axis=1) < 1.03)
    # The pupil is almost black but not quite, so the shader can tell it from silver.
    glow = np.where(eye, 0.15 + 0.85 * iris * smooth(slit, 0.8, 1.3), 0)

    file = File()
    normals = file.picture(webp(picture(normal @ UPRIGHT * 0.5 + 0.5), 90))
    masks = file.picture(webp(picture(np.stack([light, np.clip(wear, 0, 1), glow], 1)), 78))
    file.json['materials'] = [
        dict(name='silver', normalTexture=dict(index=normals), occlusionTexture=dict(index=masks)),
        dict(name='skin', doubleSided=True, normalTexture=dict(index=normals), occlusionTexture=dict(index=masks)),
        dict(name='stone'),
        dict(name='crystal'),
    ]
    # The tips of the horns are the highest points.
    scale = HEIGHT / points[:, 2].max()
    uv = np.stack([uv[..., 0], 1 - uv[..., 1]], -1)
    silver, wing, tail = (corners(points * scale, faces[mine], uv[mine]) for mine in (owner < 2, owner == 3, owner == 2))
    file.json['meshes'] = [
        dict(name='sixth', primitives=[file.part(p, f, material, uv=at) for material, (p, at, f) in enumerate((silver, wing))]),
        dict(name='tail', primitives=[file.part(tail[0], tail[2], 0, uv=tail[1])]),
        dict(name='plinth', primitives=[file.part(stone[0] * scale, stone[3], 2, normals=stone[1], light=stone[2])]),
        dict(name='crystal', primitives=[file.part(glass[0] * scale, glass[2], 3, normals=glass[1])]),
    ]
    for turn in TURNS:
        for mirrored in (False, True):
            file.node(0, turn, mirrored)
        file.node(1, turn)
    file.node(2, 90)
    file.node(3, 90)
    file.save(target)
    triangles = 6 * (owner != 2).sum() + 3 * (owner == 2).sum() + len(glass[2]) + len(stone[3])
    print(f'{triangles} triangles, {os.path.getsize(target)} bytes, scale {scale:.4f}')


def main(target):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts, glass, stone = light_model()
    skins = []
    for panel in membrane(*SKIN):
        a, c = panel.shape[:2]
        i = np.arange(a * c).reshape(a, c)
        quads = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        points, faces = panel.reshape(-1, 3), np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
        axis = unit(np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]]).sum(0))
        across = unit(np.cross(axis, (0, 0, 1)))
        skins.append((points, faces, points @ np.stack([across, np.cross(axis, across)], 1) + len(skins) * 2 + 20))
    thing, points, faces, uv, owner = unwrap(parts, skins)
    baked = bake_shapes(points, faces, uv, owner)
    shade = bake_shade(thing, points, faces, owner, glass, stone)
    save(target, points, faces, uv, owner, *baked, shade, glass, stone)


if __name__ == '__main__':
    main(sys.argv[1])
