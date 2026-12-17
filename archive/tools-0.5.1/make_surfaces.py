"""Ground detail for the farm yard: tiling gravel and turf materials applied by polygons.

The simulator's aerial image carries colour; it cannot carry close-range
detail. The SDK route for that is a Polygon with a ground material (scenery XML
properties, attributes MaterialGUID, MaterialTiling, MaterialFalloff, MaterialOpacity).
This script writes:
  project/PackageSources/MaterialLib/  two materials, each albedo + normal, 2048 px seamless
  project/PackageSources/Scenery/.../surfaces.xml  material polygons and vegetation polygons
Polygons come from ground-classes.npz, a ground classification grid that is not part of this
copy: without it the polygon step is skipped and surfaces.xml is left as it is. Materials are laid at
partial opacity so the aerial colour under them still varies across the yard, which also
hides the repeat of the tile.

Usage: python make_surfaces.py [--textures] [--preview] [--rev NAME]
"""
import sys
import uuid
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, binary_closing, binary_fill_holes, binary_opening, gaussian_filter, label, zoom

here = Path(__file__).resolve().parent
project = here.parent / "project"
lib = project / "PackageSources" / "MaterialLib"
scenery = project / "PackageSources" / "Scenery" / "kmvl-farm-yard" / "scenery"
NS = uuid.UUID("6f1d3f0a-3c55-5e0a-9a51-2f4c1b0e7d11")
N = 2048
# Mean texture value (0-255) against the colour it rendered at full opacity, per channel, seen
# top-down at 16:00Z. Read from a simulator capture of a grid of test swatches.
# With the Alpha Blend mode the same textures render 0.9 times as bright
# (gravel 179 167 144 against a target of 198 186 165).
TRANSFER = tuple((x, [0.9 * v for v in y]) for x, y in (
    ([12, 18, 26, 38, 55.5, 63, 77, 94, 117], [45, 53, 65, 85, 118.5, 141, 175, 206, 227]),
    ([16, 22, 31, 44, 47, 57, 63, 70, 88, 110], [47, 57, 71, 89, 98, 119, 124, 154, 188, 214]),
    ([5, 8, 15, 29, 38, 48, 60, 77, 99], [19, 24, 33, 52, 76, 95, 127, 165, 196])))
# Pattern size in metres for the material's own de-tiling. It bends straight features in a texture
# into swirls, so it is only used on textures without any.
DETILE_M = 40.0
# The field texture has clumps a few centimetres to metres across; de-tiling smeared them into
# curved streaks at eye level.
NO_DETILE = {"kmvl-farm-field", "kmvl-airfield-mown", "kmvl-airfield-unmown", "kmvl-airfield-r2-earth"}
MOWN_TILE_M, MOWN_STRIPES = 48.0, 16     # tile size and mowing stripe pairs across it: 3.0 m per pair
AIRPORT_XML = "project/PackageSources/Scenery/airport-kmvl-morrisville/scenery/KMVL.xml"
# kmvl-south-exit-autumn-shoulder and autumn-mown-island in the airport material library.
AUTUMN_SURFACES = {"{BEF570DB-7675-5E86-96C1-5D5BAA3206F2}", "{5DBB5F01-12E4-5097-A296-3A8F945C1371}"}
# name: (tile size in metres, surface type, roughness, opacity 0-255, colour it should render as)
MATERIALS = {"kmvl-farm-gravel": (5.0, "GRAVEL", 0.95, 190, (198, 186, 165)), "kmvl-farm-turf": (3.5, "GRASS", 0.97, 100, (108, 136, 68)),
             # Mown airfield grass for patches over prints of the aerial image. Colour, stripe period and
             # contrast are read from the image beside the patches (mean 140 148 89, stripes 3.0 m apart, light 148 155 94, dark 132 141 83).
             "kmvl-airfield-mown": (MOWN_TILE_M, "GRASS", 0.97, 255, (150, 159, 92)),
             # The mown verge beside the runway 1 threshold is lighter than the infield
             # (170 181 112 against 139 147 88).
             "kmvl-airfield-verge": (MOWN_TILE_M, "GRASS", 0.97, 255, (164, 170, 103)),
             # The dry infield beside the old connector at 44.5372
             # (159 156 94).
             "kmvl-airfield-dry": (MOWN_TILE_M, "GRASS", 0.97, 255, (163, 162, 92)),
             # Unmown grass of the same airfield, for patches that lie in it (the south infield).
             "kmvl-airfield-unmown": (MOWN_TILE_M, "GRASS", 0.97, 255, (121, 160, 97)),
             # Graded earth and stripped topsoil of the taxiway construction site, colours read from the State's
             # imagery of 21 May 2026 warped onto the simulator's image (graded earth 177 163 142 with a spread of 21, topsoil strip 120 109 98; the runway reads 198 in
             # both images, so the exposures are comparable). Project decision D-011.
             "kmvl-airfield-r2-earth": (MOWN_TILE_M, "DIRT", 0.97, 255, (177, 163, 142)),
             "kmvl-airfield-r2-topsoil": (MOWN_TILE_M, "DIRT", 0.97, 255, (120, 109, 98))}
# Materials that reuse another material's authored texture, re-coloured to their own target.
# Materials made from the authored texture of another one, scaled to their own target colour.
# Each gets its own texture file: the Diffuse colour of a ground material is not applied by the
# simulator (three materials on one texture with Diffuse 0.89 to 1.0 rendered alike).
# Side of the written texture in pixels where it is not N: 4.7 cm per pixel on the 48 m tile.
TEXTURE_SIDE = {"kmvl-airfield-mown": 1024, "kmvl-airfield-verge": 1024, "kmvl-airfield-dry": 1024, "kmvl-airfield-unmown": 1024,
                "kmvl-airfield-r2-earth": 1024, "kmvl-airfield-r2-topsoil": 1024}
