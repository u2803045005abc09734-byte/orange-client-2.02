#!/usr/bin/env python3
"""Builds an intermediary -> Mojang name table for one Minecraft version.

    mojang_map.py <minecraft version> <out.json>          downloads the two mapping files
    mojang_map.py --files <intermediary.tiny> <client.txt> <out.json>

Fabric Intermediary (tiny v2: official -> intermediary) and Mojang's own mapping (Proguard text: Mojang -> official)
share the official (obfuscated) names, so joining them on (class, name, descriptor) gives class_310 -> Minecraft,
method_1551 -> getInstance and so on. The core mod is written in intermediary names; remap_source.py turns it into
Mojang names with this table, which is what Minecraft 26.1 and newer use at run time.
"""
import io
import json
import re
import sys
import urllib.request
import zipfile

PRIMITIVES = {"int": "I", "long": "J", "boolean": "Z", "byte": "B", "short": "S", "char": "C", "float": "F",
              "double": "D", "void": "V"}


def parse_tiny(text):
    """Tiny v2 (official -> intermediary): ({official class: intermediary class},
    {(official class, official name, official descriptor): intermediary name} for methods and for fields)."""
    classes, methods, fields = {}, {}, {}
    current = None
    for line in text.splitlines():
        if not line or line.startswith("tiny"):
            continue
        parts = line.split("\t")
        if parts[0] == "c" and len(parts) >= 3:
            current = parts[1]
            classes[current] = parts[2]
        elif parts[0] == "" and len(parts) >= 5 and current is not None:
            kind, desc, official, intermediary = parts[1], parts[2], parts[3], parts[4]
            if kind == "m":
                methods[(current, official, desc)] = intermediary
            elif kind == "f":
                fields[(current, official, desc)] = intermediary
    return classes, methods, fields


def _descriptor(java_type, to_official):
    dims = 0
    while java_type.endswith("[]"):
        dims += 1
        java_type = java_type[:-2]
    if java_type in PRIMITIVES:
        base = PRIMITIVES[java_type]
    else:
        base = "L" + to_official.get(java_type, java_type).replace(".", "/") + ";"
    return "[" * dims + base


def _mojang_descriptor(java_type):
    """JVM descriptor of a Java type as Mojang's file writes it (Mojang class names stay Mojang class names)."""
    dims = 0
    while java_type.endswith("[]"):
        dims += 1
        java_type = java_type[:-2]
    base = PRIMITIVES.get(java_type) or "L" + java_type.replace(".", "/") + ";"
    return "[" * dims + base


def parse_proguard(text):
    """Mojang's client.txt: ({mojang class: official class}, [(mojang class, kind, mojang name, parameter types,
    return/field type, official name)])."""
    to_official, members = {}, []
    current = None
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        if not line.startswith(" "):
            match = re.match(r"^(\S+) -> (\S+):$", line)
            if match:
                current = match.group(1)
                to_official[current] = match.group(2)
            continue
        if current is None:
            continue
        body = line.strip()
        method = re.match(r"^(?:\d+:\d+:)?(\S+) ([^\s(]+)\(([^)]*)\)(?::\d+:\d+)? -> (\S+)$", body)
        if method:
            members_params = [p for p in method.group(3).split(",") if p]
            members.append((current, "m", method.group(2), members_params, method.group(1), method.group(4)))
            continue
        field = re.match(r"^(\S+) (\S+) -> (\S+)$", body)
        if field:
            members.append((current, "f", field.group(2), None, field.group(1), field.group(3)))
    return to_official, members


def build(tiny_text, proguard_text, signatures=False):
    """{"classes": {intermediary internal name: Mojang internal name},
        "methods": {intermediary name: [Mojang name, ...]}, "fields": {...}}
    With signatures=True the result also has "msig" and "fsig": {intermediary name: [[owner, Mojang name, descriptor]]}
    in Mojang names, which api_drift.py uses to look for a member that was renamed in a newer Minecraft version."""
    official_to_inter, inter_methods, inter_fields = parse_tiny(tiny_text)
    to_official, members = parse_proguard(proguard_text)
    classes = {}
    for mojang, official in to_official.items():
        inter = official_to_inter.get(official.replace(".", "/"))
        if inter:
            classes[inter] = mojang.replace(".", "/")
    methods, fields = {}, {}
    msig, fsig = {}, {}
    for owner, kind, name, params, type_, official_name in members:
        official_owner = to_official[owner].replace(".", "/")
        if kind == "m":
            desc = "(" + "".join(_descriptor(p, to_official) for p in params) + ")" + _descriptor(type_, to_official)
            inter = inter_methods.get((official_owner, official_name, desc))
            table, sigs = methods, msig
            mojang_desc = "(" + "".join(_mojang_descriptor(p) for p in params) + ")" + _mojang_descriptor(type_)
        else:
            desc = _descriptor(type_, to_official)
            inter = inter_fields.get((official_owner, official_name, desc))
            table, sigs = fields, fsig
            mojang_desc = _mojang_descriptor(type_)
        if inter and inter != name:
            names = table.setdefault(inter, [])
            if name not in names:
                names.append(name)
        if inter and signatures:
            sigs.setdefault(inter, []).append([owner.replace(".", "/"), name, mojang_desc])
    result = {"classes": classes, "methods": methods, "fields": fields}
    if signatures:
        result["msig"], result["fsig"] = msig, fsig
    return result


def _get(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def download(version):
    jar = _get(f"https://maven.fabricmc.net/net/fabricmc/intermediary/{version}/intermediary-{version}-v2.jar")
    with zipfile.ZipFile(io.BytesIO(jar)) as archive:
        tiny = archive.read("mappings/mappings.tiny").decode("utf-8")
    manifest = json.loads(_get("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"))
    entry = next(v for v in manifest["versions"] if v["id"] == version)
    detail = json.loads(_get(entry["url"]))
    proguard = _get(detail["downloads"]["client_mappings"]["url"]).decode("utf-8")
    return tiny, proguard


def main(argv):
    if len(argv) == 5 and argv[1] == "--files":
        tiny = open(argv[2], encoding="utf-8").read()
        proguard = open(argv[3], encoding="utf-8").read()
        out = argv[4]
    elif len(argv) == 3:
        tiny, proguard = download(argv[1])
        out = argv[2]
    else:
        print(__doc__)
        return 2
    table = build(tiny, proguard, signatures=True)
    sigs = {"msig": table.pop("msig"), "fsig": table.pop("fsig")}
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(table, handle, indent=0, sort_keys=True)
    with open(out + ".sigs", "w", encoding="utf-8") as handle:
        json.dump(sigs, handle, sort_keys=True)
    print(f"{len(table['classes'])} classes, {len(table['methods'])} methods, {len(table['fields'])} fields -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
