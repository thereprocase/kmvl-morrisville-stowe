"""Stockpiles and soil mounds of the construction site as 3D models.

  python -X utf8 tools/make_site_mounds.py [--rev r2]

Terrain cannot make a rounded heap at this size: every terraforming polygon tried, with tops from 1 m to
4.6 m radius, came out as a cone with a point. A heap is therefore a low mesh: a rounded, lopsided dome
with a rumpled surface and a skirt that runs into the ground, about 420 triangles, one 512 px texture per
material made from band-limited noise. Positions and sizes are those of site_layout.py.
Writes ModelLib/kmvl-site-heap-*/ and a marked block of SceneryObjects in KMVL-placements.xml.
Project decision D-011.
"""
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_layout as L          # noqa: E402

project = Path(__file__).resolve().parents[1] / "project" / "PackageSources"
REV = next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--rev"), "")
NS = uuid.UUID("6f1d3f0a-3c55-5e0a-9a51-2f4c1b0e7d11")
BEGIN, END = "<!-- site heaps: written by tools/make_site_mounds.py -->", "<!-- end of site heaps -->"
RINGS, SEGS = 9, 24


def guid(name):
    return "{" + str(uuid.uuid5(NS, name)).upper() + "}"


def texture(name, base, spread, seed):
    rng = np.random.default_rng(seed)

    def octave(sigma):
        f = gaussian_filter(rng.normal(size=(512, 512)).astype(np.float32), sigma, mode="wrap")
        return f / f.std()
    tone = 0.10 * octave(24) + 0.09 * octave(7) + 0.08 * octave(2.2) + 0.07 * octave(0.8)
    stones = np.clip((octave(0.7) - 2.0) / 0.8, 0, 1)[..., None]
    rgb = np.array(base, np.float32) / 255 * (1 + spread * tone)[..., None]
    rgb = rgb * (1 - 0.3 * stones) + np.array([0.78, 0.76, 0.72], np.float32) * 0.3 * stones
    # Alpha: solid over the body, fading to nothing towards the edge of the footprint with a ragged line.
    yy, xx = np.mgrid[0:512, 0:512]
    rad = np.hypot(xx - 255.5, yy - 255.5) / 255.5 * 1.25 + 0.05 * octave(10)
    a = np.clip((0.98 - rad) / 0.30, 0, 1)[..., None]
    # The alpha is not written: neither vertex alpha nor texture alpha faded the foot in the simulator
    # (up-d.jpg, up-d3.jpg); the foot is a thin opaque flare in the colour of the ground.
    Image.fromarray(np.uint8(np.clip(rgb, 0, 1) * 255)).save(project / "ModelLib" / "texture" / f"{name}.png")
    (project / "ModelLib" / "texture" / f"{name}.png.xml").write_text(
        "<?xml version='1.0' encoding='utf-8'?>\n<BitmapConfiguration>\n  <BitmapSlot>MTL_BITMAP_DECAL0</BitmapSlot>\n</BitmapConfiguration>\n", newline="\n")


def heap(name, ra, rb, height, tex, seed, suffix_=""):
    """Dome z = h (1 - r^2)^0.9 over an ellipse, pushed off-centre, with lobes and a rumpled surface."""
    rng = np.random.default_rng(seed)
    lobes = [(rng.integers(2, 5), rng.uniform(0, 2 * math.pi), rng.uniform(0.05, 0.12)) for _ in range(3)]
    lean = rng.uniform(-0.18, 0.18, 2)
    pos, uv = [(lean[0] * ra, height * (1 + 0.04 * rng.normal()), lean[1] * rb)], [(0.5, 0.5)]
    alpha = [1.0]
    for i in range(1, RINGS + 1):
        t = i / RINGS
        for k in range(SEGS):
            a = 2 * math.pi * k / SEGS
            edge = 1 + sum(amp * math.sin(n * a + ph) for n, ph, amp in lobes)
            r = t * edge
            # Bell profile: rounded top, steepest at mid-slope (about 30 degrees), and a foot that flares out
            # flat into the ground. A plain dome met the ground at a hard edge and read as a boulder.
            z = height * 0.5 * (1 + math.cos(math.pi * min(t, 1.0)))
            z *= 1 + 0.10 * math.sin(3 * a + lobes[0][1]) * t * (1 - t) * 4 + 0.05 * rng.normal() * (1 - t)
            if i == RINGS:
                z = 0.02                                          # last ring on the ground, fully transparent
            x, y = r * ra * math.cos(a) + lean[0] * ra * (1 - t), r * rb * math.sin(a) + lean[1] * rb * (1 - t)
            pos.append((x, z, y))
            # The foot fades into the ground over the outer third: a solid edge left a dark rim. Vertex colour alpha with a blended material.
            alpha.append(1.0)                                     # vertex alpha is not used by the simulator (up-d.jpg): the texture fades the foot
            uv.append((0.5 + 0.5 * r * math.cos(a) / 1.25, 0.5 + 0.5 * r * math.sin(a) / 1.25))   # footprint fills the texture: its alpha fades the foot
    tris = [(0, 1 + (k + 1) % SEGS, 1 + k) for k in range(SEGS)]
    for i in range(RINGS - 1):
        a0, b0 = 1 + i * SEGS, 1 + (i + 1) * SEGS
        for k in range(SEGS):
            k1 = (k + 1) % SEGS
            tris += [(a0 + k, a0 + k1, b0 + k), (a0 + k1, b0 + k1, b0 + k)]
    pos, uv, tris = np.array(pos, np.float32), np.array(uv, np.float32), np.array(tris)
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    if fn[:, 1].sum() < 0:
        tris, fn = tris[:, ::-1], -fn
    normals = np.zeros_like(pos)
    for c in range(3):
        np.add.at(normals, tris[:, c], fn)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    binary, views, accessors = bytearray(), [], []
    colour = np.column_stack([np.ones((len(pos), 3), np.float32), np.array(alpha, np.float32)])
    for data, kind, dt, comp, target in ((pos, "VEC3", "<f4", 5126, 34962), (normals.astype(np.float32), "VEC3", "<f4", 5126, 34962),
                                         (uv, "VEC2", "<f4", 5126, 34962), (tris.reshape(-1, 1), "SCALAR", "<u2", 5123, 34963),
                                         (colour, "VEC4", "<f4", 5126, 34962)):
        arr = np.asarray(data, dtype=dt)
        payload = arr.tobytes()
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(payload), target=target))
        accessors.append(dict(bufferView=len(views) - 1, componentType=comp, count=len(arr), type=kind, min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist()))
        binary.extend(payload)
        binary.extend(b"\0" * (-len(binary) % 4))
    gltf = dict(asset=dict(version="2.0", generator="KMVL make_site_mounds.py"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
                extensionsUsed=["ASOBO_material_detail_map"],
                materials=[dict(name=tex, pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0, roughnessFactor=0.97),
                                extensions=dict(ASOBO_material_detail_map=dict(UVScale=7.0, detailColorTexture=dict(index=1))))],
                meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2, COLOR_0=4), indices=3, material=0)])],
                images=[dict(uri=f"{tex}.png"), dict(uri=f"kmvl-site-heap-grain-detail{suffix_}.png")], textures=[dict(source=0, sampler=0), dict(source=1, sampler=1)],
                samplers=[dict(wrapS=33071, wrapT=33071), dict(wrapS=10497, wrapT=10497)],
                buffers=[dict(uri=f"{name}.bin", byteLength=len(binary))], bufferViews=views, accessors=accessors)
    folder = project / "ModelLib" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.bin").write_bytes(binary)
    (folder / f"{name}.gltf").write_text(json.dumps(gltf, indent=2) + "\n", encoding="utf-8", newline="\n")
    (folder / f"{name}.xml").write_text(f"<?xml version='1.0' encoding='UTF-8'?>\n<ModelInfo version=\"1.1\" guid=\"{guid(name)}\">\n  <LODS>\n    <LOD ModelFile=\"{name}.gltf\"/>\n  </LODS>\n</ModelInfo>\n", newline="\n")
    return len(tris)


