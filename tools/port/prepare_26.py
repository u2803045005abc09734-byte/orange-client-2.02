#!/usr/bin/env python3
"""Sets up the Gradle project in port26/ that builds the core mod for one Minecraft 26.x version.

    prepare_26.py --mc 26.1.2 [--loom 1.15.1] [--table-version 1.21.11]

Needs network access (Fabric Maven, Mojang, Modrinth), so it runs in CI. Steps:
  1. versions        Loom, Fabric Loader, Fabric API for the Minecraft version -> port26/gradle.properties
  2. libraries       OneConfig and PolyCompose for that version (compile only) -> port26/libs/oneconfig
  3. mapping table   intermediary -> Mojang names of the version the source is written for (1.21.11)
  4. source          src/main/java remapped to Mojang names -> port26/src/main/java, then port26/overlay/java on top
  5. resources       src/main/resources (without the mod json and mixin configs) + generated fabric.mod.json and one
                     mixin config for the port whose mixins are all optional, so a mixin that finds nothing to hook
                     into on this Minecraft version is skipped instead of stopping the game

What differs between the 26.x versions is kept in layers: the files with the suffix _26 apply to all of them, those
with the suffix of a version (overrides_26.2.json, patches_26.3.json, skip_mixins_26.4.txt, port26/layers/26.2/java)
from that version on, in ascending order.
"""
import argparse
import io
import json
import re
import shutil
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
ROOT = TOOLS.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(HERE))
import make_bundle  # noqa: E402
import mojang_map  # noqa: E402
import remap_source  # noqa: E402

PROJECT = ROOT / "port26"
LOOM_METADATA = "https://maven.fabricmc.net/net/fabricmc/fabric-loom/maven-metadata.xml"
MOJANG_VERSION = "1.21.11"   # the Minecraft version the source is written for
OWN_RESOURCES = {"fabric.mod.json", "orange.mixins.json", "orange.extra.mixins.json"}


def newest_loom():
    """Newest released Loom (x.y or x.y.z; snapshots and release candidates are skipped)."""
    xml = make_bundle.get_bytes(LOOM_METADATA)
    versions = [v.text for v in ET.fromstring(xml).iter("version") if v.text]
    releases = [v for v in versions if re.fullmatch(r"\d+\.\d+(?:\.\d+)?", v)]
    return max(releases, key=lambda v: tuple(int(p) for p in v.split(".")))


def fabric_api_version(mc):
    query = urllib.parse.urlencode({"loaders": json.dumps(["fabric"]), "game_versions": json.dumps([mc])})
    versions = make_bundle.get_json(f"https://api.modrinth.com/v2/project/fabric-api/version?{query}")
    pool = [v for v in versions if v.get("version_type") == "release"] or versions
    if not pool:
        raise SystemExit(f"Fabric API has no build for Minecraft {mc}")
    return pool[0]["version_number"]


def write_properties(mc, loom):
    values = {
        "org.gradle.jvmargs": "-Xmx3G",
        "org.gradle.parallel": "false",
        "minecraft_version": mc,
        "loader_version": make_bundle.latest_loader_version(),
        "fabric_api_version": fabric_api_version(mc),
        "loom_version": loom or newest_loom(),
        "mod_version": make_bundle.read_property("mod_version"),
        "archives_base_name": "orange-client",
    }
    PROJECT.mkdir(exist_ok=True)
    (PROJECT / "gradle.properties").write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    print("gradle.properties:", values)
    return values


