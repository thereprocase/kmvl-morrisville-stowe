"""Where things are on the taxiway construction site, state of 21 May 2026.

Read from the State's imagery of that date warped onto the simulator's image. Runway frame: s metres north of the runway 01 start,
c metres right of the centreline. Shared by make_site.py (ground picture) and
make_site_mounds.py and make_site_terraform.py (relief), so that a pile's colour and its height are in the same place.
Project decision D-011.
"""
import math

LAT0, LON0, COURSE = 44.52928213, -72.61379033, math.radians(358.377)
M_LAT, M_LON = 111132.0, 111320.0 * math.cos(math.radians(44.535))

SITE = [(772, -118), (772, -28), (700, -27.5), (620, -27.5), (548, -28), (535, -36), (526, -48), (521, -62), (524, -78), (533, -92),
        (548, -102), (570, -108), (590, -119), (640, -120.5), (690, -120), (730, -118)]
HAUL_LANE = [(768, -78), (745, -72), (722, -57), (695, -48), (655, -45), (618, -46)]      # dark compacted lane down the east side
HAUL_LOOP = [(742, -84), (728, -92), (715, -86), (722, -74), (738, -74), (742, -84)]      # turning loop at the north end
TRENCH = [(706, -62), (668, -62.5)]
# s, c, radius of the gravel spread on the ground; the pile itself stands on the inner two thirds
GRAVEL_PILES = [(715, -36, 8.0), (690, -40, 7.0), (642, -38, 6.5)]
SOIL_MOUNDS = [(685, -108, 7.0), (700, -95, 6.0), (745, -100, 5.0)]
TOPSOIL_STRIP = [(662, -118), (662, -103), (640, -101), (600, -100), (589, -104), (591, -117)]
LAYDOWN = (766, -52, 26.0, 6.0)             # pipe and structure laydown: s, c, half length along c, half width along s
TURN_CENTRE = (624, -60)                    # structure with circular wheel marks round it


def to_east_north(s, c):
    return s * math.sin(COURSE) + c * math.cos(COURSE), s * math.cos(COURSE) - c * math.sin(COURSE)


def to_lat_lon(s, c):
    e, n = to_east_north(s, c)
    return LAT0 + n / M_LAT, LON0 + e / M_LON


def to_frame(lat, lon):
    e, n = (lon - LON0) * M_LON, (lat - LAT0) * M_LAT
    return e * math.sin(COURSE) + n * math.cos(COURSE), e * math.cos(COURSE) - n * math.sin(COURSE)
