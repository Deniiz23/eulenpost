"""Paints the repeating tiles of the castle (stone, slate, rock, paving) and the glass of its windows.

Usage: tiles.py SOURCES OUT_DIR

SOURCES holds the scans from Poly Haven that README.md names. In a tile red and green are the slope of the surface to the
right and up, and blue is its brightness, including the shadow in the joints. The glass is a colour picture.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent.parent / 'hall'))
import castle  # noqa: E402
from paint import fractal, masonry, smooth  # noqa: E402
from shapes import foils, inside, pointed, trefoil_arch  # noqa: E402

#: Metres that a tile covers. The value for rock must match its shader in src/scene/castle.ts.
METRES = {'stone': 5.0, 'slate': 2.7, 'rock': 9.0, 'paving': 5.8}


def scan(sources, name, what, size, box=None):
    """One picture of a scan, from 0 to 1, the first row at the top."""
    image = Image.open(Path(sources) / name / f'{name}_{what}_2k.jpg').convert('RGB')
    if box:
        image = image.crop(box)
    return np.asarray(image.resize(size, Image.LANCZOS), np.float32) / 255


def grey(pixels):
    return pixels @ np.array((0.3, 0.59, 0.11), np.float32)


def soft(pixels, reach):
    """Blurs with wrap-around, so that the tile stays seamless."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(pixels.shape[1]), np.fft.fftfreq(pixels.shape[0])))
    return np.fft.ifft2(np.fft.fft2(pixels) * np.exp(-2 * (math.pi * f * reach) ** 2)).real.astype(np.float32)


def slopes(height, metres):
    """Slopes of a height map in metres, to the right and up."""
    pixel = metres / height.shape[0]
    return np.stack([(np.roll(height, 1, 1) - np.roll(height, -1, 1)) / (2 * pixel), (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * pixel)], -1)


def tile(slope, shade):
    """Packs slope and shade into RGB. Slopes are clipped at 1.2."""
    return np.concatenate([(0.5 + slope / 2.4).clip(0, 1), shade.clip(0, 1)[..., None]], -1)


def stone(sources, size=1024):
    metres = METRES['stone']
    height, shade, joints, _ = np.moveaxis(masonry(size * 2, metres, (0.30, 0.50), (0.48, 1.25), 0.013, 0.030, 3, 0.45), -1, 0)
    # The surface of the blocks comes from a rock scan, which repeats twice per tile.
    skin = np.tile(grey(scan(sources, 'rock_face_03', 'disp', (size, size))), (2, 2))
    skin = skin - soft(skin, 24)
    colour = np.tile(grey(scan(sources, 'medieval_blocks_03', 'diff', (size, size))), (2, 2))
    colour = colour / soft(colour, 60)
    relief = slopes(soft(height * 1.5 + skin * 0.030, 1.6), metres)
    light = (0.42 + 0.34 * shade) * (1 - 0.55 * joints) * (0.55 + 0.45 * colour) * (0.82 + 0.36 * fractal(shade.shape, 1.2, 8, coarsest=2))
    light *= 1 + (skin * 3.0).clip(-0.4, 0.3)
    return half(tile(relief, soft(light, 1.2)))


def half(pixels):
    return (pixels[::2, ::2] + pixels[1::2, ::2] + pixels[::2, 1::2] + pixels[1::2, 1::2]) / 4


def slate(sources, size=1024):
    # The scan ends in a ridge at its top. Below it 26 rows repeat.
    box = (0, 136, 2048, 2048 - 25)
    normal = scan(sources, 'roof_slates_03', 'nor_gl', (size, size), box)[..., :2] * 2 - 1
    # The scan is slightly tilted, which would shade every tile from top to bottom.
    normal -= np.stack([soft(normal[..., k], 70) for k in range(2)], -1)
    colour = grey(scan(sources, 'roof_slates_03', 'diff', (size, size), box))
    dark = grey(scan(sources, 'roof_slates_03', 'ao', (size, size), box))
    light = (colour / soft(colour, 90)).clip(0.4, 1.9) * 0.46 * dark ** 1.5
    return tile(normal * 1.15, light)


def rock(sources, size=1024):
    normal, small = (scan(sources, name, 'nor_gl', (size, size))[..., :2] * 2 - 1 for name in ('rock_face_03', 'mossy_rock'))
    colour, dark = (grey(scan(sources, 'rock_face_03', what, (size, size))) for what in ('diff', 'ao'))
    light = (colour / soft(colour, 120)).clip(0.3, 1.9) * 0.5 * dark ** 1.3
    return tile(normal * 1.3 + small * 0.35, light)


