"""Base textures of the airport buildings and the taxiway, and the package thumbnail, generated from numbers.

  python tools/make_base_textures.py

No image is read. Every file is written from the constants below with fixed seeds, so a run always gives the
same bytes. File names, sizes and slot files match what the models and materials refer to:

  MaterialLib/Textures/KMVL_TAXI_ASPHALT_ALBEDO.PNG            256 px  one colour plus fine scalar noise
  ModelLib/texture/kmvl-<model>-siding-normal.png (7 names)    128 px  vertical ribs of metal siding
  ModelLib/texture/kmvl-term-Gray-asphalt-shingles-albedo.png  256 px  shingle courses with staggered tabs
  ModelLib/texture/kmvl-term-Pale-yellow-clapboard-albedo.png  256 px  lap siding with a shadow under each lap
  PackageDefinitions/.../ContentInfo/thumbnail.jpg             360 x 240 card with a runway shape

The building textures are also written to each model's own texture folder where the model has one.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

project = Path(__file__).resolve().parent.parent / "project"
sources = project / "PackageSources"
shared = sources / "ModelLib" / "texture"

# Taxiway asphalt: mean colour and the standard deviation of its noise, 0-255.
TAXI_MEAN, TAXI_STD, TAXI_SMOOTH = (71.7, 78.7, 81.7), 4.7, 0.31
# Siding: ribs across the 128 px tile and the peak slope of a rib as a normal-map X offset (0-255 scale).
RIBS, RIB_AMPLITUDE = 5, 29.5
SIDING_MODELS = ("c-gray", "c-large", "c-small", "n-ne", "n-nw", "s-upper", "wr-low")
# Shingles: courses per tile, mean colour, relative brightness of the shadow line between courses.
SHINGLE_COURSES, SHINGLE_MEAN, SHINGLE_GAP = 20, (36.2, 40.6, 40.1), 0.58
# Clapboard: laps per tile, mean colour, brightness of the two shadow rows under each lap.
LAPS, LAP_MEAN, LAP_SHADOW = 23, (151.8, 142.1, 94.0), (0.88, 0.66)


def save(array, name, folders):
    for folder in folders:
        if folder.is_dir():
            Image.fromarray(np.uint8(np.clip(np.rint(array), 0, 255))).save(folder / name)


def to_mean(grey, mean):
    """Scale a single-channel pattern so that each colour channel has the wanted mean."""
    return grey[..., None] / grey.mean() * np.array(mean)[None, None, :]


def taxi_asphalt():
    rng = np.random.default_rng(7101)
    noise = rng.standard_normal((256, 256))
    # A little of each neighbour gives the grain a correlation between adjacent pixels; the tile still wraps.
    k = TAXI_SMOOTH / 2
    noise = noise + k * (np.roll(noise, 1, 0) + np.roll(noise, -1, 0) + np.roll(noise, 1, 1) + np.roll(noise, -1, 1))
    noise = noise / noise.std() * TAXI_STD
    save(np.array(TAXI_MEAN)[None, None, :] + noise[..., None], "KMVL_TAXI_ASPHALT_ALBEDO.PNG", [sources / "MaterialLib" / "Textures"])


def siding_normal():
    x = np.arange(128)
    nx = -RIB_AMPLITUDE / 127.5 * np.sin(2 * np.pi * RIBS * (x + 0.6) / 128)
    nz = np.sqrt(1 - nx ** 2)
    row = np.stack([127.5 + 127.5 * nx, np.full(128, 128.0), 127.5 + 127.5 * nz], axis=1)
    tile = np.tile(row[None, :, :], (128, 1, 1))
    for model in SIDING_MODELS:
        save(tile, f"kmvl-{model}-siding-normal.png", [shared, sources / "ModelLib" / f"kmvl-{model}" / "texture"])


def shingles():
    rng = np.random.default_rng(7102)
    y, x = np.mgrid[0:256, 0:256]
    course = y * SHINGLE_COURSES // 256
    within = y * SHINGLE_COURSES / 256 - course
    tone = 1 + 0.06 * rng.standard_normal(SHINGLE_COURSES)[course]                 # each course a little lighter or darker
    tab = (x + np.where(course % 2 == 0, 0, 16) + rng.integers(0, 6, SHINGLE_COURSES)[course]) % 32
    grey = tone * (1 + 0.05 * rng.standard_normal(8 * SHINGLE_COURSES)[(course * 8 + (x + np.where(course % 2 == 0, 0, 16)) // 32) % (8 * SHINGLE_COURSES)])
    grey = grey * (1 + 0.035 * rng.standard_normal((256, 256)))                    # mineral granules
    grey = np.where(within > 0.84, grey * SHINGLE_GAP, grey)                       # shadow under the butt of the course above
    grey = np.where((tab < 1) & (within <= 0.84), grey * 0.78, grey)               # joint between tabs
    save(to_mean(grey, SHINGLE_MEAN), "kmvl-term-Gray-asphalt-shingles-albedo.png", [shared, sources / "ModelLib" / "kmvl-term" / "texture"])


def clapboard():
    rng = np.random.default_rng(7103)
    y = np.arange(256)
    lap = y * LAPS // 256
    row_in_lap = y - np.searchsorted(lap, lap)                                     # 0 on the first row of each lap
    shade = np.ones(256)
    shade[row_in_lap == 0], shade[row_in_lap == 1] = LAP_SHADOW
    grey = shade[:, None] * (1 + 0.012 * rng.standard_normal(LAPS)[lap])[:, None] * (1 + 0.006 * rng.standard_normal((256, 256)))
    save(to_mean(np.asarray(grey), LAP_MEAN), "kmvl-term-Pale-yellow-clapboard-albedo.png", [shared, sources / "ModelLib" / "kmvl-term" / "texture"])


def thumbnail():
    card = Image.new("RGB", (360, 240), (74, 104, 64))
    d = ImageDraw.Draw(card)
    d.polygon([(168, 18), (196, 18), (206, 222), (158, 222)], fill=(58, 60, 63))   # runway, seen along its length
    for k in range(9):
        d.rectangle([181, 34 + k * 20, 183, 44 + k * 20], fill=(226, 226, 220))    # centreline
    for dx in (-17, -11, -5, 3, 9, 15):
        d.rectangle([182 + dx, 206, 184 + dx, 218], fill=(226, 226, 220))          # threshold bars
    d.polygon([(206, 150), (250, 150), (250, 196), (212, 196)], fill=(70, 72, 75)) # apron
    folder = project / "PackageDefinitions" / "reproscenes-airport-kmvl-morrisville" / "ContentInfo"
    folder.mkdir(parents=True, exist_ok=True)
    card.save(folder / "thumbnail.jpg", quality=90)


if __name__ == "__main__":
    taxi_asphalt()
    siding_normal()
    shingles()
    clapboard()
    thumbnail()
    print("base textures and thumbnail written")
