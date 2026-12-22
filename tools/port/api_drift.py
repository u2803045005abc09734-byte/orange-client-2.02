#!/usr/bin/env python3
"""Reports which Minecraft classes and members the core mod uses that a newer Minecraft version no longer has.

    api_drift.py --table table.json --sigs table.json.sigs --src src/main/java --jar minecraft-client.jar
                 [--overrides overrides.json] [--suggest overrides_suggestion.json]

The core is written for 1.21.11 and remapped to Mojang names (remap_source.py). Between 1.21.11 and 26.x Mojang renamed
and moved some things (GuiGraphics became GuiGraphicsExtractor, render became extractRenderState, ...). This tool takes
every class, method and field the source uses, looks it up in the new jar and, for each one that is gone, lists what
looks like its successor:

  * a class: classes with the same simple name in another package, or a similar name
  * a method or field: members of the same class (and its supertypes) with the same signature but another name, or
    the same name with another signature

The signatures of the old API come from the mapping files (mojang_map.py --sigs). A class that was renamed is looked up
under its new name when the overrides file says so, so one round of overrides makes the next report precise. Unique
suggestions are written to --suggest in the layout of the overrides file.
"""
import argparse
import difflib
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

TOKEN = re.compile(r"\b(class|method|field|comp)_(\d+)\b")
DESC_CLASS = re.compile(r"L([^;]+);")


def parse_class(data):
    """Name, supertypes, fields and methods of a class file: {'name', 'super', 'interfaces', 'fields', 'methods'}
    where members are (name, descriptor, access flags)."""
    if struct.unpack_from(">I", data, 0)[0] != 0xCAFEBABE:
        raise ValueError("not a class file")
    count = struct.unpack_from(">H", data, 8)[0]
    pos, i = 10, 1
    utf8, classes = {}, {}
    while i < count:
        tag = data[pos]
        if tag == 1:
            (length,) = struct.unpack_from(">H", data, pos + 1)
            utf8[i] = data[pos + 3:pos + 3 + length].decode("utf-8", "replace")
            pos += 3 + length
        elif tag in (3, 4):
            pos += 5
        elif tag in (5, 6):
            pos += 9
            i += 1
        elif tag == 7:
            classes[i] = struct.unpack_from(">H", data, pos + 1)[0]
            pos += 3
        elif tag in (8, 16, 19, 20):
            pos += 3
        elif tag in (9, 10, 11, 12, 17, 18):
            pos += 5
        elif tag == 15:
            pos += 4
        else:
            raise ValueError(f"unknown constant pool tag {tag}")
        i += 1
    _access, this_index, super_index, interface_count = struct.unpack_from(">HHHH", data, pos)
    pos += 8
    interfaces = []
    for _ in range(interface_count):
        interfaces.append(utf8[classes[struct.unpack_from(">H", data, pos)[0]]])
        pos += 2

    def members(pos):
        (n,) = struct.unpack_from(">H", data, pos)
        pos += 2
        found = []
        for _ in range(n):
            access, name_index, desc_index, attribute_count = struct.unpack_from(">HHHH", data, pos)
            pos += 8
            found.append((utf8[name_index], utf8[desc_index], access))
            for _ in range(attribute_count):
                (length,) = struct.unpack_from(">I", data, pos + 2)
                pos += 6 + length
        return found, pos

    fields, pos = members(pos)
    methods, pos = members(pos)
    return {"name": utf8[classes[this_index]], "super": utf8[classes[super_index]] if super_index else None,
            "interfaces": interfaces, "fields": fields, "methods": methods}


class Jar:
    """The classes of a Minecraft jar, parsed on demand."""

    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.names = {n[:-6] for n in self.zip.namelist() if n.endswith(".class")}
        self.cache = {}

    def get(self, name):
        if name not in self.names:
            return None
        if name not in self.cache:
            self.cache[name] = parse_class(self.zip.read(name + ".class"))
        return self.cache[name]

    def chain(self, name):
        """The class and every supertype that is in the jar (breadth first)."""
        seen, queue = [], [name]
        while queue:
            current = queue.pop(0)
            info = self.get(current)
            if info is None or current in seen:
                continue
            seen.append(current)
            queue += [info["super"]] if info["super"] else []
            queue += info["interfaces"]
        return seen


def simple(name):
    return re.split(r"[/$]", name)[-1]


def used_tokens(src, replaced=()):
    """{token: [files that use it]} over every Java file of the source tree (intermediary names), except the files
    (paths relative to src, with /) that the port replaces by its own version."""
    used = {}
    for path in sorted(Path(src).rglob("*.java")):
        if path.relative_to(src).as_posix() in replaced:
            continue
        for match in TOKEN.finditer(path.read_text(encoding="utf-8")):
            used.setdefault(match.group(0), set()).add(path.name)
    return used


def _common_prefix(a, b):
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return a[:n]


def class_candidates(old, jar, limit=6):
    """Classes of the new jar that could be what the old class became."""
    want = simple(old)
    pool = {}
    for name in jar.names:
        if name.startswith(("net/minecraft/", "com/mojang/")):
            pool.setdefault(simple(name), []).append(name)
    found = [n for n in pool.get(want, []) if n != old]                     # moved to another package
    for key in pool:
        if key != want and (want in key or key in want) and len(key) >= 4:  # renamed around the old name
            found += pool[key]
    package = old.rsplit("/", 1)[0] if "/" in old else ""
    for key in pool:   # a long common beginning in the old package: LightTexture -> Lightmap
        shared = len(_common_prefix(want.lower(), key.lower()))
        if shared >= 5 and shared >= 0.6 * min(len(want), len(key)):
            found += [n for n in pool[key] if n.rsplit("/", 1)[0] == package and n not in found]
    for key in difflib.get_close_matches(want, list(pool), n=4, cutoff=0.7):
        found += [n for n in pool[key] if n not in found]
    out = []
    for name in found:
        if name not in out:
            out.append(name)
    return out[:limit]


