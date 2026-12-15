"""One non-repeating ground picture for the taxiway construction site, as a projected mesh.

  python -X utf8 tools/make_site.py [--rev r2] [--preview]

A tiling earth material (make_surfaces.py, kmvl-airfield-r2-earth) cannot carry what makes a construction
site read as one: haul lanes, wheel tracks, grading passes, a trench, gravel spread round the stockpiles,
stripped topsoil. Those are
unique to places on the site, so they are painted once over the whole site, 263 m by 103 m at about 6 cm per
pixel, and laid on the ground as a ProjectedMesh above the tiling patch, which stays as the surface type and
as the fade at the edges.

Every feature is placed from positions read off the State's imagery of 21 May 2026 warped onto the
simulator's image. The picture is generated: no pixel of that imagery is used.
Colours are the ones measured there (graded earth 177 163 142, topsoil 120 109 98, gravel 225 202 177).

Writes ModelLib/kmvl-site-decal[-REV]/ (glTF, bin, model XML), ModelLib/texture/kmvl-site-decal[-REV].png
with its slot file, and a ProjectedMesh inside <Airport> in KMVL.xml. --preview also writes
tools/site-decal-preview.jpg. Project decision D-011.
"""
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

here = Path(__file__).resolve().parent
project = here.parent / "project" / "PackageSources"
REV = next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--rev"), "")
NAME = "kmvl-site-decal" + (f"-{REV}" if REV else "")
NS = uuid.UUID("6f1d3f0a-3c55-5e0a-9a51-2f4c1b0e7d11")
LAT0, LON0, COURSE = 44.52928213, -72.61379033, math.radians(358.377)
M_LAT, M_LON = 111132.0, 111320.0 * math.cos(math.radians(44.535))
S0, S1, C0, C1 = 515.0, 778.0, -125.0, -22.0          # extent of the picture in the runway frame
H, W = 4096, 2048                                      # rows along s (north at the top), columns along c
EARTH, TOPSOIL, GRAVEL, DAMP = (np.array(v, np.float32) / 255 for v in ((177, 163, 142), (120, 109, 98), (212, 198, 180), (128, 112, 95)))
SITE = [(772, -118), (772, -28), (700, -27.5), (620, -27.5), (548, -28), (535, -36), (526, -48), (521, -62), (524, -78), (533, -92),
        (548, -102), (570, -108), (590, -119), (640, -120.5), (690, -120), (730, -118)]
# Read from the imagery, runway frame (s, c).
HAUL_LANE = [(768, -78), (745, -72), (722, -57), (695, -48), (655, -45), (618, -46)]      # dark compacted lane down the east side
HAUL_LOOP = [(742, -84), (728, -92), (715, -86), (722, -74), (738, -74), (742, -84)]      # turning loop at the north end
TRENCH = [(706, -62), (668, -62.5)]
GRAVEL_PILES = [(715, -36, 8.0), (690, -40, 7.0), (642, -38, 6.5)]                          # s, c, radius of the spread
SOIL_MOUNDS = [(685, -108, 7.0), (700, -95, 6.0), (745, -100, 5.0)]
TOPSOIL_STRIP = [(662, -118), (662, -103), (640, -101), (600, -100), (589, -104), (591, -117)]
LAYDOWN = (766, -52, 26.0, 6.0)                                                             # pipe and structure laydown: s, c, half length along c, half width
TURN_CENTRE = (624, -60)                                                                    # structure with circular wheel marks round it
rng = np.random.default_rng(20260521)

s = S1 - (np.arange(H, dtype=np.float32) + 0.5) * (S1 - S0) / H
c = C0 + (np.arange(W, dtype=np.float32) + 0.5) * (C1 - C0) / W
C, S = np.meshgrid(c, s)
PX = (S1 - S0) / H                                     # metres per pixel (0.064 along s, 0.050 along c)


