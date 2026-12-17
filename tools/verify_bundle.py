#!/usr/bin/env python3
"""Gate before publishing: check the files make_bundle.py wrote, the way the launcher will read them.

Usage: verify_bundle.py <dist dir>

Stops (exit 1) when a bundle cannot work: a file the index points at is missing or has the wrong
hash or size, Mod Menu would list more or fewer than the one OrangeClient entry, the index
names another Minecraft version than the metadata does, or the pinned 1.21.11 bundle is gone.
Dependency problems are printed as warnings: make_bundle.py already left out what cannot load on
the versions without pinned builds, and the pinned bundle is known to work.
"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bundle_check  # noqa: E402

PINNED = "1.21.11"
CORE_PATH = "mods/orange-client.jar"


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    dist = Path(sys.argv[1])
    errors = []
    warnings = []

    metadata = json.loads((dist / "metadata.json").read_text(encoding="utf-8"))
    versions = metadata.get("versions", {})
    if PINNED not in versions:
        errors.append(f"metadata.json has no bundle for {PINNED}")

    for mc, loaders in sorted(versions.items()):
        for loader, entries in loaders.items():
            for entry in entries:
                label = f"{mc}/{loader}"
                mrpack = dist / entry["path"].lstrip("/")
                if not mrpack.is_file():
                    errors.append(f"{label}: {entry['path']} is missing")
                    continue
                if hashlib.sha1(mrpack.read_bytes()).hexdigest() != entry["sha1"]:
                    errors.append(f"{label}: {entry['path']} does not match the hash in metadata.json")
                    continue
                with zipfile.ZipFile(mrpack) as archive:
                    index = json.loads(archive.read("modrinth.index.json"))
                dependencies = index.get("dependencies", {})
                if dependencies.get("minecraft") != mc:
                    errors.append(f"{label}: the index says Minecraft {dependencies.get('minecraft')}")
                loader_version = dependencies.get("fabric-loader")

                jars = {}
                for item in index["files"]:
                    asset = dist / item["downloads"][0].rsplit("/", 1)[1]
                    if not asset.is_file():
                        errors.append(f"{label}: {item['path']}: {asset.name} was not written")
                        continue
                    data = asset.read_bytes()
                    if hashlib.sha1(data).hexdigest() != item["hashes"]["sha1"]:
                        errors.append(f"{label}: {item['path']}: hash differs from the index")
                    if len(data) != item["fileSize"]:
                        errors.append(f"{label}: {item['path']}: size differs from the index")
                    jars[item["path"]] = data

                # Mod Menu lists every mod it finds, jars nested in other jars included
                visible = []
                for path, data in jars.items():
                    mods = bundle_check.read_mods(data)
                    if not mods:
                        errors.append(f"{label}: {path} is not a Fabric mod")
                    for mod in mods:
                        if bundle_check.is_visible_in_mod_menu(mod["meta"]):
                            visible.append(f"{path} ({mod['meta'].get('id')})")
                if visible != [f"{CORE_PATH} (orange)"]:
                    errors.append(f"{label}: Mod Menu would list {visible}, expected only [{CORE_PATH} (orange)]")

                _, dropped = bundle_check.check_set(jars, mc, loader_version)
                for path, reasons in dropped.items():
                    warnings.append(f"{label}: {path}: {'; '.join(reasons)}")

                print(f"\n{label} (loader {loader_version}), {len(jars)} jars, Mod Menu lists: {visible}")
                for path in sorted(jars):
                    mods = bundle_check.read_mods(jars[path])
                    top = mods[0]["meta"] if mods else {}
                    print(f"  {path:40} {top.get('id', '?'):28} {str(top.get('version', '?')):28} {len(jars[path]):>9} bytes")

    for line in warnings:
        print(f"WARNING {line}")
    for line in errors:
        print(f"ERROR   {line}")
    if errors:
        raise SystemExit(f"{len(errors)} problem(s): not publishing")
    print("\nbundle check passed")


if __name__ == "__main__":
    main()
