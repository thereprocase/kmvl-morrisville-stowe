"""One entry point for the generated part of the scenery.

  python tools/build.py                    build, then check the outputs against build-manifest.json
  python tools/build.py --update-manifest  build, then rewrite build-manifest.json (after changing a generator)

Runs the generators in order, then checks or rewrites build-manifest.json and runs tools/check.py. Every generator here
is deterministic (fixed seeds): a run on a clean checkout gives the same bytes as the published build, which
`python tools/make_manifest.py --check` confirms.

  1. make_base_textures.py     base textures of the airport buildings and the taxiway, package thumbnail
  2. make_aerial_patches.py    six replacement aerial tiles (generated grass) from tools/data/
  3. make_surfaces.py --textures   ground materials and their textures (MaterialLib)
  4. make_site.py --rev r3     construction-site ground picture (projected mesh and its texture)
  5. make_site_mounds.py --rev r3  construction-site heaps (models and textures)
  6. make_site_terraform.py    construction-site terrain polygons (tracked: small scenery XML)

Steps 3 to 5 also rewrite marked blocks in the airport XML files (KMVL.xml, KMVL-placements.xml); those files
are tracked, and a rebuild leaves them unchanged unless a generator's input changed. REV is the revision suffix
in model and texture names (the simulator keeps textures by file name for a session); KMVL.xml refers to r3.

Not run here: tools/farm_buildings.py (Blender). Its export is not byte-stable between runs, so the farm models
and textures are tracked as source; rerun it only to change a farm building, and commit what it writes.
The simulator step is manual: open project/KMVL.xml in the Project Editor (DevMode) and choose Build All, or
use fspackagetool.exe.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REV = "r3"
STEPS = [["make_base_textures.py"], ["make_aerial_patches.py"], ["make_surfaces.py", "--textures"],
         ["make_site.py", "--rev", REV], ["make_site_mounds.py", "--rev", REV], ["make_site_terraform.py"]]

sys.path.insert(0, str(ROOT / "tools"))
from make_manifest import generated_paths          # noqa: E402

# Folders that hold only generated files do not exist in a fresh clone; the generators expect them.
for name in generated_paths():
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)

# Without --update-manifest the outputs are compared with the committed manifest, so a build that does not
# reproduce the published files fails here instead of silently rewriting the record.
manifest_step = ["make_manifest.py"] if "--update-manifest" in sys.argv else ["make_manifest.py", "--check"]
for step in STEPS + [manifest_step, ["check.py"]]:
    command = [sys.executable, "-X", "utf8", str(ROOT / "tools" / step[0]), *step[1:]]
    print(">", " ".join(["python", "tools/" + step[0], *step[1:]]), flush=True)
    subprocess.run(command, check=True, cwd=ROOT)
print("build finished; open project/KMVL.xml in the simulator's Project Editor and choose Build All")
