# Notes for coding agents

This repository holds the Microsoft Flight Simulator 2024 scenery of Morrisville-Stowe State Airport (KMVL).

## What is here

- `project/` is the complete project: scenery XML under `PackageSources/Scenery/` (the airport element in
  `KMVL.xml`, placements, exclusions, terrain), models, materials, textures and aerial tiles.
- Many models, textures and XML blocks were written by scripts that are not published yet. Comments may name
  scripts, drawings or decision numbers that are not here. Edit the files in `project/` directly.
- `archive/tools-0.5.1/` holds the generators of version 0.5.1. Do not run them against the current project:
  they write older files over newer ones.

## Build

- Open `project/KMVL.xml` in the Project Editor (DevMode) and choose Build All. Never use Save in the Scenery
  Editor on this project: it rewrites the hand-written airport XML from what the editor understood and drops
  elements it does not know.

## Before reporting a change as done

1. `tools/check.py` passes.
2. A capture from the simulator, or a render, shows the change against the evidence for it.
3. Say whether the change was checked in the simulator and at which version; a clean build is not that check.
4. Anything not backed by a photograph, drawing, measurement or published data is marked ASSUMED.
5. The part you worked on is claimed in `CLAIMS.md`.

## Never commit

- Imagery, photographs or drawings from third parties, or textures made from their pixels. The only exception is
  public-domain State of Vermont imagery, credited in `README.md`.
- Names, contact details, local paths, machine names or session links. Strip image metadata.
- Simulator build output (`project/Packages`, `_PackageInt`, `PackagesMetadata`).

## Conventions

- One change per pull request, Conventional Commits, technical-record wording.
- Bump `VERSION` (and the package definition version) and add a `CHANGELOG.md` entry with every published change.
- Licence: CC BY-NC-SA 4.0.
- Methods for this kind of work: https://github.com/thereprocase/msfs-agent-skills
