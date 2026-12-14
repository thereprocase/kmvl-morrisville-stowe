"""Build the farm-yard buildings in Blender from measured roof profiles, render previews, export glTF.

Run: blender --background --factory-startup --python farm_buildings.py -- <out dir> [--export <ModelLib dir>] [--only name]

Evidence per dimension:
  plan position, length, roof colour   aerial imagery
  ridge height, ridge offset, eaves    state lidar, DSM minus DEM
  wall and silo colours                State transportation agency photographs, about 2021: red barn
                                       walls, grey metal roofs, dark blue silo with a white cap, brown
                                       timber walls on the two dark-roofed buildings.
  doors, windows, open sides, trim     ASSUMED. The photographs are too distant to show them.

Model frame: metres, Z up, long axis along Y, origin on the ground at the survey position.
In the simulator local +X points west and +Y south at heading 0.
"""
import json
import math
import sys
import uuid
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out = Path(argv[0]).resolve()
export_dir = Path(argv[argv.index("--export") + 1]).resolve() if "--export" in argv else None
only = argv[argv.index("--only") + 1] if "--only" in argv else None
tex_dir = out / "texture"
tex_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1953)
roof_rng = np.random.default_rng(77)
N = 1024
SIDING_TILE, ROOF_TILE = 6.4, 7.2
# Metal roofs use one sheet long enough for the longest ridge so weathering never repeats on a roof.
ROOF_SHEET_M, ROOF_SLOPE_M, ROOF_W = 57.6, 12.0, 2048

# Each block: x0, x1 wall lines; ridge (x, height); e0, e1 eave heights at x0, x1; y0, y1 extent.
# leanto: (side, width, outer eave height, roof). open: sides with an open stall front.
B = dict
MODELS = {
    "kmvl-farm-barn-main": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-7.0, x1=9.3, ridge=(2.5, 5.25), e0=3.2, e1=3.0, y0=-24, y1=24, windows=(1,), doors=(-1, 1),
          # The lean-to stops either side of the silo, which stands in a notch of the low roof (lidar).
          leanto=(-1, 4.5, 2.4, "metal_rust", ((-24, -9.4), (-1.6, 24))))]),
    "kmvl-farm-barn-wing": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-6.3, x1=7.0, ridge=(1.3, 5.4), e0=2.5, e1=3.3, y0=-15.6, y1=20, windows=(-1, 1), doors=(-1,))]),
    "kmvl-farm-shed-narrow": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-0.3, x1=4.2, ridge=(-0.3, 2.65), e0=2.65, e1=2.3, y0=-15, y1=15, open=(1,))]),
    "kmvl-farm-freestall": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-8.7, x1=9.7, ridge=(0.3, 5.95), e0=3.0, e1=3.1, y0=-18, y1=18, open=(-1, 1), doors=(-1, 1))]),
    "kmvl-farm-shed-nw": dict(walls="metal_white", roof="metal_white", blocks=[
        B(x0=-5.6, x1=5.8, ridge=(0.0, 5.75), e0=3.0, e1=3.0, y0=-9.5, y1=9.5, doors=(-1,))]),
    "kmvl-farm-shop": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-7.3, x1=7.8, ridge=(2.2, 6.0), e0=2.6, e1=3.6, y0=-22.5, y1=22.5, windows=(1,), doors=(-1, 1))]),
    "kmvl-farm-shed-yard": dict(walls="metal_red", roof="metal_grey", blocks=[
        B(x0=-6.4, x1=3.3, ridge=(-2.3, 7.25), e0=5.4, e1=4.3, y0=-8.5, y1=8.5, doors=(-1,),
          leanto=(1, 4.8, 3.5, "metal_white"))]),
    "kmvl-farm-dark-n": dict(walls="clapboard_brown", roof="shingle_dark", blocks=[
        B(x0=-4.3, x1=5.2, ridge=(0.8, 5.55), e0=3.2, e1=3.2, y0=-5, y1=5, doors=(-1,))]),
    "kmvl-farm-dark-s": dict(walls="clapboard_brown", roof="shingle_dark", blocks=[
        B(x0=-5.4, x1=6.4, ridge=(1.8, 6.45), e0=3.4, e1=4.0, y0=-5.5, y1=5.5, doors=(-1,))]),
    "kmvl-farm-house-red": dict(walls="clapboard_white", roof="metal_red", blocks=[
        B(x0=-3.6, x1=4.6, ridge=(2.0, 5.2), e0=3.0, e1=3.0, y0=-7.5, y1=7.5, windows=(-1, 1), house=True)]),
    "kmvl-farm-house-white": dict(walls="clapboard_white", roof="metal_white", blocks=[
        B(x0=-4.6, x1=4.2, ridge=(-0.8, 7.8), e0=5.0, e1=4.6, y0=-6, y1=6, windows=(-1, 1), house=True, storeys=2),
        B(x0=-3.4, x1=3.4, ridge=(0.0, 3.9), e0=2.7, e1=2.7, y0=-10, y1=-6, house=True),
        B(x0=-3.4, x1=3.4, ridge=(0.0, 3.9), e0=2.7, e1=2.7, y0=6, y1=10, house=True)]),
    "kmvl-farm-longhouse": dict(walls="clapboard_white", roof="shingle_dark", blocks=[
        B(x0=-1.4, x1=3.2, ridge=(0.9, 3.8), e0=3.0, e1=3.0, y0=-10, y1=10, windows=(-1, 1), house=True)]),
}
SILO = "kmvl-farm-silo"          # 14.5 m to the dome top, about 6 m across (lidar)
RETIRED = ["kmvl-farm-shed-ne", "kmvl-farm-pasture-shed"]   # lidar: B03 is the main barn lean-to; L04 is 1 m high


