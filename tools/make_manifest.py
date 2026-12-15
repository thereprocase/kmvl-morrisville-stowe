"""Write build-manifest.json: one entry per generated file, so that a change to the generated outputs shows as a
readable text diff although the outputs themselves are not in version control.

  python tools/make_manifest.py            write the manifest
  python tools/make_manifest.py --check    compare the files on disk with the manifest; exit 1 on a difference

The generated files are the ones listed under "generated files" in .gitignore. Per file: size and SHA-256; per
glTF model: triangles; per PNG: pixel size.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "build-manifest.json"


def generated_paths():
    """Paths listed in the "generated files" section of .gitignore (one exact path per line)."""
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").split("\n")
    start = lines.index("# generated files: written by tools/build.py, listed in build-manifest.json")
    paths = []
    for line in lines[start + 1:]:
        if not line.strip():
            break
        if not line.startswith("#"):
            paths.append(line.strip().lstrip("/"))
    return paths


def describe(path):
    data = path.read_bytes()
    entry = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        entry["pixels"] = list(struct.unpack(">II", data[16:24]))
    if path.suffix == ".gltf":
        model = json.loads(data)
        entry["triangles"] = sum(model["accessors"][p["indices"]]["count"] // 3 for m in model.get("meshes", []) for p in m["primitives"])
    return entry


def build():
    files = {}
    for name in generated_paths():
        path = ROOT / name
        files[name] = describe(path) if path.is_file() else None
    return {"version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "files": files}


if __name__ == "__main__":
    current = build()
    if "--check" in sys.argv:
        stored = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
        names = sorted(set(stored) | set(current["files"]))
        differences = []
        for name in names:
            now, then = current["files"].get(name), stored.get(name)
            if (now or {}).get("sha256") != (then or {}).get("sha256"):
                differences.append(name)
                print("missing" if now is None else "extra" if then is None else "differs", name)
        print(f"{len(names) - len(differences)} of {len(names)} generated files match the manifest")
        sys.exit(1 if differences else 0)
    missing = [n for n, e in current["files"].items() if e is None]
    if missing:
        sys.exit(f"{len(missing)} generated files are missing, run tools/build.py first: {missing[:3]}")
    MANIFEST.write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8", newline="\n")
    total = sum(e["bytes"] for e in current["files"].values())
    print(f"{len(current['files'])} files, {total / 1e6:.1f} MB listed in {MANIFEST.name}")