MASTER = {"kmvl-airfield-verge": "kmvl-airfield-mown", "kmvl-airfield-dry": "kmvl-airfield-mown", "kmvl-airfield-r2-topsoil": "kmvl-airfield-r2-earth"}
# Textures with their own random seed are generated when their file is missing. The others share
# one random stream in table order and are only regenerated together, with --textures.
# Materials whose texture mean is written as the target itself. The two site materials rendered at their
# texture value, not at the brighter value of TRANSFER (which was measured on the grass and gravel
# materials): targets 177 163 142 and 120 109 98 gave textures of 89 84 74 and 60 60 53, and the capture
# read 88 81 76 and 54 52 53. "r2" in their names is the revision
# that followed: the simulator keeps a loaded texture for the session under its file name.
DIRECT = {"kmvl-airfield-r2-earth", "kmvl-airfield-r2-topsoil"}
SEEDS = {"kmvl-airfield-mown": 5107, "kmvl-airfield-unmown": 5108, "kmvl-airfield-r2-earth": 5111}


# The simulator keeps a loaded material and its textures for the session, keyed by GUID and file
# name, so a changed material only shows after a restart. A revision suffix gives a changed
# material a new name, GUID and texture file, which load on the next Build All. Usage: --rev r2.
REV = next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--rev"), "")


def mat(name):
    return f"{name}-{REV}" if REV else name


def guid(name):
    return "{" + str(uuid.uuid5(NS, name)).upper() + "}"


def wrap_noise(rng, sigma, n=N):
    f = gaussian_filter(rng.normal(size=(n, n)).astype(np.float32), sigma, mode="wrap")
    return (f - f.mean()) / f.std()


def stamp(height, colour, cy, cx, r, shape_fn, col, top):
    """Stamp one element with wrap-around; higher elements win, so stones overlap like a pile."""
    k = int(np.ceil(r)) + 1
    ys, xs = np.arange(cy - k, cy + k + 1), np.arange(cx - k, cx + k + 1)
    dy, dx = np.meshgrid(ys - cy, xs - cx, indexing="ij")
    hgt = shape_fn(dy, dx) * top
    yi, xi = np.ix_(ys % N, xs % N)
    cur = height[yi, xi]
    take = hgt > cur
    cur[take] = hgt[take]
    height[yi, xi] = cur
    c = colour[yi, xi]
    c[take] = col
    colour[yi, xi] = c


def normal_map(height, strength):
    gy = np.roll(height, -1, 0) - np.roll(height, 1, 0)
    gx = np.roll(height, -1, 1) - np.roll(height, 1, 1)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(height)])     # green down (DirectX), as the models use
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.uint8(np.rint((n * 0.5 + 0.5) * 255))


def gravel(rng):
    """Crushed bank-run gravel at 2.4 mm per pixel: fines, then three sizes of angular stone."""
    height = 0.10 + 0.05 * wrap_noise(rng, 1.2) + 0.04 * wrap_noise(rng, 14)
    fines = np.array([0.50, 0.46, 0.40], np.float32)
    colour = fines * (1 + 0.10 * wrap_noise(rng, 0.8)[..., None] + 0.08 * wrap_noise(rng, 30)[..., None])
    colour = colour.astype(np.float32)
    # Density of the larger stones varies in patches, as traffic sorts a real yard.
    patch = np.clip(0.5 + 0.35 * wrap_noise(rng, 90), 0.05, 1)
    palette = np.array([[0.56, 0.54, 0.50], [0.47, 0.45, 0.42], [0.62, 0.58, 0.50], [0.40, 0.41, 0.43], [0.70, 0.68, 0.64], [0.50, 0.43, 0.35]], np.float32)
    weights = np.array([0.30, 0.24, 0.18, 0.12, 0.08, 0.08])
    for count, r0, r1, keep in ((90000, 1.6, 3.2, 0.0), (26000, 3.2, 6.5, 0.5), (3800, 6.5, 12.0, 1.0)):
        ys, xs = rng.integers(0, N, count), rng.integers(0, N, count)
        for cy, cx in zip(ys, xs):
            if rng.random() > 1 - keep + keep * patch[cy, cx]:
                continue
            r = rng.uniform(r0, r1)
            a, squash, power = rng.uniform(0, np.pi), rng.uniform(0.55, 1.0), rng.uniform(2.2, 4.0)
            ca, sa = np.cos(a), np.sin(a)

            def shape(dy, dx, ca=ca, sa=sa, r=r, squash=squash, power=power):
                u, v = (dx * ca + dy * sa) / r, (-dx * sa + dy * ca) / (r * squash)
                d = np.abs(u) ** power + np.abs(v) ** power          # superellipse: angular, not round
                return np.clip(1 - d, 0, 1) ** 0.45

            col = palette[rng.choice(len(palette), p=weights)] * rng.uniform(0.86, 1.12)
            stamp(height, colour, int(cy), int(cx), r, shape, col, 0.25 + 0.75 * r / 12.0 * rng.uniform(0.7, 1.0) + 0.1)
    # Contact shadow in the gaps and dust on the tops.
    occl = np.clip((height - gaussian_filter(height, 4, mode="wrap")) * 3.0 + 1.0, 0.55, 1.12)
    grain = 1 + 0.05 * rng.normal(size=(N, N)).astype(np.float32)
    albedo = colour * occl[..., None] * grain[..., None]
    return np.uint8(np.clip(albedo, 0, 1) * 255), normal_map(gaussian_filter(height, 0.6, mode="wrap"), 5.0)


