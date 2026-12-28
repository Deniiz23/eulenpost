"""
Paints the backdrop of the castle, a range of mountains and a few clouds, as one picture for the shader.

    python air.py OUT_DIR

Red is the square root of the moonlight, green the square root of the skylight, both on black. Blue is the opacity. The
mountains fill the upper part as seen from the castle, and SEEN holds the directions at the edges of that part. The clouds
lie side by side below.
"""
import io
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

WIDTH, HEIGHT = 2048, 1024
#: Rows of the picture that the mountains take. The rest belongs to the clouds.
PEAKS = 416
#: Edges of the mountain picture as shares of the distance: to either side, bottom and top relative to the horizon.
SEEN = 1.12, -0.06, 0.395
#: Direction to the moon as seen from the castle, y up and the viewer at +z. Must match MOONWARD in src/scene/castle.ts. MOON is for the clouds and points to the visible moon.
MOONWARD, MOON = (-0.717, 0.5975, -0.3585), (-0.10, 0.50, -0.86)
#: Clouds, two in a row: seed, height, how ragged, density.
CLOUDS = [(3, 0.66, 0.40, 30.0), (12, 0.56, 0.44, 24.0), (23, 0.72, 0.62, 13.0), (34, 0.60, 0.66, 11.0)]
#: Grid spacing of the terrain. One unit is about a mile.
CELL = 0.0125


def noise(x, y, seed):
    """Smooth noise from -1 to 1."""
    table = np.random.default_rng(seed).random((256, 256)) * 2 - 1
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b, c, d = (table[(j + dj) % 256, (i + di) % 256] for dj, di in ((0, 0), (0, 1), (1, 0), (1, 1)))
    u, v = (t ** 3 * (t * (t * 6 - 15) + 10) for t in (x - i, y - j))
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def octaves(x, y, seed, count, ridged=False):
    total, size = np.zeros_like(x), 0.5
    for k in range(count):
        n = noise(x, y, seed + k)
        total += size * (1 - 2.2 * np.sqrt(n * n + 0.004) if ridged else n)
        size *= 0.5
        x, y = 1.6 * x - 1.2 * y + 3.1, 1.2 * x + 1.6 * y + 1.7
    return total


def rained(ground, drops, rounds, seed=2):
    """Hydraulic erosion: drops pick up soil where they run fast and leave it where they slow down."""
    luck = np.random.default_rng(seed)
    rows, columns = ground.shape
    for _ in range(rounds):
        x, y = luck.uniform(1, columns - 3, drops), luck.uniform(1, rows - 3, drops)
        dx, dy, speed, water, load = np.zeros(drops), np.zeros(drops), np.ones(drops), np.ones(drops), np.zeros(drops)
        for _ in range(70):
            i, j = x.astype(int), y.astype(int)
            u, v = x - i, y - j
            at = j * columns + i
            flat = ground.ravel()
            a, b, c, d = flat[at], flat[at + 1], flat[at + columns], flat[at + columns + 1]
            here = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
            dx = dx * 0.12 - ((b - a) * (1 - v) + (d - c) * v) * 0.88
            dy = dy * 0.12 - ((c - a) * (1 - u) + (d - b) * u) * 0.88
            far = np.maximum(np.hypot(dx, dy), 1e-9)
            dx, dy = dx / far, dy / far
            x, y = np.clip(x + dx, 1, columns - 3), np.clip(y + dy, 1, rows - 3)
            i2, j2 = x.astype(int), y.astype(int)
            u2, v2, at2 = x - i2, y - j2, j2 * columns + i2
            there = (flat[at2] * (1 - u2) + flat[at2 + 1] * u2) * (1 - v2) + (flat[at2 + columns] * (1 - u2) + flat[at2 + columns + 1] * u2) * v2
            fall = there - here
            holds = np.maximum(-fall, 0.01) * speed * water * 1.6
            change = np.where((load > holds) | (fall > 0), np.where(fall > 0, np.minimum(fall, load), (load - holds) * 0.2), -np.minimum((holds - load) * 0.2, np.maximum(-fall, 0) * 0.5))
            load -= change
            for off, share in ((0, (1 - u) * (1 - v)), (1, u * (1 - v)), (columns, (1 - u) * v), (columns + 1, u * v)):
                np.add.at(flat, at + off, change * share)
            speed = np.sqrt(np.clip(speed * speed * 0.9 - fall * 2, 0.04, 9))
            water *= 0.985
    return ground


