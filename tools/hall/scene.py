"""Fills Blender with the hall: materials, flames, moon and cup."""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import gate
import hall
import paint
from carving import blur
from shapes import Shape

# The same warm and cold colours as in `tools/landscape`, so that the hall matches the castle.
WARM = (1.0, 0.43, 0.12)
MOON = (0.36, 0.66, 1.0)
#: Direction of the moon: ahead to the left, so that its beams cross the hall.
MOONWARD = np.array((-0.72, 0.60, -0.36))
METRES = 12.0


def turned(points):
    """From the hall (y up) to Blender (z up)."""
    return np.asarray(points, float)[..., [0, 2, 1]] * (1, -1, 1)


class Nodes:
    """Shorthand for shader nodes, as in `tools/landscape`."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.surface = self.tree.nodes['Principled BSDF']

    def link(self, value, socket):
        if hasattr(value, 'links'):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = (*value, 1) if isinstance(value, tuple) and len(value) == 3 and socket.type == 'RGBA' else value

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
        return self.add('MapRange', {'Value': value, 'From Min': low, 'From Max': high, 'To Min': to_low, 'To Max': to_high}, interpolation_type='SMOOTHSTEP').outputs[0]

    def place(self):
        return self.add('NewGeometry').outputs['Position']

    def uv(self):
        return self.add('UVMap', uv_map='uv').outputs[0]

    def noise(self, scale, detail=6.0, stretch=(1, 1, 1), where=None, rough=0.5):
        place = self.add('Mapping', {'Vector': where or self.place(), 'Scale': stretch}).outputs[0]
        return self.add('TexNoise', {'Vector': place, 'Scale': scale, 'Detail': detail, 'Roughness': rough}).outputs['Fac']

    def mix(self, factor, a, b, blend='MIX'):
        node = self.add('Mix', data_type='RGBA', blend_type=blend)
        for value, index in ((factor, 0), (a, 6), (b, 7)):
            self.link(value, node.inputs[index])
        return node.outputs[2]

    def grey(self, value):
        return self.add('CombineColor', {0: value, 1: value, 2: value}).outputs[0]

    def picture(self, pixels, low=(0, 0), high=(1, 1), beyond='REPEAT', turn=0.0):
        """An array as a texture that fills the texture coordinates from `low` to `high`."""
        if pixels.shape[2] == 3:
            pixels = np.concatenate([pixels, np.ones_like(pixels[..., :1])], 2)
        image = bpy.data.images.new('picture', pixels.shape[1], pixels.shape[0], alpha=True, float_buffer=True, is_data=True)
        image.pixels.foreach_set(pixels[::-1].astype(np.float32).ravel())
        image.pack()
        scale = [1 / (b - a) for a, b in zip(low, high)]
        where = self.add('Mapping', {'Vector': self.uv(), 'Scale': (*scale, 1), 'Location': (-low[0] * scale[0], -low[1] * scale[1], 0), 'Rotation': (0, 0, turn)}).outputs[0]
        return self.add('TexImage', {'Vector': where}, image=image, extension=beyond)

    def masonry(self, *stones, turn=0.0):
        node = self.picture(paint.masonry(4096, METRES, *stones), high=(METRES, METRES), turn=turn)
        parts = self.add('SeparateColor', {0: node.outputs['Color']})
        return parts.outputs[0], parts.outputs[1], parts.outputs[2], node.outputs['Alpha']

    def bump(self, height, distance, normal=None, strength=1.0):
        inputs = {'Height': height, 'Distance': distance, 'Strength': strength}
        if normal:
            inputs['Normal'] = normal
        return self.add('Bump', inputs).outputs[0]

    def worn(self, radius):
        """1 along worn edges and 0 on flat faces, together with the normal rounded there."""
        bevel = self.add('Bevel', {'Radius': radius}, samples=4).outputs[0]
        straight = self.add('VectorMath', {0: bevel, 1: self.add('NewGeometry').outputs['Normal']}, operation='DOT_PRODUCT').outputs['Value']
        return self.span(straight, 0.995, 0.86), bevel

    def finish(self, colour, normal=None, rough=0.9, metal=0.0):
        self.link(colour, self.surface.inputs['Base Color'])
        self.link(rough, self.surface.inputs['Roughness'])
        self.link(metal, self.surface.inputs['Metallic'])
        if normal:
            self.link(normal, self.surface.inputs['Normal'])
        return self.material


def weather(n, colour):
    """Streaks of rain, patches of soot, and dust on everything that faces up."""
    streaks = n.span(n.noise(0.9, 7, (1, 1, 0.16)), 0.36, 0.64, 0.42, 1.0)
    clouds = n.span(n.noise(0.33, 5), 0.32, 0.68, 0.55, 1.12)
    colour = n.mix(1.0, colour, n.grey(n.math('MULTIPLY', streaks, clouds)), 'MULTIPLY')
    up = n.add('SeparateXYZ', {0: n.add('NewGeometry').outputs['Normal']}).outputs['Z']
    dust = n.math('MULTIPLY', n.span(up, 0.35, 0.9), n.span(n.noise(3.0, 5), 0.3, 0.6))
    return n.mix(n.math('MULTIPLY', dust, 0.55), colour, (0.20, 0.18, 0.155))


def stone():
    n = Nodes('stone')
    height, shade, joints, hue = n.masonry((0.27, 0.5), (0.45, 1.3), 0.009, 0.022, 3)
    colour = n.mix(shade, (0.085, 0.072, 0.058), (0.235, 0.20, 0.158))
    colour = n.mix(n.span(hue, 0.55, 1.0, 0.0, 0.6), colour, (0.135, 0.128, 0.122))
    colour = n.mix(n.math('MULTIPLY', n.noise(14.0, 8), 0.5), colour, (0.075, 0.062, 0.05))
    colour = n.mix(n.math('MULTIPLY', joints, 0.75), colour, (0.03, 0.026, 0.021))
    return n.finish(weather(n, colour), n.bump(n.noise(38.0, 6), 0.004, n.bump(height, 1.0)), 0.86)


def dressed():
    n = Nodes('dressed stone')
    along = n.add('SeparateXYZ', {0: n.uv()}).outputs['X']
    edge, soft = n.worn(0.014)
    # Drums and voussoirs, each with its own shade.
    block = n.math('ADD', n.math('DIVIDE', along, 0.57), 0.31)
    joint = n.span(n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', block), 0.5)), 0.4925, 0.4975)
    lot = n.add('TexWhiteNoise', {'W': n.math('FLOOR', block)}, noise_dimensions='1D').outputs['Value']
    colour = n.mix(lot, (0.125, 0.105, 0.083), (0.225, 0.192, 0.152))
    colour = n.mix(n.math('MULTIPLY', n.noise(9.0, 8), 0.55), colour, (0.08, 0.067, 0.054))
    colour = n.mix(n.math('MULTIPLY', joint, 0.7), colour, (0.03, 0.026, 0.021))
    colour = n.mix(n.math('MULTIPLY', edge, 0.6), weather(n, colour), (0.30, 0.26, 0.21))
    return n.finish(colour, n.bump(n.noise(30.0, 6), 0.004, n.bump(n.noise(5.0, 5), 0.02, soft)), 0.82)


def leaves():
    n = Nodes('carved leaves')
    hollow = n.add('SeparateXYZ', {0: n.uv()}).outputs['X']
    colour = n.mix(n.math('MULTIPLY', n.noise(9.0, 8), 0.6), (0.27, 0.23, 0.18), (0.11, 0.092, 0.073))
    return n.finish(n.mix(hollow, colour, (0.02, 0.017, 0.014)), n.bump(n.noise(30.0, 6), 0.004), 0.82)


def flags():
    n = Nodes('flagstones')
    # The rows run along the hall, towards the cup.
    height, shade, joints, hue = n.masonry((0.6, 1.05), (0.7, 1.5), 0.012, 0.03, 12, turn=math.pi / 2)
    colour = n.mix(shade, (0.030, 0.030, 0.031), (0.106, 0.101, 0.093))
    colour = n.mix(n.span(hue, 0.6, 1.0, 0.0, 0.5), colour, (0.062, 0.064, 0.066))
    colour = n.mix(n.math('MULTIPLY', n.noise(6.0, 8), 0.6), colour, (0.03, 0.026, 0.022))
    colour = n.mix(n.math('MULTIPLY', joints, 0.8), colour, (0.012, 0.010, 0.009))
    # Worn smooth, except in the joints.
    rough = n.math('ADD', n.span(n.noise(1.1, 6), 0.3, 0.7, 0.24, 0.42), n.math('MULTIPLY', joints, 0.4))
    return n.finish(colour, n.bump(n.noise(2.6, 3), 0.004, n.bump(height, 0.16)), rough)


def slate():
    n = Nodes('dark stone')
    edge, soft = n.worn(0.010)
    vein = n.span(n.math('ABSOLUTE', n.math('SUBTRACT', n.noise(1.7, 9), 0.5)), 0.0, 0.018, 1.0, 0.0)
    colour = n.mix(n.noise(5.0, 8), (0.010, 0.0098, 0.0115), (0.034, 0.032, 0.036))
    colour = n.mix(n.math('MULTIPLY', vein, 0.25), colour, (0.10, 0.095, 0.10))
    colour = n.mix(n.math('MULTIPLY', edge, 0.55), colour, (0.13, 0.12, 0.125))
    return n.finish(colour, n.bump(n.noise(26.0, 5), 0.0012, n.bump(n.noise(3.0, 4), 0.012, soft)), n.span(n.noise(2.4, 6), 0.3, 0.7, 0.22, 0.40))


def oak():
    n = Nodes('oak')
    edge, soft = n.worn(0.008)
    grain = n.noise(9.0, 7, (0.55, 9.0, 1), n.uv(), 0.62)
    colour = n.mix(n.span(grain, 0.3, 0.72), (0.016, 0.0088, 0.0048), (0.082, 0.047, 0.024))
    colour = n.mix(n.span(n.noise(0.8, 4), 0.35, 0.65, 0.0, 0.5), colour, (0.018, 0.0105, 0.006))
    colour = n.mix(n.math('MULTIPLY', edge, 0.5), colour, (0.13, 0.08, 0.045))
    return n.finish(colour, n.bump(grain, 0.006, soft), 0.46)


def carved(name, colour, white=False):
    """Takes its colour from `gate.py`. With `white` the camera sees it white, because the picture of the doors records only the light."""
    n = Nodes(name)
    n.surface.inputs['Specular IOR Level'].default_value = 0.0 if white else 0.4
    colour = n.picture(colour, beyond='EXTEND').outputs['Color']
    return n.finish(n.mix(n.add('LightPath').outputs['Is Camera Ray'], colour, (0.8, 0.8, 0.8)) if white else colour, None, 1.0 if white else 0.7)


def metal(name, colour, rough):
    n = Nodes(name)
    spots = n.noise(18.0, 6)
    return n.finish(n.mix(n.span(spots, 0.4, 0.75, 0.0, 0.7), colour, tuple(c * 0.25 for c in colour)), n.bump(spots, 0.002), n.span(spots, 0.3, 0.7, rough, rough + 0.25), 1.0)


def wax():
    n = Nodes('wax')
    n.surface.inputs['Subsurface Weight'].default_value = 0.6
    n.surface.inputs['Subsurface Radius'].default_value = (0.03, 0.015, 0.006)
    return n.finish((0.68, 0.56, 0.40), None, 0.45)


def glass():
    """Dark from inside. Every pane is tilted a little, so that each mirrors a different candle."""
    n = Nodes('glass')
    u, v = (n.add('SeparateXYZ', {0: n.uv()}).outputs[k] for k in 'XY')
    a = n.math('FLOOR', n.math('ADD', n.math('DIVIDE', u, 0.125), n.math('DIVIDE', v, 0.19)))
    b = n.math('FLOOR', n.math('SUBTRACT', n.math('DIVIDE', u, 0.125), n.math('DIVIDE', v, 0.19)))
    lot = n.add('TexWhiteNoise', {0: n.add('CombineXYZ', {0: a, 1: b}).outputs[0]}).outputs['Color']
    tilt = n.add('VectorMath', {0: lot, 1: (-0.5, -0.5, -0.5)}, operation='ADD').outputs[0]
    tilt = n.add('VectorMath', {0: tilt, 'Scale': 0.10}, operation='SCALE').outputs[0]
    normal = n.add('VectorMath', {0: n.add('VectorMath', {0: n.add('NewGeometry').outputs['Normal'], 1: tilt}, operation='ADD').outputs[0]}, operation='NORMALIZE').outputs[0]
    picture = None
    for shift, w in ((0, hall.CHOIR_WINDOW), (10, hall.NAVE_WINDOW)):
        shape = w['a'], w['sill'], w['spring'], w['apex'], w['lights']
        painted = n.picture(paint.window(*shape, hall.circles(w['a'], w['spring'], w['apex'], w['lights'])), (shift - w['a'], w['sill']), (shift + w['a'], w['apex']), 'CLIP').outputs['Color']
        picture = n.mix(1.0, picture, painted, 'ADD') if picture else painted
    picture = n.mix(1.0, picture, n.grey(n.span(n.noise(2.2, 7), 0.3, 0.7, 0.35, 1.0)), 'MULTIPLY')
    n.link(picture, n.surface.inputs['Emission Color'])
    n.finish((0.006, 0.007, 0.009), n.bump(n.noise(7.0, 3), 0.004, normal), 0.09)
    # Shadow rays pass through in the colours of the glass, so that the moonlight is tinted.
    beam = n.add('LightPath').outputs['Is Shadow Ray']
    through = n.add('BsdfTransparent', {0: n.mix(1.0, picture, (2.2, 2.2, 2.2), 'MULTIPLY')}).outputs[0]
    n.link(n.add('MixShader', {0: beam, 1: n.surface.outputs[0], 2: through}).outputs[0], n.tree.nodes['Material Output'].inputs['Surface'])
    return n.material


def lit():
    """A window with light behind it, seen from outside: leaded panes of amber, some of ruby and blue."""
    n = Nodes('lit glass')
    x, y, z = (n.add('SeparateXYZ', {0: n.place()}).outputs[k] for k in 'XYZ')
    a = n.math('ADD', n.math('DIVIDE', x, 0.11), n.math('DIVIDE', z, 0.16))
    b = n.math('SUBTRACT', n.math('DIVIDE', x, 0.11), n.math('DIVIDE', z, 0.16))
    lot = n.add('SeparateColor', {0: n.add('TexWhiteNoise', {0: n.add('CombineXYZ', {0: n.math('FLOOR', a), 1: n.math('FLOOR', b)}).outputs[0]}).outputs['Color']})
    lead = [n.span(n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', c), 0.5)), 0.40, 0.46, 1.0, 0.0) for c in (a, b)]
    colour = n.mix(lot.outputs[0], (0.95, 0.34, 0.07), (1.0, 0.60, 0.22))
    colour = n.mix(n.span(lot.outputs[1], 0.80, 0.82), colour, (0.85, 0.07, 0.03))
    colour = n.mix(n.span(lot.outputs[1], 0.93, 0.94), colour, (0.12, 0.28, 0.75))
    glow = n.math('MULTIPLY', n.math('MULTIPLY', *lead), n.span(n.noise(0.9, 4), 0.3, 0.7, 0.35, 1.1))
    n.link(n.mix(1.0, colour, n.grey(glow), 'MULTIPLY'), n.surface.inputs['Emission Color'])
    return n.finish((0.01, 0.01, 0.012), None, 0.2)


def linen():
    n = Nodes('cloth')
    n.surface.inputs['Sheen Weight'].default_value = 0.4
    height = n.add('SeparateXYZ', {0: n.place()}).outputs['Z']
    hem = n.span(n.math('ABSOLUTE', n.math('SUBTRACT', height, hall.DAIS + 0.8 - 0.62)), 0.018, 0.024, 1.0, 0.0)
    return n.finish(n.mix(hem, (0.030, 0.020, 0.018), (0.36, 0.22, 0.07)), n.bump(n.noise(160.0, 2), 0.001), 0.8)


MAKERS = {hall.STONE: stone, hall.DRESSED: dressed, hall.LEAVES: leaves, hall.FLAGS: flags, hall.SLATE: slate, hall.OAK: oak, hall.WAX: wax, hall.GLASS: glass, hall.LIT: lit, hall.LINEN: linen,
          hall.IRON: lambda: metal('iron', (0.055, 0.048, 0.043), 0.42), hall.GOLD: lambda: metal('gold', (0.72, 0.44, 0.16), 0.24), hall.PEWTER: lambda: metal('pewter', (0.36, 0.34, 0.31), 0.32)}


def mesh(name, shape, materials):
    points, faces, material, uv = shape.arrays()
    data = bpy.data.meshes.new(name)
    data.vertices.add(len(points))
    data.vertices.foreach_set('co', turned(points).ravel())
    data.loops.add(faces.size)
    data.loops.foreach_set('vertex_index', faces.ravel())
    data.polygons.add(len(faces))
    data.polygons.foreach_set('loop_start', np.arange(0, faces.size, 3))
    data.polygons.foreach_set('loop_total', np.full(len(faces), 3))
    for made in materials.values():
        data.materials.append(made)
    slots = {key: k for k, key in enumerate(materials)}
    data.polygons.foreach_set('material_index', np.array([slots.get(m, 0) for m in range(max(slots) + 1)])[material])
    layer = data.uv_layers.new(name='uv')
    layer.data.foreach_set('uv', uv[faces.ravel()].ravel())
    data.update()
    data.shade_smooth()
    data.set_sharp_from_angle(angle=math.radians(38))
    data.validate()
    thing = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(thing)
    return thing


def relief(name, r, side, face, material):
    """A carving as a grid of heights over a wall. `side` is -1 for the mirror image."""
    rows, columns = r.h.shape
    points = np.stack([side * r.x / 100, r.y / 100, face + r.h / 100], -1).reshape(-1, 3)
    k = np.arange(rows * columns).reshape(rows, columns)
    quads = np.stack([k[1:, :-1], k[1:, 1:], k[:-1, 1:], k[:-1, :-1]], -1)[:, :, ::side]
    # Keeps a small margin beyond the edge.
    quads = quads[blur(r.wood, 3)[1:, 1:] > 0.02]
    data = bpy.data.meshes.new(name)
    data.vertices.add(len(points))
    data.vertices.foreach_set('co', turned(points).ravel())
    data.loops.add(quads.size)
    data.loops.foreach_set('vertex_index', quads.ravel())
    data.polygons.add(len(quads))
    data.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4))
    data.polygons.foreach_set('loop_total', np.full(len(quads), 4))
    data.materials.append(material)
    uv = np.stack([(r.x - r.x[0, 0]) / r.step / (columns - 1), (r.y - r.y[-1, 0]) / r.step / (rows - 1)], -1).reshape(-1, 2)
    data.uv_layers.new(name='uv').data.foreach_set('uv', uv[quads.ravel()].ravel())
    data.update()
    data.shade_smooth()
    thing = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(thing)
    return thing


def lamp(kind, group, place, watts, colour, size=0.05):
    light = bpy.data.lights.new(group, kind)
    light.energy, light.color = watts, colour
    if kind == 'POINT':
        light.shadow_soft_size = size
    thing = bpy.data.objects.new(group, light)
    thing.location = turned(place)
    thing['group'] = group
    bpy.context.collection.objects.link(thing)
    return thing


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
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 5
    scene.cycles.sample_clamp_indirect = 4.0
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    scene.view_settings.view_transform = 'Raw'
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '16'
    scene.render.use_persistent_data = True
    world = bpy.data.worlds.new('sky')
    world.use_nodes = True
    scene.world = world
    return scene


def fill():
    """Builds everything. Returns the Blender objects by name, the shapes by name, and the leaves of the doors."""
    materials = {key: make() for key, make in MAKERS.items()}
    parts = hall.build()
    parts['wax'] = Shape()
    for x, y, z, size, watts, tall, r in hall.flames:
        if tall:
            parts['wax'].lathe(x, z, [(r * 1.25, y - tall), (r * 1.1, y - tall * 0.7), (r, y - tall * 0.2), (r * 1.06, y - 0.006), (r * 0.8, y), (0, y - 0.008)], hall.WAX, 10)
        # Floating candles have no watts of their own. There are many of them, so each gives little light.
        fire = lamp('POINT', 'warm', (x, y + size * 0.55, z), watts or 0.9, WARM, size * 0.35)
        # The fires outside carry their side, so that the doors can be rendered with each side on its own.
        if z > 0:
            fire['side'] = 'left' if x < 0 else 'right'
    things = {name: mesh(name, shape, materials) for name, shape in parts.items()}
    moon = lamp('SUN', 'moon', (0, 0, 0), 1.0, MOON)
    moon.data.angle = math.radians(1.2)
    moon.rotation_euler = Vector(turned(MOONWARD)).to_track_quat('Z', 'Y').to_euler()
    # The light in the bowl and the flame above it. The foot of the cup throws a shadow on the plinth.
    x, y, z = hall.CUP
    lamp('POINT', 'cup', (x, y + 1.07, z), 60.0, (1, 1, 1), 0.24)
    lamp('POINT', 'cup', (x, y + 1.55, z), 40.0, (1, 1, 1), 0.12)
    # Stands for the light that crystal and steps reflect onto the carving of the plinth.
    lamp('POINT', 'cup', (x, y + 0.5, z + 1.7), 5.0, (1, 1, 1), 0.5)
    foot = Shape()
    foot.lathe(x, z, [(0.456, y + 0.001), (0.456, y + 0.05), (0.36, y + 0.15), (0.16, y + 0.4), (0.08, y + 0.45), (0.08, y + 0.72), (0.24, y + 0.86)], hall.SLATE, 6)
    things['foot'] = mesh('foot', foot, materials)
    things['foot'].visible_camera = False
    # The light that falls out through the open doors.
    way = lamp('AREA', 'door', (0, 3.4, -0.6), 900.0, WARM)
    way.data.shape, way.data.size, way.data.size_y = 'RECTANGLE', 4.0, 6.4
    way.rotation_euler = Vector(turned((0, -0.18, 1))).to_track_quat('-Z', 'Y').to_euler()
    leaves = {name: gate.leaf(name) for name in gate.BEASTS}
    for name, r in leaves.items():
        things[name] = relief(name, r, -1 if name == 'door' else 1, gate.FACE, carved(name, r.colour, True))
        things[name]['group'] = 'not door'
    # The carving of the front lies in openings of its wall.
    corner, shields = gate.corner(), gate.shields()
    wall = hall.FRONT.o[2]
    stone = carved('carved stone', corner.colour)
    for k, side in enumerate((1, -1)):
        things[('front', 'corner', k)] = relief('corner', corner, side, wall, stone)
    things[('front', 'shields', 0)] = relief('shields', shields, 1, wall, carved('shields', shields.colour))
    things['court'] = court()
    # The app draws the night sky in place of a ceiling. This lid is rendered only with the moon, so that moonlight enters through the windows alone.
    lid = Shape()
    lid.grid([[(-9, 11.05, z), (-7, 11.05, z), (0, 18.6, z), (7, 11.05, z), (9, 11.05, z)] for z in (2, -52)], hall.OAK)
    things['lid'] = mesh('lid', lid, materials)
    things['lid'].visible_camera = things['lid'].visible_glossy = False
    things['lid']['group'] = 'moon'
    return things, parts, leaves


def court():
    """What `tools/castle` builds around the front: towers, wings, and the fires along the way. The camera does not see it, but the pictures show its shadows and its light."""
    sys.path.append(str(Path(__file__).resolve().parent.parent / 'castle'))
    import castle
    import ward
    from model import Model

    around = Model()
    ward.build(around, castle.Lights(np.array([(9999.0, 0, 0, 0)])))
    walls = [patch for patch in around.patches if patch.part != 'shell' and patch.kind != 'glass']
    first = np.cumsum([0] + [len(patch.points) for patch in walls])
    data = bpy.data.meshes.new('court')
    data.from_pydata(turned(np.concatenate([patch.points for patch in walls]) - ward.HALL).tolist(), [], np.concatenate([patch.faces + k for patch, k in zip(walls, first)]).tolist())
    n = Nodes('court')
    data.materials.append(n.finish((0.13, 0.112, 0.09)))
    for x, y, z, watts, size, _ in around.lamps:
        lamp('POINT', 'warm', np.array((x, y, z)) - ward.HALL, watts, WARM, size)['court'] = True
    thing = bpy.data.objects.new('court', data)
    thing['court'] = True
    thing.visible_camera = False
    bpy.context.collection.objects.link(thing)
    return thing


def place_material():
    """Shows where in the hall a pixel lies, moved so that no number is negative."""
    n = Nodes('place')
    shifted = n.add('VectorMath', {0: n.place(), 1: (100, 100, 100)}, operation='ADD').outputs[0]
    n.link(n.add('Emission', {'Color': shifted}).outputs[0], n.tree.nodes['Material Output'].inputs['Surface'])
    return n.material


def light(group, dull=False, outside=False):
    """Leaves one group of lights on. `dull` takes the gloss from the floor, because the picture from above would record reflections that are never seen from there.

    The court is there only for pictures from `outside`. Its towers would block the moonlight in the first windows of the hall.
    """
    for name in ('flagstones', 'dark stone', 'dressed stone'):
        bpy.data.materials[name].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0.0 if dull else 0.5
    for thing in bpy.data.objects:
        if 'group' in thing:
            kind = thing['group']
            thing.hide_render = kind == 'not ' + group if kind.startswith('not ') else group not in (kind, thing.get('side'))
        if 'court' in thing:
            thing.hide_render = not outside or 'group' in thing and thing.hide_render
    sky = bpy.context.scene.world.node_tree.nodes['Background'].inputs
    sky[0].default_value = (0.03, 0.10, 0.20, 1)
    sky[1].default_value = {'moon': 0.12, 'ambient': 1.0}.get(group, 0.0)
    if group == 'ambient':
        sky[0].default_value = (1, 1, 1, 1)
    for name, shines in (('glass', 'glass'), ('lit glass', 'warm')):
        bpy.data.materials[name].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = float(group == shines)


def shoot(path, width, height, samples):
    """Renders and returns the light as numbers, top row first."""
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.cycles.samples = samples
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    pixels = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4)[::-1]
