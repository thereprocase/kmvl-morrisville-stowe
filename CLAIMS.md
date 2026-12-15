# Claims

One line per part of the scenery that one person or agent can own. Before starting on a part, put your
handle in "Claimed by" and a short state in a pull request, so that two people do not model the same thing.
Release a claim the same way. A part is the files named in "Files"; touch other files only to place your part.

| Part | Files | Claimed by | State |
|---|---|---|---|
| Airport ground and taxi graph (runway, taxiways, aprons, paint, taxi paths, parking) | `KMVL.xml` (airport element) | maintainer | Hand-placed; changes come as issues with evidence |
| Terminal building | `ModelLib/kmvl-term/` | | Base textures only; needs doors, trim, weathering |
| Airport buildings, north side | `ModelLib/kmvl-n-ne/`, `kmvl-n-nw/`, `kmvl-n-wh/`, `kmvl-n-gar/` | | Plain; untextured walls and roofs |
| Airport buildings, centre | `ModelLib/kmvl-c-gray/`, `kmvl-c-large/`, `kmvl-c-small/` | | Plain; untextured walls and roofs |
| Airport buildings, south and west | `ModelLib/kmvl-s-upper/`, `kmvl-wr-low/`, `kmvl-wr-n/`, `kmvl-wr-s/`, `south-hangar/` | | Plain; untextured walls and roofs |
| Apron building | `ModelLib/kmvl-apron/` | | Has an interior; exterior plain |
| Segmented circle and wind cone | `ModelLib/segmented-circle/` | | Done for now |
| Farm yard buildings and vehicles | `ModelLib/kmvl-farm-*`, `tools/farm_buildings.py` | | Textured and weathered |
| Construction site | `tools/make_site*.py`, `tools/site_layout.py` | | First pass: ground picture, heaps, terrain; no pipes, plant or barriers |
| Route 100 road surface | `ModelLib/kmvl-vt100-ribbon-*`, `KMVL-VT100-ribbon.xml` | | Done for now |
| Ground materials and grass patches | `tools/make_surfaces.py`, `tools/airfield-patches.json` | | Done for now |
| Replacement aerial patches | `tools/make_aerial_patches.py`, `tools/data/` | | Not yet checked after a cold start |
