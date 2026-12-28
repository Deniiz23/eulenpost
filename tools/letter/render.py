"""Renders the layers of the envelope, its wax seal and the parchment.

Usage: render.py OUTPUT.png back|pocket|shaded|flap|lining|seal|parchment picture|normal SAMPLES [FONT.ttf]

Seen from the front: `flap` lies on `pocket`, both hide `back`. `lining` is the inside of the flap.
`shaded` is the pocket in the shadow of the closed flap, shadow.py takes the difference.
"""
import math
import sys

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUTPUT, SUBJECT, KIND, SAMPLES = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
FONT = sys.argv[5] if len(sys.argv) > 5 else None
WIDTH, HEIGHT = 1.0, 1.9 if SUBJECT == 'parchment' else 0.6875
rng = np.random.default_rng(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def smooth_noise(shape, cells):
    """Soft noise between -1 and 1 with about `cells` bumps across the picture."""
    small = rng.random((max(2, int(cells * shape[0] / shape[1])), cells)) * 255
    picture = Image.fromarray(small.astype(np.uint8)).resize((shape[1], shape[0]), Image.BICUBIC)
    return np.asarray(picture, dtype=float) / 127.5 - 1


def blur(field, radius):
    reach = int(radius * 3) + 1
    kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / radius) ** 2)
    kernel /= kernel.sum()
    for axis in (0, 1):
        field = np.apply_along_axis(np.convolve, axis, field, kernel, mode='same')
    return field


def sheet(name, xs, ys, height, keep, material, attributes=()):
    """A relief from a height field. Only the points in `keep` become faces."""
    rows, columns = height.shape
    points = np.stack([xs, ys, height], axis=-1).reshape(-1, 3)
    index = np.arange(rows * columns).reshape(rows, columns)
    corners = [index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]]
    inside = keep[:-1, :-1] & keep[1:, :-1] & keep[1:, 1:] & keep[:-1, 1:]
    faces = np.stack([corner[inside] for corner in corners], axis=-1)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    for key, values in attributes:
        layer = mesh.attributes.new(key, 'FLOAT', 'POINT')
        layer.data.foreach_set('value', values.reshape(-1).astype(np.float32))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    mesh.materials.append(material)
    return thing


