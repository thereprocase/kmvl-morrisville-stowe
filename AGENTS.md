# Notes for coding agents

This repository holds the Microsoft Flight Simulator 2024 scenery of Morrisville-Stowe State Airport (KMVL).

## What is source and what is generated

- Source, edit these: the scenery XML under `project/PackageSources/Scenery/` (the airport element in
  `KMVL.xml`, placements, exclusions, terrain), the model folders that are tracked, `tools/*.py` and their
  input data (`tools/airfield-patches.json`, `tools/data/`).
- Generated, do not edit by hand: the files listed under "generated files" in `.gitignore`. `tools/build.py`
  writes them; `build-manifest.json` records them.
- Marked blocks inside `KMVL.xml` and `KMVL-placements.xml` (between `<!-- ... written by tools/... -->` and its
  end marker) belong to the named generator. Change the generator or its data, not the block.

## Build

- `python tools/build.py` (versions in `requirements.txt`) must pass, including its manifest check. After changing
  a generator, run `python tools/build.py --update-manifest` and commit the new manifest with the change.
- After a rebuild, commit the changed `build-manifest.json` together with the change that caused it.
- `tools/farm_buildings.py` runs in Blender 5.1 and is not part of the build; its output is tracked.
- The simulator step is manual: open `project/KMVL.xml` in the Project Editor (DevMode) and choose Build All.
  Never use Save in the Scenery Editor on this project: it rewrites the hand-written airport XML from what
  the editor understood and drops elements it does not know.

## Before reporting a change as done

1. `tools/check.py` passes.
2. A capture from the simulator, or a render, shows the change against the evidence for it.
3. Say whether the change was checked in the simulator and at which version; a clean build is not that check.
4. Anything not backed by a photograph, drawing, measurement or published data is marked ASSUMED.
5. The part you worked on is claimed in `CLAIMS.md`.

## Never commit

- Imagery, photographs or drawings from third parties, or textures made from their pixels.
- Names, contact details, local paths, machine names or session links. Strip image metadata.
- Simulator build output (`project/Packages`, `_PackageInt`, `PackagesMetadata`).

## Conventions

- One change per pull request, Conventional Commits, technical-record wording.
- Bump `VERSION` (and the package definition version) and add a `CHANGELOG.md` entry with every published change.
- Licence: CC BY-NC-SA 4.0.
- Methods for this kind of work: https://github.com/thereprocase/msfs-agent-skills
