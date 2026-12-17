# KMVL Morrisville-Stowe for Microsoft Flight Simulator 2024

Scenery for Morrisville-Stowe State Airport (KMVL), Vermont, for Microsoft Flight Simulator 2024. Work in
progress.

Current version: **0.6.0** (see `CHANGELOG.md`). Versions follow semantic versioning; the version of an
installed copy is the `package_version` in its `manifest.json`.

## Working on this scenery: guide for people and agents

The airport is mostly **plain text**: the runway, taxiways, aprons, paint, taxi graph, placements, exclusions
and terrain are XML. Each building is its own model folder.

**People**

- Pick a part in `CLAIMS.md` (a building, the fence, the road) and claim it before starting, so
  two people do not model the same thing. A building can be yours from start to finish, in any tool that
  writes glTF for the simulator.
- The airport ground and taxi graph stay with one maintainer, because the airport element is one large file.
  Report problems with it as an issue: what is wrong, where, what it should be, and the photograph or
  measurement that shows it.
- Photographs, measurements and testing in the simulator help most; the wish list is in `CONTRIBUTING.md`.
- **Never save from the simulator's Scenery Editor**: it rewrites the hand-written airport XML from what the
  editor understood and drops what it does not know. Edit the XML instead.

**Agents**

- Read `AGENTS.md` first: what is here, the build, what to verify before reporting. A build that completes is
  not a finished change: check it in the simulator.
- Methods for this kind of work: https://github.com/thereprocase/msfs-agent-skills

**Everyone**

- Contribute only material you made or have the right to share, and nothing that identifies a private person.
- Versions follow semantic versioning (`VERSION`, `CHANGELOG.md`); contributions are accepted under
  CC BY-NC-SA 4.0.

## Screenshots

![Short final for Runway 19](docs/in-sim-1.jpg)

Short final for Runway 19

| | |
|---|---|
| ![The airport from the southeast](docs/in-sim-2.jpg)<br>The airport from the southeast | ![Parked on the main apron](docs/in-sim-3.jpg)<br>Parked on the main apron |
| ![Solar farm along VT-100](docs/in-sim-4.jpg)<br>Solar farm along VT-100 | ![Runway 19 markings at sunset](docs/in-sim-5.jpg)<br>Runway 19 markings at sunset |
| ![Vehicle lot and terminal](docs/in-sim-6.jpg)<br>Vehicle lot and terminal | ![Taxiway A and the grass islands](docs/in-sim-7.jpg)<br>Taxiway A and the grass islands |
| ![Fuel island](docs/in-sim-8.jpg)<br>Fuel island | ![Wrapped bales and the farm](docs/in-sim-9.jpg)<br>Wrapped bales and the farm |
| ![Roadside shops on VT-100](docs/in-sim-10.jpg)<br>Roadside shops on VT-100 | ![The MVL letters beside the runway](docs/in-sim-11.jpg)<br>The MVL letters beside the runway |
| ![The apron in December](docs/in-sim-12.jpg)<br>The apron in December | |

## What is modelled

- Runway 01/19 with its own numbers, threshold bars, stripes, arrows and centreline dashes, and the south
  turnaround.
- Taxiway A extended to the midfield entrance A2, the main and south aprons, ten parking positions and the
  taxi graph, following the Vermont airport layout plan and the FAA airport diagram.
- The airport buildings with metal siding and roof seams, an open hangar, a marked vehicle lot, frontage
  fence, gate and shrubs.
- Rotating beacon, segmented wind circle and wind cone, fuel island, Runway 19 PAPI.
- The farm yard, roadside buildings, solar farm and rows of wrapped bales along VT-100.
- Ground patches over the simulator's own aerial image, where that image shows objects or pavement that are
  no longer there.

## Install

1. Close the simulator.
2. Move any older KMVL scenery out of your Community folders.
3. Download `reproscenes-airport-kmvl-morrisville-0.6.0.zip` from the
   [releases page](https://github.com/thereprocase/kmvl-morrisville-stowe/releases).
4. Open `Community2024` inside the zip and copy the `reproscenes-airport-kmvl-morrisville` folder into your
   own `Community2024` folder. Start the simulator.

`TEST-NOTES.txt` in the zip lists what to test first and what is already known.

## What is here

| Path | Contents |
|---|---|
| `project/` | The complete scenery project this version was built from: definitions, scenery XML, models (glTF), materials, textures and aerial tiles |
| `tools/check.py` | Checks for private details, broken files, missing model files and version numbers |
| `archive/tools-0.5.1/` | The generators of version 0.5.1, for reference. They do not produce the current files |
| `CLAIMS.md`, `AGENTS.md`, `CONTRIBUTING.md`, `VERSION`, `CHANGELOG.md` | Guides and version record |

Since 0.6.0 the textures and generated models are in the repository, so the project builds from a clone
without running any script. The scripts that made the new parts are not published yet. Comments in the XML may
name scripts, drawings or decision numbers (such as D-016) that are not in this repository.

## Build

Open `project/KMVL.xml` in the simulator's Project Editor (DevMode) and choose Build All, or build it with
`fspackagetool.exe`. Run `python tools/check.py` before sending a change.

## Known issues

See `CHANGELOG.md` for the list that applies to the current version.

## Data credits

- Runway data: Federal Aviation Administration.
- Elevation and building heights: measured from State of Vermont lidar.
- Positions of pavement, paint, buildings and roads: read from State of Vermont orthoimagery and from the
  State transportation agency's road data.

- Aerial repairs and the VT-100 road surface use State of Vermont imagery: Vermont Center for Geographic
  Information, statewide 30 cm orthophotography, 2025 leaf-on and 2024 leaf-off, Public Domain with
  Attribution. Colours were matched and edges blended. https://registry.opendata.aws/vt-opendata/

The other textures are made by script. Where a surface has to match the simulator's image beside it, only
colour statistics were measured from that image.

## Licence

Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0); see `LICENSE`.
You may share and adapt this work for non-commercial purposes, provided you credit "Repro (thereprocase)",
link to this repository, say what you changed, and release your version under the same licence.

Author: Repro (thereprocase)
