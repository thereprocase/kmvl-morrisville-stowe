# Contributing

Most of this scenery is plain text: the airport, the placements, exclusions and terrain are XML.
Models are separate files, one folder per building, so a building can be one person's work from start to finish.

- **A building or other part:** claim it in `CLAIMS.md`, then send a pull request with its files and a capture
  from the simulator before and after. Models can be made in any tool that writes glTF for the simulator.
- **The airport ground and taxi graph:** report problems as issues with evidence (what is wrong, where, what it
  should be, and the photograph or measurement that shows it). The airport element is one large file kept by
  one maintainer, because two people editing it at once collide.
- Never save from the simulator's Scenery Editor: it rewrites the hand-written airport XML.

## What helps most

**Photographs**, your own, uncropped, with where you stood, which way you faced and the date:

- the hangars and the terminal building at KMVL, each side, with doors and windows;
- fences and gates round the airfield;
- current pavement markings: hold lines, taxiway centrelines, apron paint, the runway ends.

**Measurements** in feet or metres, from drawings you may share or taken on site, with how each was taken:
building lengths and eave heights, door sizes, marking positions.

**Testing in the simulator**: captures from fixed positions by day and at night, with the package version from
`manifest.json` and the simulator version. Most wanted now: loading as an ordinary add-on, cold starts from
the parking positions, taxiing by hand, frame rate against the default airport, fuel service and night lighting.

## Ground rules

- Contribute only material you made or have the right to share, and nothing that identifies a private person.
- Contributions are accepted under the repository's licence, CC BY-NC-SA 4.0.
- Versions follow semantic versioning; see `CHANGELOG.md`.