def turf(rng):
    """Mown farm turf at 1.7 mm per pixel: soil and thatch under overlapping blades."""
    height = 0.05 * wrap_noise(rng, 2) + 0.05
    soil = np.array([0.20, 0.16, 0.10], np.float32)
    colour = (soil * (1 + 0.15 * wrap_noise(rng, 1.5)[..., None])).astype(np.float32)
    clump = np.clip(0.5 + 0.3 * wrap_noise(rng, 40) + 0.2 * wrap_noise(rng, 9), 0, 1)        # blade density
    lean = wrap_noise(rng, 60) * 0.9                                                         # lay of the grass
    greens = np.array([[0.20, 0.30, 0.10], [0.26, 0.36, 0.13], [0.17, 0.26, 0.09], [0.32, 0.38, 0.15], [0.44, 0.40, 0.22], [0.52, 0.46, 0.27]], np.float32)
    weights = np.array([0.27, 0.24, 0.18, 0.15, 0.10, 0.06])
    count = 230000
    ys, xs = rng.integers(0, N, count), rng.integers(0, N, count)
    for i, (cy, cx) in enumerate(zip(ys, xs)):
        if rng.random() > 0.25 + 0.75 * clump[cy, cx]:
            continue
        length, width = rng.uniform(6, 17), rng.uniform(0.9, 1.7)
        a = lean[cy, cx] + rng.normal(0, 0.75)
        ca, sa = np.cos(a), np.sin(a)

        def shape(dy, dx, ca=ca, sa=sa, length=length, width=width):
            u, v = dx * ca + dy * sa, -dx * sa + dy * ca
            t = np.clip(u / length + 0.5, 0, 1)                                              # 0 at the base, 1 at the tip
            w = width * (1 - 0.75 * t)
            inside = (np.abs(u) <= length / 2) & (np.abs(v) <= w)
            return np.where(inside, (0.35 + 0.65 * t) * (1 - 0.4 * np.abs(v) / np.maximum(w, 1e-3)), 0)

        col = greens[rng.choice(len(greens), p=weights)] * rng.uniform(0.85, 1.15)
        stamp(height, colour, int(cy), int(cx), length / 2, shape, col, 0.25 + 0.75 * i / count)
    occl = np.clip((height - gaussian_filter(height, 3, mode="wrap")) * 1.6 + 1.0, 0.5, 1.15)
    albedo = colour * occl[..., None]
    return np.uint8(np.clip(albedo, 0, 1) * 255), normal_map(gaussian_filter(height, 0.7, mode="wrap"), 3.0)


def field(rng):
    """Mown grass from above at 6.8 mm per pixel over a 14 m tile: clumps from 5 cm to 4 m, dry and
    green areas, pale stems and dark gaps. Blade detail is left to the simulator's own 3D grass;
    this texture carries the 0.1 m to 4 m structure that reads from pattern altitude."""
    def octaves(parts):
        f = sum(w * wrap_noise(rng, s) for w, s in parts)
        return f / f.std()
    tone = octaves(((0.30, 585), (0.35, 220), (0.45, 73), (0.45, 22), (0.30, 6), (0.20, 1.5)))
    dry = np.clip(0.38 + 0.24 * octaves(((0.5, 300), (0.35, 90), (0.25, 25))), 0, 1)[..., None]
    green, straw = np.array([0.30, 0.42, 0.20], np.float32), np.array([0.50, 0.48, 0.27], np.float32)
    colour = (green * (1 - dry) + straw * dry) * (1 + 0.20 * tone)[..., None]
    fine = wrap_noise(rng, 1.0)
    colour = colour * (1 - 0.30 * np.clip((fine - 1.1) / 1.2, 0, 1))[..., None]                  # gaps between tufts
    stems = np.clip((wrap_noise(rng, 0.8) - 1.5) / 1.0, 0, 1)[..., None]
    colour = colour * (1 - 0.5 * stems) + np.array([0.62, 0.60, 0.40], np.float32) * 0.5 * stems     # dry stems
    return np.uint8(np.clip(colour, 0, 1) * 255), None


def mown(rng):
    """Mown airfield grass from above over a 48 m tile, 2.3 cm per pixel: mowing stripes running
    along V, streaks laid along the passes, mottling from 0.1 m to 5 m, pale dry stems. The tile
    is large because the mottling is what the eye picks out when it repeats: on a 12 m tile it
    read as a pattern from 150 m. The
    aerial image beside it is several times coarser than this texture; blades are left to the
    simulator's 3D grass."""
    px = MOWN_TILE_M / N                    # metres per pixel

    def noise(*sigma_m):                    # one size: round blobs; two: drawn out along V (along, across)
        sigma = [s / px for s in sigma_m] if len(sigma_m) > 1 else sigma_m[0] / px
        f = gaussian_filter(rng.normal(size=(N, N)).astype(np.float32), sigma, mode="wrap")
        return (f - f.mean()) / f.std()

    def octaves(parts):
        f = sum(w * noise(*s) for w, s in parts)
        return f / f.std()
    cols = np.arange(N, dtype=np.float32)[None, :] + (0.12 / px) * noise(5.0, 0.8)          # stripe edges wander by about 0.1 m
    stripe = np.tanh(2.0 * np.sin(2 * np.pi * MOWN_STRIPES * cols / N))                     # +1 on the light pass, -1 on the dark
    tone = octaves(((0.10, (5.0,)), (0.40, (2.0,)), (0.45, (0.8,)), (0.45, (1.2, 0.09)), (0.20, (0.4, 0.05)), (0.35, (0.14,)), (0.20, (0.05,))))
    dry = np.clip(0.42 + 0.12 * octaves(((0.15, (4.0,)), (0.5, (1.3,)), (0.5, (1.6, 0.10)), (0.3, (0.15,)))) + 0.025 * stripe, 0, 1)[..., None]
    green, straw = np.array([0.36, 0.45, 0.22], np.float32), np.array([0.58, 0.55, 0.33], np.float32)
    colour = (green * (1 - dry) + straw * dry) * (1 + 0.012 * stripe + 0.10 * tone)[..., None]
    # Fine detail is kept faint: the aerial image beside a patch has none, and a patch that is
    # sharper than its surroundings reads as a band from low height.
    colour = colour * (1 - 0.10 * np.clip((wrap_noise(rng, 1.2) - 1.0) / 1.2, 0, 1))[..., None]      # gaps between tufts
    stems = np.clip((wrap_noise(rng, 1.0) - 1.7) / 1.0, 0, 1)[..., None]
    colour = colour * (1 - 0.2 * stems) + np.array([0.66, 0.63, 0.42], np.float32) * 0.2 * stems
    return np.uint8(np.clip(colour, 0, 1) * 255), None