def paving(_, size=512):
    metres = METRES['paving']
    height, shade, joints, _ = np.moveaxis(masonry(size * 2, metres, (0.55, 0.95), (0.6, 1.4), 0.016, 0.035, 12, 0.5), -1, 0)
    relief = slopes(height * 0.8 + (fractal(height.shape, 1.1, 5, coarsest=9) - 0.5) * 0.012, metres)
    light = (0.40 + 0.38 * shade) * (1 - 0.75 * joints) * (0.7 + 0.6 * fractal(shade.shape, 1.3, 9, coarsest=3))
    return half(tile(relief, light))


# Glass ----------------------------------------------------------------------

RUBY, AMBER, SEA, NIGHT = (np.array(c) for c in ((0.75, 0.09, 0.05), (1.0, 0.52, 0.14), (0.16, 0.42, 0.50), (0.12, 0.22, 0.60)))


def near(points, line):
    """Distance of each point from a line of corners."""
    out = np.full(points.shape[:-1], 1e9, np.float32)
    for a, b in zip(line[:-1], line[1:]):
        way = b - a
        t = (((points - a) @ way) / max(way @ way, 1e-9)).clip(0, 1)
        out = np.minimum(out, np.linalg.norm(points - a - t[..., None] * way, axis=-1))
    return out


def within(points, loop):
    return inside(points.reshape(-1, 2), np.asarray(loop)).reshape(points.shape[:-1])


def candlelight(x, y, h, seed, lead=0.17, tall=0.24):
    """Leaded panes in front of a room full of candles: bright where these stand, darker towards the vault."""
    rng = np.random.default_rng(seed)
    p, q = x / lead + y / tall, x / lead - y / tall
    lots = rng.uniform(0, 1, 997)
    lot = lots[(np.floor(p).astype(int) * 31 + np.floor(q).astype(int) * 57) % 997]
    wire = np.minimum(np.abs(p - np.round(p)), np.abs(q - np.round(q))) * lead * 0.75
    up = y / h
    glow = 0.50 + 0.62 * np.exp(-((up - 0.20) / 0.22) ** 2) - 0.12 * up
    # The candles themselves, seen through uneven glass.
    for _ in range(int(9 * h)):
        cx, cy, r = rng.uniform(x.min(), x.max()), h * rng.uniform(0.06, 0.42), rng.uniform(0.035, 0.08)
        glow = glow + 0.75 * np.exp(-((x - cx) ** 2 + ((y - cy) * 0.6) ** 2) / r ** 2)
    glow = glow * (0.72 + 0.5 * lot) * (1 - 0.88 * np.exp(-(wire / 0.011) ** 4))
    colour = np.stack([np.ones_like(glow), 0.60 + 0.20 * smooth(0.5, 1.5, glow), 0.22 + 0.40 * smooth(0.6, 1.8, glow)], -1)
    return colour * glow[..., None], lot


