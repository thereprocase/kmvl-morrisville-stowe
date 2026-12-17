"""Replacement aerial tiles: small patches of generated grass over prints in the simulator's aerial image.

  python tools/make_aerial_patches.py

The simulator's aerial image shows the PAPI units and a fence line as flat prints. Six secondary aerial tiles
cover them with grass. No aerial image is read here. Each tile is built from two things kept under
tools/data/:

  aerial-masks/<tile>.png   the alpha mask of the tile (8-bit, our own geometry: where the patch is and how
                            it fades out at its edge)
  aerial-stats.json         numbers measured once per patch from the ground beside the print: a plane-fit
                            mean colour, the spread of brightness and of colour about it, and the size of
                            the grain in pixels

Inside each patch the colour is the fitted plane plus band-limited noise of the measured grain size (one
octave at that size, one at a third of it), mostly as brightness with a small independent part per colour
channel, scaled to the measured spread. Seeds are fixed, so a run always gives the same bytes. Pixels outside
the mask are transparent black. Tiles are 8-bit RGBA, 256 px, named by their quadkey.
"""
import json
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, label

here = Path(__file__).resolve().parent
tiles = here.parent / "project" / "PackageSources" / "CGL" / "aerial_images"
stats = json.loads((here / "data" / "aerial-stats.json").read_text(encoding="utf-8"))
HALF_WIDTH_TO_SIGMA = 1 / 1.665      # Gaussian-filtered noise: autocorrelation falls to half at 1.665 sigma


def unit(field, inside):
    """Zero mean and unit spread over the patch."""
    values = field[inside]
    return (field - values.mean()) / max(values.std(), 1e-9)


def grain(rng, shape, length):
    coarse = gaussian_filter(rng.standard_normal(shape), max(length, 0.6) * HALF_WIDTH_TO_SIGMA)
    fine = gaussian_filter(rng.standard_normal(shape), max(length / 3, 0.3) * HALF_WIDTH_TO_SIGMA)
    return coarse / coarse.std() * 0.8 + fine / fine.std() * 0.6


for name, patches in sorted(stats["tiles"].items()):
    alpha = np.asarray(Image.open(here / "data" / "aerial-masks" / f"{name}.png").convert("L"))
    regions, count = label(alpha > 0)
    if count != len(patches):
        raise SystemExit(f"{name}: mask has {count} patches, statistics have {len(patches)}")
    rgb = np.zeros(alpha.shape + (3,))
    rows, cols = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    for index, patch in enumerate(patches, start=1):
        inside = regions == index
        rng = np.random.default_rng(zlib.crc32(f"{name}/{index}".encode()))
        brightness = unit(grain(rng, alpha.shape, patch["grain_px"]), inside) * patch["brightness_std"]
        for channel in range(3):
            mean, per_col, per_row = patch["plane"][channel]
            plane = mean + per_col * (cols - patch["centre"][0]) + per_row * (rows - patch["centre"][1])
            colour = unit(grain(rng, alpha.shape, patch["grain_px"] / 2), inside) * patch["colour_std"][channel]
            residual = unit(brightness + colour, inside) * patch["std"][channel]
            rgb[..., channel] = np.where(inside, plane + residual, rgb[..., channel])
    out = np.dstack([np.clip(np.rint(rgb), 0, 255), alpha]).astype(np.uint8)
    out[alpha == 0] = 0
    tiles.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "RGBA").save(tiles / f"{name}.png")
    print(name, "patches", count, "pixels", int((alpha > 0).sum()))