def unmown(rng):
    """Unmown airfield grass from above over the same 48 m tile: no mowing stripes, pale blotches
    of seed heads from 1 m to 10 m across. Read from the ground around the old segmented circle
    (mean 115 149 92, no stripe period, brightness
    spread of 255: 20 after a 0.3 m blur, 17 after 1 m, 14 after 3 m).

    Each octave is scaled to unit spread before it is weighted. A plain weighted sum of filtered
    noise is dominated by its finest octave, and the first version of this texture rendered with a
    spread of 2 after a 3 m blur (circle-r13-july-plan.png)."""
    px = MOWN_TILE_M / N

    def octave(sigma_m):
        f = gaussian_filter(rng.normal(size=(N, N)).astype(np.float32), sigma_m / px, mode="wrap")
        return (f - f.mean()) / f.std()
    # Relative brightness spread per octave, solved from the three blurred spreads above and
    # divided by 1.3 (rendered contrast over texture contrast, same capture), then raised by a
    # quarter after the first render came out at 10 of 14 (circle-r14-july-plan.png).
    blotch = 0.092 * octave(6.0) + 0.075 * octave(2.0) + 0.050 * octave(0.7)
    fine = 0.063 * octave(0.2) + 0.037 * octave(0.06)
    green, pale = np.array([0.24, 0.44, 0.26], np.float32), np.array([0.47, 0.57, 0.47], np.float32)
    # The blotches are a mix toward the pale colour: 0.48 is the brightness gained per unit of mix.
    seed = np.clip(0.40 + blotch / 0.48, 0, 1)[..., None]
    colour = (green * (1 - seed) + pale * seed) * (1 + fine)[..., None]
    return np.uint8(np.clip(colour, 0, 1) * 255), None

def earth(rng):
    """Graded earth of a construction site from above over the 48 m tile: no vegetation, tone
    blotches from 0.2 m to 8 m (damp and dry ground), faint streaks drawn out along V from grading
    passes, sparse stones. Band-limited noise only: no stamped tracks or piles, which the eye would
    count when the tile repeats. Wheel tracks and stockpiles are separate objects."""
    px = MOWN_TILE_M / N

    def noise(*sigma_m):
        sigma = [v / px for v in sigma_m] if len(sigma_m) > 1 else sigma_m[0] / px
        f = gaussian_filter(rng.normal(size=(N, N)).astype(np.float32), sigma, mode="wrap")
        return (f - f.mean()) / f.std()

    def octaves(parts):
        f = sum(w * noise(*v) for w, v in parts)
        return f / f.std()
    # Brightness spread of the imagery is 21 of 177 (12 %) at 0.1 m per pixel.
    # The first version had a strong 5 m damp patch and an 8 m tone octave: from above the same dark blob
    # showed once per tile, five times along the site. Large-scale
    # variation is now left out of the tile; it comes from separate patches and objects.
    tone = octaves(((0.12, (4.0,)), (0.40, (1.4,)), (0.40, (0.5,)), (0.30, (0.18,)), (0.18, (0.06,))))
    streak = octaves(((0.6, (6.0, 0.18)), (0.4, (2.5, 0.08))))
    damp = np.clip((noise(1.1) - 0.9) / 1.5, 0, 1)[..., None]                       # many small darker, browner patches with soft edges
    dry, wet = np.array([0.62, 0.57, 0.49], np.float32), np.array([0.44, 0.38, 0.31], np.float32)
    colour = (dry * (1 - 0.30 * damp) + wet * 0.30 * damp) * (1 + 0.085 * tone + 0.035 * streak)[..., None]
    stones = np.clip((wrap_noise(rng, 0.9) - 2.1) / 0.8, 0, 1)[..., None]
    colour = colour * (1 - 0.25 * stones) + np.array([0.70, 0.68, 0.64], np.float32) * 0.25 * stones
    return np.uint8(np.clip(colour, 0, 1) * 255), None


def texture_mean(target):
    """Mean texture value (0-1 per channel) that renders with the target colour: the simulator
    shows ground albedo about twice as bright as the texture value, with a shoulder."""
    return np.array([np.interp(v, y, x) for v, (x, y) in zip(target, TRANSFER)]) / 255


def to_target(master, want):
    """Scale an authored texture (float 0-1) to the mean texture value wanted."""
    return np.clip(master / master.reshape(-1, 3).mean(0) * want, 0, 1)


def write_material(name, surface, rough, texture, detile_m=0.0):
    """One ground material and its albedo texture (float array 0-1, written as given).

    The file layout is the one the simulator's Material Editor saves for a ground surface
    (saved once from the editor on 2026-12-13 and copied here). BlendMode must be one of the
    editor's two ground modes; a hand-written "Opaque" made partial opacity add the material to
    the ground instead of blending. Parameter 12 is the
    de-tiling switch: 0 off, otherwise 25 m / pattern size.
    Albedo only: with a normal map bound, a polygon drew as an outline with no fill."""
    (lib / "Textures").mkdir(parents=True, exist_ok=True)
    stem = name.upper().replace("-", "_")
    Image.fromarray(np.uint8(np.rint(255 * texture))).save(lib / "Textures" / f"{stem}_ALBEDO.PNG")
    (lib / "Textures" / f"{stem}_ALBEDO.PNG.xml").write_text(
        "<?xml version='1.0' encoding='utf-8'?>\n<BitmapConfiguration>\n  <BitmapSlot>MTL_BITMAP_DECAL0</BitmapSlot>\n</BitmapConfiguration>\n", newline="\n")
    extra = [0, 0, 0, 0, 0.1, 20, 1, 0.24, 1, 1, 1, 1, 25.0 / detile_m if detile_m else 0, 1, 1, 20, 0, 0, 0, 0, 0, 0, 0, 0]
    params = "".join(f'\n\t\t\t<Parameter Value="{v:.6f}"/>' for v in extra)
    (lib / f"{name}.material").write_text(f"""<Material Version="1.5.0" Name="{name}" Guid="{guid(name)}" Context="Ground surface" SurfaceType="{surface}" Type="CODE_DIFFUSE" Metal="0.000000" Rough="{rough:.6f}" Opacity="1.000000" BlendMode="Alpha Blend">
\t<TagList/>
\t<FlagList/>
\t<TextureList>
\t\t<Texture FileName="Textures\\{stem}_ALBEDO.PNG" Binding="MTL_BITMAP_DECAL0"/>
\t</TextureList>
\t<Attributes>
\t\t<Diffuse Red="1.000000" Green="1.000000" Blue="1.000000"/>
\t\t<Emissive Red="0.000000" Green="0.000000" Blue="0.000000"/>
\t\t<UVScale U="1.000000" V="1.000000"/>
\t\t<UVRotate>0.000000</UVRotate>
\t\t<TwoSided>TRUE</TwoSided>
\t\t<FlipBackface>FALSE</FlipBackface>
\t\t<NoCastShadow>FALSE</NoCastShadow>
\t\t<SurfaceTypeOnTransparent>FALSE</SurfaceTypeOnTransparent>
\t\t<Labels/>
\t\t<ExtraParameters>{params}
\t\t</ExtraParameters>
\t</Attributes>
</Material>
""", encoding="utf-8", newline="\n")


