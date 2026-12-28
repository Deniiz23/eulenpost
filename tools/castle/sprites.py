"""Renders what is too fine for a model: firs and pines, each in moonlight and in skylight.

Usage: sprites.py SOURCES OUT_DIR

SOURCES holds the scans from Poly Haven that README.md names. In trees.jpg red is the moonlight, green the skylight, both
on black, and blue is the opacity.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

from light import MOONWARD, start, turned, world

#: Model, tree in it, height in metres at which its picture begins, rotation, and its place in the picture: left edge and width in pixels.
TREES = [('fir_tree_01', 'fir_tree_01_a_LOD0', 6.9, 0.3, 3, 252), ('fir_tree_01', 'fir_tree_01_b_LOD0', 4.0, 1.2, 258, 280), ('fir_tree_01', 'fir_tree_01_a_LOD0', 7.4, 2.6, 541, 258), ('pine_tree_01', 'pine_tree_01_a_LOD0', 4.0, 0.0, 802, 220)]
SIZE = (1024, 512)
#: The trees fill the picture between these two lines, in pixels.
LOW, HIGH = 8, 504


def load(sources):
    trees = {}
    for model in dict.fromkeys(tree[0] for tree in TREES):
        bpy.ops.import_scene.gltf(filepath=str(Path(sources) / model / f'{model}_2k.gltf'))
        for thing in bpy.context.scene.objects:
            if thing.type == 'MESH' and any(tree[1] == thing.name for tree in TREES):
                trees[thing.name] = thing
            elif thing.type == 'MESH':
                bpy.data.objects.remove(thing)
    return trees


def taken(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path), check_existing=False)
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    out = pixels.reshape(image.size[1], image.size[0], 4)[::-1]
    bpy.data.images.remove(image)
    path.unlink()
    return out


def trees(sources, out):
    scene = start()
    scene.cycles.use_denoising = False
    scene.cycles.transparent_max_bounces = 48
    scene.cycles.max_bounces = 3
    scene.render.film_transparent = True
    scene.render.resolution_y = SIZE[1] * 2
    things = load(sources)
    sun = bpy.data.objects.new('moon', bpy.data.lights.new('moon', 'SUN'))
    sun.data.energy, sun.data.angle = math.pi, math.radians(4)
    sun.rotation_euler = Vector(turned(MOONWARD)).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(sun)
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    scene.collection.objects.link(eye)
    scene.camera = eye
    eye.data.type, eye.data.clip_end = 'ORTHO', 1000
    atlas = np.zeros((SIZE[1], SIZE[0], 3), np.float32)
    for _, name, low, turn, left, wide in TREES:
        for other in things.values():
            other.hide_render = other.name != name
        thing = things[name]
        points = np.empty(len(thing.data.vertices) * 3, np.float32)
        thing.data.vertices.foreach_get('co', points)
        points = points.reshape(-1, 3) @ np.array(thing.matrix_world)[:3, :3].T + np.array(thing.matrix_world)[:3, 3]
        foot = points[points[:, 2] < 0.6].mean(0)
        high = points[:, 2].max()
        scene.render.resolution_x = wide * 2
        # From slightly above, as seen from the lake and during the climb.
        tilt = 0.14
        eye.data.sensor_fit = 'VERTICAL'
        eye.data.ortho_scale = (high - low) * math.cos(tilt) * SIZE[1] / (HIGH - LOW)
        way = Vector((math.sin(turn) * math.cos(tilt), -math.cos(turn) * math.cos(tilt), math.sin(tilt)))
        eye.location = Vector((foot[0], foot[1], (low + high) / 2)) + way * 60
        eye.rotation_euler = way.to_track_quat('Z', 'Y').to_euler()
        # The light turns with the camera.
        moon = turned(MOONWARD)
        sun.rotation_euler = Vector((moon[0] * math.cos(turn) - moon[1] * math.sin(turn), moon[0] * math.sin(turn) + moon[1] * math.cos(turn), moon[2])).to_track_quat('Z', 'Y').to_euler()
        scene.cycles.samples = 96
        sun.hide_render = False
        world(0, 0, 0)
        moonlit = taken(scene, Path(out) / 'part.exr')
        sun.hide_render = True
        world(0.75, 2.0, 0.12)
        skylit = taken(scene, Path(out) / 'part.exr')
        half = lambda p: (p[::2, ::2] + p[1::2, ::2] + p[::2, 1::2] + p[1::2, 1::2]) / 4
        cover = half(skylit[..., 3:])[..., 0]
        grey = lambda p: half(p[..., :3] @ np.array((0.3, 0.55, 0.15), np.float32)[:, None])[..., 0]
        atlas[:, left:left + wide] = np.stack([grey(moonlit), grey(skylit), cover], -1)
        print(name, 'moon', np.quantile(grey(moonlit)[cover > 0.5], (0.5, 0.95, 0.995)).round(4), 'sky', np.quantile(grey(skylit)[cover > 0.5], (0.5, 0.95)).round(4), flush=True)
    # Square roots keep detail in the dark tones. The brightest needles become white.
    for k in range(2):
        atlas[..., k] = np.sqrt(atlas[..., k] / np.quantile(atlas[..., k][atlas[..., 2] > 0.5], 0.995))
    return atlas


if __name__ == '__main__':
    sources, out = sys.argv[1:3]
    pixels = trees(sources, out)
    path = Path(out) / 'trees.jpg'
    Image.fromarray((pixels.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=76, subsampling=0, optimize=True, progressive=True)
    print(path, round(path.stat().st_size / 1000), 'kB')
