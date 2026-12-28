"""Textures computed as arrays: masonry, flagstones, stained glass. All of them original work."""
import numpy as np


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def fractal(size, beta=1.7, seed=0, stretch=(1, 1), coarsest=1):
    """Cloudy noise from 0 to 1 that repeats without a seam."""
    rng = np.random.default_rng(seed)
    h, w = size
    fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w
    f = np.hypot(fx * stretch[0], fy * stretch[1])
    keep = f >= coarsest
    f[~keep] = 1
    spectrum = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) * f ** -beta * keep
    noise = np.fft.irfft2(spectrum, size)
    return np.clip(0.5 + noise / noise.std() / 6, 0, 1).astype(np.float32)


def masonry(pixels, metres, courses, lengths, joint, edge, seed, bent=1.0):
    """Irregular blocks in courses.

    Returns height in metres, a shade for each block, the joints and a hue for each block. Repeats after `metres`.
    """
    rng = np.random.default_rng(seed)

    def split(low, high):
        sizes = []
        while sum(sizes) < metres:
            sizes.append(rng.uniform(low, high))
        return np.concatenate([[0], np.cumsum(sizes)]) * metres / sum(sizes)

    size = (pixels, pixels)
    scale = metres / pixels
    y, x = np.mgrid[0:pixels, 0:pixels].astype(np.float32) * scale
    # Bends the edges a little.
    x += (fractal(size, 1.6, seed + 1, coarsest=metres * 1.5) - 0.5) * 0.05 * bent
    y += (fractal(size, 1.6, seed + 2, coarsest=metres * 1.5) - 0.5) * 0.045 * bent
    x, y = x % metres, y % metres
    height, shade, joints, hue = (np.zeros(size, np.float32) for _ in range(4))
    rows = split(*courses)
    row = np.clip(np.searchsorted(rows, y, 'right') - 1, 0, len(rows) - 2)
    for r in range(len(rows) - 1):
        here = row == r
        px, py = x[here], y[here]
        shift = rng.uniform(0, metres)
        ends = split(*lengths)
        along = (px + shift) % metres
        block = np.clip(np.searchsorted(ends, along, 'right') - 1, 0, len(ends) - 2)
        dx = np.minimum(along - ends[block], ends[block + 1] - along)
        dy = np.minimum(py - rows[r], rows[r + 1] - py)
        # Rounded corners.
        round_off = 0.035
        far = round_off - np.hypot(np.maximum(round_off - dx, 0), np.maximum(round_off - dy, 0))
        far = np.where((dx > round_off) | (dy > round_off), np.minimum(np.minimum(dx, dy), round_off), far)
        n = len(ends)
        tilt = rng.normal(0, 0.006, (2, n))
        level = rng.normal(0, 0.0035, n)
        body = level[block] + tilt[0][block] * (along - (ends[block] + ends[block + 1]) / 2) + tilt[1][block] * (py - (rows[r] + rows[r + 1]) / 2)
        rises = smooth(joint / 2, joint / 2 + edge, far)
        height[here] = body * rises - 0.012 * (1 - rises)
        shade[here] = np.clip(rng.normal(0.5, 0.2, n), 0, 1)[block]
        hue[here] = rng.uniform(0, 1, n)[block]
        joints[here] = 1 - smooth(joint * 0.35, joint * 0.8, far)
    height += (fractal(size, 1.35, seed + 3, coarsest=metres * 2) - 0.5) * 0.02
    height += (fractal(size, 0.8, seed + 4, coarsest=metres * 14) - 0.5) * 0.0035
    return np.stack([height, shade, joints, hue], -1)


RUBY, AMBER, SEA, NIGHT, VIOLET, PEARL = (np.array(c) for c in ((0.62, 0.05, 0.035), (0.95, 0.5, 0.1), (0.10, 0.36, 0.42), (0.05, 0.14, 0.42), (0.2, 0.08, 0.32), (0.5, 0.62, 0.62)))
BLUES = np.stack([NIGHT, SEA, (0.09, 0.22, 0.4), (0.16, 0.34, 0.44), PEARL, (0.07, 0.16, 0.3)])