def remove_generated(prefix, keep):
    """Remove this script's own generated materials of other revisions, so the package holds one set."""
    for f in list(lib.glob(f"{prefix}*.material")) + list((lib / "Textures").glob(f"{prefix.upper().replace('-', '_')}*")):
        if not any(f.name.upper().replace("-", "_").startswith(k.upper().replace("-", "_") + s) for k in keep for s in (".", "_ALBEDO")):
            f.unlink()


def write_materials(textures):
    rng = np.random.default_rng(4411)
    for prefix in ("kmvl-farm-", "kmvl-airfield-"):
        remove_generated(prefix, [mat(n) for n in MATERIALS])
    for name, (tile, surface, rough, _, target) in MATERIALS.items():
        source = MASTER.get(name, name)
        if source == name and (textures or (name in SEEDS and not (here / f"{name}-albedo-srgb.png").exists())):
            make = {"gravel": gravel, "turf": turf, "field": field, "mown": mown, "unmown": unmown, "earth": earth}[name.split("-")[-1]]
            albedo, normal = make(np.random.default_rng(SEEDS[name]) if name in SEEDS else rng)
            Image.fromarray(albedo).save(here / f"{name}-albedo-srgb.png")
            Image.fromarray(np.tile(albedo[::2, ::2], (2, 2, 1))).save(here / f"{name}-tiled-preview.jpg", quality=90)
        master = Image.open(here / f"{source}-albedo-srgb.png")
        if name in TEXTURE_SIDE:
            master = master.resize((TEXTURE_SIDE[name],) * 2, Image.LANCZOS)
        write_material(mat(name), surface, rough, to_target(np.asarray(master, np.float32) / 255, np.array(target) / 255 if name in DIRECT else texture_mean(target)),
                       0.0 if source in NO_DETILE else DETILE_M)


# ---------------------------------------------------------------- polygons
DIRS = [(0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1)]     # clockwise from west, (row, col)


def trace(mask):
    """Moore-neighbour outline of a hole-free region, as (row, col) pixel centres."""
    rows, cols = np.nonzero(mask)
    start = (int(rows[0]), int(cols[np.nonzero(rows == rows[0])[0][0]]))
    padded = np.pad(mask, 1)
    cur, search, out, first = start, 1, [start], None
    for _ in range(mask.size * 4):
        for i in range(8):
            k = (search + i) % 8
            nxt = (cur[0] + DIRS[k][0], cur[1] + DIRS[k][1])
            if padded[nxt[0] + 1, nxt[1] + 1]:
                break
        else:
            return out                                   # single pixel
        if first is None:
            first = nxt
        elif cur == start and nxt == first:
            return out[:-1]
        out.append(nxt)
        cur, search = nxt, (k + 5) % 8
    return out


def simplify(points, tol):
    """Douglas-Peucker on a closed ring."""
    pts = np.asarray(points, float)
    if len(pts) < 4:
        return pts
    far = int(np.argmax(np.hypot(*(pts - pts[0]).T)))

    def rdp(seg):
        if len(seg) < 3:
            return seg
        a, b = seg[0], seg[-1]
        d = b - a
        norm = np.hypot(*d)
        dist = np.hypot(*(seg - a).T) if norm == 0 else np.abs(d[0] * (seg[:, 1] - a[1]) - d[1] * (seg[:, 0] - a[0])) / norm
        i = int(np.argmax(dist))
        if dist[i] <= tol:
            return np.array([a, b])
        return np.vstack([rdp(seg[:i + 1])[:-1], rdp(seg[i:])])

    return np.vstack([rdp(pts[:far + 1])[:-1], rdp(np.vstack([pts[far:], pts[:1]]))[:-1]])


def fillet(points, rounds=2):
    """Round every corner of a closed ring (Chaikin corner cutting). Ground shapes have no sharp
    corners unless the real feature does; outlines copied from surveyed pavement skip this."""
    pts = np.asarray(points, float)
    for _ in range(rounds):
        nxt = np.roll(pts, -1, axis=0)
        pts = np.stack([0.75 * pts + 0.25 * nxt, 0.25 * pts + 0.75 * nxt], axis=1).reshape(-1, 2)
    return pts