def new_material(name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    return material, tree.nodes, tree.links, tree.nodes['Principled BSDF']


def show_normals(nodes, links, normal=None):
    """Replaces the surface by its normal as colour: x right, y up, z to the viewer."""
    source = normal or nodes.new('ShaderNodeNewGeometry').outputs['Normal']
    half = nodes.new('ShaderNodeVectorMath')
    half.operation = 'MULTIPLY_ADD'
    half.inputs[1].default_value = half.inputs[2].default_value = (0.5, 0.5, 0.5)
    links.new(source, half.inputs[0])
    light = nodes.new('ShaderNodeEmission')
    links.new(half.outputs[0], light.inputs['Color'])
    links.new(light.outputs[0], nodes['Material Output'].inputs['Surface'])


def paper(pale=(0.70, 0.52, 0.30), light=(0.90, 0.76, 0.52)):
    material, nodes, links, surface = new_material('paper')
    place = nodes.new('ShaderNodeTexCoord').outputs['Object']

    def noise(scale, detail, stretch=(1, 1, 1)):
        mapping = nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = stretch
        links.new(place, mapping.inputs['Vector'])
        node = nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        links.new(mapping.outputs[0], node.inputs['Vector'])
        return node.outputs['Fac']

    def ramp(source, stops):
        node = nodes.new('ShaderNodeValToRGB')
        node.color_ramp.elements[0].position, node.color_ramp.elements[0].color = stops[0][0], (*stops[0][1], 1)
        node.color_ramp.elements[1].position, node.color_ramp.elements[1].color = stops[1][0], (*stops[1][1], 1)
        links.new(source, node.inputs['Fac'])
        return node.outputs['Color']

    def mix(kind, factor, a, b):
        node = nodes.new('ShaderNodeMix')
        node.data_type, node.blend_type = 'RGBA', kind
        if isinstance(factor, float):
            node.inputs[0].default_value = factor
        else:
            links.new(factor, node.inputs[0])
        links.new(a, node.inputs[6])
        links.new(b, node.inputs[7])
        return node.outputs[2]

    def attribute(name):
        node = nodes.new('ShaderNodeAttribute')
        node.attribute_name = name
        return node.outputs['Fac']

    colour = ramp(noise(4.5, 6), [(0.3, pale), (0.62, light)])
    flecks = ramp(noise(190, 4, (0.5, 1.3, 1)), [(0.27, (0.55, 0.40, 0.24)), (0.40, (1, 1, 1))])
    colour = mix('MULTIPLY', 0.4, colour, flecks)
    # Worn edges are darker.
    worn = ramp(attribute('edge'), [(0.0, (0.50, 0.34, 0.18)), (0.16, (1, 1, 1))])
    colour = mix('MULTIPLY', 0.85, colour, worn)
    gold = nodes.new('ShaderNodeRGB')
    gold.outputs[0].default_value = (0.86, 0.50, 0.14, 1)
    links.new(mix('MIX', attribute('gold'), colour, gold.outputs[0]), surface.inputs['Base Color'])
    links.new(attribute('gold'), surface.inputs['Metallic'])
    rough = nodes.new('ShaderNodeMapRange')
    rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = 0.88, 0.27
    links.new(attribute('gold'), rough.inputs['Value'])
    links.new(rough.outputs[0], surface.inputs['Roughness'])

    normal = None
    for source, strength, distance in [(noise(240, 4), 0.35, 0.0012), (noise(28, 5), 0.5, 0.004)]:
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = distance
        links.new(source, bump.inputs['Height'])
        if normal:
            links.new(normal, bump.inputs['Normal'])
        normal = bump.outputs['Normal']
    links.new(normal, surface.inputs['Normal'])
    if KIND == 'normal':
        show_normals(nodes, links, normal)
    return material


def star_field(shape):
    """Stars and a few moons for the lining."""
    rows, columns = shape
    picture = Image.new('L', (columns * 2, rows * 2), 0)
    draw = ImageDraw.Draw(picture)
    step = columns * 2 / 15
    for row in range(int(rows * 2 / step) + 1):
        for column in range(16):
            x, y = (column + (row % 2) / 2) * step, row * step
            kind = (row * 5 + column * 3) % 7
            r = step * (0.23 if kind == 0 else 0.13 if kind % 2 else 0.055)
            if kind == 3:
                draw.ellipse((x - r, y - r, x + r, y + r), fill=255)
                draw.ellipse((x - r * 0.45, y - r * 1.15, x + r * 1.5, y + r * 0.8), fill=0)
            else:
                draw.polygon([(x + math.sin(k * math.pi / 4) * r * (1 if k % 2 == 0 else 0.3), y - math.cos(k * math.pi / 4) * r * (1 if k % 2 == 0 else 0.3)) for k in range(8)], fill=255)
    small = picture.resize((columns, rows), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM)
    return np.asarray(small, dtype=float) / 255


def build_envelope():
    lined = SUBJECT in ('back', 'lining')
    material = paper((0.008, 0.022, 0.065), (0.014, 0.036, 0.095)) if lined else paper()
    rows, columns = 620, 900
    xs, ys = np.meshgrid(np.linspace(-WIDTH / 2, WIDTH / 2, columns), np.linspace(-HEIGHT / 2, HEIGHT / 2, rows))
    half_w, half_h = WIDTH / 2 - 0.012, HEIGHT / 2 - 0.012
    ragged = lambda strength: strength * (smooth_noise(xs.shape, 46) * 0.6 + smooth_noise(xs.shape, 150) * 0.4)

    def rounded(x, y, w, h, radius):
        dx, dy = np.abs(x) - w + radius, np.abs(y) - h + radius
        return radius - np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - np.minimum(np.maximum(dx, dy), 0)

    outside = rounded(xs, ys, half_w, half_h, 0.012) + ragged(0.0035)
    wave = 0.0035 * smooth_noise(xs.shape, 5)

    def layer(name, inner, z, lift, gold_at=None, seen=True):
        """`inner` is the distance to the folded-in edges."""
        inside = np.minimum(outside, inner + ragged(0.0028))
        height = z + wave + lift * np.exp(-np.maximum(inner, 0) / 0.05)
        # Paper is rounded at a fold.
        height -= 0.010 * np.exp(-np.maximum(outside, 0) / 0.007)
        gold = np.zeros_like(xs)
        if gold_at:
            for at, thick in gold_at:
                gold = np.maximum(gold, np.clip(1.6 - np.abs(inner - at) / thick * 1.6, 0, 1))
            gold *= np.clip((outside - 0.012) / 0.004, 0, 1)
        if lined:
            gold = np.maximum(gold, star_field(xs.shape) * np.clip((inside - 0.05) / 0.004, 0, 1))
        thing = sheet(name, xs, ys, height, inside > 0, material, [('edge', np.clip(inside * 4, 0, 1)), ('gold', gold)])
        thickness = thing.modifiers.new('thickness', 'SOLIDIFY')
        thickness.thickness = 0.0045
        # Hidden layers still cast their shadow.
        thing.visible_camera = seen

    def wedge(x, y, tip, slope, radius):
        """Distance to the two sides of a triangle that points down to `tip`, with a round tip."""
        length = np.hypot(1, slope)
        a, b = (y - tip - slope * x) / length, (y - tip + slope * x) / length
        soft = -radius * np.log(np.exp(-a / radius) + np.exp(-b / radius))
        return soft

    if SUBJECT in ('back', 'pocket', 'shaded'):
        if SUBJECT == 'back':
            layer('back', np.full_like(xs, 1.0), 0.0, 0.0)
        front = SUBJECT != 'back'
        layer('left', wedge(ys, -xs, -0.03, 0.72, 0.012), 0.008, 0.003, seen=front)
        layer('right', wedge(ys, xs, -0.03, 0.72, 0.012), 0.008, 0.003, seen=front)
        layer('bottom', wedge(xs, -ys, -0.06, 0.60, 0.016), 0.018, 0.006, seen=front)
    if SUBJECT in ('shaded', 'flap', 'lining'):
        layer('top', wedge(xs, ys, -0.085, 0.80, 0.022), 0.034, 0.012, [(0.026, 0.0042), (0.038, 0.0018)], seen=SUBJECT != 'shaded')


def build_parchment():
    rows, columns = 1500, 800
    xs, ys = np.meshgrid(np.linspace(-WIDTH / 2, WIDTH / 2, columns), np.linspace(-HEIGHT / 2, HEIGHT / 2, rows))
    ragged = 0.007 * smooth_noise(xs.shape, 22) + 0.0035 * smooth_noise(xs.shape, 90)
    inside = np.minimum(WIDTH / 2 - 0.02 - np.abs(xs), HEIGHT / 2 - 0.02 - np.abs(ys)) + ragged
    height = 0.010 * smooth_noise(xs.shape, 4) + 0.004 * smooth_noise(xs.shape, 11)
    # Two folds.
    for fold in (-HEIGHT / 6, HEIGHT / 6):
        height -= 0.010 * np.exp(-np.abs(ys - fold) / 0.012)
    height += 0.02 * np.exp(-np.maximum(inside, 0) / 0.02) * (0.5 + 0.5 * smooth_noise(xs.shape, 9))
    sheet('parchment', xs, ys, height, inside > 0, paper((0.80, 0.64, 0.41), (0.95, 0.83, 0.61)), [('edge', np.clip(inside * 2.6, 0, 1)), ('gold', np.zeros_like(xs))])


def build_seal():
    size = 760
    span = np.linspace(-1.25, 1.25, size)
    xs, ys = np.meshgrid(span, span)
    radius, angle = np.hypot(xs, ys), np.arctan2(ys, xs)
    # Wax spreads unevenly and pushes out in a few places.
    edge = 1.0 + 0.035 * np.sin(angle * 2 + 0.6) + 0.045 * np.sin(angle * 5 + 2.0) + 0.02 * np.sin(angle * 9 + 1.0)
    for at, reach, wide in [(-1.95, 0.11, 0.22), (0.5, 0.08, 0.2), (2.5, 0.09, 0.24)]:
        gap = np.angle(np.exp(1j * (angle - at)))
        edge += reach * np.exp(-(gap / wide) ** 2)
    inside = edge - radius
    rim = 0.20 * np.sqrt(np.clip(1 - (1 - np.clip(inside / 0.17, 0, 1)) ** 2, 0, 1))
    rim += 0.03 * np.exp(-((radius - 0.86) / 0.07) ** 2) + 0.012 * smooth_noise(xs.shape, 7)

    picture = Image.new('L', (size * 2, size * 2), 0)
    draw = ImageDraw.Draw(picture)
    unit = size * 2 / 2.5
    middle = size
    font = ImageFont.truetype(FONT, int(unit * 1.12))
    draw.text((middle, middle + unit * 0.01), 'K', font=font, fill=255, anchor='mm', stroke_width=int(unit * 0.03), stroke_fill=255)
    for i in range(24):
        turn = i / 24 * 2 * np.pi
        x, y, r = middle + np.cos(turn) * unit * 0.635, middle + np.sin(turn) * unit * 0.635, unit * 0.021
        if i % 6 == 0:
            star = [(x + np.cos(k * np.pi / 4 + turn) * r * (3.2 if k % 2 == 0 else 1.1), y + np.sin(k * np.pi / 4 + turn) * r * (3.2 if k % 2 == 0 else 1.1)) for k in range(8)]
            draw.polygon(star, fill=255)
        else:
            draw.ellipse((x - r, y - r, x + r, y + r), fill=255)
    relief = np.asarray(picture.resize((size, size), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM), dtype=float) / 255
    relief = 0.55 * blur(relief, 1.6) + 0.45 * blur(relief, 4.5)

    pressed = np.clip((0.745 - radius) / 0.05, 0, 1)
    pressed = pressed * pressed * (3 - 2 * pressed)
    height = rim - 0.085 * pressed + 0.095 * relief * pressed + 0.006 * smooth_noise(xs.shape, 26)

    material, nodes, links, surface = new_material('wax')
    surface.inputs['Base Color'].default_value = (0.21, 0.004, 0.010, 1)
    surface.inputs['Roughness'].default_value = 0.33
    surface.inputs['Subsurface Weight'].default_value = 0.12
    surface.inputs['Subsurface Radius'].default_value = (0.12, 0.02, 0.015)
    surface.inputs['Coat Weight'].default_value = 0.35
    surface.inputs['Coat Roughness'].default_value = 0.18
    grain = nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 14
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.25, 0.02
    links.new(grain.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], surface.inputs['Normal'])
    if KIND == 'normal':
        show_normals(nodes, links)
    sheet('seal', xs, ys, height, inside > 0, material)

    if KIND == 'picture':
        # The shadow on the paper belongs to the seal, so it goes when the seal breaks.
        bpy.ops.mesh.primitive_plane_add(size=6)
        bpy.context.object.is_shadow_catcher = True