def sampled(field, i, j):
    """Samples a field between its cells."""
    i, j = np.clip(i, 0, field.shape[1] - 1.001), np.clip(j, 0, field.shape[0] - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    return (field[b, a] * (1 - u) + field[b, a + 1] * u) * (1 - v) + (field[b + 1, a] * (1 - u) + field[b + 1, a + 1] * u) * v


def softened(field, rounds=1):
    for _ in range(rounds):
        for axis in (0, 1):
            field = (np.roll(field, 1, axis) + 2 * field + np.roll(field, -1, axis)) / 4
    return field


def start(width, height, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    wanted = bpy.context.preferences.addons['cycles'].preferences
    wanted.compute_device_type = 'METAL'
    wanted.get_devices()
    for device in wanted.devices:
        device.use = True
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = 'GPU', samples, True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Raw'
    scene.render.image_settings.file_format, scene.render.image_settings.color_depth = 'OPEN_EXR', '32'
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    return scene


def lit(scene, by, towards=None, strength=math.pi, width=0.5):
    """Leaves only the moon or only the sky as light."""
    for lamp in [thing for thing in scene.objects if thing.type == 'LIGHT']:
        bpy.data.objects.remove(lamp)
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (*(1.0 if by == 'sky' else 0.0,) * 3, 1)
    if by == 'moon':
        data = bpy.data.lights.new('moon', 'SUN')
        data.energy, data.angle = strength, math.radians(width)
        lamp = bpy.data.objects.new('moon', data)
        lamp.rotation_euler = Vector((towards[0], -towards[2], towards[1])).to_track_quat('Z', 'Y').to_euler()
        scene.collection.objects.link(lamp)


def shot(scene):
    path = Path(tempfile.mkdtemp()) / 'shot.exr'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path))
    pixels = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(image.size[1], image.size[0], 4)[::-1]


def link(scene, name, data):
    thing = bpy.data.objects.new(name, data)
    scene.collection.objects.link(thing)
    return thing


def grown(cell=CELL):
    """Heights of the range, 22 wide and from 1.2 to 9.4 away, and a function that maps places to their cells."""
    x, y = np.meshgrid(np.arange(-11, 11, cell), np.arange(1.2, 9.4, cell))
    heads = octaves(x * 0.34 + 9.3, y * 0.40 + 4.2, 5, 5, ridged=True) + 0.45 * octaves(x * 0.9 + 2.3, y * 0.9 + 8.2, 25, 7)
    # Low near the lake, with a gap in the middle for the moon.
    rise = np.clip((y - 1.7) / 3.2, 0, 1) ** 1.2 * np.clip((9.4 - y) / 2.0, 0, 1) ** 0.5
    gap = 1 - 0.55 * np.exp(-((x / y + 0.04) / 0.26) ** 2)
    ground = rise * gap * (0.55 + 1.02 * np.clip(heads + 0.32, 0, None) ** 1.25) * (y / 4.6) ** 0.25
    ground = softened(rained(ground / cell, 12000, 120) * cell, 1)
    return ground + 0.016 * octaves(x * 9, y * 9, 45, 5) * np.clip(ground * 3, 0, 1) - 0.09, lambda x, y: ((x + 11) / cell, (y - 1.2) / cell)