ATTR = {"UniqueGUID": ("{359C73E8-06BE-4FB2-ABCB-EC942F7761D0}", "GUID"), "FlattenMode": ("{065E9D4D-6984-4D2A-91FD-3C33C4F53B22}", "UINT8"),
        "MaterialGUID": ("{CD28EFD0-D3F0-43B6-9F88-4E4707344A04}", "GUID"), "MaterialTiling": ("{58D2D4FF-1657-4AB0-BDB2-09B2D8A77688}", "FLOAT32"),
        "MaterialFalloff": ("{C17EBBDE-627D-4585-94F0-7C329CD69C4E}", "FLOAT32"), "MaterialOpacity": ("{591218A9-7B17-40CC-B38C-57A201A20C1D}", "UINT8"),
        "MaterialRotation": ("{A27E9C0F-D3F5-4FB2-B020-82179BDB622D}", "FLOAT32"), "Layer": ("{9E2B4C3E-7D84-453F-9DCC-B6498FF46703}", "UINT32"),
        "VegetationDensity": ("{41EFF715-C392-4B31-A457-50A504353A90}", "UINT32"), "VegetationScale": ("{6A043F59-E6F2-4117-A2E4-D510E7317C29}", "UINT32"), "VegetationFalloff": ("{E82ABE17-FB4C-4F67-A28C-ED41969AEAD6}", "FLOAT32")}


def polygon(name, ring, **attrs):
    lines = [f'  <Polygon displayName="{name}" altitude="222">']
    for key, value in dict(UniqueGUID=guid(name), FlattenMode=1, **attrs).items():      # FlattenMode 1: no terraforming
        g, t = ATTR[key]
        lines.append(f'    <Attribute name="{key}" guid="{g}" type="{t}" value="{value}" />')
    lines += [f'    <Vertex lat="{lat:.9f}" lon="{lon:.9f}" />' for lat, lon in ring]
    return lines + ["  </Polygon>"]


# Polygons of this package draw above every surface of the airport package (aprons of any
# priority, taxiways, the runway and its markings) whatever their Layer: Layer only orders this
# package's polygons among themselves. Turf over the
# airfield is therefore cut to the pavement edges instead of being layered under them.
CLIP_CELL = 0.1               # metres, raster used for the cut
PAVEMENT_MARGIN = 0.18        # metres of the airport's own surface left showing beside pavement
TURF_EDGE_FALLOFF = 0.15      # metres; fades outward, so it must stay below PAVEMENT_MARGIN
# Field variation is made of geometry, not of a large texture: a large tile shows a straight
# seam where the simulator restarts ground UVs, and
# soft-edged patches of fine-grained materials have nothing to repeat.
VARIATION_CELL = 0.5          # metres
PATCH_FALLOFF = 5.0           # metres
PASS_WIDTH, PASS_FALLOFF = 4.5, 0.6     # mower pass and the softness of its edge, metres


def outlines(mask, cell, tol_m, min_area_m2, round_corners):
    """Closed outlines, as (row, col) arrays, of every connected piece of a mask."""
    result = []
    parts, count = label(mask)
    for j in range(1, count + 1):
        part = parts == j
        if part.sum() * cell * cell < min_area_m2:
            continue
        # The tracer needs a hole-free region: open each hole with a one-cell slit to the outside.
        holes, m = label(binary_fill_holes(part) & ~part)
        for k in range(1, m + 1):
            rows, cols = np.nonzero(holes == k)
            r, c = int(rows[0]) - 1, int(cols[0])
            while r >= 0 and part[r, c]:
                part[r, c] = False
                r -= 1
        pts = simplify(trace(part), tol_m / cell)
        if len(pts) >= 3:
            result.append(fillet(pts) if round_corners else pts)
    return result


def runway_ring(runway):
    """Corner ring of the runway surface from its centre, true heading, length and width."""
    def metres(v):
        return float(v[:-1]) * 0.3048 if v.endswith("F") else float(v.rstrip("M"))
    lat, lon, h = float(runway.get("lat")), float(runway.get("lon")), np.radians(float(runway.get("heading")))
    m_lat, m_lon = 111132.0, 111320.0 * np.cos(np.radians(lat))
    half_l, half_w = metres(runway.get("length")) / 2, metres(runway.get("width")) / 2
    return [(lat + (s * half_l * np.cos(h) - w * half_w * np.sin(h)) / m_lat, lon + (s * half_l * np.sin(h) + w * half_w * np.cos(h)) / m_lon)
            for s, w in ((1, 1), (1, -1), (-1, -1), (-1, 1))]


def airfield_turf():
    """Each piece of the airport's autumn-surface aprons that is not under pavement.

    Each source apron is rasterised with the pavement the airport draws above it; pavement that
    is visible in the simulator (the runway, and paved aprons where no turf apron of higher
    priority covers them) is kept clear by PAVEMENT_MARGIN. Outlines keep their sharp corners:
    they follow surveyed pavement edges. Returns dicts with the name, the outline ring, the
    raster mask of the piece and what is needed to map that raster to coordinates.
    """
    from xml.etree import ElementTree as ET
    from PIL import ImageDraw
    airport = ET.parse(here.parent / AIRPORT_XML).getroot()
    aprons = [(a.get("displayName"), int(a.get("priority", "0")), a.get("surface", "").upper() in AUTUMN_SURFACES,
               [(float(v.get("lat")), float(v.get("lon"))) for v in a.iter("Vertex")])
              for a in airport.iter("Apron") if a.get("drawSurface", "TRUE").upper() == "TRUE"]
    runways = list(airport.iter("Runway"))
    heading = float(runways[0].get("heading"))
    result = []
    for name, priority, is_turf, ring in aprons:
        if not is_turf:
            continue
        north, west = max(p[0] for p in ring) + 3 / 111132.0, min(p[1] for p in ring) - 4e-5
        south, east = min(p[0] for p in ring) - 3 / 111132.0, max(p[1] for p in ring) + 4e-5
        m_lat, m_lon = 111132.0, 111320.0 * np.cos(np.radians((north + south) / 2))
        shape = (int((north - south) * m_lat / CLIP_CELL) + 1, int((east - west) * m_lon / CLIP_CELL) + 1)

        def raster(points):
            im = Image.new("L", shape[::-1], 0)
            ImageDraw.Draw(im).polygon([((lon - west) * m_lon / CLIP_CELL, (north - lat) * m_lat / CLIP_CELL) for lat, lon in points], fill=1)
            return np.asarray(im, bool)

        above = np.zeros(shape, bool)           # pavement the airport draws over this apron
        for r in runways:
            above |= raster(runway_ring(r))
        visible = above.copy()                  # pavement that shows in the simulator
        for _, p, turf_apron, points in aprons:
            if turf_apron:
                continue
            paved = raster(points)
            if p > priority:
                above |= paved
            for _, q, covering, cover in aprons:
                if covering and q > p:
                    paved = paved & ~raster(cover)
            visible |= paved
        region = raster(ring) & ~above & (distance_transform_edt(~visible) * CLIP_CELL > PAVEMENT_MARGIN)
        parts, _ = label(region)
        for n, pts in enumerate(outlines(region, CLIP_CELL, 0.08, 4, False), 1):
            r0, c0 = (int(v) for v in pts[0])
            result.append({"name": f"{name} part {n:02d}", "mask": parts == parts[r0, c0], "north": north, "west": west, "m_lat": m_lat, "m_lon": m_lon,
                           "heading": heading, "ring": [(north - float(r) * CLIP_CELL / m_lat, west + float(c) * CLIP_CELL / m_lon) for r, c in pts]})
    return result


