"""Puts castle, land and upper ward together."""
import numpy as np

import castle
import land
import picture
import shore
import ward
from model import Model


def build(cache, sources):
    data = picture.load(cache)
    pieces, stand, trees = land.load(data, cache, sources)
    m = Model()
    lights = castle.Lights(data['windows'])
    castle.build(m, lights, lambda x, y: float(land.sampled(data['land'], data['x'], data['y'], x, y)))
    shore.build(m, lights, stand)
    # Everything in the frame of the picture leans, the upper ward does not.
    for patch in m.patches:
        patch.points = picture.lean(patch.points)
    m.lamps = [(*picture.lean(np.array(lamp[:3])), *lamp[3:]) for lamp in m.lamps]
    m.floods = [(*picture.lean(np.array(flood[:3])), *picture.lean(np.array(flood[3:6])), *flood[6:]) for flood in m.floods]
    ward.build(m, lights)
    land.build(m, pieces, trees)
    return m