def noise(sigma_m):
    f = gaussian_filter(rng.normal(size=(H // 4, W // 4)).astype(np.float32), [sigma_m / PX / 4, sigma_m / 0.05 / 4]) if sigma_m > 0.6 else \
        gaussian_filter(rng.normal(size=(H, W)).astype(np.float32), [sigma_m / PX, sigma_m / 0.05])
    if f.shape != (H, W):
        f = np.asarray(Image.fromarray(f).resize((W, H), Image.BICUBIC))
    return (f - f.mean()) / f.std()


def dist_polyline(points, closed=False):
    """Distance in metres from every pixel to a polyline given in (s, c)."""
    d = np.full((H, W), np.inf, np.float32)
    pts = list(points) + ([points[0]] if closed else [])
    for (sa, ca), (sb, cb) in zip(pts[:-1], pts[1:]):
        vs, vc = sb - sa, cb - ca
        t = np.clip(((S - sa) * vs + (C - ca) * vc) / (vs * vs + vc * vc), 0, 1)
        d = np.minimum(d, np.hypot(S - (sa + t * vs), C - (ca + t * vc)))
    return d


def inside(ring):
    """Even-odd test for a ring given in (s, c)."""
    m = np.zeros((H, W), bool)
    for (sa, ca), (sb, cb) in zip(ring, ring[1:] + ring[:1]):
        cross = ((sa > S) != (sb > S)) & (C < (cb - ca) * (S - sa) / (sb - sa + 1e-9) + ca)
        m ^= cross
    return m


def soft(x):
    return np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))


def ruts(d_centre, gauge=1.9, width=0.38):
    """Two wheel ruts either side of a path, from the distance to its centre line."""
    return np.exp(-((d_centre - gauge / 2) / (width / 2)) ** 2)


def mix(colour, other, k):
    return colour * (1 - k[..., None]) + other * k[..., None]


site_edge = dist_polyline(SITE, closed=True)
site = inside(SITE)
signed = np.where(site, site_edge, -site_edge) + 1.2 * noise(4.0) + 0.5 * noise(1.0)      # ragged edge
alpha = soft((signed - 0.5) / 3.0)

# Base: graded earth, paler where freshly graded in the south, darker and more worked in the north.
worked = soft((S - 640) / 90)
tone = 0.050 * noise(22.0) + 0.045 * noise(7.0) + 0.035 * noise(2.2) + 0.030 * noise(0.6) + 0.030 * noise(0.15)
colour = EARTH * (1.04 - 0.09 * worked + tone)[..., None]

# Grading passes: the blade leaves parallel bands about 3 m apart. South of s = 610 they sweep in arcs
# round a point north-east of the site's south end; north of it they run along the site.
radius = np.hypot(S - 660, C + 5) + 1.2 * noise(9.0)
along = C + 1.5 * noise(14.0)
arcs = np.sin(2 * np.pi * radius / 3.1)
straight = np.sin(2 * np.pi * along / 3.4)
south = soft((625 - S) / 30)
passes = arcs * south + straight * (1 - south) * 0.6
colour *= (1 + 0.022 * passes * (0.6 + 0.4 * np.clip(noise(6.0), -1, 1)))[..., None]

# Stripped topsoil strip along the west side, and the skirts of the soil mounds.
top_d = dist_polyline(TOPSOIL_STRIP, closed=True)
top = soft((np.where(inside(TOPSOIL_STRIP), top_d, -top_d) + 1.0 * noise(3.0) + 1.0) / 2.5)
for ms, mc, mr in SOIL_MOUNDS:
    top = np.maximum(top, soft((mr * (1 + 0.25 * noise(2.5)) - np.hypot(S - ms, C - mc)) / 2.5 + 0.2))
clods = 1 + 0.10 * noise(0.35) + 0.07 * noise(0.09)
colour = mix(colour, TOPSOIL * clods[..., None], top * 0.92)

# Haul lane and turning loop: compacted, damp, darker, with wheel ruts.
lane_d = np.minimum(dist_polyline(HAUL_LANE) + 0.8 * noise(5.0), dist_polyline(HAUL_LOOP) + 0.6 * noise(4.0))
lane = soft((4.2 - lane_d) / 2.2)
colour = mix(colour, DAMP * (1 + 0.06 * noise(0.8))[..., None], lane * 0.62)
colour *= (1 - 0.10 * ruts(lane_d) * lane)[..., None]

# Other wheel tracks: long wandering runs across the graded ground and circles round the structure.
tracks = np.zeros((H, W), np.float32)
for _ in range(16):
    a = np.array([rng.uniform(535, 765), rng.uniform(-112, -34)])
    heading = rng.uniform(0, 2 * np.pi) if a[0] < 610 else rng.normal(0, 0.35) + rng.choice([0, np.pi])
    pts = [tuple(a)]
    for _step in range(rng.integers(4, 9)):
        heading += rng.normal(0, 0.28)
        a = a + 18 * np.array([math.cos(heading), math.sin(heading)])
        pts.append(tuple(a))
    tracks = np.maximum(tracks, ruts(dist_polyline(pts)) * rng.uniform(0.45, 1.0))
ring_r = np.hypot(S - TURN_CENTRE[0], C - TURN_CENTRE[1])
for r in (6.5, 9.0, 12.5):
    tracks = np.maximum(tracks, ruts(np.abs(ring_r - r) + 0.3 * noise(3.0)) * 0.8)
colour *= (1 - 0.075 * tracks * (1 - top))[..., None]
colour *= (1 + 0.035 * np.exp(-((np.abs(ring_r - 9.0) - 4.5) / 1.0) ** 2))[..., None]     # paler dry ring between the circles

# Trench with spoil ridges either side.
tr_d = dist_polyline(TRENCH) + 0.25 * noise(1.5)
colour = mix(colour, np.array([0.20, 0.17, 0.14], np.float32), soft((1.3 - tr_d) / 0.5) * 0.9)
spoil = np.exp(-((tr_d - 3.0) / 1.3) ** 2)
colour = mix(colour, DAMP * (1 + 0.12 * noise(0.3))[..., None], spoil * 0.7)

# Gravel spread round the stockpiles and the compacted laydown pad at the north end.
for gs, gc, gr in GRAVEL_PILES:
    k = soft((gr * (1 + 0.2 * noise(2.0)) - np.hypot(S - gs, C - gc)) / 3.0 + 0.15)
    colour = mix(colour, GRAVEL * (1 + 0.09 * noise(0.12) + 0.05 * noise(0.5))[..., None], k * 0.85)
ls, lc, lhalf, lwide = LAYDOWN
pad = soft((lhalf - np.abs(C - lc)) / 3.0) * soft((lwide - np.abs(S - ls) + 0.8 * noise(3.0)) / 2.0)
colour = mix(colour, (EARTH * 1.10 + GRAVEL * 0.0), pad * 0.5)

# Stones and fine grain everywhere.
stones = np.clip((noise(0.07) - 2.3) / 0.7, 0, 1)
colour = mix(colour, np.array([0.74, 0.72, 0.68], np.float32), stones * 0.35 * (1 - top))
rgba = np.dstack([np.clip(colour, 0, 1), alpha[..., None] if alpha.ndim == 2 else alpha])
image = Image.fromarray(np.uint8(np.rint(rgba * 255)), "RGBA")
texture = project / "ModelLib" / "texture"
image.save(texture / f"{NAME}.png")          # the picture itself; --mesh-only is not offered: 2 minutes
(texture / f"{NAME}.png.xml").write_text("<?xml version='1.0' encoding='utf-8'?>\n<BitmapConfiguration>\n  <BitmapSlot>MTL_BITMAP_DECAL0</BitmapSlot>\n</BitmapConfiguration>\n", newline="\n")
if "--preview" in sys.argv:
    bg = Image.new("RGB", (W, H), (96, 104, 74))
    bg.paste(image, (0, 0), image)
    bg.resize((W // 4, H // 4), Image.LANCZOS).save(here / "site-decal-preview.jpg", quality=90)


def guid(name):
    return "{" + str(uuid.uuid5(NS, name)).upper() + "}"


def to_east_north(sv, cv):
    return sv * math.sin(COURSE) + cv * math.cos(COURSE), sv * math.cos(COURSE) - cv * math.sin(COURSE)


# Mesh: a lattice in the runway frame, 10 m cells, local axes as in the project's road ribbon meshes (x east,
# z south, placed with heading 180, checked there to 1 mm). UV (0, 0) is the picture's top-left corner.
anchor_s, anchor_c = (S0 + S1) / 2, (C0 + C1) / 2
ae, an = to_east_north(anchor_s, anchor_c)
rows, cols = int(round((S1 - S0) / 10)) + 1, int(round((C1 - C0) / 10)) + 1
xyz, uv = [], []
for sv in np.linspace(S1, S0, rows):
    for cv in np.linspace(C0, C1, cols):
        e, n = to_east_north(sv, cv)
        xyz.append((e - ae, 0.0, -(n - an)))
        uv.append(((cv - C0) / (C1 - C0), (S1 - sv) / (S1 - S0)))
xyz, uv = np.array(xyz, np.float32), np.array(uv, np.float32)
tris = []
for r in range(rows - 1):
    for k in range(cols - 1):
        i = r * cols + k
        tris += [(i, i + cols, i + 1), (i + 1, i + cols, i + cols + 1)]
tris = np.array(tris)
up = np.cross(xyz[tris[:, 1]] - xyz[tris[:, 0]], xyz[tris[:, 2]] - xyz[tris[:, 0]])[:, 1]
if up.min() < 0:
    tris = tris[:, ::-1]
binary, views, accessors = bytearray(), [], []
for data, kind, dt, component, target in ((xyz, "VEC3", "<f4", 5126, 34962), (np.tile([0, 1, 0], (len(xyz), 1)), "VEC3", "<f4", 5126, 34962),
                                          (uv, "VEC2", "<f4", 5126, 34962), (tris.reshape(-1, 1), "SCALAR", "<u2", 5123, 34963)):
    arr = np.asarray(data, dtype=dt)
    payload = arr.tobytes()
    views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(payload), target=target))
    accessors.append(dict(bufferView=len(views) - 1, componentType=component, count=len(arr), type=kind, min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist()))
    binary.extend(payload)
    binary.extend(b"\0" * (-len(binary) % 4))
# Close-range detail. The picture is 5 to 6 cm per pixel, which is soft from eye level. A larger picture would cost four times the memory for each halving; instead a small
# tiling grain texture is laid over it as the material's detail map (ASOBO_material_detail_map, as on the
# farm buildings: 0.5 leaves the colour alone). It repeats DETAIL_REPEAT times across the picture, so one
# repeat covers 4.3 m by 11 m of ground at about 4 mm by 11 mm per pixel; the grain is generated stretched
# the other way so that it comes out round on the ground.
DETAIL, DETAIL_REPEAT, DN = "kmvl-site-grain-detail" + (f"-{REV}" if REV else ""), 24, 1024
drng = np.random.default_rng(77)
du, dv = (C1 - C0) / DETAIL_REPEAT / DN, (S1 - S0) / DETAIL_REPEAT / DN          # metres per detail pixel


def grain(size_m):
    f = gaussian_filter(drng.normal(size=(DN, DN)).astype(np.float32), [size_m / dv, size_m / du], mode="wrap")
    return f / f.std()


fine = 0.050 * grain(0.30) + 0.060 * grain(0.10) + 0.070 * grain(0.035) + 0.060 * grain(0.012)
pebbles = np.clip((grain(0.02) - 1.9) / 0.6, 0, 1)
pits = np.clip((grain(0.03) - 1.8) / 0.7, 0, 1)
# A third of the first strength: at full strength the grain turned the whole site dark and blotchy and hid
# the lane and the gravel. The mean is held at exactly 0.5.
d = 0.32 * (fine + 0.16 * pebbles - 0.14 * pits)
# Neutral is 0.735 in the file, not 0.5: with the mean at 0.5 the whole site rendered about half as bright, which is what a blend of base x detail x 2 in linear
# light gives for an sRGB value of 0.5 (0.21 linear). 0.735 sRGB is 0.5 linear.
d = np.clip(0.735 + d - d.mean(), 0, 1)
Image.fromarray(np.uint8(np.dstack([d, d * 0.992, d * 0.975]) * 255)).save(texture / f"{DETAIL}.png")
(texture / f"{DETAIL}.png.xml").write_text("<BitmapConfiguration><BitmapSlot>MTL_BITMAP_ADD_DECAL0</BitmapSlot></BitmapConfiguration>\n", encoding="utf-8", newline="\n")
gltf = dict(asset=dict(version="2.0", generator="KMVL make_site.py"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
            extensionsUsed=["ASOBO_material_detail_map"],
            materials=[dict(name="KMVL construction site ground", alphaMode="BLEND", doubleSided=True,
                            pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0, roughnessFactor=0.95),
                            extensions=dict(ASOBO_material_detail_map=dict(UVScale=DETAIL_REPEAT, detailColorTexture=dict(index=1))))],
            meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3, material=0)])],
            images=[dict(uri=f"{NAME}.png"), dict(uri=f"{DETAIL}.png")], textures=[dict(source=0, sampler=0), dict(source=1, sampler=1)],
            samplers=[dict(wrapS=33071, wrapT=33071), dict(wrapS=10497, wrapT=10497)],
            buffers=[dict(uri=f"{NAME}.bin", byteLength=len(binary))], bufferViews=views, accessors=accessors)