def star(x, y, points, outer, inner):
    """Positive inside a star, in metres from its edge."""
    step = np.pi / points
    t = np.abs((np.arctan2(x, y) + step) % (2 * step) - step) / step
    return outer * inner / (inner + (outer - inner) * t ** 0.8) - np.hypot(x, y)


def roundel(x, y, radius, n, lot):
    """A medallion with a star or a crescent: colour and distance to the next lead."""
    r, turn = np.hypot(x, y), np.arctan2(x, y) / (2 * np.pi) + 0.5
    sector = np.floor(turn * 16).astype(int) % 16
    colour = np.where((sector % 2 == 0)[..., None], RUBY, AMBER) * (0.7 + 0.4 * lot[sector])[..., None]
    lead = np.minimum(np.abs((turn * 16 + 0.5) % 1 - 0.5) / 16 * 2 * np.pi * r, np.abs(r - radius * 0.74))
    sign = np.where(n % 2 == 0, star(x, y, 8, radius * 0.6, radius * 0.24), np.minimum(radius * 0.5 - r, np.hypot(x - radius * 0.2, y - radius * 0.08) - radius * 0.42))
    field = np.where((sign > 0)[..., None], AMBER * 1.15, NIGHT * (0.8 + 0.4 * lot[sector // 2])[..., None])
    inner = r < radius * 0.74
    return np.where(inner[..., None], field, colour), np.where(inner, np.minimum(np.abs(sign), np.abs(r - radius * 0.74)), lead)


def window(a, sill, spring, apex, lights, circles, seed=5, fine=200):
    """The stained glass of a whole window, its foot in the last row, `fine` pixels to the metre.

    Diamond panes in blue, borders of ruby, amber and violet, and roundels with a star or a crescent.
    """
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[round((apex - sill) * fine) - 1:-1:-1, 0:round(2 * a * fine)].astype(np.float32) / fine
    x, y = x - a, y + sill
    lots = rng.uniform(0, 1, (4, 257))
    lot = lambda k, *cells: lots[k][sum(cell.astype(int) * prime for cell, prime in zip(cells, (31, 57))) % 257]
    p, q = x / 0.125 + y / 0.19, x / 0.125 - y / 0.19
    colour = BLUES[np.minimum((lot(0, np.floor(p), np.floor(q)) * 6).astype(int), 5)] * (0.45 + 0.85 * lot(1, np.floor(q), np.floor(p)))[..., None]
    lead = np.minimum(np.abs(p - np.round(p)), np.abs(q - np.round(q))) * 0.104

    step = 2 * a / lights
    half = step / 2 - 0.05
    k = np.clip(np.floor((x + a) / step), 0, lights - 1)
    u = x + a - (k + 0.5) * step
    below = y < spring + 0.05
    edge = half - np.abs(u)
    piece = np.floor(y / 0.17)
    side = np.sign(u) + 2 * k
    pieces = np.stack([RUBY, AMBER, RUBY, VIOLET])[np.minimum((lot(2, piece, side) * 4).astype(int), 3)] * (0.6 + 0.5 * lot(3, piece, side))[..., None]
    border = below & (edge < 0.085)
    colour = np.where(border[..., None], pieces, colour)
    lead = np.where(border, np.minimum(np.abs(edge - 0.085), np.abs(y / 0.17 - np.round(y / 0.17)) * 0.17), np.where(below, np.minimum(lead, edge - 0.085), lead))

    radius = min(half - 0.1, 0.3)
    n = np.round((y - sill - 0.85) / 1.36)
    v = y - sill - 0.85 - n * 1.36
    disc = (np.hypot(u, v) < radius) & (n >= 0) & (y - v + radius < spring + 0.05)
    medal, wire = roundel(u, v, radius, n + k, lots[1])
    colour = np.where(disc[..., None], medal, colour)
    lead = np.where(disc, np.minimum(wire, radius - np.hypot(u, v)), lead)
    for i, (cx, cy, r, _) in enumerate(circles):
        disc = np.hypot(x - cx, y - cy) < r
        medal, wire = roundel(x - cx, y - cy, r * 0.8, np.full(x.shape, i), lots[2])
        colour = np.where(disc[..., None], medal, colour)
        lead = np.where(disc, wire, lead)
    return (colour * (1 - 0.97 * np.exp(-(lead / 0.0055) ** 4))[..., None]).astype(np.float32)