def wooded(relief, steep, count=520000):
    """Firs on the slopes as cones with five sides, as many as can be told apart from the castle."""
    luck = np.random.default_rng(8)
    away = 1.5 * (8.8 / 1.5) ** luck.random(count)
    x = luck.uniform(-1.19, 1.19, count) * away
    ground = relief(x, away)
    grows = (ground < 0.66 + 0.34 * noise(x * 1.7, away * 1.7, 61) + 0.10 * noise(x * 11, away * 11, 64)) & (steep(x, away) < 1.6 + 0.6 * noise(x * 9, away * 9, 62)) & (octaves(x * 2.6, away * 2.6, 63, 4) > -0.22)
    x, away, ground = x[grows], away[grows], ground[grows]
    tall = luck.uniform(0.013, 0.026, x.size) * (away / 3.4) ** 0.35
    turn = luck.uniform(0, 2 * math.pi, x.size)[:, None] + np.arange(5) * 2 * math.pi / 5
    foot = np.stack([x[:, None] + np.cos(turn) * tall[:, None] * 0.24, away[:, None] + np.sin(turn) * tall[:, None] * 0.24, np.repeat(ground[:, None] - 0.003, 5, 1)], -1)
    tip = np.stack([x, away, ground + tall], -1)[:, None]
    sides = np.array([(k, (k + 1) % 5, 5) for k in range(5)])
    faces = (np.arange(x.size)[:, None, None] * 6 + sides).ravel()
    mesh = bpy.data.meshes.new('wood')
    mesh.vertices.add(x.size * 6)
    mesh.vertices.foreach_set('co', np.concatenate([foot, tip], 1).astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index', faces.astype(np.int32))
    mesh.polygons.add(faces.size // 3)
    mesh.polygons.foreach_set('loop_start', np.arange(0, faces.size, 3, np.int32))
    mesh.update(calc_edges=True)
    print('firs', x.size)
    return mesh


def painted(name, tone):
    """A matte surface. `tone` is a grey value or the name of a colour attribute of the mesh."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value, shader.inputs['Specular IOR Level'].default_value = 1.0, 0.0
    if isinstance(tone, float):
        shader.inputs['Base Color'].default_value = (tone, tone, tone, 1)
    else:
        node = tree.nodes.new('ShaderNodeVertexColor')
        node.layer_name = tone
        tree.links.new(node.outputs[0], shader.inputs['Base Color'])
    return material


def mountains():
    side, low, high = SEEN
    scene = start(WIDTH, PEAKS, 128)
    field, cells = grown()
    slopes = np.hypot(*np.gradient(field, CELL))
    steep = lambda x, y: sampled(slopes, *cells(x, y))

    def relief(x, y):
        # Steep slopes show bare, jagged rock.
        rock = np.clip((steep(x, y) - 0.7) / 0.9, 0, 1)
        return sampled(field, *cells(x, y)) + rock * (0.085 * octaves(x * 7.5, y * 7.5, 85, 7, ridged=True) + 0.020)

    # Rows run away from the viewer and get wider with distance.
    away = np.geomspace(1.5, 9.2, 900)[:, None]
    aside = np.linspace(-1.19, 1.19, 2400)[None]
    x, y = aside * away, away * np.ones_like(aside)
    ground = relief(x, y)
    points = np.stack([x, y, ground], -1).reshape(-1, 3)
    n = aside.size
    i, j = np.meshgrid(np.arange(n - 1), np.arange(len(away) - 1))
    a = (j * n + i).ravel()
    mesh = bpy.data.meshes.new('range')
    mesh.from_pydata(points.tolist(), [], np.stack([a, a + 1, a + n + 1, a + n], 1).tolist())
    # Heather below, rock above, and a little snow where the slope is gentle.
    bare = np.clip((steep(x, y) - 0.6) / 0.8, 0, 1)
    speck = noise(x * 60, y * 60, 77) * 0.10 + noise(x * 17, y * 17, 78) * 0.14
    snow = np.clip((ground + speck - 0.80) / 0.25, 0, 1) * np.clip((1.3 - steep(x, y) + 2 * speck) / 0.5, 0, 1)
    shade = 0.055 + (0.15 - 0.055) * bare + 0.12 * speck
    shade = np.clip(shade + (0.55 - shade) * snow, 0.02, 1)
    mesh.color_attributes.new('tone', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.stack([shade.ravel()] * 3 + [np.ones(shade.size)], 1).astype(np.float32).ravel())
    mesh.materials.append(painted('range', 'tone'))
    link(scene, 'range', mesh)
    wood = wooded(relief, steep)
    wood.materials.append(painted('wood', 0.045))
    link(scene, 'wood', wood)
    camera = link(scene, 'eye', bpy.data.cameras.new('eye'))
    camera.location, camera.rotation_euler = (0, 0, 0.0), (math.pi / 2, 0, 0)
    camera.data.sensor_fit, camera.data.sensor_width = 'HORIZONTAL', 2 * side
    camera.data.lens = 1.0
    camera.data.shift_y = (low + high) / 2 / (2 * side)
    camera.data.clip_start = 0.01
    scene.camera = camera
    scene.render.pixel_aspect_y = (high - low) / PEAKS * WIDTH / (2 * side)
    lit(scene, 'moon', MOONWARD)
    moon = shot(scene)
    lit(scene, 'sky')
    sky = shot(scene)
    # Haze grows with distance and separates the ridges.
    override = bpy.data.materials.new('far')
    override.use_nodes = True
    nodes = override.node_tree
    out = nodes.nodes.new('ShaderNodeEmission')
    where, parts = nodes.nodes.new('ShaderNodeNewGeometry'), nodes.nodes.new('ShaderNodeSeparateXYZ')
    nodes.links.new(where.outputs['Position'], parts.inputs[0])
    nodes.links.new(parts.outputs['Y'], out.inputs['Strength'])
    nodes.links.new(out.outputs[0], nodes.nodes['Material Output'].inputs[0])
    scene.view_layers[0].material_override = override
    scene.cycles.use_denoising = False
    far = shot(scene)
    cover = moon[..., 3]
    clear = np.exp(-np.clip(far[..., 0] / np.clip(cover, 1e-3, None) - 1.2, 0, None) * 0.22)
    print('mountains cover', cover.mean().round(3), 'moon', np.quantile(moon[..., 0][cover > 0.9], (0.1, 0.5, 0.9, 0.99)).round(3), 'sky', np.quantile(sky[..., 0][cover > 0.9], (0.1, 0.5, 0.9, 0.99)).round(3))
    # Haze removes light and adds skylight. It goes into green, because the shader does not tell the two apart. The moonlight is tripled because the woods are dark.
    return moon[..., 0] * clear * 3, sky[..., 0] * clear * 0.6 + cover * (1 - clear) * 0.55, cover


def cloud(seed, flat, torn, dense):
    """A cloud as a volume, lit by the moon behind it and by the sky."""
    width, height = WIDTH // 2, (HEIGHT - PEAKS) // 2
    scene = start(width, height, 160)
    scene.cycles.volume_bounces, scene.cycles.max_bounces = 6, 8
    scene.cycles.volume_step_rate = 0.5
    wide, tall = width / height * 2, 2.0
    bpy.ops.mesh.primitive_cube_add(size=1)
    box = bpy.context.object
    box.scale = (wide, 1.3, tall)
    material = bpy.data.materials.new('cloud')
    material.use_nodes = True
    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    nodes.remove(nodes['Principled BSDF'])
    volume = nodes.new('ShaderNodeVolumePrincipled')
    volume.inputs['Anisotropy'].default_value = 0.62
    volume.inputs['Color'].default_value = (1, 1, 1, 1)
    links.new(volume.outputs[0], nodes['Material Output'].inputs['Volume'])
    place = nodes.new('ShaderNodeNewGeometry')

    def maths(kind, *inputs):
        node = nodes.new('ShaderNodeMath')
        node.operation = kind
        for k, value in enumerate(inputs):
            if isinstance(value, (int, float)):
                node.inputs[k].default_value = value
            else:
                links.new(value, node.inputs[k])
        return node.outputs[0]

    def field(size, detail, rough, warp, z):
        moved, node = nodes.new('ShaderNodeVectorMath'), nodes.new('ShaderNodeTexNoise')
        moved.operation = 'ADD'
        moved.inputs[1].default_value = (seed * 7.1, z, seed * 3.3)
        stretched = nodes.new('ShaderNodeVectorMath')
        stretched.operation = 'MULTIPLY'
        stretched.inputs[1].default_value = (0.62, 1.0, 1.25)
        links.new(place.outputs['Position'], stretched.inputs[0])
        links.new(stretched.outputs[0], moved.inputs[0])
        links.new(moved.outputs[0], node.inputs['Vector'])
        node.inputs['Scale'].default_value, node.inputs['Detail'].default_value = size, detail
        node.inputs['Roughness'].default_value, node.inputs['Distortion'].default_value = rough, warp
        return node.outputs[0]

    parts = nodes.new('ShaderNodeSeparateXYZ')
    links.new(place.outputs['Position'], parts.inputs[0])
    # A lens shape, flatter at the bottom, with edges torn by the noise.
    across = maths('POWER', maths('ABSOLUTE', maths('DIVIDE', parts.outputs['X'], wide * 0.485)), 2.6)
    deep = maths('POWER', maths('DIVIDE', parts.outputs['Y'], 0.62), 2.0)
    up = maths('DIVIDE', maths('ADD', parts.outputs['Z'], 0.16), flat)
    up = maths('MULTIPLY', maths('POWER', maths('ABSOLUTE', up), 2.0), maths('ADD', maths('MULTIPLY', maths('LESS_THAN', up, 0.0), 1.6), 1.0))
    shape = maths('SUBTRACT', 1.0, maths('ADD', maths('ADD', across, deep), up))
    big, small = field(1.35, 3.0, 0.55, 0.4, 0.0), field(4.2, 9.0, 0.62, 0.7, 5.0)
    mass = maths('ADD', maths('MULTIPLY', shape, 0.42), maths('ADD', maths('MULTIPLY', big, 1.25), maths('MULTIPLY', small, 0.62)))
    links.new(maths('MULTIPLY', maths('MAXIMUM', maths('SUBTRACT', mass, torn + 0.62), 0.0), dense), volume.inputs['Density'])
    box.data.materials.clear()
    box.data.materials.append(material)
    camera = link(scene, 'eye', bpy.data.cameras.new('eye'))
    camera.location, camera.rotation_euler = (0, -8, 0), (math.pi / 2, 0, 0)
    camera.data.type, camera.data.ortho_scale = 'ORTHO', max(wide, tall)
    scene.camera = camera
    lit(scene, 'moon', MOON, width=3.0)
    moon = shot(scene)
    lit(scene, 'sky')
    sky = shot(scene)
    # Fade out towards the edges, so that no cloud is cut off.
    y, x = np.mgrid[0:height, 0:width]
    edge = np.minimum(np.minimum(x, width - 1 - x), np.minimum(y, height - 1 - y)) / 26.0
    fade = np.clip(edge, 0, 1) ** 2 * (3 - 2 * np.clip(edge, 0, 1))
    print('cloud', seed, 'covers', moon[..., 3].mean().round(3), 'moon', np.quantile(moon[..., 0], (0.5, 0.9, 0.99)).round(3), 'sky', np.quantile(sky[..., 0], (0.5, 0.9, 0.99)).round(3))
    return moon[..., 0] * fade, sky[..., 0] * fade, moon[..., 3] * fade


def main(out):
    picture = np.zeros((HEIGHT, WIDTH, 3))
    picture[:PEAKS] = np.stack(mountains(), -1)
    wide, tall = WIDTH // 2, (HEIGHT - PEAKS) // 2
    for k, kind in enumerate(CLOUDS):
        top, left = PEAKS + k // 2 * tall, k % 2 * wide
        picture[top:top + tall, left:left + wide] = np.stack(cloud(*kind), -1)
    print('highest', picture.reshape(-1, 3).max(0).round(2))
    picture[..., :2] = np.sqrt(np.clip(picture[..., :2], 0, 1))
    page = io.BytesIO()
    Image.fromarray((np.clip(picture, 0, 1) * 255).round().astype(np.uint8)).save(page, 'JPEG', quality=80, subsampling=0, optimize=True, progressive=True)
    path = Path(out) / 'air.jpg'
    path.write_bytes(page.getvalue())
    print(path, len(page.getvalue()) // 1000, 'kB')


if __name__ == '__main__':
    main(sys.argv[1])