suffix = f"-{REV}" if REV else ""
# Colours as measured in the 2026 imagery (make_site.py): gravel 212 198 180, topsoil 120 109 98.
# Softer than the first version (spread 0.9), which was whiter and sharper than the gravel painted on the
# ground under the heap; the close grain now comes from the detail map.
texture(f"kmvl-site-gravel{suffix}", (206, 192, 174), 0.45, 11)
texture(f"kmvl-site-soil{suffix}", (114, 102, 90), 0.6, 12)
drng = np.random.default_rng(78)


def grain(sigma):
    f = gaussian_filter(drng.normal(size=(512, 512)).astype(np.float32), sigma, mode="wrap")
    return f / f.std()


d = np.clip(0.735 + 0.4 * (0.06 * grain(18) + 0.07 * grain(6) + 0.08 * grain(2) + 0.07 * grain(0.8) + 0.16 * np.clip((grain(1.2) - 1.8) / 0.6, 0, 1)
            - 0.13 * np.clip((grain(1.6) - 1.8) / 0.7, 0, 1)), 0, 1)
Image.fromarray(np.uint8(np.dstack([d, d * 0.992, d * 0.975]) * 255)).save(project / "ModelLib" / "texture" / f"kmvl-site-heap-grain-detail{suffix}.png")
(project / "ModelLib" / "texture" / f"kmvl-site-heap-grain-detail{suffix}.png.xml").write_text("<BitmapConfiguration><BitmapSlot>MTL_BITMAP_ADD_DECAL0</BitmapSlot></BitmapConfiguration>\n", encoding="utf-8", newline="\n")
rows, total = [f"  {BEGIN}"], 0
rng = np.random.default_rng(20260521)
for kind, items, tex, hfac in (("gravel", L.GRAVEL_PILES, f"kmvl-site-gravel{suffix}", 0.30), ("soil", L.SOIL_MOUNDS, f"kmvl-site-soil{suffix}", 0.27)):
    for i, (s, c, spread) in enumerate(items, 1):
        name = f"kmvl-site-heap-{kind}-{i}{suffix}"
        total += heap(name, spread * 1.25, spread * 0.95, spread * hfac, tex, 100 * len(rows) + i, suffix)
        lat, lon = L.to_lat_lon(s, c)
        rows.append(f'  <SceneryObject displayName="KMVL site {kind} heap {i}" instanceId="{guid(name + "/placed")}" lat="{lat:.9f}" lon="{lon:.9f}" alt="0" altitudeIsAgl="TRUE" '
                    f'snapToGround="TRUE" snapToNormal="FALSE" pitch="0" bank="0" heading="{rng.uniform(0, 360):.1f}" imageComplexity="VERY_SPARSE">'
                    f'<LibraryObject name="{guid(name)}" scale="1"/></SceneryObject>')
rows.append(f"  {END}")
path = project / "Scenery" / "airport-kmvl-morrisville" / "scenery" / "KMVL-placements.xml"
text = path.read_bytes().decode("utf-8")
if BEGIN in text:
    text = text[:text.rindex("\n", 0, text.index(BEGIN)) + 1] + text[text.index(END) + len(END):].lstrip("\r\n")
at = text.rindex("</FSData>")
path.write_bytes((text[:at] + "\n".join(rows) + "\n" + text[at:]).encode("utf-8"))
print(f"{len(rows) - 2} heaps, {total} triangles in all")
