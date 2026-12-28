"""Packs the parts of the castle that the flight sees into one file.

Usage: build.py CACHE SOURCES TILES OUT.glb

CACHE holds the output of `light.py`, SOURCES the scans that README.md names, TILES the output of `tiles.py`.
"""
import io
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import whole
from land import cloud, smooth
from tiles import METRES
from ward import HALL

#: Light values that become white in the light picture: windows and fires, moon, sky. Must match the shaders in src/scene/castle.ts.
BRIGHTEST = (1.6, 1.05, 1.2)
#: The same for the trees: moon, sky, windows and fires.
LIGHTEST = (1.0, 1.1, 0.8)
#: Positions are stored as integers relative to MIDDLE, in steps per metre. The land reaches farther than the walls and is never seen as close, so it uses COARSE.
FINE, COARSE = 200, 100
MIDDLE = np.array((0.0, 45.0, -320.0))
#: Steps of a texture coordinate per tile. Glass uses 16 times as many, for its whole picture.
STEPS = 1024


def light(cache):
    """The three lights in one picture. Stains are baked in as well, because they darken every light equally."""
    warm, moon, sky = (np.load(Path(cache) / f'light {name}.npy').astype(np.float32) for name in ('warm', 'moon', 'sky'))
    place, normal = (np.load(Path(cache) / f'light {name}.npy').astype(np.float32) for name in ('place', 'normal'))
    known = np.abs(place).sum(-1) > 0
    p, up, tone = place[known], (normal[known] * 2 - 1)[:, 2], np.load(Path(cache) / 'light tone.npy').astype(np.float32)[..., 0][known]
    streaks = smooth(0.34, 0.62, cloud(p * (1, 1, 0.12), 1.7, 3))
    stains = smooth(0.30, 0.66, cloud(p, 6.5, 5))
    wall = 1 - smooth(0.3, 0.7, np.abs(up))
    worn = (0.62 + 0.38 * np.where(wall > 0, 1 - wall + wall * streaks, 1)) * (0.70 + 0.42 * stains)
    # Scanned rock brings its own stains.
    worn = np.where(tone > 0, tone.clip(0.25, 1.7) * (0.8 + 0.3 * stains), worn)
    out = np.zeros((*warm.shape, 3), np.float32)
    for k, (pixels, white) in enumerate(zip((warm, moon, sky), BRIGHTEST)):
        out[known, k] = np.sqrt((pixels[known] * worn / white).clip(0, 1))
    return out[::-1]