def translate(desc, rename):
    return DESC_CLASS.sub(lambda m: "L" + rename.get(m.group(1), m.group(1)) + ";", desc)


def check_member(kind, token, entries, jar, rename, member_override, counts):
    """Lines describing a method or field that is gone, and a suggested new name when there is exactly one."""
    lines, suggestion = [], None
    for owner, name, desc in entries:
        new_owner = rename.get(owner, owner)
        if jar.get(new_owner) is None:
            continue   # the class report says it
        want_name = member_override or name
        want_desc = translate(desc, rename)
        chain = jar.chain(new_owner)
        key = "methods" if kind != "field" else "fields"
        all_members = [(c, m) for c in chain for m in jar.get(c)[key]]
        if any(m[0] == want_name and m[1] == want_desc for _, m in all_members):
            return [], None
        same_desc = sorted({m[0] for _, m in all_members if m[1] == want_desc and not m[0].startswith(("<", "lambda$", "access$"))},
                           key=lambda n: -difflib.SequenceMatcher(None, want_name.lower(), n.lower()).ratio())
        same_name = sorted({m[1] for _, m in all_members if m[0] == want_name})
        lines.append(f"  {kind} {new_owner.replace('/', '.')}.{want_name} {want_desc}  ({token}, {counts})")
        if same_desc:
            lines.append(f"      same signature, other name: {', '.join(same_desc[:8])}")
        if same_name:
            lines.append(f"      same name, other signature: {', '.join(same_name[:4])}")
        if len(same_desc) == 1 and not same_name:
            suggestion = same_desc[0]
    return lines, suggestion


def drift(table, sigs, src, jar, overrides=None, replaced=()):
    """(report lines, suggested overrides) for the source in src against the jar."""
    overrides = overrides or {}
    class_over = overrides.get("classes", {})
    old_class = table["classes"]
    by_number = {re.split(r"[/$]", k)[-1]: k for k in old_class}
    rename = {}
    for key, new in class_over.items():
        if key in old_class:
            rename[old_class[key]] = new
    used = used_tokens(src, set(replaced))
    lines, suggestions = [], {"classes": {}, "methods": {}, "fields": {}}

    missing_classes = []
    for token in sorted(t for t in used if t.startswith("class_")):
        key = by_number.get(token)
        if key is None:
            lines.append(f"class {token}: not in the 1.21.11 mapping")
            continue
        old = old_class[key]
        new = class_over.get(key, old)
        if jar.get(new) is None:
            candidates = class_candidates(old, jar)
            missing_classes.append(old)
            lines.append(f"class {old.replace('/', '.')} ({token}) is gone" + (f" (override says {new})" if new != old else ""))
            if candidates:
                lines.append("      candidates: " + ", ".join(c.replace("/", ".") for c in candidates))
            if len(candidates) == 1 or (candidates and simple(candidates[0]).startswith(simple(old)) and
                                        len([c for c in candidates if simple(c).startswith(simple(old))]) == 1):
                suggestions["classes"][key] = candidates[0]

    member_lines = []
    for kind in ("method", "comp", "field"):
        sig_table = sigs["fsig"] if kind == "field" else sigs["msig"]
        over = overrides.get("fields" if kind == "field" else "methods", {})
        for token in sorted(t for t in used if t.startswith(kind + "_")):
            entries = sig_table.get(token)
            if not entries:
                member_lines.append(f"  {kind} {token}: no signature in the 1.21.11 mapping")
                continue
            found, suggestion = check_member(kind, token, entries, jar, rename, over.get(token), f"{len(used[token])} file(s)")
            member_lines += found
            if suggestion:
                suggestions["fields" if kind == "field" else "methods"][token] = suggestion
    if member_lines:
        lines.append("members that are gone from the classes that still exist:")
        lines += member_lines
    if not lines:
        lines.append("nothing the source uses is missing")
    return lines, suggestions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--table", required=True)
    parser.add_argument("--sigs", required=True)
    parser.add_argument("--src", required=True)
    parser.add_argument("--jar", required=True)
    parser.add_argument("--overrides")
    parser.add_argument("--suggest")
    parser.add_argument("--overlay", action="append", default=[],
                        help="directory of files that replace source files; they are not checked (repeatable)")
    args = parser.parse_args(argv)
    table = json.loads(Path(args.table).read_text(encoding="utf-8"))
    sigs = json.loads(Path(args.sigs).read_text(encoding="utf-8"))
    overrides = json.loads(Path(args.overrides).read_text(encoding="utf-8")) if args.overrides else {}
    replaced = set()
    for overlay in args.overlay:
        if Path(overlay).is_dir():
            replaced |= {p.relative_to(overlay).as_posix() for p in Path(overlay).rglob("*.java")}
    lines, suggestions = drift(table, sigs, args.src, Jar(args.jar), overrides, replaced)
    print("\n".join(lines))
    print("\nsuggested overrides (unique matches only, review before use):")
    print(json.dumps(suggestions, indent=2, sort_keys=True))
    if args.suggest:
        Path(args.suggest).write_text(json.dumps(suggestions, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