def field_variation(piece, rng):
    """Tone patches and mower passes inside one turf piece, as (kind, ring).

    Patches are irregular, rounded and far enough inside the piece that their falloff ends on
    turf. Mower passes run parallel to the runway; every second pass is laid the other way and
    reads lighter.
    """
    step = round(VARIATION_CELL / CLIP_CELL)
    region = piece["mask"][::step, ::step]
    depth = distance_transform_edt(region) * VARIATION_CELL
    field = gaussian_filter(rng.normal(size=region.shape), 7.0 / VARIATION_CELL)
    field = field / field.std() + 0.35 * (lambda f: f / f.std())(gaussian_filter(rng.normal(size=region.shape), 2.2 / VARIATION_CELL))
    field /= field.std()
    rows, cols = np.indices(region.shape)
    h = np.radians(piece["heading"])
    across = cols * VARIATION_CELL * np.cos(h) + rows * VARIATION_CELL * np.sin(h)        # metres at right angles to the runway
    result = []
    for kind, mask, margin, tol, area, rounded in (
            ("dry", field > 0.8, PATCH_FALLOFF, 0.6, 30, True), ("lush", field < -0.95, PATCH_FALLOFF, 0.6, 30, True),
            ("pass", np.floor(across / PASS_WIDTH) % 2 == 0, PASS_FALLOFF, 0.25, 60, False)):
        for pts in outlines(mask & (depth > margin + 0.4), VARIATION_CELL, tol, area, rounded):
            result.append((kind, [(piece["north"] - float(r) * VARIATION_CELL / piece["m_lat"], piece["west"] + float(c) * VARIATION_CELL / piece["m_lon"]) for r, c in pts]))
    return result


PATCH_BEGIN = "<!-- airfield patches: written by tools/make_surfaces.py from airfield-patches.json -->"
PATCH_END = "<!-- end of airfield patches -->"


def ragged(ring, seed, step_m=3.0, amp_m=1.2):
    """A ring with a point every step_m, each moved outward by 0 to 2 amp_m, so that a patch has
    no straight edge for the eye to follow and still covers the ring it was given. The wander is
    smoothed over neighbouring points."""
    rng = np.random.default_rng(seed)
    pts = np.asarray(ring, float)
    m = np.array([111132.0, 111320.0 * np.cos(np.radians(pts[:, 0].mean()))])
    xy = (pts - pts.mean(0)) * m
    dense = []
    for a, b in zip(xy, np.roll(xy, -1, axis=0)):
        n = max(1, int(np.linalg.norm(b - a) / step_m))
        dense += [a + (b - a) * k / n for k in range(n)]
    dense = np.array(dense)
    tangent = np.roll(dense, -1, axis=0) - np.roll(dense, 1, axis=0)
    normal = np.stack([tangent[:, 1], -tangent[:, 0]], axis=1) / np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-9)
    wander = rng.normal(size=len(dense))
    wander = (wander + np.roll(wander, 1) + np.roll(wander, -1)) / 3
    outward = 1.0 if np.sum(normal * (dense - dense.mean(0))) > 0 else -1.0
    dense = dense + outward * normal * (amp_m * (1 + np.clip(wander / max(wander.std(), 1e-9), -1.5, 1.5) / 1.5))[:, None]
    return dense / m + pts.mean(0)


def write_airfield_patches():
    """Grass aprons over prints of the aerial image, written into the airport XML.

    Polygons of the surroundings group draw above all pavement, so a patch that must end
    cleanly at a pavement edge is an Apron of the airport instead: at priority 1 the runway and
    the paved aprons draw above it (SDK reading on draw order). The block
    between the two marker comments is replaced on every run; nothing else in the file changes.
    """
    import json
    spec = json.loads((here / "airfield-patches.json").read_text(encoding="utf-8"))
    path = here.parent / AIRPORT_XML
    text = path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = ["      " + PATCH_BEGIN]
    for patch in spec["patches"]:
        material = "kmvl-airfield-" + patch.get("material", "mown")
        tile = MATERIALS[material][0]
        lines.append(f'      <Apron displayName="{patch["name"]}" surface="{guid(mat(material))}" drawSurface="TRUE" drawDetail="FALSE" groundMerging="FALSE" '
                     f'excludeVegetationInside="{'TRUE' if patch.get('bare') else 'FALSE'}" excludeVegetationAround="FALSE" priority="{patch.get('priority', 1)}" tiling="{tile}" stretchUV="FALSE" opacity="255" falloff="{patch["falloff"]}">')
        lines += [f'        <Vertex lat="{lat:.9f}" lon="{lon:.9f}"/>' for lat, lon in fillet(ragged(patch["ring"], zlib.crc32(patch["name"].encode())), 1)]
        lines.append("      </Apron>")
    lines.append("      " + PATCH_END)
    block = newline.join(lines)
    if PATCH_BEGIN in text:
        start = text.rindex(newline, 0, text.index(PATCH_BEGIN)) + len(newline)
        text = text[:start] + block + text[text.index(PATCH_END) + len(PATCH_END):]
    else:
        anchor = "<Aprons>"
        at = text.index(anchor) + len(anchor)
        text = text[:at] + newline + block + text[at:]
    path.write_text(text, encoding="utf-8", newline="")
    print("airfield patches", len(spec["patches"]))

