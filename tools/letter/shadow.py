"""Turns the difference between two pictures into a shadow with transparency.

Usage: shadow.py LIT.png SHADED.png OUTPUT.png
"""
import sys

import numpy as np
from PIL import Image, ImageFilter

lit, shaded = (np.asarray(Image.open(path).convert('RGBA'), dtype=float) for path in sys.argv[1:3])
light = np.clip(shaded[..., :3].sum(-1) / np.maximum(lit[..., :3].sum(-1), 1), 0, 1)
alpha = (1 - light) * (lit[..., 3] > 128) * 255
picture = np.zeros((*alpha.shape, 4), dtype=np.uint8)
picture[..., :3] = (24, 12, 4)
picture[..., 3] = alpha
Image.fromarray(picture).filter(ImageFilter.GaussianBlur(1.5)).save(sys.argv[3])
