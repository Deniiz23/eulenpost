"""Renders the castle by the lake.

Usage: render.py OUTPUT.png valley|lake SCALE SAMPLES

The castle is an original design. One unit is one metre, the camera stands 5 m above the water and looks along +y.
When imported, it only builds the scene. `tools/castle` derives its model from it.
"""
import math
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

random.seed(4)

# Size of the picture at a distance of 100. Must match PICTURE in src/scene/landscape.ts.
WIDTH, TOP, BOTTOM = 125.0, 36.0, -34.0

HAZE = (0.006, 0.030, 0.052)
WARM = (1.0, 0.43, 0.12)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# Materials ------------------------------------------------------------------

class Nodes:
    """Shorthand for building shader nodes."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.surface = self.tree.nodes['Principled BSDF']
        self.surface.inputs['Roughness'].default_value = 0.9

    def link(self, value, socket):
        if hasattr(value, 'links'):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def add(self, kind, inputs=(), **settings):
        node = self.tree.nodes.new('ShaderNode' + kind)
        for key, value in settings.items():
            setattr(node, key, value)
        for key, value in dict(inputs).items():
            self.link(value, node.inputs[key])
        return node

    def math(self, operation, a, b=0.0):
        return self.add('Math', {0: a, 1: b}, operation=operation).outputs[0]

    def span(self, value, low, high, to_low=0.0, to_high=1.0):
        return self.add('MapRange', {'Value': value, 'From Min': low, 'From Max': high, 'To Min': to_low, 'To Max': to_high}).outputs[0]

    def noise(self, scale, detail=6.0, stretch=(1, 1, 1)):
        place = self.add('Mapping', {'Vector': self.add('TexCoord').outputs['Object'], 'Scale': stretch}).outputs[0]
        return self.add('TexNoise', {'Vector': place, 'Scale': scale, 'Detail': detail}).outputs['Fac']

    def mix(self, factor, a, b):
        node = self.add('Mix', data_type='RGBA')
        for value, index in ((factor, 0), (a, 6), (b, 7)):
            self.link((*value, 1) if isinstance(value, tuple) else value, node.inputs[index])
        return node.outputs[2]

    def bump(self, height, distance, strength=1.0, normal=None):
        inputs = {'Height': height, 'Distance': distance, 'Strength': strength}
        if normal:
            inputs['Normal'] = normal
        return self.add('Bump', inputs).outputs[0]

    def finish(self, colour=None, normal=None, haze=2600.0, mist=0.5):
        """Connects the surface and fades it into the haze over the lake."""
        if colour:
            self.link(colour, self.surface.inputs['Base Color'])
        if normal:
            self.link(normal, self.surface.inputs['Normal'])
        distance = self.add('CameraData').outputs['View Distance']
        far = self.math('SUBTRACT', 1.0, self.math('EXPONENT', self.math('DIVIDE', distance, -haze)))
        height = self.add('SeparateXYZ', {0: self.add('NewGeometry').outputs['Position']}).outputs['Z']
        low = self.math('MULTIPLY', self.span(height, 0, 55, mist, 0), self.span(distance, 200, 700))
        light = self.add('Emission', {'Color': (*HAZE, 1)}).outputs[0]
        faded = self.add('MixShader', {0: self.math('MAXIMUM', far, low), 1: self.surface.outputs[0], 2: light}).outputs[0]
        self.link(faded, self.tree.nodes['Material Output'].inputs['Surface'])
        return self.material


def ground():
    n = Nodes('ground')
    up = n.add('SeparateXYZ', {0: n.add('NewGeometry').outputs['Normal']}).outputs['Z']
    rough = n.noise(0.09, 11)
    rock = n.mix(n.span(n.noise(0.05, 8), 0.35, 0.65), (0.055, 0.048, 0.04), (0.17, 0.15, 0.125))
    moss = n.mix(n.span(n.noise(0.3, 6), 0.35, 0.65), (0.012, 0.018, 0.007), (0.04, 0.042, 0.016))
    grown = n.span(n.math('ADD', up, n.math('MULTIPLY', n.math('SUBTRACT', rough, 0.5), 0.7)), 0.55, 0.78)
    return n.finish(n.mix(grown, rock, moss), n.bump(rough, 3.2))


def far_hill():
    n = Nodes('far hill')
    return n.finish((0.008, 0.014, 0.012, 1), n.bump(n.noise(0.03, 8), 12.0), haze=2300)


def stone():
    n = Nodes('stone')
    place = n.add('SeparateXYZ', {0: n.add('TexCoord').outputs['Object']})
    along = n.math('ADD', place.outputs['X'], n.math('MULTIPLY', place.outputs['Y'], 0.8))
    wall = n.add('CombineXYZ', {'X': along, 'Y': place.outputs['Z']}).outputs[0]
    bricks = n.add('TexBrick', {'Vector': wall, 'Scale': 1.0, 'Brick Width': 2.2, 'Row Height': 0.95, 'Mortar Size': 0.07, 'Color1': (0.21, 0.175, 0.135, 1), 'Color2': (0.36, 0.31, 0.25, 1), 'Mortar': (0.10, 0.085, 0.07, 1)})
    # Rain leaves dark streaks.
    stains = n.span(n.noise(0.12, 8, (1, 1, 0.22)), 0.38, 0.62, 0.35, 1.0)
    colour = n.add('Mix', data_type='RGBA', blend_type='MULTIPLY')
    n.link(1.0, colour.inputs[0])
    n.link(bricks.outputs['Color'], colour.inputs[6])
    n.link(n.add('CombineColor', {0: stains, 1: stains, 2: stains}).outputs[0], colour.inputs[7])
    return n.finish(colour.outputs[2], n.bump(n.noise(0.9, 8), 0.35, 1.0, n.bump(bricks.outputs['Fac'], -0.12)), mist=0.0)


def slate():
    n = Nodes('slate')
    n.surface.inputs['Roughness'].default_value = 0.55
    height = n.add('SeparateXYZ', {0: n.add('TexCoord').outputs['Object']}).outputs['Z']
    rows = n.math('FRACT', n.math('MULTIPLY', height, 0.8))
    colour = n.mix(n.noise(0.7, 6), (0.018, 0.028, 0.035), (0.06, 0.075, 0.08))
    return n.finish(colour, n.bump(rows, 0.3), mist=0.0)


def leaves(name, dark, light):
    n = Nodes(name)
    tone = n.add('ObjectInfo').outputs['Random']
    n.surface.inputs['Transmission Weight'].default_value = 0.0
    return n.finish(n.mix(tone, dark, light), haze=2600, mist=0.4)


def glow(name, strength, colour=WARM):
    n = Nodes(name)
    n.surface.inputs['Base Color'].default_value = (0, 0, 0, 1)
    n.surface.inputs['Emission Color'].default_value = (*colour, 1)
    n.surface.inputs['Emission Strength'].default_value = strength
    return n.material


def mesh(name, points, faces, material, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.materials.append(material)
    if smooth:
        data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
    thing = bpy.data.objects.new(name, data)
    scene.collection.objects.link(thing)
    return thing


def turned(points, x, y, z, turn):
    c, s = math.cos(turn), math.sin(turn)
    return [(x + a * c - b * s, y + a * s + b * c, z + h) for a, b, h in points]


def box(x, y, z, w, d, h, material, turn=0.0):
    points = [(a * w / 2, b * d / 2, k) for k in (0, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return mesh('box', turned(points, x, y, z, turn), [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], material)


def drum(x, y, z, low, high, h, material, sides=28):
    ring = [(math.cos(i / sides * math.tau), math.sin(i / sides * math.tau)) for i in range(sides)]
    points = [(x + a * r, y + b * r, k) for r, k in ((low, z), (high, z + h)) for a, b in ring]
    faces = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + [tuple(range(sides, 2 * sides))]
    return mesh('drum', points, faces, material)


def smooth(low, high, x):
    t = min(1.0, max(0.0, (x - low) / (high - low)))
    return t * t * (3 - 2 * t)


# Land -----------------------------------------------------------------------

CASTLE_X, CASTLE_Y, CASTLE_Z = 24.0, 620.0, 86.0


def climb(x, y):
    """0 at the shore, 1 on the plateau of the castle."""
    shore = (1 - math.hypot((x - 150) / 430, (y - 650) / 250)) * 250
    shore += 16 * math.sin(x / 31 + 1) + 9 * math.sin(x / 13)
    plateau = max(0.0, math.hypot(x - CASTLE_X - 14, (y - CASTLE_Y + 2) * 1.9) - 122) * 0.62
    return shore / (max(shore, 0) + plateau + 1e-6) if shore > 0 else shore / 60


def land(x, y):
    t = climb(x, y)
    if t <= 0:
        return max(-12.0, t * 20 - 1)
    if t >= 1:
        return CASTLE_Z
    steps = t + 0.045 * math.sin(t * 19 + noise.noise(Vector((x / 60, y / 60, 1))) * 3)
    crags = noise.ridged_multi_fractal(Vector((x / 55, y / 55, 4.0)), 0.9, 2.1, 8, 1.0, 2.0) - 0.9
    fine = noise.fractal(Vector((x / 14, y / 14, 8.0)), 0.9, 2.1, 5)
    edge = 4 * t * (1 - t)
    return CASTLE_Z * steps + edge * (11 * crags + 3 * fine) + 1.5 * smooth(0, 0.03, t)


def terrain(name, xs, ys, height, material):
    points = [(x, y, height(x, y)) for y in ys for x in xs]
    n = len(xs)
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1)]
    return mesh(name, points, faces, material, True)


def distant(x, y):
    ridge = noise.ridged_multi_fractal(Vector((x / 900 + 5.1, y / 900, 2.0)), 1.0, 2.0, 8, 1.0, 2.0)
    return -30 + smooth(1500, 2700, y) * (90 + 95 * ridge + 60 * math.exp(-((x + 1100) / 600) ** 2))


def leafy_tree(name, seed, material):
    r = random.Random(seed)
    points, faces = [], []

    def quad(centre, size):
        a = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        b = a.cross(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1)))).normalized()
        first = len(points)
        points.extend([tuple(centre + a * size), tuple(centre + b * size * 0.7), tuple(centre - a * size), tuple(centre - b * size * 0.7)])
        faces.append((first, first + 1, first + 2, first + 3))

    for _ in range(9):
        blob = Vector((r.gauss(0, 0.17), r.gauss(0, 0.17), r.uniform(0.36, 0.84)))
        reach = r.uniform(0.13, 0.22)
        for _ in range(130):
            way = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
            quad(blob + way * reach * r.uniform(0.72, 1.05), r.uniform(0.018, 0.036))
    for i in range(5):
        turn = i / 5 * math.tau
        first = len(points)
        points.extend([(math.cos(turn) * 0.02, math.sin(turn) * 0.02, 0), (math.cos(turn + 1.3) * 0.02, math.sin(turn + 1.3) * 0.02, 0), (0, 0, 0.6)])
        faces.append((first, first + 1, first + 2))
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.materials.append(material)
    return data


def fir_tree(name, seed, material):
    r = random.Random(seed)
    points, faces = [], []
    for i in range(20):
        t = i / 19
        z, reach = 0.08 + 0.9 * t, 0.2 * (1 - t) ** 0.85 + 0.008
        for k in range(9):
            turn = (k + r.random()) / 9 * math.tau
            length = reach * r.uniform(0.7, 1.15)
            out, side = Vector((math.cos(turn), math.sin(turn), 0)), Vector((-math.sin(turn), math.cos(turn), 0))
            root, tip = Vector((0, 0, z)), out * length + Vector((0, 0, z - length * r.uniform(0.4, 0.7)))
            middle = (root + tip) / 2 + Vector((0, 0, length * 0.12))
            first = len(points)
            points.extend([tuple(p) for p in (root, middle + side * length * 0.24, tip, middle - side * length * 0.24)])
            faces.append((first, first + 1, first + 2, first + 3))
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.materials.append(material)
    return data


def plant(kind, x, y, z, size):
    tree = bpy.data.objects.new('tree', kind)
    tree.location = (x, y, z)
    tree.rotation_euler = (random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), random.random() * math.tau)
    tree.scale = (size * random.uniform(0.85, 1.25), size * random.uniform(0.85, 1.25), size)
    scene.collection.objects.link(tree)


# Castle ---------------------------------------------------------------------

def lamp(x, y, z, watts, size=0.6, colour=WARM):
    data = bpy.data.lights.new('lamp', 'POINT')
    data.energy, data.color, data.shadow_soft_size = watts, colour, size
    thing = bpy.data.objects.new('lamp', data)
    # The water reflects what the lamps light up, but not the lamps themselves.
    thing.visible_glossy = False
    thing.location = (x, y, z)
    scene.collection.objects.link(thing)


def flood(x, y, z, target, watts, angle=70):
    data = bpy.data.lights.new('flood', 'SPOT')
    data.energy, data.color, data.shadow_soft_size, data.spot_size, data.spot_blend = watts, (1.0, 0.47, 0.16), 1.5, math.radians(angle), 0.8
    thing = bpy.data.objects.new('flood', data)
    thing.visible_glossy = False
    thing.location = (x, y, z)
    thing.rotation_euler = (Vector(target) - thing.location).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(thing)


def window(x, y, z, w, h, turn=0.0):
    """A pointed arch that glows, set in a stone frame."""
    arch = lambda w, h: [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h * 0.68), (w * 0.27, 0, h * 0.88), (0, 0, h), (-w * 0.27, 0, h * 0.88), (-w / 2, 0, h * 0.68)]
    c, s = math.cos(turn), math.sin(turn)
    face = tuple(range(7))
    mesh('frame', turned(arch(w + 0.7, h + 0.6), x - s * -0.12, y - c * 0.12, z - 0.3, turn), [face], STONE)
    mesh('window', turned(arch(w, h), x - s * -0.24, y - c * 0.24, z, turn), [face], random.choice(WINDOWS))
    for bar in ([0.0] if w < 2.4 else [-w / 6, w / 6]):
        box(x + bar * c + s * 0.32, y + bar * s - c * 0.32, z, 0.16, 0.1, h * 0.93, STONE, turn)


def battlement(points, z, material_height=1.7):
    """Merlons along a closed or open line of points."""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = math.hypot(bx - ax, by - ay)
        count = max(1, int(length / 2.4))
        for i in range(count):
            t = (i + 0.5) / count
            box(ax + (bx - ax) * t, ay + (by - ay) * t, z, 1.35, 1.1, material_height, STONE, math.atan2(by - ay, bx - ax))


def cone_roof(x, y, z, r, h, sides=28):
    # The roof flares slightly towards the eaves.
    for a, b, low, high in ((1.0, 0.66, 0, 0.27), (0.66, 0.3, 0.27, 0.65), (0.3, 0.02, 0.65, 1.0)):
        drum(x, y, z + h * low, r * a, r * b, h * (high - low), SLATE, sides)
    drum(x, y, z + h * 0.98, 0.22, 0.04, 5, SLATE, 6)


def round_tower(x, y, z, r, h, roof, lit=0.4, turret=0):
    drum(x, y, z - 34, r * 1.1, r, h + 34, STONE)
    drum(x, y, z - 2, r * 1.18, r * 1.03, 5, STONE)
    for share in (0.34, 0.66):
        drum(x, y, z + h * share, r * 1.05, r * 1.05, 0.9, STONE)
    # Corbels carry the walkway.
    count = max(10, int(r * 2.6))
    for i in range(count):
        turn = i / count * math.tau
        box(x + math.cos(turn) * r * 1.08, y + math.sin(turn) * r * 1.08, z + h - 2.6, r * 0.2, 0.7, 2.6, STONE, turn)
    drum(x, y, z + h, r * 1.2, r * 1.2, 2.4, STONE)
    ring = [(x + math.cos(i / 24 * math.tau) * r * 1.16, y + math.sin(i / 24 * math.tau) * r * 1.16) for i in range(25)]
    battlement(ring, z + h + 2.4)
    drum(x, y, z + h, r * 0.93, r * 0.93, 5.6, STONE)
    for i in range(7):
        turn = -math.pi / 2 + (i - 3) * 0.42
        if random.random() < 0.7:
            window(x + math.cos(turn) * r * 0.94, y + math.sin(turn) * r * 0.94, z + h + 2.7, 1.0, 2.4, turn + math.pi / 2)
    cone_roof(x, y, z + h + 5.4, r * 1.08, roof)
    level = z + 6
    while level < z + h - 8:
        for i in range(5):
            turn = -math.pi / 2 + (i - 2) * 0.46 + (0.2 if int(level) % 2 else 0)
            if random.random() < lit:
                window(x + math.cos(turn) * r * 1.03, y + math.sin(turn) * r * 1.03, level, 1.25, 3.8, turn + math.pi / 2)
        level += 8.2
    for i in range(turret):
        side = 1 if i == 0 else -1
        tx, ty, tz, tr = x + side * r * 0.98, y - r * 0.45, z + h * 0.62, r * 0.32
        drum(tx, ty, tz - 6, 0.3, tr, 6, STONE, 16)
        drum(tx, ty, tz, tr, tr, h * 0.5, STONE, 16)
        drum(tx, ty, tz + h * 0.5, tr * 1.2, tr * 1.2, 1.4, STONE, 16)
        cone_roof(tx, ty, tz + h * 0.5 + 1.4, tr * 1.22, roof * 0.5, 16)
        for k in range(3):
            window(tx, ty - tr * 1.02, tz + 3 + k * h * 0.15, 0.9, 2.8)


def square_tower(x, y, z, w, h, turn, spire=0.0):
    corners = turned([(a * w / 2, b * w / 2, 0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], x, y, 0, turn)
    box(x, y, z - 34, w, w, h + 34, STONE, turn)
    for share in (0.3, 0.6, 0.86):
        box(x, y, z + h * share, w + 1.1, w + 1.1, 0.9, STONE, turn)
    box(x, y, z + h, w + 2.2, w + 2.2, 2.2, STONE, turn)
    battlement([(a, b) for a, b, _ in corners], z + h + 2.2)
    for a, b, _ in corners[:4]:
        drum(a, b, z - 30, 2.2, 1.8, h + 34, STONE, 8)
        drum(a, b, z + h + 4, 2.2, 2.2, 1.2, STONE, 8)
        cone_roof(a, b, z + h + 5.2, 2.0, 11, 8)
    c, s = math.cos(turn), math.sin(turn)
    for row in range(int(h / 13)):
        for i in (-1, 0, 1):
            if random.random() < 0.72:
                window(x + i * w * 0.25 * c + s * w / 2, y + i * w * 0.25 * s - c * w / 2, z + 5 + row * 13, 1.9, 7.5, turn)
    if spire:
        drum(x, y, z + h, w * 0.36, w * 0.36, 10, STONE, 8)
        for i in range(8):
            a = i / 8 * math.tau + math.pi / 8
            window(x + math.cos(a) * w * 0.34, y + math.sin(a) * w * 0.34, z + h + 3.4, 1.5, 5, a + math.pi / 2)
        cone_roof(x, y, z + h + 10, w * 0.42, spire, 8)


def hall(x, y, z, w, d, h, roof, turn=0.0, windows=8, tall=0.62):
    c, s = math.cos(turn), math.sin(turn)
    front = lambda a, b=0.0: (x + a * c + (d / 2 + b) * s, y + a * s - (d / 2 + b) * c)
    box(x, y, z - 30, w, d, h + 30, STONE, turn)
    ridge = [(-w / 2 - 1, -d / 2 - 1.2, h), (w / 2 + 1, -d / 2 - 1.2, h), (w / 2 + 1, d / 2 + 1.2, h), (-w / 2 - 1, d / 2 + 1.2, h), (-w / 2, 0, h + roof), (w / 2, 0, h + roof)]
    mesh('roof', turned(ridge, x, y, z, turn), [(0, 1, 5, 4), (2, 3, 4, 5)], SLATE)
    mesh('gable', turned(ridge, x, y, z, turn), [(1, 2, 5), (3, 0, 4)], STONE)
    for i in range(windows):
        a = -w / 2 + w * (i + 0.5) / windows
        window(*front(a), z + h * 0.24, min(3.6, w / windows * 0.5), h * tall, turn)
        if i % 2:
            px, py = front(a, -d * 0.2)
            box(px, py, z + h + roof * 0.1, 2.4, 3.4, roof * 0.36, STONE, turn)
            mesh('dormer', turned([(-1.6, -1.9, 0), (1.6, -1.9, 0), (0, -1.9, 2.6), (-1.6, 3, 0), (1.6, 3, 0), (0, 3, 2.6)], px, py, z + h + roof * 0.46, turn), [(0, 1, 2), (1, 4, 5, 2), (3, 0, 2, 5)], SLATE)
            window(*front(a, -d * 0.2 + 1.7), z + h + roof * 0.16, 1.1, roof * 0.26, turn)
    for i in range(windows + 1):
        bx, by = front(-w / 2 + w * i / windows, 0.9)
        box(bx, by, z - 26, 1.5, 2.6, h * 0.9 + 26, STONE, turn)
        drum(bx, by, z + h * 0.9, 1.0, 0.05, 6.5, STONE, 4)
    edge = [front(-w / 2, 0.6), front(w / 2, 0.6)]
    battlement(edge, z + h, 1.2)


def wall(points, z, h, windows=False):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length, turn = math.hypot(bx - ax, by - ay), math.atan2(by - ay, bx - ax)
        base = z if z is not None else min(land(ax, ay), land(bx, by))
        box((ax + bx) / 2, (ay + by) / 2, base - 26, length, 4, h + 26, STONE, turn)
        box((ax + bx) / 2, (ay + by) / 2, base + h - 1.4, length, 5, 1.2, STONE, turn)
        battlement([(ax + math.sin(turn) * 2, ay - math.cos(turn) * 2), (bx + math.sin(turn) * 2, by - math.cos(turn) * 2)], base + h - 0.2)
        if windows:
            for i in range(int(length / 7)):
                if random.random() < 0.6:
                    t = (i + 0.5) * 7 / length
                    window(ax + (bx - ax) * t + math.sin(turn) * 2.05, ay + (by - ay) * t - math.cos(turn) * 2.05, base + h - 8, 1.0, 2.8, turn)


def lantern_post(x, y):
    z = land(x, y)
    box(x, y, z - 1, 0.25, 0.25, 4.2, STONE)
    drum(x, y, z + 3.2, 0.42, 0.42, 0.95, WINDOWS[0], 8)
    lamp(x, y - 0.8, z + 4.4, 2600, 0.3)


def build_castle():
    x, y, z = CASTLE_X, CASTLE_Y, CASTLE_Z
    # The back row, which only shows above the roofs.
    round_tower(x - 66, y + 26, z, 6.5, 58, 34)
    round_tower(x - 26, y + 34, z, 8, 74, 40, turret=1)
    round_tower(x + 47, y + 24, z, 10.5, 92, 40, 0.5, turret=2)
    round_tower(x + 104, y + 24, z, 6.5, 56, 32)
    square_tower(x - 46, y + 14, z, 15, 52, 0.1, 26)
    # The keep.
    round_tower(x + 10, y + 4, z, 17, 60, 44, 0.55, turret=2)
    hall(x - 45, y - 20, z, 66, 24, 28, 24, 0.06, 9)
    round_tower(x - 80, y - 22, z, 5.2, 44, 27, 0.5)
    round_tower(x - 11, y - 25, z, 5, 42, 25, 0.5)
    hall(x + 46, y - 16, z, 46, 22, 36, 20, -0.05, 6)
    square_tower(x + 78, y - 10, z, 20, 66, -0.08)
    hall(x + 108, y - 14, z - 3, 42, 18, 20, 15, -0.1, 6)
    round_tower(x + 132, y - 18, z - 6, 8, 36, 29, 0.5)
    wall([(x - 98, y - 30), (x - 62, y - 48), (x - 8, y - 56), (x + 48, y - 54), (x + 98, y - 44), (x + 142, y - 28)], z - 6, 15, True)
    round_tower(x - 62, y - 48, z - 12, 5.5, 25, 15, 0.4)
    round_tower(x + 48, y - 54, z - 12, 6, 27, 16, 0.4)

    # Outworks further down the slope.
    for tx, ty, r, h, roof in ((-122, -62, 7.5, 30, 24), (-168, -88, 5, 20, 18), (-30, -112, 5, 17, 14), (112, -96, 6, 22, 18), (178, -50, 7, 32, 25)):
        round_tower(x + tx, y + ty, land(x + tx, y + ty), r, h, roof, 0.45)
    wall([(x - 122, y - 62), (x - 78, y - 92), (x - 30, y - 112)], None, 9)
    wall([(x + 40, y - 108), (x + 112, y - 96), (x + 178, y - 50)], None, 9)

    for tx, watts in ((-78, 1.0), (-40, 1.3), (6, 1.5), (52, 1.3), (92, 1.0), (128, 0.7)):
        flood(x + tx, y - 47, z + 8, (x + tx * 0.92, y, z + 44), 170000 * watts, 96)
        flood(x + tx + 12, y - 92, z - 26, (x + tx, y - 50, z + 8), 150000 * watts, 85)
    for tx, ty, level in ((10, -16, 62), (-26, 22, 78), (47, 10, 95), (78, -24, 68), (-46, 2, 54)):
        lamp(x + tx, y + ty - 6, z + level, 34000, 1.5)
    for t in np.linspace(0, 1, 20):
        lantern_post(x - 150 + 210 * t + 16 * math.sin(t * 9), y - 185 + 105 * t + 15 * math.sin(t * 14))
    for _ in range(26):
        tx, ty = random.uniform(-170, 190), random.uniform(-165, -62)
        if land(x + tx, y + ty) > 16:
            lamp(x + tx, y + ty, land(x + tx, y + ty) + 9, random.uniform(9000, 26000), 0.6)


def build_forest():
    dark, olive, rust = leaves('dark', (0.008, 0.017, 0.006), (0.02, 0.032, 0.01)), leaves('olive', (0.022, 0.027, 0.008), (0.055, 0.05, 0.014)), leaves('rust', (0.05, 0.026, 0.008), (0.09, 0.042, 0.012))
    kinds = [leafy_tree(f'leafy{i}', i, m) for i, m in enumerate((dark, dark, olive, olive, rust))] + [fir_tree(f'fir{i}', 40 + i, dark) for i in range(3)]
    planted = 0
    while planted < 5200:
        x, y = random.uniform(-330, 620), random.uniform(385, 640)
        t = climb(x, y)
        if not 0.015 < t < 0.985 or noise.noise(Vector((x / 26, y / 26, 3))) < -0.24:
            continue
        z = land(x, y)
        slope = math.hypot(land(x + 2, y) - z, land(x, y + 2) - z) / 2
        if slope > 1.5:
            continue
        size = random.uniform(6, 12.5) * (0.62 if t > 0.86 else 1)
        plant(random.choice(kinds), x, y, z - 0.6, size)
        planted += 1


def build_water():
    n = Nodes('water')
    n.surface.inputs['Base Color'].default_value = (0.0015, 0.006, 0.010, 1)
    n.surface.inputs['Roughness'].default_value = 0.07
    n.surface.inputs['IOR'].default_value = 1.33
    swell = n.bump(n.noise(0.11, 3, (0.5, 1, 1)), 0.5)
    n.link(n.bump(n.noise(0.62, 5, (0.55, 1, 1)), 0.13, 1.0, swell), n.surface.inputs['Normal'])
    mesh('water', [(-3000, -50, 0), (3000, -50, 0), (3000, 3500, 0), (-3000, 3500, 0)], [(0, 1, 2, 3)], n.material)


def aim_camera(location, pitch=0.0):
    data = bpy.data.cameras.new('camera')
    data.clip_end = 60000
    camera = bpy.data.objects.new('camera', data)
    camera.location = location
    camera.rotation_euler = (math.pi / 2 + pitch, 0, 0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return data


def add_sun(towards, strength, colour, angle, glossy=True):
    data = bpy.data.lights.new('sun', 'SUN')
    data.energy, data.color, data.angle = strength, colour, angle
    thing = bpy.data.objects.new('sun', data)
    thing.rotation_euler = Vector(towards).to_track_quat('Z', 'Y').to_euler()
    thing.visible_glossy = glossy
    scene.collection.objects.link(thing)


def add_world(low, high, strength):
    world = bpy.data.worlds.new('world')
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    split, ramp = nodes.new('ShaderNodeSeparateXYZ'), nodes.new('ShaderNodeValToRGB')
    links.new(nodes.new('ShaderNodeTexCoord').outputs['Generated'], split.inputs[0])
    links.new(split.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*low, 1), (*high, 1)
    ramp.color_ramp.elements[1].position = 0.55
    links.new(ramp.outputs[0], nodes['Background'].inputs['Color'])
    nodes['Background'].inputs['Strength'].default_value = strength


STONE, SLATE = stone(), slate()
WINDOWS = [glow('window', 9), glow('dim window', 5.5), glow('dark window', 2.6, (1.0, 0.36, 0.08))]
terrain('land', np.linspace(-420, 720, 900), np.linspace(370, 760, 330), land, ground())
terrain('far', np.linspace(-3600, 3600, 420), np.linspace(1400, 4200, 130), distant, far_hill())
build_castle()
build_forest()
build_water()

if __name__ == '__main__':
    OUTPUT, LAYER, SCALE, SAMPLES = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
    camera = aim_camera((0, 0, 5))
    camera.sensor_fit, camera.sensor_width, camera.lens = 'HORIZONTAL', 36, 36 * 100 / WIDTH
    camera.shift_y = (TOP + BOTTOM) / 2 / WIDTH
    scene.render.resolution_x, scene.render.resolution_y = int(2400 * SCALE), int(2400 * SCALE * (TOP - BOTTOM) / WIDTH)
    add_world((0.012, 0.062, 0.105), (0.002, 0.010, 0.022), 1.7)
    add_sun((-0.8, -0.35, 0.6), 1.5, (0.36, 0.66, 1.0), 0.05, False)
    # The moon is only visible as a reflection in the water.
    towards = Vector((-8, 80, 39.6)).normalized() * 30000
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1200, location=towards, segments=48, ring_count=24)
    moon = bpy.context.object
    moon.data.name = 'moon'
    moon.data.materials.append(glow('moon', 7, (1, 0.93, 0.8)))
    moon.visible_camera = moon.visible_shadow = moon.visible_diffuse = False

    scene.render.engine = 'CYCLES'
    try:
        devices = bpy.context.preferences.addons['cycles'].preferences
        devices.compute_device_type = 'METAL'
        devices.get_devices()
        for device in devices.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    except TypeError as error:
        print('Renders on the CPU:', error)
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = LAYER != 'lake'
    scene.cycles.max_bounces = 4
    scene.cycles.sample_clamp_indirect = 3
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    if LAYER == 'lake':
        # White where the water is, black everywhere else.
        for data in bpy.data.meshes:
            shade = 1.0 if data.name.startswith('water') else 0.0
            data.materials[0] = glow('mask', shade, (1, 1, 1))
        scene.view_settings.view_transform, scene.view_settings.look = 'Raw', 'None'

    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = OUTPUT
    bpy.ops.render.render(write_still=True)
    print('OK', LAYER)
