# KMVL Morrisville-Stowe for Microsoft Flight Simulator 2024

Scenery for Morrisville-Stowe State Airport (KMVL), Vermont, for Microsoft Flight Simulator 2024. Work in
progress.

Current version: **0.5.1** (see `CHANGELOG.md`). Versions follow semantic versioning; the version of an
installed copy is the `package_version` in its `manifest.json`.

## Working on this scenery: guide for people and agents

The airport is mostly **plain text**: the runway, taxiways, aprons, paint, taxi graph, placements, exclusions
and terrain are XML, and the generated parts come from short Python scripts and small data files. Each
building is its own model folder.

**People**

- Pick a part in `CLAIMS.md` (a building, the construction site, the road) and claim it before starting, so
  two people do not model the same thing. A building can be yours from start to finish, in any tool that
  writes glTF for the simulator.
- The airport ground and taxi graph stay with one maintainer, because the airport element is one large file.
  Report problems with it as an issue: what is wrong, where, what it should be, and the photograph or
  measurement that shows it.
- Photographs, measurements and testing in the simulator help most; the wish list is in `CONTRIBUTING.md`.
- **Never save from the simulator's Scenery Editor**: it rewrites the hand-written airport XML from what the
  editor understood and drops what it does not know. Edit the XML or the generator data instead.

**Agents**

- Read `AGENTS.md` first: what is source and what is generated, the build, what to verify before reporting.
- Change generated parts through `tools/` and rebuild; never edit a generated file or a generator's marked
  block in the XML by hand. A build that completes is not a finished change: check it in the simulator.
- Methods for this kind of work: https://github.com/thereprocase/msfs-agent-skills

**Everyone**

- Contribute only material you made or have the right to share; no third-party imagery, photographs or
  drawings, and nothing that identifies a private person.
- Versions follow semantic versioning (`VERSION`, `CHANGELOG.md`); contributions are accepted under
  CC BY-NC-SA 4.0.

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

## What is here

Hand-written files and generator inputs are in version control; files the generators write are not.

| In the repository | Generated, not in the repository |
|---|---|
| `project/`: project and package definitions, all scenery XML, the hand-made and Blender-made models | Ground material textures and materials (`MaterialLib`) |
| `tools/*.py`: generators, build, manifest, checks; `tools/airfield-patches.json`, `tools/data/` | The six replacement aerial tiles (`CGL/aerial_images`) |
| `build-manifest.json`: every generated file with size, checksum, triangles or pixel size | Construction-site models and textures, base building textures, thumbnail |
| `CLAIMS.md`, `AGENTS.md`, `CONTRIBUTING.md`, `VERSION`, `CHANGELOG.md`, `requirements.txt` | The built package (`project/Packages`) |

The exact list of generated files is in `.gitignore` and `build-manifest.json`. A change to a generator shows
in `build-manifest.json` as the outputs it altered.

Generators in `tools/`:

- `make_base_textures.py`: base textures of the airport buildings and the taxiway, and the thumbnail.
- `make_aerial_patches.py`: six small replacement aerial tiles of generated grass over prints of the PAPI
  units and a fence line, from alpha masks and colour statistics under `tools/data/`.
- `make_surfaces.py --textures`: ground materials and the grass patches of the airfield. Its farm-yard
  polygon step needs a ground classification grid that is not included; without it that step is skipped
  and the polygons in `project/` are left as they are.
- `make_site.py`, `make_site_mounds.py`, `make_site_terraform.py`, `site_layout.py`: the construction site
  (ground picture, heaps, terrain).
- `farm_buildings.py`: the farm buildings, for Blender 5.1. Not part of the build: its export is not byte-stable,
  so the farm models are tracked as they are.

The other models were made by hand in Blender and are included as exported glTF only.

## Build

- `python tools/build.py` runs the generators, checks the outputs against `build-manifest.json` and runs
  `tools/check.py`; after changing a generator use `python tools/build.py --update-manifest` and commit the
  new manifest with the change (Python 3.12; versions in `requirements.txt`). The generators are
  deterministic, so a build on a clean checkout reproduces the published files and the check passes.
- Then open `project/KMVL.xml` in the simulator's Project Editor (DevMode) and choose Build All, or build it
  with `fspackagetool.exe`.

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
