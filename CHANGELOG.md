# Changelog

Versions follow [Semantic Versioning](https://semver.org/): MAJOR.MINOR.PATCH. Before 1.0.0 the scenery is
work in progress and any release may change how it looks. The version is in `VERSION`, in the package's
`manifest.json` (`package_version`) and in the name of each release download.

- PATCH: fixes that do not add features (a texture or material fix, a documentation correction).
- MINOR: new or visibly changed content (new objects, ground, paint, lighting).
- MAJOR: a change that needs action from the user (package renamed, dependencies changed).

## 0.6.0 - 2026-12-17

Test release ahead of 1.0.0, from development build 28.

- Taxiway A reaches the new midfield entrance A2. South apron, two grass islands and ten parking positions. The
  construction site shown in 0.5.x is replaced by the finished taxiway.
- Runway numbers, threshold bars, stripes, arrows and centreline dashes drawn from the FAA marking standard.
  South turnaround, pavement grain, wheel tracks and touchdown wear.
- Metal siding and roofs, an open hangar with a Cessna 152, marked vehicle lot, frontage fence, gate, shrubs.
  Glider, tow plane and two singles on the grass.
- Rotating beacon, segmented wind circle, fuel island, Runway 19 PAPI at its surveyed position.
- Roadside buildings, solar farm and wrapped bales along VT-100.
- Repository: textures and generated models are tracked again, so a clone builds without scripts. The 0.5.1
  generators moved to `archive/tools-0.5.1/`.
- Aerial repairs and the VT-100 surface now use public-domain State of Vermont imagery, credited in the README.
- Known issues:
  - Not yet tested as an ordinary add-on on a clean install. Frame rate, cold starts from parking, taxiing by
    hand, fuel service, night wind cone lighting, AI traffic and ATC are untested.
  - The hangar walls have no collision. Neighbouring parking positions are tight.
  - The Runway 19 PAPI centres about 37 ft above the displaced threshold; 31 ft is published.
  - The airport sits at about 728 ft instead of 733 ft, unchanged for multiplayer.
  - Faint patches may show where the simulator's built-in runway markings are covered.
  - Traces of the old crossing or wind circle, a pale roadside spot and seasonal colour differences may show.
  - Exact pavement edges, holds, sign wording and fence details are estimates.

## 0.5.1 - 2026-12-14

No change to the scenery itself.

- Repository: files written by the generators are no longer in version control. `build-manifest.json` lists
  each with size, checksum and triangle or pixel counts; `tools/build.py` regenerates them and
  `tools/check.py` runs the checks. All 81 generated files regenerate byte for byte from the scripts. The farm
  buildings (Blender) stay tracked: their export is not byte-stable.
- Generators write text files with LF line endings on every platform, and `.gitattributes` keeps tracked
  text files LF, so the manifest holds on any operating system and a rebuild leaves the tree clean.
- Guide for people and agents at the top of the README; `AGENTS.md`, `CONTRIBUTING.md` and `CLAIMS.md` added.
- The package definition carries the version from `VERSION`.

## 0.5.0 - 2026-12-14

First public release.

- Runway, taxiway, aprons, paint and taxi graph placed by hand; airport buildings; farm yard and roadside;
  ground patches over the simulator's aerial image.
- Taxiway-extension area shown as the construction site of 21 May 2026.
- Known issues:
  - The airport hangars are plain: untextured walls and roofs, no doors, trim or weathering yet.
  - The construction site is unfinished: its ground textures and heaps are a first pass, and there are no
    pipes, plant or barriers yet.
  - The aerial patches over the PAPI units and a fence line are generated grass matched to the surrounding
    image by colour statistics; not yet checked in the simulator after a cold start.
  - This version has not yet been checked as a release build on a clean install.