def add_light(location, size, power, colour):
    lamp = bpy.data.lights.new('light', 'AREA')
    lamp.size, lamp.energy, lamp.color = size, power, colour
    thing = bpy.data.objects.new('light', lamp)
    thing.location = location
    thing.rotation_euler = (-thing.location).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(thing)


if SUBJECT == 'parchment':
    build_parchment()
    view, scene.render.resolution_x, scene.render.resolution_y = HEIGHT, 760, 1444
    add_light((-1.3, 2.2, 2.2), 1.6, 88, (1, 0.94, 0.85))
    add_light((1.8, -1.2, 2.6), 2.5, 50, (1, 0.93, 0.84))
elif SUBJECT != 'seal':
    build_envelope()
    view, scene.render.resolution_x, scene.render.resolution_y = WIDTH, 1024, 704
    add_light((-1.1, 1.5, 1.0), 0.6, 26, (1, 0.94, 0.85))
    add_light((1.6, -0.4, 1.9), 2.0, 11, (0.8, 0.88, 1))
else:
    build_seal()
    view, scene.render.resolution_x, scene.render.resolution_y = 2.7, 512, 512
    add_light((-2.6, 3.4, 2.6), 1.3, 330, (1, 0.95, 0.88))
    add_light((3.6, -1.0, 3.6), 3.4, 90, (0.8, 0.88, 1))

world = bpy.data.worlds.new('world')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.6, 0.75, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.35

camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
camera.data.type, camera.data.ortho_scale = 'ORTHO', view
camera.location = (0, 0, 5)
scene.collection.objects.link(camera)
scene.camera = camera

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
scene.cycles.use_denoising = KIND == 'picture'
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Raw' if KIND == 'normal' else 'Standard'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = OUTPUT
bpy.ops.render.render(write_still=True)
print('OK', SUBJECT, KIND)
