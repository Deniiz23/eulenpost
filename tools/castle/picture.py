"""What the model takes from the picture of the valley (`tools/landscape`): its lit windows, its trees and its land."""
import sys
from pathlib import Path

import numpy as np

#: Scene units per metre of the picture.
SCALE = 0.5
#: Relative brightness of the three kinds of windows.
STRENGTH = {'window': 1.0, 'dim window': 0.61, 'dark window': 0.29}


def place(x, y, z):
    """
    Converts metres of the picture, y away and z up, to the scene. The frame of the picture is shifted to the left, so the
    scene leans to the left with distance. `lean` applies that to everything at the end.
    """
    return np.stack(np.broadcast_arrays(SCALE * np.asarray(x, float), SCALE * (np.asarray(z, float) - 5), -SCALE * np.asarray(y, float)), -1)


def lean(points):
    return points + points[..., 2:] * (0.05, 0, 0)


def load(cache):
    """Building the scene of the picture takes a while, so the result is cached."""
    path = Path(cache) / 'picture.npz'
    if not path.exists():
        import bpy

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'landscape'))
        import render as lake

        bpy.context.view_layer.update()
        windows, trees = [], []
        for thing in bpy.data.objects:
            if thing.type != 'MESH':
                continue
            if thing.data.materials[0].name in STRENGTH and thing.name.startswith('window'):
                points = np.array([thing.matrix_world @ v.co for v in thing.data.vertices])
                foot = place(*points[:2].mean(0))
                windows.append((*foot, STRENGTH[thing.data.materials[0].name]))
            elif thing.name.startswith('tree'):
                trees.append((*place(*thing.location), thing.scale.z * SCALE, float(thing.data.name.startswith('fir')), thing.rotation_euler.z))
        x, y = np.arange(-420, 724, 2.5), np.arange(370, 944, 2.5)
        land = np.array([[lake.land(a, b) for a in x] for b in y])
        far = next(thing for thing in bpy.data.objects if thing.name == 'far').data
        hills = np.empty(len(far.vertices) * 3)
        far.vertices.foreach_get('co', hills)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, windows=np.array(windows), trees=np.array(trees), x=x, y=y, land=land, hills=hills.reshape(130, 420, 3))
    return np.load(path)