def _mod_json(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return json.loads(archive.read("fabric.mod.json"))


def fetch_libs(mc):
    """Extracts OneConfig's and PolyCompose's jars (compile only). Returns the ids OneConfig answers to."""
    out = PROJECT / "libs" / "oneconfig"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    target = make_bundle.Target(mc, "fabric")
    found = make_bundle.fetch_mod("oneconfig", None, target)
    if not found:
        raise SystemExit(f"OneConfig has no build for Minecraft {mc}")
    raw, version, _ = found
    meta = _mod_json(raw)
    print(f"OneConfig {version}: id={meta.get('id')} provides={meta.get('provides')} depends={meta.get('depends')}")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name in archive.namelist():
            if name.startswith("META-INF/jars/") and name.endswith(".jar"):
                (out / Path(name).name).write_bytes(archive.read(name))
    (out / "oneconfig-main.jar").write_bytes(raw)
    ids = [meta.get("id")] + list(meta.get("provides") or [])
    try:
        raw, version, _ = make_bundle.fetch_mod("polycompose", None, target)
        (out / "polycompose-main.jar").write_bytes(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for name in archive.namelist():
                if name.startswith("META-INF/jars/") and name.endswith(".jar"):
                    (out / ("pc-" + Path(name).name)).write_bytes(archive.read(name))
        print("PolyCompose", version)
    except Exception as exc:  # noqa: BLE001 - the Hud classes need it, the error shows up at compile time
        print("PolyCompose not fetched:", exc)
    print("libs:", sorted(p.name for p in out.glob("*.jar")))
    return [i for i in ids if i]


def build_table(version):
    tiny, proguard = mojang_map.download(version)
    table = mojang_map.build(tiny, proguard, signatures=True)
    sigs = {"msig": table.pop("msig"), "fsig": table.pop("fsig")}
    path = PROJECT / "build" / f"table-{version}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(table, sort_keys=True), encoding="utf-8")
    path.with_suffix(".sigs.json").write_text(json.dumps(sigs, sort_keys=True), encoding="utf-8")
    print(f"mapping {version}: {len(table['classes'])} classes, {len(table['methods'])} methods, {len(table['fields'])} fields")
    return table


VERSION = r"26\.\d+(?:\.\d+)?"


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def layers_for(mc):
    """The version layers that apply to mc, oldest first: every version up to mc that has a file or folder of its own."""
    names = set()
    folder = PROJECT / "layers"
    if folder.is_dir():
        names |= {p.name for p in folder.iterdir() if p.is_dir()}
    for path in HERE.iterdir():
        match = re.search(rf"_({VERSION})\.(?:json|txt)$", path.name)
        if match:
            names.add(match.group(1))
    if mc is None:
        return []
    return sorted((n for n in names if re.fullmatch(VERSION, n) and version_key(n) <= version_key(mc)), key=version_key)


def _layered(stem, extension, mc):
    return [p for p in (HERE / f"{stem}_{layer}.{extension}" for layer in ["26"] + layers_for(mc)) if p.exists()]


def load_overrides(mc):
    merged = {"classes": {}, "methods": {}, "fields": {}}
    for path in _layered("overrides", "json", mc):
        data = json.loads(path.read_text(encoding="utf-8"))
        for section in merged:
            merged[section].update(data.get(section, {}))
    return merged


def apply_patches(java, mc=None):
    """patches_26*.json: [{"file": "de/orange/client/X.java", "old": text, "new": text, "why": ..., "count": n}] applied
    to the remapped source (so they are written in Mojang names). The old text must occur exactly count times (1
    when it is not given), so a change in the source that the patch does not expect stops the build."""
    for path in _layered("patches", "json", mc):
        for patch in json.loads(path.read_text(encoding="utf-8")):
            target = java / patch["file"]
            text = target.read_text(encoding="utf-8")
            found, wanted = text.count(patch["old"]), patch.get("count", 1)
            if found != wanted:
                raise SystemExit(f"{path.name}: patch for {patch['file']} ({patch.get('why', '')}): the old text occurs "
                                 f"{found} times, expected {wanted}: {patch['old'][:100]!r}")
            target.write_text(text.replace(patch["old"], patch["new"]), encoding="utf-8")
            print("  patched:", patch["file"], "-", patch.get("why", ""))


def overlay_dirs(mc):
    """Folders whose files replace remapped source files, later ones win."""
    folders = [PROJECT / "overlay" / "java"] + [PROJECT / "layers" / layer / "java" for layer in layers_for(mc)]
    return [f for f in folders if f.is_dir()]


def skipped_mixins(mc):
    names = set()
    for path in _layered("skip_mixins", "txt", mc):
        names |= {l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    return names


def remap_and_overlay(table, mc):
    java = PROJECT / "src" / "main" / "java"
    shutil.rmtree(PROJECT / "src", ignore_errors=True)
    overrides = load_overrides(mc)
    (PROJECT / "build").mkdir(parents=True, exist_ok=True)
    (PROJECT / "build" / "overrides.json").write_text(json.dumps(overrides, indent=2) + "\n", encoding="utf-8")
    print("layers:", ", ".join(layers_for(mc)) or "(base only)")
    report = remap_source.Report()
    count = remap_source.remap_tree(ROOT / "src" / "main" / "java", java, remap_source.Table(table, overrides), report)
    print(f"remapped {count} files")
    for line in report.lines():
        print("  " + line)
    apply_patches(java, mc)
    for overlay in overlay_dirs(mc):
        for path in sorted(overlay.rglob("*")):
            if path.is_file():
                target = java / path.relative_to(overlay)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                print("  overlay:", path.relative_to(PROJECT))
    (PROJECT / "build" / "overlays.txt").write_text("".join(f"{d}\n" for d in overlay_dirs(mc)), encoding="utf-8")
    skipped = skipped_mixins(mc)
    for name in sorted(skipped):
        for path in java.rglob(f"{name}.java"):
            path.unlink()
            print("  mixin left out:", name)
    return skipped


def write_resources(oneconfig_ids, skipped_mixins):
    res = PROJECT / "src" / "main" / "resources"
    source = ROOT / "src" / "main" / "resources"
    for path in source.rglob("*"):
        if path.is_file() and path.name not in OWN_RESOURCES:
            target = res / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    meta = json.loads((source / "fabric.mod.json").read_text(encoding="utf-8"))
    oneconfig = "oneconfigv1" if "oneconfigv1" in oneconfig_ids else (oneconfig_ids[0] if oneconfig_ids else "oneconfig")
    meta["depends"] = {
        "fabricloader": ">=0.18.4",
        "minecraft": ">=26.1",
        "java": ">=25",
        "fabric-api": "*",
        "fabric-language-kotlin": "*",
        oneconfig: "*",
    }
    meta["mixins"] = ["orange.mixins.json"]
    (res / "fabric.mod.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    mixins = []
    for name in ("orange.mixins.json", "orange.extra.mixins.json"):
        config = json.loads((source / name).read_text(encoding="utf-8"))
        mixins += [m for m in config.get("client", []) if m not in skipped_mixins and m not in mixins]
    (res / "orange.mixins.json").write_text(json.dumps({
        "required": False,
        "package": "de.orange.client.mixin",
        "compatibilityLevel": "JAVA_25",
        "client": mixins,
        "injectors": {"defaultRequire": 0},
    }, indent=2) + "\n", encoding="utf-8")
    print(f"resources written; {len(mixins)} mixins, depends on {oneconfig}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mc", required=True)
    parser.add_argument("--loom")
    parser.add_argument("--table-version", default=MOJANG_VERSION)
    args = parser.parse_args(argv)
    write_properties(args.mc, args.loom)
    ids = fetch_libs(args.mc)
    table = build_table(args.table_version)
    skipped = remap_and_overlay(table, args.mc)
    write_resources(ids, skipped)
    return 0


if __name__ == "__main__":
    sys.exit(main())
