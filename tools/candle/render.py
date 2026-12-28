"""Renders a floating candle, burning or burnt down.

Usage: render.py OUTPUT.png tall|stub SAMPLES

The flame itself is drawn by the page so that it can flicker. Here it only lights the wax.
"""
import math
import sys

import bpy
import numpy as np

OUTPUT, KIND, SAMPLES = sys.argv[1], sys.argv[2], int(sys.argv[3])
HEIGHT = 7.2 if KIND == 'tall' else 1.5
FRAME = (4.0, 9.6)
PIXELS_PER_UNIT = 80
AROUND, ALONG = 360, 420
rng = np.random.default_rng(7 if KIND == 'tall' else 3)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, **inputs):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    shader = result.node_tree.nodes['Principled BSDF']
    for key, value in inputs.items():
        shader.inputs[key.replace('_', ' ')].default_value = value
    return result


def smooth(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def wax():
    angle = np.linspace(0, 2 * math.pi, AROUND, endpoint=False)
    z = np.linspace(0, 1, ALONG)
    angles, heights = np.meshgrid(angle, z)
    rim = HEIGHT + 0.16 * np.sin(angles * 2 + 0.6) + 0.09 * np.sin(angles * 5 + 2)
    level = heights * rim
    radius = 1 + 0.018 * np.sin(angles * 3 + level * 0.9) + 0.012 * np.sin(level * 2.3 + angles)
    # Runs of wax with a drop at the end.
    count = 15 if KIND == 'tall' else 18
    for turn in np.arange(count) / count * 2 * math.pi + rng.uniform(-0.12, 0.12, count):
        width = rng.uniform(0.1, 0.2)
        end = HEIGHT - rng.uniform(0.12, 0.62) ** 1.3 * HEIGHT if KIND == 'tall' else rng.uniform(-0.2, 0.7)
        off = (angles - turn + math.pi) % (2 * math.pi) - math.pi + 0.05 * np.sin(level * 1.7 + turn)
        profile = np.sqrt(np.clip(1 - (off / width) ** 2, 0, 1))
        run = smooth(end - 0.06, end + 0.12, level) * (0.5 + 0.5 * smooth(end + 1.4, end, level))
        radius += 0.17 * profile * run * width / 0.15
    if KIND == 'stub':
        # The molten wax has gathered at the foot.
        radius += 0.55 * np.exp(-level / 0.16) * (1 + 0.25 * np.sin(angles * 4 + 1))
    else:
        radius *= 1 - 0.12 * np.exp(-level / 0.12)
    # The rim is thin and rounded.
    radius -= 0.09 * smooth(rim - 0.16, rim, level) ** 2
    vertices = [np.stack([radius * np.cos(angles), radius * np.sin(angles), level], -1).reshape(-1, 3)]
    # Inside the rim lies a pool of molten wax.
    rings = 26
    top_radius, top_rim = radius[-1], rim[-1]
    for i in range(1, rings):
        share = 1 - i / rings
        depth = 0.34 * smooth(0, 0.35, 1 - share)
        vertices.append(np.stack([top_radius * share * np.cos(angle), top_radius * share * np.sin(angle), HEIGHT - 0.3 + (top_rim - HEIGHT + 0.3) * (1 - depth / 0.34)], -1))
    points = np.concatenate(vertices)
    rows = ALONG + rings - 1
    faces = [
        (r * AROUND + a, r * AROUND + (a + 1) % AROUND, (r + 1) * AROUND + (a + 1) % AROUND, (r + 1) * AROUND + a)
        for r in range(rows - 1)
        for a in range(AROUND)
    ]
    faces.append(tuple((rows - 1) * AROUND + a for a in range(AROUND)))
    faces.append(tuple(reversed(range(AROUND))))
    mesh = bpy.data.meshes.new('wax')
    mesh.from_pydata(points.tolist(), [], faces)
    mesh.shade_smooth()
    result = bpy.data.objects.new('wax', mesh)
    mesh.materials.append(
        material('wax', Base_Color=(0.86, 0.74, 0.54, 1), Roughness=0.42, Subsurface_Weight=1.0, Subsurface_Radius=(1.0, 0.5, 0.22), Subsurface_Scale=0.55)
    )
    scene.collection.objects.link(result)


def wick():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=0.62, location=(0.02, 0, HEIGHT - 0.02), rotation=(0, 0.12, 0))
    bpy.context.object.data.materials.append(material('wick', Base_Color=(0.012, 0.009, 0.008, 1), Roughness=0.9))


def light(kind, location, energy, color, size, target=(0, 0, HEIGHT / 2)):
    data = bpy.data.lights.new(kind, kind)
    data.energy, data.color = energy, color
    if kind == 'AREA':
        data.size = size
    else:
        data.shadow_soft_size = size
    lamp = bpy.data.objects.new(kind, data)
    lamp.location = location
    offset = [t - p for t, p in zip(target, location)]
    lamp.rotation_euler = __import__('mathutils').Vector(offset).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(lamp)


wax()
wick()
if KIND == 'tall':
    light('POINT', (0.03, 0, HEIGHT + 0.95), 520, (1, 0.56, 0.2), 0.22)
    # The flame also shines through the upper wax.
    light('POINT', (0, 0, HEIGHT - 0.9), 210, (1, 0.46, 0.13), 0.35)
light('AREA', (-7, -6, 9), 230 if KIND == 'tall' else 420, (0.6, 0.78, 1), 4)
light('AREA', (8, -3, 2), 130, (1, 0.62, 0.32), 5)

world = bpy.data.worlds.new('night')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.05, 0.1, 0.16, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.7
scene.world = world

camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
camera.data.type = 'ORTHO'
camera.data.ortho_scale = FRAME[1]
tilt = math.radians(9)
middle = 4.35
camera.location = (0, -30 * math.cos(tilt), middle + 30 * math.sin(tilt))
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
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = OUTPUT if OUTPUT.startswith('/') else f'{__import__("os").getcwd()}/{OUTPUT}'
bpy.ops.render.render(write_still=True)
print('OK', KIND)