def packed(pixels, quality, subsampling=0):
    file = io.BytesIO()
    Image.fromarray((pixels * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(file, 'JPEG', quality=quality, subsampling=subsampling, optimize=True, progressive=True)
    return file.getvalue()


def whole_numbers(points, fine):
    out = np.round((points - MIDDLE) * fine)
    assert np.abs(out).max() < 32768, 'too far from the middle'
    return out


class Glb:
    """A minimal GLB writer."""

    def __init__(self):
        self.chunks, self.views, self.accessors, self.meshes, self.nodes = [], [], [], [], []

    def view(self, data, **more):
        self.views.append({'buffer': 0, 'byteOffset': sum(map(len, self.chunks)), 'byteLength': len(data), **more})
        self.chunks.append(data + b'\0' * (-len(data) % 4))
        return len(self.views) - 1

    def node(self, name, fine):
        self.nodes.append({'name': name, 'mesh': len(self.meshes) - 1, 'scale': [1 / fine] * 3, 'translation': MIDDLE.tolist()})

    def mesh(self, name, corners, faces, fine):
        """Corners as records of 20 bytes: position and tone, normal, tile coordinate, light coordinate."""
        corners, order = np.unique(corners, return_inverse=True)
        faces = order.reshape(-1)[faces]
        # In the order of the triangles, so that corners used together are stored together.
        first = np.full(len(corners), faces.size)
        np.minimum.at(first, faces.ravel(), np.arange(faces.size))
        rank = np.empty_like(first)
        rank[np.argsort(first)] = np.arange(len(first))
        corners, faces = corners[np.argsort(first)], rank[faces]
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        # Unused corners are at the end.
        corners = corners[:faces.max() + 1]
        view = self.view(corners.tobytes(), byteStride=corners.itemsize, target=34962)
        attributes = {}
        for key, offset, component, kind, normalized in (('_PLACE', 0, 5122, 'VEC4', False), ('NORMAL', 8, 5120, 'VEC3', True), ('TEXCOORD_0', 12, 5122, 'VEC2', False), ('TEXCOORD_1', 16, 5123, 'VEC2', True)):
            self.accessors.append({'bufferView': view, 'byteOffset': offset, 'componentType': component, 'count': len(corners), 'type': kind, 'normalized': normalized})
            attributes[key] = len(self.accessors) - 1
        wide = len(corners) > 65535
        self.accessors.append({'bufferView': self.view(faces.ravel().astype(np.uint32 if wide else np.uint16).tobytes(), target=34963), 'componentType': 5125 if wide else 5123, 'count': faces.size, 'type': 'SCALAR'})
        self.meshes.append({'name': name, 'primitives': [{'attributes': attributes, 'indices': len(self.accessors) - 1}]})
        self.node(name, fine)
        print(f'{name}: {len(faces)} triangles, {len(corners)} corners')

    def dots(self, name, places, about):
        """Points with a position and size, and four small numbers about each."""
        attributes = {}
        for key, array, component in (('_PLACE', places, 5122), ('_ABOUT', about, 5121)):
            array = np.ascontiguousarray(array, np.int16 if component == 5122 else np.uint8)
            self.accessors.append({'bufferView': self.view(array.tobytes(), byteStride=array.strides[0], target=34962), 'componentType': component, 'count': len(array), 'type': 'VEC4', 'normalized': component == 5121})
            attributes[key] = len(self.accessors) - 1
        self.meshes.append({'name': name, 'primitives': [{'attributes': attributes, 'mode': 0}]})
        self.node(name, COARSE)
        print(name, len(places))

    def write(self, path, pictures, extras):
        """`pictures` must be in the order that castle.ts expects. No material uses them, because castle.ts brings its own."""
        images = [{'bufferView': self.view(data), 'mimeType': 'image/webp' if data[:4] == b'RIFF' else 'image/jpeg'} for data in pictures.values()]
        binary = b''.join(self.chunks)
        head = {'asset': {'version': '2.0', 'generator': 'tools/castle'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
                'scene': 0, 'scenes': [{'nodes': list(range(len(self.nodes))), 'extras': extras}], 'nodes': self.nodes, 'meshes': self.meshes,
                'textures': [{'source': k, 'sampler': 0, 'name': name} for k, name in enumerate(pictures)], 'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
                'images': images, 'accessors': self.accessors, 'bufferViews': self.views, 'buffers': [{'byteLength': len(binary)}]}
        text = json.dumps(head, separators=(',', ':')).encode()
        text += b' ' * (-len(text) % 4)
        with open(path, 'wb') as file:
            file.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(binary)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
        sizes = {name: round(len(data) / 1e3) for name, data in pictures.items()}
        print(f'{path}: {(28 + len(text) + len(binary)) / 1e6:.2f} MB, model {round((len(binary) - sum(map(len, pictures.values()))) / 1e3)} kB, pictures {sizes} kB')


CORNER = np.dtype([('place', '<i2', 4), ('normal', 'i1', 4), ('tile', '<i2', 2), ('light', '<u2', 2)])


def records(patch, uv, seed):
    out = np.zeros(len(patch.points), CORNER)
    out['place'][:, :3] = whole_numbers(patch.points, COARSE if patch.part == 'land' else FINE)
    out['place'][:, 3] = round(min(patch.tone, 8) * 1000)
    out['normal'][:, :3] = np.round(patch.normals * 127)
    if patch.kind == 'glass':
        # Glass has a brightness and a seed in place of a light coordinate.
        out['tile'] = np.round(patch.tile * STEPS * 16)
        out['light'] = seed
    elif patch.kind == 'rock':
        # The shader projects the rock tile from three sides, so there is no tile coordinate.
        out['light'] = np.round(np.stack([uv[:, 0], 1 - uv[:, 1]], 1) * 65535)
    else:
        flat = patch.tile / METRES[patch.kind]
        flat = flat - np.floor(flat.min(0))
        out['tile'] = np.round(flat * STEPS).clip(-32767, 32767)
        out['light'] = np.round(np.stack([uv[:, 0], 1 - uv[:, 1]], 1) * 65535)
    return out


if __name__ == '__main__':
    cache, sources, tiles, path = sys.argv[1:5]
    m = whole.build(cache, sources)
    near, uv = (np.load(Path(cache) / f'{name}.npy') for name in ('seen', 'islands'))
    luck = np.random.default_rng(5)
    parts, glows, corner, face = {}, [], 0, 0
    for patch in m.patches:
        seen, own = np.isfinite(near[face:face + len(patch.faces)]), uv[corner:corner + len(patch.points)]
        corner, face = corner + len(patch.points), face + len(patch.faces)
        if seen.any():
            if patch.kind == 'glass' and patch.tone > 0.3:
                middle, size = (patch.points.max(0) + patch.points.min(0)) / 2, np.ptp(patch.points, 0)
                glows.append((*(middle + patch.normals[0] * 0.3), math.sqrt(max(size[1] * math.hypot(size[0], size[2]), 0.02)), min(patch.tone, 1.6), 0))
            made = parts.setdefault(f'{patch.part} {patch.kind}', [[], [], 0])
            made[0].append(records(patch, own, luck.integers(0, 65536, 2)))
            made[1].append(patch.faces[seen] + made[2])
            made[2] += len(patch.points)
    glb = Glb()
    for name, (corners, faces, _) in sorted(parts.items()):
        glb.mesh(name, np.concatenate(corners), np.concatenate(faces), COARSE if name.startswith('land') else FINE)
    # From far to near, because they are blended over each other.
    trees, lit = m.trees, np.load(Path(cache) / 'light trees.npy')
    order = np.argsort(trees[:, 2])
    trees, lit = trees[order], lit[order]
    # Compress strong lantern light, or trees next to a lantern are overexposed.
    lit[:, 2] /= 1 + lit[:, 2] / 0.22
    glb.dots('trees', np.concatenate([whole_numbers(trees[:, :3], COARSE), np.round(trees[:, 3:4] * 1000)], 1), np.concatenate([np.sqrt((lit / LIGHTEST).clip(0, 1)) * 255, (trees[:, 4:5] * 2 + trees[:, 5:6]) * 16], 1))
    glows += [(*place, size, 1.6, 1) for *place, _, size, kind in m.lamps if kind == 'lamp']
    glows = np.array(glows)
    glows = glows[np.argsort(glows[:, 2])]
    glb.dots('glows', np.concatenate([whole_numbers(glows[:, :3], COARSE), np.round(glows[:, 3:4] * 1000)], 1), np.stack([glows[:, 4] / 1.6 * 255, luck.integers(0, 256, len(glows)), glows[:, 5] * 255, 0 * glows[:, 5]], 1))
    pictures = {'light': packed(light(cache), 80)}
    pictures |= {name: (Path(tiles) / f'{name}.jpg').read_bytes() for name in ('stone', 'slate', 'rock', 'paving', 'glass', 'trees', 'air')}
    fires = [np.round(np.array(place) - HALL, 3).tolist() for *place, _, size, kind in m.lamps if kind == 'fire']
    glb.write(path, pictures, {'fires': fires})
