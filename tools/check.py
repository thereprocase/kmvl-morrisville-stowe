"""Checks that need neither Blender nor the simulator. Exit 1 on any failure.

  python tools/check.py

1. Hygiene: no tracked text file holds contact details, local paths, private network addresses, machine names,
   tool or session names, or personal attributions.
2. JSON and XML files parse.
3. Every buffer and image a glTF model names can be found (in the model's folder, its texture folder, or the
   shared ModelLib/texture folder). References to generated files are skipped while those are not built.
4. If the generated files are present, they match build-manifest.json.
5. VERSION equals the newest CHANGELOG.md entry and the version in the package definition.
"""
import json
import re
import subprocess
import sys
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from make_manifest import generated_paths          # noqa: E402

SKIP = {".git", "Packages", "_PackageInt", "PackagesMetadata", "__pycache__"}
BAD = re.compile(
    r"(?i)[\w.+-]+@[\w-]+\.[a-z]{2,}"                                   # e-mail address
    r"|\(\d{3}\)\s?\d{3}[.-]\d{4}|\b\d{3}-\d{3}-\d{4}\b"                 # telephone number
    r"|users[\\/]|/home/\w|/mnt/[a-z]/|\b[A-Z]:[\\/](?!\\?Program Files|\\?MSFS 2024 SDK|\\?Windows)"   # local paths
    r"|\b(?:10|192\.168|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}\b"                # private addresses
    r"|\bBT2\b|\bcachy\b|\btoaster\d*\b|\bpve\w*\b"                       # machine names
    r"|\bclaude\b|anthropic|\bgemini\b|\bneon\b|claude\.ai|session_\w{6,}"  # tool and session names
    r"|\bowner\b")                                                      # personal attributions
TEXT = {".md", ".py", ".json", ".xml", ".txt", ".cfg", ".material", ""}

failures, notes = [], []
generated = set(generated_paths())
built = all((ROOT / name).is_file() for name in generated)
tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
for name in filter(None, tracked):
    path = ROOT / name
    if path.suffix.lower() not in TEXT or path.name in ("LICENSE",) or not path.is_file():
        continue
    for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
        if name == "tools/check.py" and (line.lstrip().startswith('r"') or "BAD = " in line):
            continue
        match = BAD.search(line)
        if match:
            failures.append(f"hygiene {name}:{number}: {match.group(0)!r}")


def files(pattern):
    return [p for p in ROOT.rglob(pattern) if not SKIP & set(p.parts)]


for path in files("*.gltf") + files("*.json"):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        failures.append(f"json {path.relative_to(ROOT)}: {error}")
        continue
    if path.suffix != ".gltf":
        continue
    shared = next((p for p in path.parents if p.name == "ModelLib"), path.parent) / "texture"
    for uri in [b["uri"] for b in data.get("buffers", [])] + [i["uri"] for i in data.get("images", [])]:
        name = Path(uri.replace("%20", " ")).name
        found = next((c for c in (path.parent / name, path.parent / "texture" / name, shared / name) if c.is_file()), None)
        if found is None:
            candidates = {(c.relative_to(ROOT).as_posix()) for c in (path.parent / name, path.parent / "texture" / name, shared / name)}
            if candidates & generated and not built:
                continue
            failures.append(f"gltf {path.relative_to(ROOT)}: {uri} not found")
for path in files("*.xml"):
    try:
        xml.dom.minidom.parse(str(path))
    except Exception as error:                              # any parser error is a failure of this check
        failures.append(f"xml {path.relative_to(ROOT)}: {error}")

if built:
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "make_manifest.py"), "--check"], capture_output=True, text=True)
    print(result.stdout.strip().split("\n")[-1])
    if result.returncode:
        failures.append("manifest: generated files differ from build-manifest.json (run tools/build.py, then commit the manifest)")
else:
    notes.append("generated files not built yet: reference and manifest checks for them skipped (run tools/build.py)")

version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
newest = re.search(r"^## (\d+\.\d+\.\d+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
if not newest or newest.group(1) != version:
    failures.append(f"version: VERSION is {version}, newest changelog entry is {newest.group(1) if newest else 'missing'}")
for definition in (ROOT / "project" / "PackageDefinitions").glob("*.xml"):
    declared = re.search(r'<AssetPackage Version="([^"]+)"', definition.read_text(encoding="utf-8"))
    if not declared or declared.group(1) != version:
        failures.append(f"version: {definition.name} declares {declared.group(1) if declared else 'nothing'}, VERSION is {version}")

print("\n".join(notes + failures) if notes or failures else "", end="\n" if notes or failures else "")
print("all checks passed" if not failures else f"{len(failures)} check failures")
sys.exit(1 if failures else 0)
