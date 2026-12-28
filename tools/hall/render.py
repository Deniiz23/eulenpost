"""Renders the pictures of the hall, each light on its own, and saves them as arrays for `build.py`.

Usage: render.py CACHE SAMPLES [CHART...]
"""
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

import charts
import gate
import scene

CACHE, SAMPLES, ONLY = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
#: Share of the samples for each light. `place` is not a light: it records where in the hall a pixel lies.
GROUPS = {'warm': 1.0, 'moon': 0.6, 'cup': 0.6, 'ambient': 0.25, 'glass': 0.1, 'place': 0.0}
#: For the doors the two fires are rendered apart, so that each can flicker on its own.
CARVED = {'left': 0.6, 'right': 0.6}


def aim(chart):
    data = bpy.data.cameras.new('chart')
    thing = bpy.data.objects.new('chart', data)
    bpy.context.collection.objects.link(thing)
    left, right, low, high = chart.rect
    middle = np.array(((left + right) / 2, (low + high) / 2))
    data.sensor_fit, data.clip_start, data.clip_end = 'HORIZONTAL', 0.01, 300
    if chart.eye is None:
        data.type, data.ortho_scale = 'ORTHO', right - left
        place = chart.right * middle[0] + chart.up * middle[1] + chart.ahead * (chart.near - 1)
    else:
        data.sensor_width, data.lens = 36, 36 / (right - left)
        data.shift_x, data.shift_y = middle / (right - left)
        place = chart.eye
    columns = [scene.turned(axis) for axis in (chart.right, chart.up, -chart.ahead)]
    turn = Matrix([[*(axis[i] for axis in columns), scene.turned(place)[i]] for i in range(3)] + [[0, 0, 0, 1]])
    thing.matrix_world = turn
    bpy.context.scene.camera = thing


os.makedirs(CACHE, exist_ok=True)
stage = scene.start()
stage.render.film_transparent = True
things, parts, leaves = scene.fill()
where = scene.place_material()
for name, chart in charts.CHARTS.items():
    if ONLY and name not in ONLY:
        continue
    chart.frame(parts)
    aim(chart)
    for part, thing in things.items():
        thing.visible_camera = (part if isinstance(part, str) else part[0]) in chart.shows
    if name in charts.GATE:
        for what, pixels in gate.pictures(leaves[chart.shows[0]], np.abs(chart.rect[:2]), chart.rect[2:], chart.size).items():
            np.save(os.path.join(CACHE, f'{name} {what}.npy'), pixels)
    for group, share in (CARVED if name in charts.GATE else GROUPS).items():
        if group == 'glass' and name not in ('end', 'right', 'left'):
            continue
        start = time.time()
        scene.light('door' if group == 'cup' and name in charts.OUTSIDE else group, chart.dull, name in charts.OUTSIDE)
        bpy.context.view_layer.material_override = where if group == 'place' else None
        stage.cycles.use_denoising = group != 'place'
        stage.render.image_settings.color_depth = '32' if group == 'place' else '16'
        pixels = scene.shoot(os.path.join(CACHE, 'last.exr'), *chart.size, max(1, round(SAMPLES * share)))
        np.save(os.path.join(CACHE, f'{name} {group}.npy'), pixels.astype(np.float32 if group == 'place' else np.float16))
        print(name, group, chart.size, round(time.time() - start, 1), 's', flush=True)
