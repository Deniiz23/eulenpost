"""Finds out which parts of the castle the flight sees, and bakes the light on them with Cycles.

Usage: light.py PATH.json CACHE SOURCES SAMPLES [seen] [SIZE]

PATH.json holds the camera path, see README.md. The visible parts are cached in CACHE and only looked up again with
`seen` or when the number of triangles changes. The light is stored as three pictures: windows and fires, moon, and sky.
A fourth one holds the tone of the scanned rock.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

import whole
from model import unit
from ward import HALL

sys.path.append(str(Path(__file__).resolve().parent.parent / 'hall'))
import hall  # noqa: E402

#: The moon of the model stands to the left, as in the hall and in the picture of the valley. The visible moon is straight ahead and would light nothing that the flight sees.
MOONWARD = np.array((-0.72, 0.60, -0.36))
#: Reflectance of the materials, for the light they reflect onto each other.
ALBEDO = {'stone': 0.24, 'slate': 0.07, 'rock': 0.13, 'paving': 0.12, 'glass': 0.02}
#: Fields of view in degrees, wide enough for every screen from a slim phone to a desktop.
VIEW = (74.0, 64.0)
#: Light texels per metre for each phone pixel per metre, and the highest and lowest density.
SHARE, FINEST, COARSEST = 0.34, 26.0, 0.9
#: Margin around every island, in texels.
GUTTER = 1.5


def turned(points):
    """From the scene (y up) to Blender (z up)."""
    return np.asarray(points, float)[..., [0, 2, 1]] * (1, -1, 1)


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    cards = bpy.context.preferences.addons['cycles'].preferences
    cards.compute_device_type = 'METAL'
    cards.refresh_devices()
    for device in cards.devices:
        device.use = device.type == 'METAL'
    scene.cycles.device = 'GPU'
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = scene.cycles.diffuse_bounces = 4
    scene.cycles.sample_clamp_indirect = 6.0
    scene.view_settings.view_transform = 'Raw'
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '32'
    scene.render.use_persistent_data = True
    scene.world = bpy.data.worlds.new('sky')
    return scene


def gathered(patches):
    """Corners and triangles of many patches in one piece."""
    starts = np.cumsum([0] + [len(p.points) for p in patches[:-1]])
    return np.concatenate([p.points for p in patches]), np.concatenate([p.faces + s for p, s in zip(patches, starts)])


def thing(name, points, faces, normals=None, layers=()):
    data = bpy.data.meshes.new(name)
    data.from_pydata(turned(points).tolist(), [], faces.tolist())
    for layer, uv in layers:
        data.uv_layers.new(name=layer).data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    if normals is not None:
        data.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
        data.normals_split_custom_set_from_vertices(turned(normals).tolist())
    out = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(out)
    return out


def hall_front():
    """The front of the hall and its stairs have their own model. Here they only block and reflect light."""
    points, faces, first = [], [], 0
    for name in ('front', 'stairs', 'rails'):
        for own, tris, *_ in PARTS[name].parts:
            points.append(own + HALL)
            faces.append(tris + first)
            first += len(own)
    # Closed doors.
    points.append(np.array(((-2.4, 0, -0.1), (2.4, 0, -0.1), (2.4, 8, -0.1), (-2.4, 8, -0.1))) + HALL)
    faces.append(np.array(((0, 1, 2), (0, 2, 3))) + first)
    return thing('hall', np.concatenate(points), np.concatenate(faces))


# What is seen -----------------------------------------------------------------

def look(scene, patches, path, cache):
    """Shortest distance of every triangle to the camera in metres, infinite if it is never seen."""
    points, faces = gathered(patches)
    number = np.repeat(np.arange(len(faces)), 3)
    seen = thing('all', points, faces, layers=[('number', np.stack([number % 4096, number // 4096], 1))])
    material = bpy.data.materials.new('number')
    material.use_nodes = True
    tree = material.node_tree
    uv, camera = tree.nodes.new('ShaderNodeUVMap'), tree.nodes.new('ShaderNodeCameraData')
    uv.uv_map = 'number'
    split, colour, light = tree.nodes.new('ShaderNodeSeparateXYZ'), tree.nodes.new('ShaderNodeCombineXYZ'), tree.nodes.new('ShaderNodeEmission')
    tree.links.new(uv.outputs[0], split.inputs[0])
    tree.links.new(split.outputs[0], colour.inputs[0])
    tree.links.new(split.outputs[1], colour.inputs[1])
    tree.links.new(camera.outputs['View Distance'], colour.inputs[2])
    tree.links.new(colour.outputs[0], light.inputs[0])
    tree.links.new(light.outputs[0], tree.nodes['Material Output'].inputs[0])
    seen.data.materials.append(material)
    # The front of the hall only blocks the view. It is black, so that it does not reflect the emitted numbers.
    black = bpy.data.materials.new('black')
    black.use_nodes = True
    dark = black.node_tree.nodes.new('ShaderNodeEmission')
    dark.inputs[1].default_value = 0
    black.node_tree.links.new(dark.outputs[0], black.node_tree.nodes['Material Output'].inputs[0])
    hall_front().data.materials.append(black)
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    scene.collection.objects.link(eye)
    scene.camera = eye
    eye.data.sensor_fit, eye.data.angle, eye.data.clip_start, eye.data.clip_end = 'HORIZONTAL', math.radians(VIEW[0]), 0.3, 4000
    scene.render.resolution_x = 1400
    scene.render.resolution_y = round(1400 * math.tan(math.radians(VIEW[1] / 2)) / math.tan(math.radians(VIEW[0] / 2)))
    scene.render.film_transparent = True
    scene.cycles.samples, scene.cycles.max_bounces = 1, 0
    scene.cycles.pixel_filter_type = 'BOX'
    upright = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    near = np.full(len(faces), np.inf, np.float32)
    begun = time.time()
    # Twice as many samples where the flight passes close.
    rows = [row for k, row in enumerate(path) if row['toDoors'] > -1 and (k % 4 == 0 or 8 < row['s'] < 15 and k % 2 == 0)]
    for row in rows:
        eye.matrix_world = upright @ Matrix(np.array(row['tall']['matrix']).reshape(4, 4).T.tolist())
        scene.render.filepath = str(Path(cache) / 'look.exr')
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath, check_existing=False)
        pixels = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        pixels = pixels.reshape(-1, 4)
        pixels = pixels[(pixels[:, 3] > 0.5) & (pixels[:, 2] > 0)]
        k = np.round(pixels[:, 0]).astype(int) + 4096 * np.round(pixels[:, 1]).astype(int)
        np.minimum.at(near, k, pixels[:, 2])
    print(f'looked {len(rows)} times in {time.time() - begun:.0f} s, saw {np.isfinite(near).sum()} of {len(faces)} triangles')
    return near


# Islands ----------------------------------------------------------------------

def pack(sizes, width):
    """Packs rectangles along a skyline. Returns their places and the height they need."""
    order = np.lexsort((-sizes[:, 0], -sizes[:, 1]))
    places = np.zeros_like(sizes)
    sky = [(0, 0, width)]
    for k in order:
        w, h = sizes[k]
        best = None
        for i in range(len(sky)):
            x, top, j, left = sky[i][0], 0, i, w
            if x + w > width:
                break
            while left > 0:
                top = max(top, sky[j][1])
                left -= sky[j][2]
                j += 1
            if best is None or (top + h, x) < best[:2]:
                best = top + h, x, i, top
        high, x, i, top = best
        places[k] = x, top
        after = [(x, high, w)]
        for sx, sy, sw in sky[i:]:
            if sx + sw <= x + w:
                continue
            cut = max(sx, x + w)
            after.append((cut, sy, sx + sw - cut))
        sky = sky[:i]
        for piece in after:
            if sky and sky[-1][1] == piece[1]:
                sky[-1] = (sky[-1][0], piece[1], sky[-1][2] + piece[2])
            else:
                sky.append(piece)
    return places, max(s[1] for s in sky)


def islands(patches, near, size):
    """Gives every visible patch its place in the light picture. The closer the flight comes, the more texels it gets."""
    first, out = 0, []
    for p in patches:
        own = near[first:first + len(p.faces)]
        first += len(p.faces)
        seen = np.isfinite(own)
        if p.kind == 'glass' or not seen.any():
            out.append(None)
            continue
        corners = p.isle[p.faces[seen].ravel()]
        low, high = corners.min(0), corners.max(0)
        # Up to a tenth of its triangles may be closer than this.
        away = np.quantile(own[seen], 0.1)
        out.append((low, high - low, float(np.clip(SHARE * 687 / max(away, 1) * p.dull, COARSEST, FINEST))))
    known = [k for k, isle in enumerate(out) if isle]
    low, high = 0.05, 4.0
    for _ in range(12):
        scale = math.sqrt(low * high)
        sizes = np.array([np.sort(np.maximum(np.ceil(out[k][1] * out[k][2] * scale), 1))[::-1] + 2 * GUTTER + 1 for k in known]).astype(int)
        if sizes[:, 0].max() > size:
            high = scale
            continue
        places, needed = pack(sizes, size)
        low, high = (scale, high) if needed <= size else (low, scale)
    scale = low
    sizes = np.array([np.sort(np.maximum(np.ceil(out[k][1] * out[k][2] * scale), 1))[::-1] + 2 * GUTTER + 1 for k in known]).astype(int)
    places, needed = pack(sizes, size)
    print(f'{len(known)} islands, finest {max(out[k][2] for k in known) * scale:.1f} texels to the metre, height used {needed} of {size}')
    uv, isles = [None] * len(patches), {}
    for k, (x, y) in zip(known, places):
        p, (corner, extent, fine) = patches[k], out[k]
        # Turn the island so that its long side lies flat.
        lies = np.ceil(extent[1] * fine * scale) > np.ceil(max(extent[0] * fine * scale, 1))
        isles[k] = lambda flat, corner=corner, fine=fine * scale, at=np.array((x, y)) + GUTTER, way=-1 if lies else 1: ((flat - corner) * fine)[:, ::way] + at
        uv[k] = (isles[k](p.isle) / size).clip(0, 1)
    return uv, isles


# Light ------------------------------------------------------------------------

def surface(kind, target):
    """A matte material. Its light is baked into `target`."""
    material = bpy.data.materials.new(kind)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes['Principled BSDF']
    if kind == 'rock':
        # The tone of the scan, only used for the tone picture.
        tone = tree.nodes.new('ShaderNodeVertexColor')
        tone.layer_name = 'tone'
        glow = tree.nodes.new('ShaderNodeEmission')
        glow.name = 'tone'
        tree.links.new(tone.outputs[0], glow.inputs[0])
    shader.inputs['Base Color'].default_value = (*[ALBEDO[kind]] * 3, 1)
    shader.inputs['Roughness'].default_value = 1.0
    shader.inputs['Specular IOR Level'].default_value = 0.0
    if kind == 'glass':
        glow = tree.nodes.new('ShaderNodeUVMap')
        glow.uv_map = 'glow'
        split = tree.nodes.new('ShaderNodeSeparateXYZ')
        tree.links.new(glow.outputs[0], split.inputs[0])
        tree.links.new(split.outputs[0], shader.inputs['Emission Strength'])
        shader.inputs['Emission Color'].default_value = (0, 0, 0, 1)
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = target
    tree.nodes.active = node
    return material


def cones(trees):
    """A cone for every tree, with two rings of six corners and a tip. It casts the shadow and receives the light of the tree."""
    turn = np.arange(6) / 6 * math.tau
    ring = np.stack([np.sin(turn), 0 * turn, np.cos(turn)], 1)
    shape = np.concatenate([ring * 0.17 + (0, 0.12, 0), ring * 0.10 + (0, 0.55, 0), [(0, 1, 0)]])
    normals = unit(np.concatenate([ring + (0, 0.25, 0), ring + (0, 0.35, 0), [(0, 1, 0)]]))
    k = np.arange(6)
    after = (k + 1) % 6
    faces = np.concatenate([np.stack([k, after, after + 6], 1), np.stack([k, after + 6, k + 6], 1), np.stack([k + 6, after + 6, k * 0 + 12], 1)])
    points = trees[:, None, :3] + shape * trees[:, None, 3:4]
    return points.reshape(-1, 3), (faces + np.arange(len(trees))[:, None, None] * 13).reshape(-1, 3), np.tile(normals, (len(trees), 1))


def world(low, high, below):
    """The sky as light, brighter towards the moon and dark from below."""
    tree = bpy.context.scene.world.node_tree
    tree.nodes.clear()
    where = tree.nodes.new('ShaderNodeTexCoord').outputs['Generated']
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(where, split.inputs[0])

    def math_(kind, a, b):
        node = tree.nodes.new('ShaderNodeMath')
        node.operation = kind
        for value, socket in ((a, node.inputs[0]), (b, node.inputs[1])):
            if hasattr(value, 'links'):
                tree.links.new(value, socket)
            else:
                socket.default_value = value
        return node.outputs[0]

    towards = tree.nodes.new('ShaderNodeVectorMath')
    towards.operation = 'DOT_PRODUCT'
    tree.links.new(where, towards.inputs[0])
    towards.inputs[1].default_value = turned(MOONWARD / np.linalg.norm(MOONWARD))
    halo = math_('POWER', math_('MAXIMUM', towards.outputs['Value'], 0.0), 3.0)
    sky = math_('ADD', low, math_('MULTIPLY', halo, high - low))
    up = math_('GREATER_THAN', split.outputs[2], 0.0)
    light = math_('ADD', math_('MULTIPLY', sky, up), math_('MULTIPLY', below, math_('SUBTRACT', 1.0, up)))
    back = tree.nodes.new('ShaderNodeBackground')
    back.inputs['Color'].default_value = (1, 1, 1, 1)
    tree.links.new(light, back.inputs['Strength'])
    tree.links.new(back.outputs[0], tree.nodes.new('ShaderNodeOutputWorld').inputs[0])


def cut(polygon, low, high):
    """Clips a polygon to a rectangle. The first two columns of its corners are their position."""
    for axis in (0, 1):
        for edge, side in ((low[axis], 1), (high[axis], -1)):
            within = side * (polygon[:, axis] - edge)
            after = []
            for i in range(len(polygon)):
                j = i - 1
                if (within[i] >= 0) != (within[j] >= 0):
                    after.append(polygon[j] + (polygon[i] - polygon[j]) * (within[j] / (within[j] - within[i])))
                if within[i] >= 0:
                    after.append(polygon[i])
            if len(after) < 3:
                return None
            polygon = np.array(after)
    return polygon


def fine_land(m, isles, size):
    """Places the scanned rock where the few drawn triangles have their light, so that its cracks are baked in."""
    points, faces, normals, tones, light, first = [], [], [], [], [], 0
    for k, isle in isles.items():
        patch = m.patches[k]
        if patch.kind != 'rock':
            continue
        piece = m.pieces[patch.piece]
        low, high = (f(patch.isle[patch.faces[patch.seen].ravel()], 0) for f in (np.min, np.max))
        least, most = piece['low flat'], piece['high flat']
        inside = ((least >= low) & (most <= high)).all(1)
        across = ((most > low) & (least < high)).all(1) & ~inside
        used, compact = np.unique(piece['faces'][inside], return_inverse=True)
        # Beyond the edge is the light of another island.
        corners = np.concatenate([piece['flat'], piece['points'], piece['normals'], piece['tone'][:, None]], 1)
        polygons = [own for own in (cut(corners[face], low, high) for face in piece['faces'][across]) if own is not None]
        fans = [compact.reshape(-1, 3)]
        at = len(used)
        for own in polygons:
            k = np.arange(1, len(own) - 1)
            fans.append(np.stack([0 * k, k, k + 1], 1) + at)
            at += len(own)
        corners = np.concatenate([corners[used], *polygons])
        # Slightly above the rock that casts the shadows.
        points.append(corners[:, 2:5] + corners[:, 5:8] * 0.03)
        normals.append(corners[:, 5:8])
        tones.append(corners[:, 8])
        light.append(isle(corners[:, :2]) / size)
        faces.append(np.concatenate(fans) + first)
        first += at
    return [np.concatenate(part) for part in (points, faces, normals, tones, light)]


def bake(scene, m, near, uv, isles, size, samples, cache):
    points, faces = gathered(m.patches)
    normals = np.concatenate([p.normals for p in m.patches])
    kinds = list(ALBEDO)
    of = np.concatenate([np.full(len(p.faces), kinds.index(p.kind)) for p in m.patches])
    light = np.concatenate([np.full((len(p.points), 2), -1.0) if own is None else own for p, own in zip(m.patches, uv)])
    glow = np.concatenate([np.full((len(p.points), 2), p.tone if p.kind == 'glass' else 0.0) for p in m.patches])
    target = bpy.data.images.new('light', size, size, alpha=False, float_buffer=True, is_data=True)
    materials = [surface(kind, target) for kind in kinds]
    rock = of == kinds.index('rock')
    shown = np.isfinite(near) & (of != kinds.index('glass')) & ~rock
    things = []
    for name, pick in (('seen', shown), ('others', ~shown & ~rock)):
        used, compact = np.unique(faces[pick], return_inverse=True)
        compact = compact.reshape(-1, 3)
        own = thing(name, points[used], compact, normals[used], [('light', light[used][compact.ravel()]), ('glow', glow[used][compact.ravel()])])
        for material in materials:
            own.data.materials.append(material)
        own.data.polygons.foreach_set('material_index', of[pick])
        things.append(own)
    hall_front().data.materials.append(surface('stone', target))

    def coloured(own, tones):
        layer = own.data.color_attributes.new('tone', 'FLOAT_COLOR', 'POINT')
        layer.data.foreach_set('color', np.stack([tones, tones, tones, np.ones(len(tones))], 1).astype(np.float32).ravel())
        own.data.materials.append(materials[kinds.index('rock')])

    for piece in m.pieces:
        coloured(thing('rock', piece['points'], piece['faces'], piece['normals']), piece['tone'])
    points, faces, normals, tones, light = fine_land(m, isles, size)
    land = thing('land', points, faces, normals, [('light', light[faces.ravel()])])
    coloured(land, tones)
    # It lies on the rock and must neither shade nor light it.
    for ray in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter', 'shadow'):
        setattr(land, f'visible_{ray}', False)
    trees = thing('trees', *cones(m.trees))
    trees.data.materials.append(surface('glass', target))
    layer = trees.data.color_attributes.new('light', 'FLOAT_COLOR', 'POINT')
    trees.data.color_attributes.active_color = layer
    on_trees = {}
    lamps = []
    for x, y, z, tx, ty, tz, watts, wide in m.floods:
        data = bpy.data.lights.new('flood', 'SPOT')
        data.energy, data.shadow_soft_size, data.spot_size, data.spot_blend = watts, 0.6, math.radians(wide), 0.8
        own = bpy.data.objects.new('flood', data)
        own.location = turned((x, y, z)).tolist()
        own.rotation_euler = Vector(turned((x - tx, y - ty, z - tz))).to_track_quat('Z', 'Y').to_euler()
        scene.collection.objects.link(own)
        lamps.append(own)
    for x, y, z, watts, _, kind in m.lamps + [(HALL[0] + side * 3.6, HALL[1] + 1.95, HALL[2] + 3.0, 60, 0.75, 'fire') for side in (-1, 1)]:
        data = bpy.data.lights.new('lamp', 'POINT')
        data.energy, data.shadow_soft_size = watts, 0.16 if kind == 'fire' else 0.06
        own = bpy.data.objects.new('lamp', data)
        own.location = turned((x, y, z)).tolist()
        scene.collection.objects.link(own)
        lamps.append(own)
    sun = bpy.data.objects.new('moon', bpy.data.lights.new('moon', 'SUN'))
    sun.data.energy, sun.data.angle = math.pi, math.radians(5)
    sun.rotation_euler = Vector(turned(MOONWARD)).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(sun)
    for own in (things[0], land):
        own.data.uv_layers.active = own.data.uv_layers['light']
    settings = scene.render.bake
    settings.margin, settings.margin_type = 2, 'EXTEND'
    glass = materials[kinds.index('glass')].node_tree.nodes['Principled BSDF']

    def shoot(name, kind='DIFFUSE', count=samples, **more):
        begun = time.time()
        scene.cycles.samples = count
        if kind == 'DIFFUSE':
            more = {'pass_filter': {'DIRECT', 'INDIRECT'}}
        for own in (things[0], land, trees)[:3 if kind == 'DIFFUSE' else 2]:
            settings.use_clear = own is not land
            settings.target = 'VERTEX_COLORS' if own is trees else 'IMAGE_TEXTURES'
            bpy.ops.object.select_all(action='DESELECT')
            own.select_set(True)
            bpy.context.view_layer.objects.active = own
            bpy.ops.object.bake(type=kind, target=settings.target, **more)
        if kind == 'DIFFUSE':
            corners = np.empty(len(trees.data.vertices) * 4, np.float32)
            trees.data.color_attributes['light'].data.foreach_get('color', corners)
            on_trees[name] = corners.reshape(-1, 13, 4)[..., 0]
        pixels = np.empty(size * size * 4, np.float32)
        target.pixels.foreach_get(pixels)
        pixels = pixels.reshape(size, size, 4)[..., :3]
        np.save(Path(cache) / f'light {name}.npy', (pixels.mean(-1) if kind == 'DIFFUSE' else pixels).astype(np.float16))
        print(f'{name}: {time.time() - begun:.0f} s, mean {pixels.mean():.3f}, highest {pixels.max():.2f}', flush=True)

    world(0, 0, 0)
    sun.hide_render = True
    glass.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    shoot('warm', count=samples * 2)
    glass.inputs['Emission Color'].default_value = (0, 0, 0, 1)
    for lamp in lamps:
        lamp.hide_render = True
    sun.hide_render = False
    shoot('moon', count=max(samples // 2, 16))
    sun.hide_render = True
    world(0.75, 2.0, 0.12)
    shoot('sky')
    moon, sky, warm = on_trees['moon'], on_trees['sky'], on_trees['warm']
    # The moon from the side that faces it, the sky as an average, and the lamps from the side that the flight sees.
    np.save(Path(cache) / 'light trees.npy', np.stack([np.sort(moon, 1)[:, -3:].mean(1), sky.mean(1), np.maximum(warm[:, (0, 1, 5)].mean(1), warm[:, (6, 7, 11)].mean(1))], 1))
    print('trees', len(m.trees), np.quantile(moon.max(1), (0.1, 0.5, 0.9)).round(2), np.quantile(warm.max(1), (0.5, 0.9, 0.99)).round(3))
    shoot('place', 'POSITION', 1)
    shoot('normal', 'NORMAL', 1, normal_space='OBJECT')
    tree = materials[kinds.index('rock')].node_tree
    tree.links.new(tree.nodes['tone'].outputs[0], tree.nodes['Material Output'].inputs[0])
    shoot('tone', 'EMIT', 1)


if __name__ == '__main__':
    path_file, CACHE, SOURCES, SAMPLES = *sys.argv[1:4], int(sys.argv[4])
    SIZE = int(sys.argv[-1]) if len(sys.argv) > 5 and sys.argv[-1].isdigit() else 2048
    PARTS = hall.build()
    m = whole.build(CACHE, SOURCES)
    count = sum(len(p.faces) for p in m.patches)
    kept = Path(CACHE) / 'seen.npy'
    if 'seen' in sys.argv or not kept.exists() or len(np.load(kept)) != count:
        scene = start()
        np.save(kept, look(scene, m.patches, json.load(open(path_file)), CACHE))
    near = np.load(kept)
    first = 0
    for patch in m.patches:
        patch.seen = np.isfinite(near[first:first + len(patch.faces)])
        first += len(patch.faces)
    uv, isles = islands(m.patches, near, SIZE)
    np.save(Path(CACHE) / 'islands.npy', np.concatenate([np.full((len(p.points), 2), -1.0) if own is None else own for p, own in zip(m.patches, uv)]))
    bake(start(), m, near, uv, isles, SIZE, SAMPLES, CACHE)