# ---------------------------------------------------------------- textures
def smooth_noise(shape, cells):
    h, w = shape
    g = rng.random((cells, cells))
    ys, xs = np.linspace(0, cells, h, endpoint=False), np.linspace(0, cells, w, endpoint=False)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = g[np.ix_(y0 % cells, x0 % cells)]
    b = g[np.ix_(y0 % cells, (x0 + 1) % cells)]
    c = g[np.ix_((y0 + 1) % cells, x0 % cells)]
    d = g[np.ix_((y0 + 1) % cells, (x0 + 1) % cells)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(shape, base=4, octaves=5):
    total, amp, norm = np.zeros(shape), 1.0, 0.0
    for o in range(octaves):
        total += amp * smooth_noise(shape, min(base * 2 ** o, min(shape)))
        norm += amp
        amp *= 0.5
    return total / norm


def normal_from_height(height, strength):
    """DirectX-convention tangent-space normal map."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    nz = np.ones_like(height)
    length = np.sqrt(dx * dx + dy * dy + nz * nz)
    return np.dstack([(-dx / length) * 0.5 + 0.5, (dy / length) * 0.5 + 0.5, nz / length * 0.5 + 0.5])


def save(name, rgb, colorspace="sRGB"):
    rgba = np.dstack([np.clip(rgb, 0, 1), np.ones(rgb.shape[:2])]).astype(np.float32)
    img = bpy.data.images.new(name, rgb.shape[1], rgb.shape[0], alpha=False)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = str(tex_dir / f"{name}.png")
    img.file_format = "PNG"
    img.save()
    img.colorspace_settings.name = colorspace
    return img


def vertical_streaks(width_div, cells, octaves=3):
    return fbm((N // width_div, N), cells, octaves).repeat(width_div, axis=0)[:N]


def metal_siding(name, colour):
    """Ribbed steel wall panel, ribs every 0.2 m. Image top is the eave, bottom the sill."""
    ribs = 32
    x = np.arange(N)
    within = (x * ribs / N) % 1.0
    panel = (x * 8 // N)
    v = np.linspace(0, 1, N)[:, None]
    profile = np.clip(1 - np.abs(within - 0.5) / 0.12, 0, 1)             # raised rib
    tint = rng.normal(0, 0.02, 8)[panel][None, :]
    chalk = (fbm((N, N), 5, 5) - 0.5) * 0.10
    rgb = np.array(colour)[None, None, :] * (1 + tint + chalk)[..., None]
    rgb *= (0.90 + 0.14 * profile)[None, :, None]                        # baked rib shading
    runs = vertical_streaks(8, 96)
    rgb *= (1 - 0.16 * np.clip(runs - 0.5, 0, 1) * 2)[..., None]         # dirt runs under the eave
    rust = np.clip((vertical_streaks(8, 64) * 0.6 + fbm((N, N), 6, 3) * 0.5 + np.clip((v - 0.8) / 0.2, 0, 1) * 0.5 - 0.95) * 7, 0, 1)
    rgb = rgb * (1 - 0.75 * rust[..., None]) + np.array([0.33, 0.16, 0.08]) * 0.75 * rust[..., None]
    splash = np.clip((v - 0.88) / 0.12, 0, 1) ** 1.4 * (0.4 + 0.6 * fbm((N, N), 16, 3))
    rgb = rgb * (1 - 0.6 * splash[..., None]) + np.array([0.19, 0.16, 0.12]) * 0.6 * splash[..., None]
    screws = ((np.arange(N) % 128) < 3)[:, None] & (np.abs(within - 0.5) < 0.03)[None, :]
    rgb[screws] *= 0.55
    height = profile[None, :].repeat(N, 0)
    return save(f"kmvl-farm-{name}-albedo", rgb), save(f"kmvl-farm-{name}-normal", normal_from_height(height, 3.0), "Non-Color")


def clapboard(name, colour):
    """Horizontal lap siding, 11 cm exposure."""
    rows = 40
    y = np.arange(N)
    within = (y * rows / N) % 1.0
    v = np.linspace(0, 1, N)[:, None]
    grain = (fbm((N // 8, N), 6, 4).repeat(8, axis=0)[:N] - 0.5) * 0.08
    rgb = np.array(colour)[None, None, :] * (1 + grain + (fbm((N, N), 4, 4) - 0.5) * 0.08)[..., None]
    rgb *= (0.80 + 0.20 * np.clip(within / 0.18, 0, 1))[:, None, None]   # shadow under each lap
    green = np.clip((v - 0.8) / 0.2, 0, 1) ** 2 * fbm((N, N), 10, 3)
    rgb = rgb * (1 - 0.5 * green[..., None]) + np.array([0.20, 0.24, 0.14]) * 0.5 * green[..., None]
    height = within[:, None].repeat(N, 1)
    return save(f"kmvl-farm-{name}-albedo", rgb), save(f"kmvl-farm-{name}-normal", normal_from_height(height, 2.0), "Non-Color")


def metal_roof(name, colour, rust_amount):
    """Standing-seam roofing, seams every 0.45 m. The image covers ROOF_SHEET_M along the ridge by
    ROOF_SLOPE_M down the slope; top is the ridge side."""
    shape = (N, ROOF_W)
    seams = round(ROOF_SHEET_M / 0.45)
    x = np.arange(ROOF_W)
    within = (x * seams / ROOF_W) % 1.0
    panel = (x * seams // ROOF_W)
    v = np.linspace(0, 1, N)[:, None]
    tint = rng.normal(0, 0.03, seams)[panel][None, :]
    mottling = (fbm(shape, 6, 5) - 0.5) * 0.10
    patches = (fbm(shape, 3, 3) - 0.5) * 0.16                    # sheet-scale fading, never repeats on a roof
    rgb = np.array(colour)[None, None, :] * (1 + tint + mottling + patches)[..., None]
    runs = fbm((N // 8, ROOF_W), 256, 3).repeat(8, axis=0)[:N]
    mask = np.clip((runs * 0.75 + fbm(shape, 5, 4) * 0.55 + v * 0.30 - (1.10 - rust_amount)) * 6, 0, 1) * min(1.0, 0.5 + rust_amount)
    rgb = rgb * (1 - mask[..., None] * 0.85) + np.array([0.36, 0.17, 0.08]) * mask[..., None] * 0.85
    seam = np.minimum(within, 1 - within) < 0.04
    rgb[:, seam] *= 0.86
    height = np.where(seam, 1.0, 0.0)[None, :].repeat(N, 0) + mottling
    return save(f"kmvl-farm-{name}-albedo", rgb), save(f"kmvl-farm-{name}-normal", normal_from_height(height, 3.0), "Non-Color")


def shingle_roof(name, colour):
    rows, cols = 36, 24
    y, x = np.arange(N)[:, None], np.arange(N)[None, :]
    row = y * rows // N
    xs = x + (row % 2) * (N // cols // 2)
    tab = (xs * cols // N)
    tone = rng.random((rows, cols + 1))[row.repeat(N, 1), tab % (cols + 1)]
    rgb = np.array(colour)[None, None, :] * (0.75 + 0.5 * tone + (fbm((N, N), 32, 3) - 0.5) * 0.3)[..., None]
    edge = ((y * rows / N) % 1.0 < 0.08) | ((xs * cols / N) % 1.0 < 0.04)
    rgb[edge] *= 0.6
    moss = np.clip(fbm((N, N), 5, 4) - 0.62, 0, 1) * 3
    rgb = rgb * (1 - moss[..., None]) + np.array([0.16, 0.20, 0.10]) * moss[..., None]
    return save(f"kmvl-farm-{name}-albedo", rgb), save(f"kmvl-farm-{name}-normal", normal_from_height(np.where(edge, 0.0, 1.0), 2.0), "Non-Color")


def detail_mottle(path):
    """Shared detail colour map: 0.5 is no change, darker and slightly warm blotches, a few lighter ones.
    Built from band-limited noise in the frequency domain so the image repeats without a seam."""
    n = 512
    g = np.random.default_rng(404)
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    f = np.hypot(fx, fy)

    def band(lo, hi):
        spec = np.fft.fft2(g.normal(size=(n, n))) * ((f >= lo) & (f <= hi)) / np.maximum(f, 1) ** 1.2
        v = np.fft.ifft2(spec).real
        return v / np.abs(v).max()

    blotch = 0.75 * band(1, 5) + 0.25 * band(6, 24)
    blotch /= np.abs(blotch).max()
    dark = np.clip(-blotch, 0, 1)[..., None]
    light = np.clip(blotch, 0, 1)[..., None]
    rgb = 0.5 + 0.035 * light - dark * np.array([0.050, 0.060, 0.085])
    rgba = np.dstack([np.clip(rgb, 0, 1), np.ones((n, n))]).astype(np.float32)
    img = bpy.data.images.new("kmvl-mottle-detail", n, n, alpha=False)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


# Detail-map tiling per material family: detail uv = uv * scale. The scales are deliberately not simple
# fractions, so whole-number uv shifts (Builder.reseed) give many distinct phases, and the mottle period
# (uv unit in metres / scale) is unrelated to the base texture's period.
DETAIL_SCALE = (("Farm wall", 0.173), ("Farm roof", 1.557), ("Farm concrete", 0.081), ("Farm planks", 0.293))
DETAIL_IMAGE = "kmvl-mottle-detail-r2.png"  # revision suffix: a texture changed under one name stays cached in a running simulator


def concrete_texture():
    n = fbm((N // 2, N // 2), 8, 5)
    stain = np.clip(fbm((N // 2, N // 2), 3, 3) - 0.5, 0, 1)
    rgb = np.array([0.52, 0.51, 0.48])[None, None, :] * (0.8 + 0.4 * n)[..., None] * (1 - 0.6 * stain)[..., None]
    return save("kmvl-farm-concrete-albedo", rgb)


def plastic_wrap():
    """Stretch film over a bale: tight wrinkles running around the bale, dust settled on top."""
    wrinkle = fbm((N, N // 16), 6, 4).repeat(16, axis=1) * 0.7 + fbm((N, N), 24, 3) * 0.3
    dirt = np.clip(fbm((N, N), 5, 4) - 0.45, 0, 1) * 1.6
    # The bales read a little bright without it, so they carry a subtle yellowish-brown mottling. The mottle
    # is baked here because the shared detail map is too weak to read on pale film at 12 m. One texture serves every bale; each bale samples it at its own offset.
    rgb = np.array([0.80, 0.80, 0.77])[None, None, :] * (0.95 + 0.07 * wrinkle)[..., None]
    rgb = rgb * (1 - 0.18 * dirt[..., None]) + np.array([0.55, 0.52, 0.44]) * 0.18 * dirt[..., None]
    # Separate blotches on clean film, not an overall tint: only the upper half of the noise stains.
    f = fbm((N, N), 5, 4)
    mottle = np.clip((f - f.mean()) / f.std() * 0.7, 0, 1)[..., None]
    # Strength 0.10: 0.34 was far too strong when seen in the simulator.
    rgb = rgb * (1 - 0.10 * mottle) + np.array([0.52, 0.43, 0.27]) * 0.10 * mottle
    # Revision suffix: a texture changed under one name stays cached in a running simulator.
    return save("kmvl-farm-wrap-r4-albedo", rgb), save("kmvl-farm-wrap-normal", normal_from_height(wrinkle, 2.5), "Non-Color")


def planks():
    """Weathered deck boards 15 cm wide running along v; one image spans 1.2 m of deck width."""
    boards = 8
    x = np.arange(N)
    within = (x * boards / N) % 1.0
    gap = (within < 0.035) | (within > 0.965)
    tone = rng.normal(0, 0.07, boards)[x * boards // N][None, :]
    grain = fbm((N, N // 32), 48, 3).repeat(32, axis=1)[:, :N] if False else fbm((N // 4, N), 64, 3).repeat(4, axis=0).T
    rgb = np.array([0.36, 0.33, 0.29])[None, None, :] * (1 + tone + 0.22 * (grain - 0.5))[..., None]
    rgb[:, gap] *= 0.25
    height = np.where(gap, 0.0, 1.0)[None, :].repeat(N, 0) + 0.15 * grain
    return save("kmvl-farm-planks-albedo", rgb), save("kmvl-farm-planks-normal", normal_from_height(height, 3.0), "Non-Color")


def material(name, color=(1, 1, 1), rough=0.8, metal=0.0, albedo=None, normal=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if albedo:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = albedo
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = normal
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MATS = {}


def mat(key):
    if key in MATS:
        return MATS[key]
    wall_colours = {"metal_white": (0.78, 0.79, 0.76), "metal_grey": (0.50, 0.53, 0.54), "metal_tan": (0.60, 0.54, 0.42),
                    "metal_red": (0.40, 0.10, 0.085), "metal_blue": (0.07, 0.11, 0.24),
                    # Door leaves: dull weathered off-white; a brighter white read too bright.
                    "metal_door": (0.50, 0.49, 0.45)}
    roof_colours = {"metal_white": ((0.74, 0.76, 0.76), 0.12), "metal_grey": ((0.52, 0.55, 0.57), 0.18),
                    "metal_rust": ((0.50, 0.42, 0.36), 0.55), "metal_red": ((0.46, 0.14, 0.11), 0.10)}
    kind, _, name = key.partition(":")
    if kind == "wall" and name.startswith("metal"):  # noqa: E501
        a, n = metal_siding("wall-" + name.replace("_", "-"), wall_colours[name])
        m = material("Farm wall " + name, rough=0.55, metal=0.35, albedo=a, normal=n)
    elif kind == "wall":
        a, n = clapboard("wall-" + name.replace("_", "-"), {"clapboard_brown": (0.30, 0.17, 0.10)}.get(name, (0.80, 0.79, 0.74)))
        m = material("Farm wall " + name, rough=0.85, albedo=a, normal=n)
    elif kind == "roof" and name.startswith("shingle"):
        a, n = shingle_roof("roof-" + name.replace("_", "-"), (0.11, 0.11, 0.12))
        m = material("Farm roof " + name, rough=0.92, albedo=a, normal=n)
    elif kind == "roof":
        a, n = metal_roof("roof-" + name.replace("_", "-"), *roof_colours[name])
        m = material("Farm roof " + name, rough=0.42, metal=0.75, albedo=a, normal=n)
    elif key == "wrap":
        a, n = plastic_wrap()
        m = material("Farm bale wrap", rough=0.88, albedo=a, normal=n)
    elif key == "planks":
        a, n = planks()
        m = material("Farm planks", rough=0.9, albedo=a, normal=n)
    else:
        flat = {"concrete": None, "trim": ((0.80, 0.79, 0.74), 0.8, 0.0), "glass": ((0.03, 0.045, 0.05), 0.08, 0.0),
                "dark": ((0.03, 0.028, 0.026), 0.95, 0.0), "steel": ((0.55, 0.57, 0.58), 0.45, 0.8),
                "post": ((0.33, 0.27, 0.20), 0.9, 0.0), "door": ((0.62, 0.63, 0.62), 0.5, 0.5),
                "door_trim": ((0.42, 0.41, 0.38), 0.8, 0.1),
                "wrap": ((0.80, 0.81, 0.79), 0.38, 0.0), "wrap_seam": ((0.62, 0.63, 0.62), 0.5, 0.0), "tyre": ((0.035, 0.035, 0.035), 0.9, 0.0),
                "rust": ((0.30, 0.16, 0.09), 0.85, 0.3), "trailer": ((0.66, 0.67, 0.66), 0.45, 0.6), "green": ((0.07, 0.19, 0.08), 0.5, 0.3)}[key]
        m = material("Farm concrete", rough=0.93, albedo=concrete_texture()) if flat is None else material("Farm " + key, *flat)
    MATS[key] = m
    return m


# ---------------------------------------------------------------- geometry
class Builder:
    def __init__(self):
        self.verts, self.faces, self.uvs, self.mats, self.materials = [], [], [], [], []
        self.shift = (0, 0)

    def reseed(self, key, fractional=False):
        """Whole-number uv shift for the faces that follow. The base textures repeat, so they are unchanged;
        the shared detail map is sampled at uv times a non-integer scale, so each shift lands on a different
        part of it. One mottle texture then never lines up the same way on two parts."""
        h = zlib.crc32(str(key).encode())
        self.shift = (h % 17 - 8, (h >> 8) % 17 - 8)
        if fractional:
            # For a part whose own texture carries the variation: any offset, not only whole tiles.
            self.shift = ((h % 997) / 997.0, ((h >> 10) % 991) / 991.0)

    def quad(self, m, pts, uv=None):
        if m not in self.materials:
            self.materials.append(m)
        base = len(self.verts)
        self.verts += [tuple(p) for p in pts]
        self.faces.append(tuple(range(base, base + len(pts))))
        default = [(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 1.2)]
        # One uv per corner, always: a short list would shift the uvs of every later face.
        uv = uv or (default[:len(pts)] if len(pts) <= 5 else [(0.5, 0.5)] * len(pts))
        self.uvs.append([(u + self.shift[0], v + self.shift[1]) for u, v in uv])
        self.mats.append(self.materials.index(m))

    def box(self, m, lo, hi, tile=1.0):
        x0, y0, z0 = (min(a, b) for a, b in zip(lo, hi))
        x1, y1, z1 = (max(a, b) for a, b in zip(lo, hi))
        for pts in ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
                    [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
                    [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]):
            a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[3])
            u, v = (b - a).length / tile, (c - a).length / tile
            self.quad(m, pts, [(0, 0), (u, 0), (u, v), (0, v)])

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        layer = me.uv_layers.new(name="UVMap")
        i = 0
        for poly, uv, mi in zip(me.polygons, self.uvs, self.mats):
            poly.material_index = mi
            for k in range(len(uv)):
                layer.data[i + k].uv = uv[k]
            i += len(uv)
        for m in self.materials:
            me.materials.append(m)
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        return obj


BASE = 0.3


def wall(b, m, p0, p1, z_low, z0, z1, ref):
    """Vertical wall quad from p0 to p1 (counter-clockwise from outside), eave heights z0, z1.
    v runs 0 at the sill to 1 at ref height so rib scale stays constant."""
    d = math.dist(p0, p1) / SIDING_TILE
    b.quad(m, [(*p0, z_low), (*p1, z_low), (*p1, z1), (*p0, z0)],
           [(0, 0), (d, 0), (d, (z1 - z_low) / ref), (0, (z0 - z_low) / ref)])


def roof_plane(b, m, lo, hi, y0, y1, trim, flip):
    """Sloping roof between (x, z) points lo (eave) and hi (ridge), with 8 cm thickness."""
    pts = [(lo[0], y0, lo[1]), (lo[0], y1, lo[1]), (hi[0], y1, hi[1]), (hi[0], y0, hi[1])]
    if "shingle" in m.name:
        u, v = (y1 - y0) / ROOF_TILE, math.dist(lo, hi) / 6.0
        uv = [(0, 0), (u, 0), (u, v), (0, v)]
    else:
        # Each plane takes its own stretch of the sheet, snapped to a seam, so no two roofs match.
        u, v = (y1 - y0) / ROOF_SHEET_M, math.dist(lo, hi) / ROOF_SLOPE_M
        seam = 0.45 / ROOF_SHEET_M
        u0 = round(roof_rng.uniform(0, max(1 - u, 0)) / seam) * seam
        v0 = roof_rng.uniform(0, max(1 - v, 0))
        uv = [(u0, 1 - v0 - v), (u0 + u, 1 - v0 - v), (u0 + u, 1 - v0), (u0, 1 - v0)]
    if flip:
        pts, uv = [pts[1], pts[0], pts[3], pts[2]], [uv[1], uv[0], uv[3], uv[2]]
    b.quad(m, pts, uv)
    under = [(p[0], p[1], p[2] - 0.08) for p in pts][::-1]
    b.quad(trim, under)
    e = [pts[0], pts[1]] if not flip else [pts[0], pts[1]]
    b.quad(trim, [(e[0][0], e[0][1], e[0][2] - 0.16), (e[1][0], e[1][1], e[1][2] - 0.16), e[1], e[0]])
    for y, rev in ((y0, flip), (y1, not flip)):
        f = [(lo[0], y, lo[1] - 0.16), (hi[0], y, hi[1] - 0.16), (hi[0], y, hi[1]), (lo[0], y, lo[1])]
        b.quad(trim, f[::-1] if rev else f)


def block(b, spec, s, detail):
    walls, roofing = mat("wall:" + spec["walls"]), mat("roof:" + spec["roof"])
    trim, conc = mat("trim"), mat("concrete")
    x0, x1, y0, y1, e0, e1 = s["x0"], s["x1"], s["y0"], s["y1"], s["e0"], s["e1"]
    rx, rz = s["ridge"]
    ref = max(e0, e1, 3.0) - BASE
    b.box(conc, (x0 - 0.03, y0 - 0.03, 0), (x1 + 0.03, y1 + 0.03, BASE), tile=3.0)
    opens = s.get("open", ())
    for side, x, e in ((-1, x0, e0), (1, x1, e1)):
        pa, pb = ((x, y1), (x, y0)) if side < 0 else ((x, y0), (x, y1))
        if side in opens and detail:
            # Open stall front: knee wall, posts every 4.8 m, header under the eave, dark interior behind.
            wall(b, walls, pa, pb, BASE, 1.3, 1.3, ref)
            b.box(walls, (x, y0, e - 0.45), (x - side * 0.06, y1, e))
            inner = x - side * 1.2
            back = [(inner, pa[1], 1.3), (inner, pb[1], 1.3), (inner, pb[1], e - 0.45), (inner, pa[1], e - 0.45)]
            b.quad(mat("dark"), back)
            b.quad(mat("dark"), [(x, pa[1], 1.3), (x, pb[1], 1.3), (inner, pb[1], 1.3), (inner, pa[1], 1.3)][::-1] if side > 0 else
                   [(x, pa[1], 1.3), (x, pb[1], 1.3), (inner, pb[1], 1.3), (inner, pa[1], 1.3)])
            n = max(2, round((y1 - y0) / 4.8))
            for i in range(n + 1):
                y = y0 + i * (y1 - y0) / n
                b.box(mat("post"), (x - 0.09, y - 0.09, BASE), (x + 0.09, y + 0.09, e - 0.45))
        else:
            wall(b, walls, pa, pb, BASE, e, e, ref)
    # Gable ends as one pentagon each.
    for sy, y in ((-1, y0), (1, y1)):
        pts = [(x0, y, BASE), (x1, y, BASE), (x1, y, e1), (rx, y, rz), (x0, y, e0)]
        uv = [((p[0] - x0) / SIDING_TILE, (p[2] - BASE) / ref) for p in pts]
        if sy > 0:
            pts, uv = pts[::-1], uv[::-1]
        b.quad(walls, pts, uv)
    # Roof planes with 0.45 m eave and rake overhang.
    oe, orake = 0.45, 0.35
    for side, x, e in ((-1, x0, e0), (1, x1, e1)):
        if abs(rx - x) < 0.05:
            continue
        slope = (rz - e) / abs(rx - x)
        lo = (x + side * oe, e - oe * slope)
        lt = s.get("leanto")
        if lt and lt[0] == side:
            lo = (x, e)
        roof_plane(b, roofing, lo, (rx, rz), y0 - orake, y1 + orake, trim, flip=side < 0)
    b.box(mat("steel"), (rx - 0.15, y0 - orake, rz - 0.02), (rx + 0.15, y1 + orake, rz + 0.05))
    lt = s.get("leanto")
    if lt:
        side, width, outer, lroof = lt[:4]
        x, e = (x0, e0) if side < 0 else (x1, e1)
        xo = x + side * width
    for ly0, ly1 in (lt[4] if lt and len(lt) > 4 else [(y0, y1)] if lt else []):
        b.box(conc, (min(x, xo), ly0, 0), (max(x, xo), ly1, BASE), tile=3.0)
        pa, pb = ((xo, ly1), (xo, ly0)) if side < 0 else ((xo, ly0), (xo, ly1))
        wall(b, walls, pa, pb, BASE, outer, outer, ref)
        for sy, y in ((-1, ly0), (1, ly1)):
            pts = [(x, y, BASE), (xo, y, BASE), (xo, y, outer), (x, y, e)]
            if (side > 0) != (sy > 0):
                pts = [pts[1], pts[0], pts[3], pts[2]]
            b.quad(walls, pts, [((p[0] - min(x, xo)) / SIDING_TILE, (p[2] - BASE) / ref) for p in pts])
        slope = (e - outer) / width
        roof_plane(b, mat("roof:" + lroof), (xo + side * oe, outer - oe * slope), (x, e), ly0 - orake, ly1 + orake, trim, flip=side < 0)
    if not detail:
        return
    glass = mat("glass")
    house = s.get("house")
    # Corner trim.
    for x, e, sx in ((x0, e0, -1), (x1, e1, 1)):
        for y, sy in ((y0, -1), (y1, 1)):
            b.box(trim, (x, y, BASE), (x + sx * 0.03, y - sy * 0.12, e))
            b.box(trim, (x, y, BASE), (x - sx * 0.12, y + sy * 0.03, e))
    # Windows.
    for side in s.get("windows", ()):
        x, e = (x0, e0) if side < 0 else (x1, e1)
        if lt and lt[0] == side:
            continue
        levels = [1.0] if not house else [0.95 + 2.6 * k for k in range(s.get("storeys", 1))]
        w, hgt = (0.9, 0.7) if not house else (0.8, 1.3)
        spacing = 3.6 if not house else 2.6
        n = max(1, int((y1 - y0 - 2.4) // spacing))
        for z0 in levels:
            z0 = z0 + (0.75 if not house else 0)
            if z0 + hgt > e - 0.25:
                continue
            for i in range(n):
                y = y0 + (y1 - y0) * (i + 0.5) / n
                xo = x + side * 0.05
                for lo, hi in (((x, y - w / 2 - 0.07, z0 - 0.07), (xo, y + w / 2 + 0.07, z0)), ((x, y - w / 2 - 0.07, z0 + hgt), (xo, y + w / 2 + 0.07, z0 + hgt + 0.07)),
                               ((x, y - w / 2 - 0.07, z0), (xo, y - w / 2, z0 + hgt)), ((x, y + w / 2, z0), (xo, y + w / 2 + 0.07, z0 + hgt)),
                               ((x, y - w / 2, z0 + hgt / 2 - 0.02), (x + side * 0.03, y + w / 2, z0 + hgt / 2 + 0.02))):
                    b.box(trim, lo, hi)
                xi = x + side * 0.012
                pane = [(xi, y - w / 2, z0), (xi, y + w / 2, z0), (xi, y + w / 2, z0 + hgt), (xi, y - w / 2, z0 + hgt)]
                b.quad(glass, pane if side > 0 else pane[::-1])
    # Sliding steel doors on gable ends, centred under the ridge, with track and concrete apron.
    for sy in s.get("doors", ()):
        y = y0 if sy < 0 else y1
        top = min(e0, e1, 4.2) - 0.35
        half = min(2.4, (x1 - x0) / 2 - 1.0)
        cx = max(x0 + half + 0.6, min(x1 - half - 0.6, rx))
        yo = y + sy * 0.06
        for xa, xb in ((cx - half, cx - 0.02), (cx + 0.02, cx + half)):
            b.box(mat("wall:metal_door"), (xa, y, BASE + 0.03), (xb, yo, top), tile=SIDING_TILE)
            for lo, hi in (((xa, top - 0.1), (xb, top)), ((xa, BASE + 0.03), (xb, BASE + 0.13)), ((xa, BASE + 0.03), (xa + 0.1, top)), ((xb - 0.1, BASE + 0.03), (xb, top)),
                           ((xa, (top + BASE) / 2 - 0.05), (xb, (top + BASE) / 2 + 0.05))):
                b.box(mat("door_trim"), (lo[0], yo, lo[1]), (hi[0], yo + sy * 0.025, hi[1]))
        b.box(mat("steel"), (cx - 2 * half - 0.2, y, top + 0.03), (cx + 2 * half + 0.2, y + sy * 0.1, top + 0.14))
        b.box(conc, (cx - half - 0.8, y, 0), (cx + half + 0.8, y + sy * 3.2, 0.06), tile=3.0)
    if house:
        # Entry door with a step on the +x wall, and a brick-coloured chimney at the ridge.
        y = y0 + (y1 - y0) * 0.3
        b.box(mat("post"), (x1, y - 0.45, BASE), (x1 + 0.05, y + 0.45, BASE + 2.05))
        b.box(conc, (x1, y - 0.8, 0), (x1 + 1.0, y + 0.8, BASE - 0.05), tile=3.0)
        if rz > 5:
            b.box(mat("post"), (rx - 0.3, y1 - 2.3, rz - 0.6), (rx + 0.3, y1 - 1.7, rz + 0.8))


def build(name, detail=True):
    spec = MODELS[name]
    b = Builder()
    for i, s in enumerate(spec["blocks"]):
        b.reseed(f"{name}/{i}")
        block(b, spec, s, detail)
    return b.mesh(name)


def build_silo(detail=True):
    b = Builder()
    b.reseed(SILO)
    # Dome is a hemisphere (round from above in current imagery, height not yet confirmed
    # from a ground photograph). The lidar top of 14.5 m is kept: wall 11.5 m plus a 3 m radius dome.
    r, h, segs = 3.0, 11.5, 24 if detail else 10
    stave = mat("wall:metal_blue")
    ring = [(r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    for i in range(segs):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % segs]
        u0, u1 = i * 2 * math.pi * r / segs / 3.0, (i + 1) * 2 * math.pi * r / segs / 3.0
        b.quad(stave, [(ax, ay, 0), (bx, by, 0), (bx, by, h), (ax, ay, h)], [(u0, 0), (u1, 0), (u1, h / 3.0), (u0, h / 3.0)])
    dome = mat("roof:metal_white")
    bands = 6 if detail else 3
    rd = r + 0.08
    lat = [(rd * math.cos(math.pi / 2 * k / bands), h + rd * math.sin(math.pi / 2 * k / bands)) for k in range(bands)] + [(0.25, h + rd - 0.01)]
    for (ra, za), (rb, zb) in zip(lat, lat[1:]):
        for i in range(segs):
            a0, a1 = 2 * math.pi * i / segs, 2 * math.pi * (i + 1) / segs
            b.quad(dome, [(ra * math.cos(a0), ra * math.sin(a0), za), (ra * math.cos(a1), ra * math.sin(a1), za),
                          (rb * math.cos(a1), rb * math.sin(a1), zb), (rb * math.cos(a0), rb * math.sin(a0), zb)],
                   [(i / segs * 2, 0), ((i + 1) / segs * 2, 0), ((i + 1) / segs * 2, 0.3), (i / segs * 2, 0.3)])
    b.quad(dome, [(0.25 * math.cos(2 * math.pi * i / segs), 0.25 * math.sin(2 * math.pi * i / segs), h + rd - 0.01) for i in range(segs)])
    if detail:
        # Steel hoops every 0.75 m and the unloading chute down one side.
        for k in range(1, 8):
            z = k * 1.4
            for i in range(segs):
                (ax, ay), (bx, by) = ring[i], ring[(i + 1) % segs]
                f = 1.012
                b.quad(mat("dark"), [(ax * f, ay * f, z), (bx * f, by * f, z), (bx * f, by * f, z + 0.03), (ax * f, ay * f, z + 0.03)])
        b.box(mat("roof:metal_grey"), (-0.55, r - 0.1, 0), (0.55, r + 0.75, h - 0.2), tile=3.0)
    return b.mesh(SILO)


# ---------------------------------------------------------------- yard props
# Sizes are typical for the equipment, not measured: the 2025 orthoimage shows these objects
# as pale shapes 1.5 to 5 m long beside the yard lane.
def cyl(b, m, centre, r, length, axis, segs, squash=1.0, caps=True):
    """Cylinder along local x or y, optionally flattened vertically (a bale sags under its own weight)."""
    cx, cy, cz = centre
    ring = [(r * math.cos(2 * math.pi * i / segs), r * squash * math.sin(2 * math.pi * i / segs)) for i in range(segs)]

    def point(end, p):
        return (cx + end, cy + p[0], cz + p[1]) if axis == "x" else (cx - p[0], cy + end, cz + p[1])

    for i in range(segs):
        a, c = ring[i], ring[(i + 1) % segs]
        u0, u1 = i / segs * 2 * math.pi * r, (i + 1) / segs * 2 * math.pi * r
        # Wound so the face normal points away from the axis (the reverse order lit the sides from inside).
        b.quad(m, [point(-length / 2, c), point(length / 2, c), point(length / 2, a), point(-length / 2, a)],
               [(0, u1 / 4.5), (length / 4.5, u1 / 4.5), (length / 4.5, u0 / 4.5), (0, u0 / 4.5)])
    if caps:
        # Planar uvs at the side scale; without them a cap samples one texel and draws as a flat colour.
        cap_uv = [(p[0] / 4.5, p[1] / 4.5) for p in ring]
        b.quad(m, [point(length / 2, p) for p in ring], cap_uv)
        b.quad(m, [point(-length / 2, p) for p in ring][::-1], cap_uv[::-1])


def wheel(b, x, y, r=0.42, w=0.26, segs=12):
    cyl(b, mat("tyre"), (x, y, r), r, w, "x", segs)
    cyl(b, mat("steel"), (x, y, r), r * 0.5, w + 0.02, "x", 8)


def build_bale_row(detail=True, count=6):
    """Round bales wrapped in line, end to end, as an inline wrapper leaves them."""
    b = Builder()
    r, step = 0.72, 1.22
    segs = 24 if detail else 8
    wrap = mat("wrap")
    total = count * step
    # Slight wander so the row is not a ruled cylinder.
    offsets = [0.05 * math.sin(1.7 * k) for k in range(count)]
    for k in range(count):
        y = -total / 2 + (k + 0.5) * step
        b.reseed(f"bale/{k}", fractional=True)
        cyl(b, wrap, (offsets[k], y, r * 0.93), r, step + 0.02, "y", segs, squash=0.93, caps=k in (0, count - 1))
        if detail and k:
            cyl(b, mat("wrap_seam"), ((offsets[k] + offsets[k - 1]) / 2, y - step / 2, r * 0.93), r * 0.985, 0.10, "y", segs, squash=0.93, caps=False)
    return b.mesh("kmvl-farm-bale-row")


def build_wagon(detail=True):
    """Flat hay wagon: timber deck on a steel running gear, racks at both ends."""
    b = Builder()
    wood, steel = mat("post"), mat("rust")
    b.box(mat("planks"), (-1.2, -2.75, 0.92), (1.2, 2.75, 1.04), tile=1.2)
    for x in (-0.55, 0.55):
        b.box(steel, (x - 0.05, -2.6, 0.72), (x + 0.05, 2.6, 0.92))
    for y in (-1.9, 1.9):
        b.box(steel, (-0.95, y - 0.05, 0.38), (0.95, y + 0.05, 0.48))
        for x in (-1.0, 1.0):
            wheel(b, x, y, r=0.40, w=0.22, segs=12 if detail else 6)
    b.box(steel, (-0.04, -4.4, 0.40), (0.04, -1.9, 0.48))               # tongue
    if detail:
        for y in (-2.72, 2.72):
            for x in (-1.1, 0.0, 1.1):
                b.box(wood, (x - 0.04, y - 0.04, 1.04), (x + 0.04, y + 0.04, 2.5))
            for z in (1.5, 2.0, 2.45):
                b.box(wood, (-1.15, y - 0.03, z - 0.05), (1.15, y + 0.03, z + 0.05))
    return b.mesh("kmvl-farm-wagon")


def build_stock_trailer(detail=True):
    """Bumper-pull livestock trailer: steel box with slatted upper sides on a tandem axle."""
    b = Builder()
    body, dark = mat("trailer"), mat("dark")
    b.box(mat("wall:metal_white"), (-1.05, -2.4, 0.55), (1.05, 2.4, 2.55), tile=2.0)      # ribbed aluminium sides
    b.box(mat("rust"), (-0.9, -2.3, 0.42), (0.9, 2.3, 0.55))
    for y in (0.35, 1.25):
        for x in (-1.12, 1.12):
            wheel(b, x, y, r=0.38, w=0.22, segs=12 if detail else 6)
    b.box(mat("rust"), (-0.05, -3.9, 0.50), (0.05, -2.4, 0.60))        # tongue
    b.box(mat("rust"), (-0.6, -2.9, 0.50), (0.6, -2.4, 0.56))
    if detail:
        for side in (-1, 1):
            x = side * 1.055
            for z in (1.75, 2.0, 2.25):                                 # ventilation slats
                b.box(dark, (x, -2.25, z), (x + side * 0.01, 2.25, z + 0.11))
            for y in (0.35, 1.25):                                      # fenders
                b.box(body, (x, y - 0.5, 0.80), (x + side * 0.28, y + 0.5, 0.86))
        b.box(dark, (-0.95, 2.4, 0.6), (0.95, 2.41, 2.45))              # rear gate recess
        b.box(body, (-0.03, 2.4, 0.6), (0.03, 2.43, 2.45))
    return b.mesh("kmvl-farm-stock-trailer")


PROPS = {"kmvl-farm-bale-row": build_bale_row, "kmvl-farm-wagon": build_wagon, "kmvl-farm-stock-trailer": build_stock_trailer}


# ---------------------------------------------------------------- render and export
def setup_scene():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.70, 0.82, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 6.0
    sun.rotation_euler = (math.radians(55), 0, math.radians(215))
    scene.collection.objects.link(sun)
    g = Builder()
    g.quad(material("Preview grass", (0.16, 0.24, 0.08), 0.95), [(-120, -120, 0), (120, -120, 0), (120, 120, 0), (-120, 120, 0)])
    ground = g.mesh("Preview ground")
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam, ground, sun


def render(cam, obj, name):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    size = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) * 2)
    centre = Vector(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, max(zs) * 0.4))
    for tag, direction, dist in (("a", Vector((0.75, -1.0, 0.33)), 1.15), ("b", Vector((-1.0, 0.55, 0.16)), 0.95)):
        cam.location = centre + direction.normalized() * size * dist
        cam.data.lens = 35
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.render.filepath = str(out / f"{name}-{tag}.png")
        bpy.ops.render.render(write_still=True)


def export(obj, name, level, extent):
    dest = export_dir / name
    dest.mkdir(parents=True, exist_ok=True)
    c = Builder()
    (cx0, cy0, cx1, cy1, cz) = extent
    c.box(material("KMVL invisible collision"), (cx0, cy0, 0), (cx1, cy1, cz))
    hull = c.mesh(name + "-collision")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    hull.select_set(True)
    bpy.context.view_layer.objects.active = obj
    target = dest / f"{name}_LOD{level:02d}.gltf"
    bpy.ops.export_scene.gltf(filepath=str(target), use_selection=True, export_yup=True, export_format="GLTF_SEPARATE",
                              export_animations=False, export_texcoords=True, export_texture_dir="texture", export_apply=True)
    data = json.loads(target.read_text())
    for m in data["materials"]:
        if m["name"].startswith("KMVL invisible collision"):
            m["extensions"] = {"ASOBO_material_invisible": {"enabled": True}, "ASOBO_tags": {"tags": ["Collision"]}}
    data.setdefault("asset", {}).setdefault("extensions", {})["ASOBO_normal_map_convention"] = {"tangent_space_convention": "DirectX"}
    data["extensionsUsed"] = sorted(set(data.get("extensionsUsed", [])) | {"ASOBO_unique_id", "ASOBO_material_invisible", "ASOBO_tags", "ASOBO_normal_map_convention"})
    for node in data["nodes"]:
        node.setdefault("extensions", {})["ASOBO_unique_id"] = {"id": f"{name}-{node['name']}"}
    normals = {m["normalTexture"]["index"] for m in data["materials"] if "normalTexture" in m}
    normal_images = {data["textures"][i]["source"] for i in normals}
    for i, image in enumerate(data.get("images", [])):
        slot = "MTL_BITMAP_NORMAL" if i in normal_images else "MTL_BITMAP_DECAL0"
        # The package tool expects a bare file name in the glTF with the file in the model's texture folder (layout of the sim-tested airport project).
        file = dest / image["uri"].replace("%20", " ")
        (file.parent / (file.name + ".xml")).write_text(f"<BitmapConfiguration><BitmapSlot>{slot}</BitmapSlot></BitmapConfiguration>\n")
        image["uri"] = file.name
    # Shared mottle: one image for every weathered material, in the detail colour slot
    # (ASOBO_material_detail_map; slot name from the SDK texture XML properties table).
    scaled = [(m, s) for m in data["materials"] for prefix, s in DETAIL_SCALE if m["name"].startswith(prefix)]
    if scaled:
        data["images"].append({"uri": DETAIL_IMAGE, "mimeType": "image/png", "name": "kmvl-mottle-detail"})
        data["textures"].append({"source": len(data["images"]) - 1, **({"sampler": 0} if data.get("samplers") else {})})
        for m, scale in scaled:
            m.setdefault("extensions", {})["ASOBO_material_detail_map"] = {"UVScale": scale, "detailColorTexture": {"index": len(data["textures"]) - 1}}
        data["extensionsUsed"] = sorted(set(data["extensionsUsed"]) | {"ASOBO_material_detail_map"})
        shared_dir = export_dir / "texture"
        shared_dir.mkdir(exist_ok=True)
        # Written once: with live asset reloading on, the simulator holds the file open while it compiles it,
        # and a rewrite for every model failed with "Could not open file" part way through an export.
        if not (shared_dir / DETAIL_IMAGE).exists():
            detail_mottle(shared_dir / DETAIL_IMAGE)
        (shared_dir / (DETAIL_IMAGE + ".xml")).write_text("<BitmapConfiguration><BitmapSlot>MTL_BITMAP_ADD_DECAL0</BitmapSlot></BitmapConfiguration>\n")
    target.write_text(json.dumps(data, indent=2) + "\n")
    # The package tool compiles model textures only from ModelLib/texture (verified against the
    # sim-tested airport project and two builds here that produced no textures).
    shared = export_dir / "texture"
    shared.mkdir(exist_ok=True)
    for f in (dest / "texture").glob("*"):
        f.replace(shared / f.name)
    (dest / "texture").rmdir()
    bpy.data.objects.remove(hull, do_unlink=True)
    return target.name


def extent_of(obj):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return (min(xs) + 0.5, min(ys) + 0.5, max(xs) - 0.5, max(ys) - 0.5, max(zs) * 0.6)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
cam, ground, sun = setup_scene()
report = {}
for name in list(MODELS) + [SILO] + list(PROPS):
    if only and name != only:
        continue
    make = (lambda d: build_silo(d)) if name == SILO else (lambda d, n=name: PROPS[n](d)) if name in PROPS else (lambda d, n=name: build(n, d))
    hi = make(True)
    report[name] = {"faces_lod0": len(hi.data.polygons), "verts_lod0": len(hi.data.vertices)}
    render(cam, hi, name)
    if export_dir:
        ext = extent_of(hi)
        files = [export(hi, name, 0, ext)]
        bpy.data.objects.remove(hi, do_unlink=True)
        lo = make(False)
        report[name]["faces_lod1"] = len(lo.data.polygons)
        files.append(export(lo, name, 1, ext))
        bpy.data.objects.remove(lo, do_unlink=True)
        xml = export_dir / name / f"{name}.xml"
        # A model keeps its GUID across rebuilds so placements stay valid; a new one gets a name-derived GUID.
        guid = ET.parse(xml).getroot().get("guid") if xml.exists() else "{" + str(uuid.uuid5(uuid.UUID("6f1d3f0a-3c55-5e0a-9a51-2f4c1b0e7d11"), name)).upper() + "}"
        info = ET.Element("ModelInfo", version="1.1", guid=guid)
        lods = ET.SubElement(info, "LODS")
        ET.SubElement(lods, "LOD", ModelFile=files[0], minSize="3" if name in PROPS else "6")
        ET.SubElement(lods, "LOD", ModelFile=files[1])
        ET.indent(info)
        ET.ElementTree(info).write(xml, encoding="utf-8", xml_declaration=True)
    else:
        bpy.data.objects.remove(hi, do_unlink=True)
    print("BUILT", name, report[name])
(out / "build-report.json").write_text(json.dumps(report, indent=1))
