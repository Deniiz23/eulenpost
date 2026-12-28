"""Models a rowing boat and bakes its light into the corners of the mesh.

Usage: boat.py OUTPUT.glb SAMPLES

One unit is one metre. The bow points along +x, the water line lies at z = 0.
The vertex colours hold data: red is the light of the lantern, green the light of the night, both as square roots,
and blue tells wood (0), wool (0.25), the lantern (0.5) and its flame (1) apart.
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

OUTPUT, SAMPLES = sys.argv[1], int(sys.argv[2])
LANTERN = Vector((2.02, 0, 1.62))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def paint(name, colour, roughness):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    surface = material.node_tree.nodes['Principled BSDF']
    surface.inputs['Base Color'].default_value = (*colour, 1)
    surface.inputs['Roughness'].default_value = roughness
    return material


WOOD, WOOL, METAL = paint('wood', (0.34, 0.34, 0.34), 0.6), paint('wool', (0.13, 0.13, 0.13), 0.95), paint('metal', (0.08, 0.08, 0.08), 0.5)


def mesh(points, faces, material, part=0.0, smooth=True):
    data = bpy.data.meshes.new('part')
    data.from_pydata([tuple(p) for p in points], [], faces)
    data.materials.append(material)
    data.polygons.foreach_set('use_smooth', [smooth] * len(data.polygons))
    data.attributes.new('part', 'FLOAT', 'POINT').data.foreach_set('value', [part] * len(data.vertices))
    thing = bpy.data.objects.new('part', data)
    scene.collection.objects.link(thing)
    return thing


def skin(rings, closed=True):
    """Joins rings with the same number of points."""
    n = len(rings[0])
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n if closed else n - 1)]
    return [p for ring in rings for p in ring], faces


def tube(path, radii, material, part=0.0, sides=8):
    rings = []
    for i, p in enumerate(path):
        way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        a = way.orthogonal().normalized() if abs(way.y) > 0.99 else way.cross(Vector((0, 1, 0))).normalized()
        b = way.cross(a)
        rings.append([p + (a * math.cos(t) + b * math.sin(t)) * radii[i] for t in np.linspace(0, math.tau, sides, endpoint=False)])
    return mesh(*skin(rings), material, part)


def drum(centre, z, low, high, h, material, part, sides=8):
    top, bottom = Vector((centre.x, centre.y, z + h)), Vector((centre.x, centre.y, z))
    return tube([bottom, bottom + (top - bottom) * 0.001, top, top + Vector((0, 0, 0.001))], [0.001, low, high, 0.001], material, part, sides)


def hull():
    """Overlapping planks, a high curved bow and a lower stern."""
    stations, planks = 41, 6
    profile = []
    for side in (-1, 1):
        half = [(k / planks + d, 0.0 if d else 0.028) for k in range(planks) for d in (0.0, 0.94 / planks)]
        profile.append([(side, t, lap) for t, lap in half])
    line = profile[0][::-1] + profile[1]
    rings = []
    for i in range(stations):
        s = i / (stations - 1) * 2 - 1
        ahead, behind = max(s, 0), max(-s, 0)
        beam = 0.84 * max(0.0, 1 - ahead ** 2.3 - 0.52 * behind ** 3.2) ** 0.8 + 0.025
        rim = 0.46 + 0.62 * ahead ** 2.8 + 0.26 * behind ** 2.6
        keel = -0.3 + 0.62 * ahead ** 5 + 0.2 * behind ** 4
        ring = []
        for side, t, lap in line:
            a = t * math.pi / 2
            width = beam * math.sin(a) ** 0.7
            ring.append((s * 2.45 + 0.24 * ahead ** 3 * t, side * (width + lap * min(1, beam * 2)), rim - (rim - keel) * math.cos(a) ** 0.8))
        rings.append(ring)
    n = len(line)
    body = mesh(*skin(rings, closed=False), WOOD, smooth=False)
    body.modifiers.new('thickness', 'SOLIDIFY').thickness = 0.05
    # The flat stern has its own corners, so that its light does not run into the planks.
    edge = [Vector(p) for p in rings[0]]
    middle = Vector((edge[0].x, 0, 0.1))
    for x, turn in ((-0.02, 1), (0.05, -1)):
        board = [middle + (p - middle) * r + Vector((x, 0, 0)) for r in (1.02, 0.75, 0.5, 0.25, 0.01) for p in edge][::1]
        mesh(board, [face[::turn] for face in skin([board[i * n:(i + 1) * n] for i in range(5)])[1]], WOOD, smooth=False)
    tube([edge[0] + (edge[-1] - edge[0]) * t + Vector((0, 0, 0.03)) for t in np.linspace(0, 1, 7)], [0.05] * 7, WOOD, sides=6)
    for side in (0, n - 1):
        tube([Vector(ring[side]) + Vector((0, 0, 0.015)) for ring in rings], [0.045] * stations, WOOD, sides=6)
    for x, wide in ((-1.55, 0.62), (-0.35, 0.8), (1.0, 0.72)):
        box = [Vector((x + a * 0.16, b * wide, 0.27 + c)) for c in (0, 0.05) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        mesh(box, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], WOOD, smooth=False)


def traveller(x, side, size, seed):
    """A traveller seen from behind, in a pleated cloak and a hood whose tip hangs back."""
    height = [0.0, 0.25, 0.5, 0.66, 0.76, 0.83, 0.90, 1.00, 1.10, 1.19, 1.26, 1.29]
    depth = [0.36, 0.33, 0.27, 0.22, 0.17, 0.13, 0.145, 0.175, 0.17, 0.125, 0.06, 0.01]
    width = [0.37, 0.36, 0.34, 0.30, 0.22, 0.14, 0.145, 0.165, 0.155, 0.11, 0.05, 0.01]
    back = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.01, 0.02, 0.05, 0.10, 0.17, 0.21]
    rings = []
    for z in np.concatenate([np.linspace(0, 0.8, 13), np.linspace(0.84, 1.29, 14)]):
        d, w, b = (np.interp(z, height, column) for column in (depth, width, back))
        fold = 0.14 * np.interp(z, [0.0, 0.62, 0.8], [1, 0.35, 0])
        ring = []
        for a in np.linspace(0, math.tau, 40, endpoint=False):
            r = 1 + fold * (math.sin(a * 9 + seed + z) + 0.6 * math.sin(a * 5 + seed * 2))
            # The two lean towards each other.
            lean = -side * 0.13 * max(0.0, z - 0.3)
            ring.append((x + (math.cos(a) * d * r - b) * size, side * 0.31 + (math.sin(a) * w * r + lean) * size, 0.3 + z * size))
        rings.append(ring)
    mesh(*skin(rings), WOOL, 0.25)


hull()
traveller(-0.35, 1, 1.0, 1.0)
traveller(-0.35, -1, 0.92, 4.0)
# The stem ends in a crook that carries the lantern.
crook = [Vector(p) for p in ((2.62, 0, 0.75), (2.72, 0, 1.15), (2.74, 0, 1.5), (2.66, 0, 1.8), (2.46, 0, 1.98), (2.22, 0, 2.02), (2.06, 0, 1.95), (2.02, 0, 1.86))]
tube(crook, [0.06, 0.05, 0.042, 0.036, 0.032, 0.028, 0.024, 0.014], WOOD)
drum(LANTERN, 1.42, 0.13, 0.13, 0.035, METAL, 0.5)
drum(LANTERN, 1.74, 0.15, 0.03, 0.11, METAL, 0.5)
for k in range(4):
    a = k / 4 * math.tau + 0.4
    drum(LANTERN + Vector((math.cos(a) * 0.11, math.sin(a) * 0.11, 0)), 1.44, 0.011, 0.011, 0.31, METAL, 0.5, 4)

bpy.context.view_layer.update()
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active = scene.objects[0]
bpy.ops.object.convert(target='MESH')
bpy.ops.object.join()
boat = bpy.context.object

scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
world = scene.world = bpy.data.worlds.new('night')
world.use_nodes = True


def bake(name):
    attribute = boat.data.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    boat.data.color_attributes.active_color = attribute
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'}, target='VERTEX_COLORS')
    values = np.empty(len(boat.data.vertices) * 4, np.float32)
    boat.data.color_attributes[name].data.foreach_get('color', values)
    return values.reshape(-1, 4)[:, 0]


def light(kind, energy, **settings):
    data = bpy.data.lights.new('light', kind)
    data.energy = energy
    thing = bpy.data.objects.new('light', data)
    scene.collection.objects.link(thing)
    return thing, data


background = world.node_tree.nodes['Background']
background.inputs['Color'].default_value = (0, 0, 0, 1)
lamp, data = light('POINT', 60)
lamp.location, data.shadow_soft_size = LANTERN, 0.05
lantern = bake('lantern')
bpy.data.objects.remove(lamp)

background.inputs['Color'].default_value = (0.025, 0.025, 0.025, 1)
# Light from over the viewer's left shoulder brings out folds and planks.
sky, data = light('SUN', 0.9)
sky.rotation_euler, data.angle = Vector((-0.3, 0.9, 0.35)).to_track_quat('Z', 'Y').to_euler(), 0.15
moon, data = light('SUN', 9)
# The moon stands over the castle, ahead and a little to the left.
moon.rotation_euler, data.angle = Vector((0.88, 0.1, 0.46)).to_track_quat('Z', 'Y').to_euler(), 0.05
night = bake('night')
print('LIGHT', *(np.round(np.percentile(v, (50, 90, 99)), 3) for v in (lantern, night)))

part = np.empty(len(boat.data.vertices), np.float32)
boat.data.attributes['part'].data.foreach_get('value', part)
packed = np.stack([np.sqrt(lantern / (lantern + 0.12)), np.sqrt(np.clip(night, 0, 1)), part, np.ones_like(part)], 1).astype(np.float32)
for name in ('lantern', 'night', 'part'):
    boat.data.attributes.remove(boat.data.attributes[name])

flame = drum(LANTERN, 1.455, 0.07, 0.075, 0.27, METAL, 1.0, 10)
flame.data.attributes.remove(flame.data.attributes['part'])
for thing, values in ((boat, packed), (flame, np.tile(np.float32([0, 0, 1, 1]), (len(flame.data.vertices), 1)))):
    thing.data.color_attributes.new('light', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', values.ravel())
flame.select_set(True)
boat.select_set(True)
bpy.context.view_layer.objects.active = boat
bpy.ops.object.join()
boat.data.materials.clear()
boat.data.color_attributes.active_color = boat.data.color_attributes['light']
boat.data.polygons.foreach_set('use_smooth', [True] * len(boat.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUTPUT, use_selection=True, export_normals=False, export_texcoords=False, export_materials='NONE', export_vertex_color='ACTIVE')
print('CORNERS', len(boat.data.vertices))