model = project / "ModelLib" / NAME
model.mkdir(parents=True, exist_ok=True)
(model / f"{NAME}.bin").write_bytes(binary)
(model / f"{NAME}.gltf").write_text(json.dumps(gltf, indent=2) + "\n", encoding="utf-8", newline="\n")
(model / f"{NAME}.xml").write_text(f"<?xml version='1.0' encoding='UTF-8'?>\n<ModelInfo version=\"1.1\" guid=\"{guid(NAME)}\">\n  <LODS>\n    <LOD ModelFile=\"{NAME}.gltf\"/>\n  </LODS>\n</ModelInfo>\n", newline="\n")
lat, lon = LAT0 + an / M_LAT, LON0 + ae / M_LON
# The mesh belongs to the airport: written as its own scenery file it compiled but did not draw over the
# airport's aprons; the project's other projected meshes over airport
# pavement are children of <Airport> in KMVL.xml. The block between the two markers is replaced on each run.
BEGIN, END = "<!-- site ground: written by tools/make_site.py -->", "<!-- end of site ground -->"
block = (f"  {BEGIN}\n"
         "  <ProjectedMesh displayName=\"KMVL construction site ground 2026-05-21\" drawOrder=\"MARKING\" priority=\"2\" surface=\"DIRT\" groundMerging=\"FALSE\">"
         f"<SceneryObject lat=\"{lat:.10f}\" lon=\"{lon:.10f}\" heading=\"180\" alt=\"0\" altitudeIsAgl=\"TRUE\" pitch=\"0\" bank=\"0\" imageComplexity=\"NORMAL\" "
         f"snapToGround=\"TRUE\" snapToNormal=\"FALSE\" instanceId=\"{guid(NAME + '/placed')}\">"
         f"<LibraryObject name=\"{guid(NAME)}\" scale=\"1\"/></SceneryObject></ProjectedMesh>\n  {END}\n")
airport = project / "Scenery" / "airport-kmvl-morrisville" / "scenery" / "KMVL.xml"
text = airport.read_bytes().decode("utf-8")
if BEGIN in text:
    start = text.rindex("\n", 0, text.index(BEGIN)) + 1
    text = text[:start] + block + text[text.index(END) + len(END):].lstrip("\r\n")
else:
    at = text.index("</Airport>")
    text = text[:at] + "\n" + block + text[at:]
airport.write_bytes(text.encode("utf-8"))
print(f"{NAME}: texture {W} x {H}, mesh {len(xyz)} vertices {len(tris)} triangles, placed at {lat:.7f}, {lon:.7f}")
