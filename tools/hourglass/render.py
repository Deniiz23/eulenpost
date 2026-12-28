"""Renders the hourglasses that show the points.

Usage: render.py OUTPUT.png frame|STONES|STONES-top SAMPLES

Frame and gems share one camera. The page puts the frame on top, cuts the gems off at the current level and
hides the cut behind the heap ("top"), whose surface lies in the middle of its picture.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

OUTPUT, KIND, SAMPLES = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
FRAME = (3.4, 1.6) if KIND.endswith('-top') else (3.4, 9.6)
PIXELS_PER_UNIT = 80
rng = np.random.default_rng(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, **inputs):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    shader = result.node_tree.nodes['Principled BSDF']
    for key, value in inputs.items():
        shader.inputs[key.replace('_', ' ')].default_value = value
    return result


def add(name, mesh, surface):
    result = bpy.data.objects.new(name, mesh)
    mesh.materials.append(surface)
    scene.collection.objects.link(result)
    return result


def lathe(name, profile, surface, around=128):
    """Turns a list of (radius, height) around the vertical axis."""
    angle = np.linspace(0, 2 * math.pi, around, endpoint=False)
    points = [(r * math.cos(a), r * math.sin(a), z) for r, z in profile for a in angle]
    faces = [
        (i * around + a, i * around + (a + 1) % around, (i + 1) * around + (a + 1) % around, (i + 1) * around + a)
        for i in range(len(profile) - 1)
        for a in range(around)
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    return add(name, mesh, surface)


def soft(points, steps=14):
    """Rounds a coarse profile (Catmull-Rom)."""
    p = [points[0], *points, points[-1]]
    result = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, steps, endpoint=False):
            result.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t**2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3) for k in (0, 1)))
    return [*result, points[-1]]


GOLD = material('gold', Base_Color=(0.83, 0.52, 0.17, 1), Metallic=1.0, Roughness=0.24)
BRONZE = material('bronze', Base_Color=(0.5, 0.29, 0.12, 1), Metallic=1.0, Roughness=0.3)
LAMP = material('lamp', Emission_Color=(1, 0.86, 0.62, 1), Emission_Strength=9.0)


# Inner radius of the glass above and below the bronze collar, which hides the waist.
BULB = np.array(soft([(0.36, 0.0), (0.38, 0.55), (0.52, 1.2), (0.8, 1.95), (1.1, 2.65), (1.27, 3.2), (1.25, 3.6), (1.02, 3.95), (0.62, 4.14), (0.3, 4.2)]))
TOP = 4.2


def bulb(height):
    return float(np.interp(abs(height), BULB[:, 1], BULB[:, 0]))


def glass():
    surface = bpy.data.materials.new('glass')
    surface.use_nodes = True
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    nodes.clear()
    out, mix = nodes.new('ShaderNodeOutputMaterial'), nodes.new('ShaderNodeMixShader')
    clear, shine, facing = nodes.new('ShaderNodeBsdfTransparent'), nodes.new('ShaderNodeBsdfGlossy'), nodes.new('ShaderNodeFresnel')
    clear.inputs[0].default_value = (0.93, 0.96, 0.98, 1)
    shine.inputs['Roughness'].default_value = 0.04
    facing.inputs[0].default_value = 1.3
    # Full reflection at the rim would show the dark background and hide the gems.
    weaker = nodes.new('ShaderNodeMath')
    weaker.operation = 'MULTIPLY'
    weaker.inputs[1].default_value = 0.65
    links.new(facing.outputs[0], weaker.inputs[0])
    links.new(weaker.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(shine.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])
    lathe('glass', [(bulb(z) + 0.05, z) for z in np.linspace(-TOP, TOP, 240)], surface)


def ring(z, radius, thickness, surface):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=thickness, major_segments=128, minor_segments=24, location=(0, 0, z))
    bpy.ops.object.shade_smooth()
    bpy.context.object.data.materials.append(surface)


def tube(points, thickness, surface):
    curve = bpy.data.curves.new('tube', 'CURVE')
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = '3D', thickness, 8, 24
    spline = curve.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for point, (x, z) in zip(spline.points, points):
        point.co = (x, 0, z, 1)
    spline.use_endpoint_u, spline.order_u = True, 4
    add('tube', curve, surface)


def frame():
    glass()
    # The collar around the waist, with a spool on either side that carries the glass.
    collar = [(0.4, -0.52), (0.58, -0.52), (0.62, -0.46), (0.62, -0.38), (0.54, -0.33), (0.54, 0.33), (0.62, 0.38), (0.62, 0.46), (0.58, 0.52), (0.4, 0.52)]
    lathe('collar', collar, BRONZE)
    for z in (-0.42, 0.42):
        ring(z, 0.6, 0.045, GOLD)
    spool = soft([(0.0, 0.5), (0.2, 0.5), (0.17, 0.75), (0.14, 0.95), (0.2, 1.15), (0.36, 1.3), (0.4, 1.36), (0.4, 1.46), (0.3, 1.5), (0.0, 1.52)])
    for side in (-1, 1):
        lathe('spool', spool, BRONZE, 64).rotation_euler = (0, side * math.pi / 2, 0)
        # Slender brackets follow the glass up and down.
        for up in (-1, 1):
            line = [(0.72, 0.16), (1.0, 0.45), (0.9, 0.9), (0.78, 1.35), (0.98, 1.9), (1.2, 2.5), (1.36, 3.0), (1.33, 3.35), (1.24, 3.4)]
            tube([(side * x, up * z) for x, z in line], 0.05, BRONZE)
    for side in (-1, 1):
        cap = [(0.0, 4.12), (0.5, 4.12), (0.56, 4.18), (0.56, 4.26), (0.42, 4.32), (0.4, 4.42), (0.22, 4.47), (0.0, 4.48)]
        lathe('cap', [(r, side * z) for r, z in cap], BRONZE)
        # A lamp in each cap lights the stones.
        lamp = lathe('lamp', [(0.0, side * 4.04), (0.42, side * 4.05), (0.42, side * 4.11), (0.0, side * 4.11)], LAMP)
        lamp.visible_shadow = False


def gems(color, bright, places):
    # Smooth pebbles of glass, lit from behind by the lamps.
    surface = material('gem', Roughness=0.06, IOR=1.5, Coat_Weight=1.0)
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    shader = nodes['Principled BSDF']
    # Every stone gets its own shade, and some glow brighter.
    which, shade, glow = nodes.new('ShaderNodeObjectInfo'), nodes.new('ShaderNodeValToRGB'), nodes.new('ShaderNodeValToRGB')
    ramp = shade.color_ramp
    ramp.elements[0].color = (*[c * 0.25 for c in color], 1)
    ramp.elements[1].color = (*bright, 1)
    ramp.elements.new(0.72).color = (*color, 1)
    glow.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1)
    glow.color_ramp.elements[1].color = (1, 1, 1, 1)
    glow.color_ramp.elements.new(0.7).color = (0.3, 0.3, 0.3, 1)
    links.new(which.outputs['Random'], shade.inputs[0])
    links.new(which.outputs['Random'], glow.inputs[0])
    for socket in ('Base Color', 'Emission Color'):
        links.new(shade.outputs[0], shader.inputs[socket])
    links.new(glow.outputs[0], shader.inputs['Emission Strength'])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=0.125)
    bpy.ops.object.shade_smooth()
    stone = bpy.context.object
    stone.data.materials.append(surface)
    for place in places():
        copy = bpy.data.objects.new('gem', stone.data)
        copy.location = place
        copy.rotation_euler = rng.uniform(0, 6.28, 3)
        copy.scale = Vector(rng.uniform(0.75, 1.15, 3))
        scene.collection.objects.link(copy)
    bpy.data.objects.remove(stone)


STEP = 0.175


def filling():
    """Both bulbs full to the brim."""
    for z in np.arange(-TOP + 0.14, TOP - 0.1, STEP * 0.82):
        reach = bulb(z) - 0.17
        if abs(z) < 0.5:
            continue
        for x in np.arange(-reach, reach + STEP, STEP):
            # Only the visible layers.
            for depth in range(3):
                px = x + rng.uniform(-0.07, 0.07)
                if abs(px) <= reach:
                    yield px, -math.sqrt(max(reach**2 - px**2, 0)) + 0.05 + depth * 0.2, z + rng.uniform(-0.07, 0.07)


def heap():
    """The surface: poured stones lie higher in the middle and at uneven heights."""
    reach = 1.16
    for layer in range(4):
        for x in np.arange(-reach, reach + STEP, STEP):
            for y in np.arange(-reach, reach + STEP, STEP):
                px, py = x + rng.uniform(-0.06, 0.06), y + rng.uniform(-0.06, 0.06)
                r = math.hypot(px, py) / reach
                if r <= 1:
                    yield px, py, 0.2 - 0.34 * r**1.5 - layer * STEP * 0.8 + rng.uniform(-0.07, 0.07)


def light(location, energy, color, size, target=(0, 0, 0)):
    data = bpy.data.lights.new('light', 'AREA')
    data.energy, data.color, data.size = energy, color, size
    lamp = bpy.data.objects.new('light', data)
    lamp.location = location
    lamp.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(lamp)


STONES = {
    'rubies': ((0.7, 0.004, 0.03), (1, 0.09, 0.14)),
    'ambers': ((0.95, 0.27, 0.008), (1, 0.6, 0.12)),
    'sapphires': ((0.008, 0.07, 0.8), (0.12, 0.38, 1)),
    'emeralds': ((0.004, 0.42, 0.09), (0.1, 0.95, 0.36)),
}
if KIND == 'frame':
    frame()
else:
    gems(*STONES[KIND.removesuffix('-top')], heap if KIND.endswith('-top') else filling)

# Candlelight from the right, moonlight from the left, and two weaker lights for reflections.
light((6, -7, 3), 900, (1, 0.68, 0.36), 2.5)
light((-7, -6, 6), 700, (0.62, 0.8, 1), 3)
light((0, 5, 7), 160, (1, 0.8, 0.55), 4)
light((3, -9, -4), 160, (1, 0.6, 0.3), 1.2)

world = bpy.data.worlds.new('night')
world.use_nodes = True
nodes, links = world.node_tree.nodes, world.node_tree.links
sky, ramp, where = nodes.new('ShaderNodeTexGradient'), nodes.new('ShaderNodeValToRGB'), nodes.new('ShaderNodeTexCoord')
turn = nodes.new('ShaderNodeMapping')
turn.inputs['Rotation'].default_value = (0, math.radians(90), 0)
links.new(where.outputs['Generated'], turn.inputs[0])
links.new(turn.outputs[0], sky.inputs[0])
links.new(sky.outputs[0], ramp.inputs[0])
ramp.color_ramp.elements[0].color = (0.02, 0.05, 0.09, 1)
ramp.color_ramp.elements[1].color = (0.3, 0.22, 0.14, 1)
links.new(ramp.outputs[0], nodes['Background'].inputs[0])
nodes['Background'].inputs[1].default_value = 0.6
scene.world = world

camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
camera.data.type = 'ORTHO'
camera.data.ortho_scale = max(FRAME)
tilt = math.radians(7)
camera.location = (0, -30 * math.cos(tilt), 30 * math.sin(tilt))
camera.rotation_euler = (math.radians(90) - tilt, 0, 0)
scene.collection.objects.link(camera)
scene.camera = camera

scene.render.engine = 'CYCLES'
preferences = bpy.context.preferences.addons['cycles'].preferences
try:
    preferences.compute_device_type = 'METAL'
    preferences.get_devices()
    for device in preferences.devices:
        device.use = True
    scene.cycles.device = 'GPU'
except TypeError:
    pass
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = int(FRAME[0] * PIXELS_PER_UNIT)
scene.render.resolution_y = int(FRAME[1] * PIXELS_PER_UNIT)
# AgX would wash out the colour of the stones.
if KIND != 'frame':
    scene.view_settings.view_transform = 'Standard'
else:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = OUTPUT
bpy.ops.render.render(write_still=True)
print('OK', KIND)