def write_polygons(preview):
    data = np.load(here / "ground-classes.npz")
    grass, alpha, lats, lons, cell = data["grass"], data["alpha"], data["lat"], data["lon"], float(data["cell_m"])
    inside = (alpha > 0.35) & ~data["turnaround"]        # no farm surfaces over the airport pavement block
    alpha = np.where(data["turnaround"], 0, alpha)
    # Gravel is pale and nearly colourless in the orthoimage; dry grass is as pale but tan.
    # Thresholds read from the class grid: bare ground has median brightness 159 and colour range 33.
    pale = np.clip((data["lum"] - 152) / 18, 0, 1) * np.clip((36 - data["sat"]) / 12, 0, 1)
    bare = gaussian_filter((1 - grass) * pale * inside, 1.0 / cell) > 0.4
    bare = binary_closing(binary_opening(bare, iterations=max(1, round(1.0 / cell))), iterations=max(1, round(1.5 / cell)))
    regions, count = label(bare)
    out, shapes = ['<?xml version="1.0" encoding="utf-8"?>', '<FSData version="9.0">'], []

    def ring_of(mask, tol_m):
        pts = fillet(simplify(trace(mask), tol_m / cell))
        return [(float(np.interp(r, np.arange(len(lats)), lats)), float(np.interp(c, np.arange(len(lons)), lons))) for r, c in pts]

    # No turf sheet under the yard: natural ground is the aerial image (project decision
    # D-004). The sheet that used to lie here drew as a pale faceted plate over the pasture.
    tile, _, _, opacity, _ = MATERIALS["kmvl-farm-gravel"]
    # Only the main yard is laid gravel. The smaller pale areas are worn tracks; a gravel fill and
    # vegetation exclusion there read as sand, so they keep turf.
    largest = max((regions == i).sum() for i in range(1, count + 1))
    n = 0
    for i in range(1, count + 1):
        region = regions == i
        if region.sum() != largest:
            continue
        filled = binary_fill_holes(region)
        n += 1
        ring = ring_of(filled, 0.7)
        if len(ring) < 3:
            continue
        # The yard edge is two layers, each with its own ragged outline and a soft falloff: a
        # near-solid core and a thin scatter beyond it, so gravel thins into grass instead of
        # stopping at a line. Vegetation is excluded only from the core, so tufts stand in the
        # scatter and break the edge.
        depth = (distance_transform_edt(filled) - distance_transform_edt(~filled)) * cell          # metres inside the outline
        rough = np.random.default_rng(912)
        for k, (inset, strength, falloff) in enumerate(((1.6, opacity, 2.2), (-1.2, 105, 3.0))):
            wander = gaussian_filter(rough.normal(size=filled.shape), 1.6 / cell)
            wander = 1.6 * wander / wander.std() + 0.7 * gaussian_filter(rough.normal(size=filled.shape), 0.5 / cell) / 0.2
            layer = binary_opening((depth + wander) > inset, iterations=1) & (alpha > 0.35)
            parts, m = label(layer)
            for j in range(1, m + 1):
                part = binary_fill_holes(parts == j)
                if part.sum() * cell * cell < 25:
                    continue
                ring = ring_of(part, 0.5)
                if len(ring) < 3:
                    continue
                out += polygon(f"kmvl-farm gravel {n:02d} layer {k} part {j:02d}", ring, MaterialGUID=guid(mat("kmvl-farm-gravel")), MaterialTiling=tile,
                               MaterialFalloff=falloff, MaterialOpacity=strength, MaterialRotation=round((k * 1.3 + j * 0.7) % 6.28, 3), Layer=1 + k)
                if k == 0:
                    out += polygon(f"kmvl-farm gravel {n:02d} part {j:02d} no vegetation", ring, VegetationDensity=0, VegetationFalloff=1.5)
                shapes.append(("gravel", ring))
        islands, k = label(filled & ~region)
        for j in range(1, k + 1):
            island = islands == j
            if island.sum() * cell * cell < 40:
                continue
            ring = ring_of(island, 0.7)
            if len(ring) >= 3:
                tt, _, _, to, _ = MATERIALS["kmvl-farm-turf"]
                out += polygon(f"kmvl-farm turf island {n:02d}-{j:02d}", ring, MaterialGUID=guid(mat("kmvl-farm-turf")), MaterialTiling=tt,
                               MaterialFalloff=1.6, MaterialOpacity=to, Layer=4)
                shapes.append(("island", ring))
    out.append("</FSData>")
    (scenery / "surfaces.xml").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("polygons", {k: sum(1 for s in shapes if s[0] == k) for k in ("turf", "gravel", "island")}, "vertices", sum(len(s[1]) for s in shapes))
    if preview:
        from PIL import ImageDraw
        s = 3
        im = Image.fromarray(np.uint8(zoom(np.where(inside, 90 + 110 * grass, 30), s, order=0))).convert("RGB")
        d = ImageDraw.Draw(im)
        for kind, ring in shapes:
            pts = [(float(np.interp(-lon, -lons[::-1], np.arange(len(lons))[::-1])) * s if lons[0] > lons[-1] else float(np.interp(lon, lons, np.arange(len(lons)))) * s,
                    float(np.interp(-lat, -lats, np.arange(len(lats)))) * s) for lat, lon in ring]
            d.line(pts + pts[:1], fill={"turf": (60, 200, 60), "gravel": (255, 140, 0), "island": (80, 160, 255)}[kind], width=2)
        im.save(here / "surfaces-preview.png")


if __name__ == "__main__":
    write_materials("--textures" in sys.argv)
    if (here / "ground-classes.npz").exists():
        write_polygons("--preview" in sys.argv)
    else:
        print("ground-classes.npz is not here: farm-yard polygons left as they are")
    write_airfield_patches()