def pane(kind, w, h, pixels, seed=1):
    """One window, w by h metres, the first row at the top."""
    scale = 3
    wide, tall = pixels[0] * scale, pixels[1] * scale
    y, x = np.mgrid[tall - 1:-1:-1, 0:wide].astype(np.float32)
    x, y = (x + 0.5) / wide * w - w / 2, (y + 0.5) / tall * h
    points = np.stack([x, y], -1)
    colour, lot = candlelight(x, y, h, seed)
    bar = np.full(x.shape, 1e9, np.float32)
    half_width = 0.05
    if kind in ('great', 'pair'):
        lights = 3 if kind == 'great' else 2
        spring = h * 0.68
        step = w / lights
        for k in range(1, lights):
            bar = np.minimum(bar, np.where(y < spring + 0.05, np.abs(x + w / 2 - k * step), 1e9))
        for k in range(lights):
            middle = -w / 2 + (k + 0.5) * step
            head = trefoil_arch(step / 2 - 0.03, spring - step * 0.55, spring + step * 0.42, None, 8) + (middle, 0)
            outer = pointed(step / 2, spring - step * 0.55, spring + step * 0.55, None, 10) + (middle, 0)
            bar = np.minimum(bar, near(points, outer))
            solid = within(points, np.concatenate([outer, outer[:1]])) & ~within(points, np.concatenate([head, [(middle + step / 2, spring - step * 0.6), (middle - step / 2, spring - step * 0.6)]])) & (y > spring - step * 0.55)
            bar = np.where(solid, 0, bar)
        circles = [(0.0, spring + (h - spring) * 0.56, w * 0.20, 6), *((side * w * 0.23, spring + (h - spring) * 0.27, w * 0.115, 4) for side in (-1, 1))] if kind == 'great' else [(0.0, spring + (h - spring) * 0.50, w * 0.21, 4)]
        head = y > spring
        in_foil = np.zeros(x.shape, bool)
        for cx, cy, r, n in circles:
            r = min(r, 0.42)
            leaf = foils(n, r, r * 0.52, 90) + (cx, cy)
            disc = within(points, leaf)
            in_foil |= disc
            bar = np.minimum(bar, near(points, leaf))
            tint = (RUBY, NIGHT, AMBER)[n % 3] if kind == 'great' else SEA
            strong = np.hypot(x - cx, y - cy) < r * 0.5
            colour = np.where((disc & ~strong)[..., None], tint * (0.7 + 0.6 * lot)[..., None] * 1.15, colour)
        # Between the lights and the foils there is stone with small openings.
        above = pointed(w / 2, spring, h, None, 14)
        bar = np.where(head & ~in_foil & (near(points, above) < 0.07), 0, bar)
        # Borders of coloured glass along the bars.
        edge = (np.abs(((x + w / 2) / step) % 1 - 0.5) > 0.5 - 0.075 / step) & (y < spring - step * 0.5)
        lots = np.random.default_rng(seed + 9).integers(0, 4, 400)
        tints = np.stack([RUBY, AMBER, NIGHT, AMBER])[lots[(np.floor(y / 0.22).astype(int) * 7 + np.floor(x / step).astype(int)) % 400]]
        colour = np.where(edge[..., None], tints * (0.55 + 0.5 * smooth(0, 1, colour[..., :1])), colour)
        for level in np.arange(1.15, spring - step * 0.5, 1.15):
            bar = np.minimum(bar, np.abs(y - level) + 0.026)
    elif kind == 'lancet':
        bar = np.minimum(np.abs(y - h * 0.36), np.abs(y - h * 0.68)) + 0.03
    elif kind == 'small':
        bar = np.minimum(np.abs(x), np.abs(y - h * 0.42)) + 0.018
    elif kind == 'door':
        # Boards on iron hinges, and light in the gaps.
        plank = np.abs(((x + w / 2) / 0.21) % 1 - 0.5) * 0.21
        colour = np.stack([np.full_like(x, 0.20), np.full_like(x, 0.105), np.full_like(x, 0.05)], -1) * (0.6 + 0.6 * lot * 0 + 0.8 * fractal(x.shape, 1.2, 4, stretch=(1, 0.08)))[..., None]
        colour = colour * (0.35 + 0.65 * smooth(0.0, 0.012, 0.105 - plank))[..., None]
        for level in (0.18, 0.55):
            iron = np.abs(y - h * level) < 0.045
            colour = np.where(iron[..., None], 0.05, colour)
    if kind != 'door':
        colour = colour * (0.03 + 0.97 * smooth(half_width * 0.75, half_width * 1.15, bar))[..., None]
    colour = colour.reshape(pixels[1], scale, pixels[0], scale, 3).mean((1, 3))
    return colour


#: The most common size of each window type, in metres.
SIZES = {'great': (1.8, 8.7), 'pair': (1.0, 3.6), 'lancet': (0.66, 1.9), 'small': (0.5, 1.15), 'door': (1.3, 2.5)}


def glass(_, size=1024):
    out = np.zeros((size, size, 3), np.float32)
    for seed, (kind, (left, bottom, wide, tall)) in enumerate(castle.GLASS.items()):
        x, y, w, h = (round(n * size) for n in (left, 1 - bottom - tall, wide, tall))
        out[y:y + h, x:x + w] = pane(kind.split()[0], *SIZES[kind.split()[0]], (w, h), seed + 3)
    return (out / 1.9).clip(0, 1) ** (1 / 2.2)


MAKERS = {'stone': (stone, 66), 'slate': (slate, 74), 'rock': (rock, 66), 'paving': (paving, 74), 'glass': (glass, 74)}

if __name__ == '__main__':
    sources, out = sys.argv[1:3]
    Path(out).mkdir(parents=True, exist_ok=True)
    for name, (make, quality) in MAKERS.items():
        if len(sys.argv) > 3 and name not in sys.argv[3:]:
            continue
        pixels = make(sources)
        path = Path(out) / f'{name}.jpg'
        Image.fromarray((pixels * 255 + 0.5).astype(np.uint8)).save(path, quality=quality, subsampling=0, optimize=True, progressive=True)
        print(name, pixels.shape, round(path.stat().st_size / 1000), 'kB', pixels.reshape(-1, 3).mean(0).round(3))
