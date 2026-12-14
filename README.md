# KMVL Morrisville-Stowe for Microsoft Flight Simulator 2024

Scenery for Morrisville-Stowe State Airport (KMVL), Vermont, for Microsoft Flight Simulator 2024. Work in
progress.

Current version: **0.5.0** (see `CHANGELOG.md`). Versions follow semantic versioning; the version of an
installed copy is the `package_version` in its `manifest.json`.

![In the simulator 1](docs/in-sim-1.jpg)

| | |
|---|---|
| ![In the simulator 2](docs/in-sim-2.jpg) | ![In the simulator 3](docs/in-sim-3.jpg) |

![In the simulator 4](docs/in-sim-4.jpg)

## What is modelled

- Runway, taxiway, aprons, paint and the taxi graph, placed by hand.
- The airport buildings.
- A farm yard and the roadside next to the airport.
- Ground patches over the simulator's own aerial image, where that image shows objects or pavement that are
  no longer there.
- The taxiway-extension area as the construction site it was in State imagery of 21 May 2026. It will be
  brought up to date when newer imagery is published.

## Install

Download the package from the latest release, unzip it and put the `reproscenes-airport-kmvl-morrisville`
folder in the Community folder.

To build it yourself: open `project/KMVL.xml` in the simulator's Project Editor (DevMode) and choose Build
All, or build it with `fspackagetool.exe`.

## What is here

- `project/`: the simulator project. `PackageSources` holds the airport and scenery XML, the models, the
  ground materials and their textures.
- `tools/`: the scripts that generate part of the project.
  - `make_base_textures.py`: base textures of the airport buildings and the taxiway, and the thumbnail.
  - `make_aerial_patches.py`: six small replacement aerial tiles of generated grass over prints of the PAPI
    units and a fence line, from alpha masks and colour statistics under `tools/data/`.
  - `make_surfaces.py --textures`: ground materials and the grass patches of the airfield (`--textures`
    regenerates the texture masters, which are not stored). Its farm-yard polygon step
    needs a ground classification grid that is not included; without it that step is skipped and the
    polygons in `project/` are left as they are.
  - `make_site.py`, `make_site_mounds.py`, `make_site_terraform.py`, `site_layout.py`: the construction site
    (ground picture, heaps, terrain).
  - `farm_buildings.py`: the farm buildings, for Blender.
  The other models were made by hand in Blender and are included as exported glTF only.

## Known issues

See `CHANGELOG.md` for the list that applies to the current version.

## Data credits

- Runway data: Federal Aviation Administration.
- Elevation and building heights: measured from State of Vermont lidar.
- Positions of pavement, paint, buildings and roads: read from State of Vermont orthoimagery and from the
  State transportation agency's road data.

No third-party imagery pixels are included: every texture and aerial tile is generated from numbers or
painted by script. Where a generated surface has to match the simulator's image beside it, only colour
statistics (mean, spread, grain size) were measured from imagery.

## Licence

Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0); see `LICENSE`.
You may share and adapt this work for non-commercial purposes, provided you credit "Repro (thereprocase)",
link to this repository, say what you changed, and release your version under the same licence.

Author: Repro (thereprocase)
