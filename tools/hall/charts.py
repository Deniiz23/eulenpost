"""Charts: pictures of the hall that are laid onto its light model.

Each is taken from where the flight sees that part best, so the model needs neither carving nor reflections of its own.
"""
import numpy as np

import gate
import hall

#: Metres in the picture, or tangents when it is taken from the seat: left, right, low, high.
END = (-0.70, 0.70, -0.72, 1.08)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


class Chart:
    """The camera for one picture. `shows` names the parts it sees, all others only shade and light them."""

    def __init__(self, shows, density, ahead=(0, 0, -1), right=(1, 0, 0), eye=None, rect=None, low=(-99, -99, -99), high=(99, 99, 99), dull=False, near=None):
        self.shows, self.density, self.eye, self.rect, self.dull, self.near = shows.split(','), density, eye, rect, dull, near
        self.low, self.high = np.array(low, float), np.array(high, float)
        self.ahead = unit(ahead)
        self.right = unit(right - np.dot(right, self.ahead) * self.ahead)
        self.up = np.cross(self.right, self.ahead)

    def flat(self, points):
        """Where places in the hall lie in the picture."""
        way = np.asarray(points, float) - (0 if self.eye is None else self.eye)
        flat = np.stack([way @ self.right, way @ self.up], -1)
        return flat if self.eye is None else flat / (way @ self.ahead)[..., None]

    def frame(self, parts):
        """Fits the picture around what it shows between two corners of the hall."""
        if self.near is None:
            points = np.concatenate([p for name in self.shows for p, *_ in parts[name].parts])
            points = points[((points > self.low) & (points < self.high)).all(1)]
            self.near = (points @ self.ahead).min()
        if self.rect is None:
            flat = self.flat(points)
            self.rect = (flat[:, 0].min(), flat[:, 0].max(), flat[:, 1].min(), flat[:, 1].max())
        left, right, low, high = self.rect
        self.size = round((right - left) * self.density), round((high - low) * self.density)


CHARTS = {
    'end': Chart('right,left,choir,floor,steps,dais', 1400, eye=np.array(hall.SEAT), rect=END),
    # The floor in front of the cup, with the reflections seen on the way there.
    'apron': Chart('floor,steps,dais', 1000, eye=np.array((0, 1.75, -27.0)), rect=(-1.18, 1.18, -0.25, -0.06)),
    'right': Chart('right', 62, ahead=(1, 0, -1)),
    'left': Chart('left', 62, ahead=(-1, 0, -1)),
    'floor': Chart('floor,steps,dais', 96, ahead=(0, -1, 0), right=(0, 0, 1), rect=(-33.4, 1.4, -hall.AISLE, hall.AISLE), dull=True),
    'steps': Chart('steps', 110, ahead=(0, -0.5, -1)),
    'truss': Chart('truss 3', 75, ahead=(0, 0.42, -0.907), low=(-0.01, -9, -99)),
    'ribs': Chart('ribs', 40, ahead=(0, 0.42, -0.907)),
    'table': Chart('table 1', 170, ahead=(0.45, -0.55, -0.70), right=(0, 0, 1), low=(0, -1, -99)),
    'torch': Chart('torches', 130, ahead=(0.5, -0.15, -0.85), low=(5, 3, -18.4), high=(7, 5, -17.6)),
    'chairs': Chart('chairs', 95, ahead=(0, -0.03, -1)),
    'high table': Chart('high table', 100, ahead=(0, -0.05, -1)),
    'plinth': Chart('plinth', 280, ahead=(0, -0.12, -1)),
    'bowl': Chart('bowls', 130, ahead=(0.3, -0.1, -1), low=(0, -1, -99)),
}
#: Parts seen from the court. Here the light through the open doors takes the place of the light of the cup.
OUTSIDE = {
    # Taken from above the court. The flight comes in lower, but the front looks right from there too. The portal is taken from where the flight almost stops in front of it.
    'gable': Chart('front', 1900, eye=np.array((0, 7.0, 26.0)), rect=(-0.305, 0.305, 0.155, 0.61), near=-3),
    # Only the right half, mirrored for the left, so that it can have more pixels. The flight almost stops in front of it.
    'flank': Chart('front', 1450, eye=np.array((0, 7.0, 26.0)), rect=(0.195, 0.315, -0.475, 0.19), near=-3),
    'portal': Chart('front', 1600, eye=np.array((0, 2.2, 9.6)), low=(-0.01, -0.2, -1), high=(4.99, 11.3, 3)),
    'shields': Chart('front', 150, ahead=(0, 0, -1), rect=gate.ROW[::2] + gate.ROW[1::2], near=-3),
    'stairs': Chart('stairs', 120, ahead=(0, -0.5, -1), low=(-0.01, -99, -99)),
    'rail': Chart('rails', 64, ahead=(0.5, -0.35, -0.8), low=(0, -9, -99)),
    'lantern': Chart('lanterns', 190, ahead=(0.2, -0.3, -1), low=(0, -0.3, 8), high=(3, 9, 9.4)),
    'basket': Chart('baskets', 130, ahead=(0.3, -0.05, -1), low=(0, -1, -99)),
}
CHARTS |= OUTSIDE
#: The doors. Both leaves share one picture, except for the boards with the beasts, which have their own at a higher density.
GATE = {'leaf': Chart('other door', 200, rect=(0, hall.PORTAL['a'], 0, hall.PORTAL['apex']), near=-0.3)}
for leaf, beasts in gate.BEASTS.items():
    for column, beast in enumerate(beasts):
        left, right, low, high = gate.board(column)
        GATE[beast] = Chart(leaf, 340, rect=(left, right, low, high) if leaf == 'other door' else (-right, -left, low, high), near=-0.3)
CHARTS |= GATE
