"""Relief for the taxiway construction site from the SDK's terraforming polygons.

  python -X utf8 tools/make_site_terraform.py [--test]
  python -X utf8 tools/make_site_terraform.py --remove

Each stockpile, mound and the trench is one flattening Polygon (SDK, Scenery XML Properties > Polygon:
FlattenMode, FlattenFalloff) set above or below the ground; the falloff makes the sloped sides. They are
written to their own scenery file, KMVL-site-terraform.xml. The base heightmap file is not touched: a
change to it makes the live Project Editor unresponsive for three to four minutes (seen three times on
2026-12-14), and a second heightmap rectangle over it never drew.
--remove empties the file, which puts the ground back (Project decision D-011). --test writes two piles only,
one with FlattenMode 0 and one with 1, because the SDK page states the values the opposite way round from
every other switch on the page.
"""
import math
import re
import sys
import uuid
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_layout as L          # noqa: E402

scenery = Path(__file__).resolve().parents[1] / "project" / "PackageSources" / "Scenery" / "airport-kmvl-morrisville" / "scenery"
out = scenery / "KMVL-site-terraform.xml"
NS = uuid.UUID("6f1d3f0a-3c55-5e0a-9a51-2f4c1b0e7d11")
DATUM = 29.2          # project heightmap (ellipsoidal) to simulator altitude, measured by stereo from simulator captures at this site
EMPTY = "<?xml version='1.0' encoding='UTF-8'?>\n<FSData version=\"9.0\">\n  </FSData>\n"
if "--remove" in sys.argv:
    out.write_text(EMPTY, encoding="utf-8", newline="\n")
    print("site terraforming removed")
    sys.exit()

text = (scenery / "KMVL-heightmap.xml").read_text(encoding="utf-8")
rect = dict(re.findall(r'(\w+)="([^"]*)"', re.search(r"<Rectangle[^>]*>", text).group(0)))
m = re.search(r'<Heightmap width="(\d+)" data="([^"]*)"', text)
DEM = np.array(m.group(2).split(), np.float64).reshape(-1, int(m.group(1)))


def ground(s, c):
    lat, lon = L.to_lat_lon(s, c)
    r = (float(rect["latitude"]) - lat) / (float(rect["latitude"]) - float(rect["latitude2"])) * (DEM.shape[0] - 1)
    k = ((lon - float(rect["longitude"])) * L.M_LON + float(rect["width"]) / 2) / float(rect["width"]) * (DEM.shape[1] - 1)
    return float(map_coordinates(DEM, [[r], [k]], order=1)[0]) + DATUM


def polygon(name, ring, altitude, falloff, mode=1):
    rows = [f'  <Polygon displayName="{name}" altitude="{altitude:.2f}">',
            f'    <Attribute name="UniqueGUID" guid="{{359C73E8-06BE-4FB2-ABCB-EC942F7761D0}}" type="GUID" value="{{{str(uuid.uuid5(NS, name)).upper()}}}"/>',
            f'    <Attribute name="FlattenMode" guid="{{065e9d4d-6984-4d2a-91fd-3c33c4f53b22}}" type="UINT8" value="{mode}"/>',
            f'    <Attribute name="FlattenFalloff" guid="{{5548fdb5-2267-4328-8e6f-fd0a45adec8f}}" type="FLOAT32" value="{falloff:.2f}"/>']
    for s, c in ring:
        lat, lon = L.to_lat_lon(s, c)
        rows.append(f'    <Vertex lat="{lat:.9f}" lon="{lon:.9f}"/>')
    return rows + ["  </Polygon>"]


def disc(s, c, r, n=10):
    return [(s + r * math.cos(2 * math.pi * k / n), c + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


rows = ["<?xml version='1.0' encoding='UTF-8'?>", '<FSData version="9.0">']
if "--test" in sys.argv:
    # Two on the site (under the earth apron) and two on plain grass east of the runway, to tell whether
    # an apron above a terraformer stops it from showing. Large on purpose: 6 m plateau, 5 m high.
    for k, (ps, pc) in enumerate(((715, -36), (690, -40), (700, 70), (660, 70))):
        rows += polygon(f"KMVL site test pile {k} FlattenMode {k % 2}", disc(ps, pc, 6.0), ground(ps, pc) + 5.0, 6.0, k % 2)
else:
    mode = int(next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--mode"), 1))
    # A stockpile tipped by a loader is a rounded, lopsided heap, longer one way than the other, not a cone.
    # Each heap has a broad irregular top that the terrain mesh
    # can hold (2.6 m radius or more).
    rng = np.random.default_rng(20260521)

    def blob(s0, c0, ra, rb, turn, n=12, wobble=0.14):
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n
            r = 1 + wobble * rng.normal()
            x, y = ra * r * math.cos(a), rb * r * math.sin(a)
            pts.append((s0 + x * math.cos(turn) - y * math.sin(turn), c0 + x * math.sin(turn) + y * math.cos(turn)))
        return pts

    def heap(name, s0, c0, spread, height, slope_deg):
        # One polygon per heap. Two overlapping polygons (a shoulder with a crown on it) drew nothing at
        # all, so the rounding comes from a broad lopsided top that the
        # terrain mesh softens, not from stacking.
        turn = rng.uniform(0, math.pi)
        # A top narrower than about 4 m still came to a point from across the site (relief-a4.jpg).
        top = blob(s0, c0, max(4.6, spread * 0.60), max(3.8, spread * 0.46), turn, 12, 0.10)
        return polygon(name, top, ground(s0, c0) + height, height / math.tan(math.radians(slope_deg)), mode)

    # Heaps are 3D models now (make_site_mounds.py): every terrain heap came out as a pointed cone.
    # Under each one the ground swells by 0.35 m over a wide, soft skirt, so the model's foot sits on a rise
    # and not on a flat plane. Low enough that the point the mesh makes stays inside the model.
    rng = np.random.default_rng(20260521)
    for kind, items in (("gravel", L.GRAVEL_PILES), ("soil", L.SOIL_MOUNDS)):
        for i, (hs, hc, spread) in enumerate(items, 1):
            top = [(hs + spread * 0.55 * math.cos(a_) * (1 + 0.12 * rng.normal()), hc + spread * 0.45 * math.sin(a_) * (1 + 0.12 * rng.normal()))
                   for a_ in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
            rows += polygon(f"KMVL site {kind} heap {i} swell", top, ground(hs, hc) + 0.35, spread * 0.9, mode)
    (sa, ca), (sb, cb) = L.TRENCH
    rows += polygon("KMVL site trench", [(sa, ca - 1.5), (sa, ca + 1.5), (sb, cb + 1.5), (sb, cb - 1.5)], ground((sa + sb) / 2, ca) - 1.5, 1.2, mode)
rows.append("</FSData>")
out.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
print(f"wrote {sum(r.startswith('  <Polygon') for r in rows)} terraforming polygons to {out.name}")
