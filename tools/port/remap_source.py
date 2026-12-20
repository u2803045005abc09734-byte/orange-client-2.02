#!/usr/bin/env python3
"""Rewrites the core mod's Java source from Fabric intermediary names to Mojang names.

    remap_source.py --table mojang_map.json --src src/main/java --out build/port/java
                    [--overrides overrides.json] [--allow-unmapped] [--report report.txt]

The core mod is written against Minecraft 1.21.11 in intermediary names (class_310, method_1551, field_1724, ...).
Minecraft 26.1 and newer ship without obfuscation, so mods are compiled and run with Mojang's names. mojang_map.py
builds the table that joins the two naming schemes; this script applies it to the source text:

  * imports and fully qualified names  net.minecraft.class_310           -> net.minecraft.client.Minecraft
  * simple names                       class_310                         -> Minecraft
  * methods, fields, record accessors  method_1551 / field_1724 / comp_656 -> getInstance / player / ambientLight
  * names inside strings (mixin targets, descriptors) are rewritten the same way, so
    "Lnet/minecraft/class_310;method_1542()Z" becomes "Lnet/minecraft/client/Minecraft;isLocalServer()Z"

Intermediary numbers are unique across the whole mapping, so a token never needs its context to be resolved, except
when one intermediary method name stands for several Mojang names (reported, and decidable in the overrides file).
Mojang renamed a few things between 1.21.11 and 26.x: the overrides file maps intermediary names to the new names
(same layout as the table: {"classes": {"net/minecraft/class_332": "net/minecraft/..."}, "methods": {...},
"fields": {...}}), without touching the table that is built from the official files.
"""
import argparse
import json
import re
import sys
from pathlib import Path

TOKEN = re.compile(r"\b(class|method|field|comp)_(\d+)\b")
FQN = re.compile(r"\bnet\.minecraft\.class_\d+(?:[.$]class_\d+)*")
# no \b in front: in a descriptor the name follows the L of Lnet/minecraft/class_310;
INTERNAL = re.compile(r"net/minecraft/class_\d+(?:\$class_\d+)*")
IMPORT = re.compile(r"^(?P<head>[ \t]*import[ \t]+)(?P<name>net\.minecraft\.class_\d+(?:\.class_\d+)*)[ \t]*;[ \t]*(?P<eol>\r?\n|$)", re.M)
OTHER_IMPORT = re.compile(r"^[ \t]*import[ \t]+(?:static[ \t]+)?[\w.]*\.(\w+)[ \t]*;", re.M)
DECLARED_TYPE = re.compile(r"\b(?:class|interface|enum|record|@interface)[ \t]+([A-Z]\w*)")
JAVA_LANG = {"Object", "String", "Math", "Record", "Enum", "Class", "System", "Runnable", "Thread", "Process", "Character",
             "Number", "Integer", "Long", "Double", "Float", "Boolean", "Byte", "Short", "Void", "Iterable", "Override",
             "Deprecated", "Exception", "Error", "Throwable", "StringBuilder", "Comparable", "CharSequence"}


class Table:
    """The mapping table (see mojang_map.build) plus the overrides, looked up by intermediary name."""

    def __init__(self, data, overrides=None):
        overrides = overrides or {}
        self.classes = dict(data["classes"])
        self.classes.update(overrides.get("classes", {}))
        self.methods = {k: list(v) for k, v in data["methods"].items()}
        for key, value in overrides.get("methods", {}).items():
            self.methods[key] = [value]
        self.fields = {k: list(v) for k, v in data["fields"].items()}
        for key, value in overrides.get("fields", {}).items():
            self.fields[key] = [value]
        # class_N numbers are unique across the mapping: the last segment of a class key identifies it
        self.by_number = {}
        for inter in self.classes:
            last = re.split(r"[/$]", inter)[-1]
            self.by_number[last] = inter

    def class_internal(self, token):
        """Mojang internal name (a/b/C$D) of an intermediary class token such as class_310, or None."""
        inter = self.by_number.get(token)
        return self.classes[inter] if inter else None

    def class_chain(self, dotted, keep_dollar=False):
        """Mojang name of net.minecraft.class_A[.class_B...] (inner classes after a dot or a $), or None. Written as
        Java source writes it (inner classes after a dot), or with $ before inner classes for strings."""
        parts = re.split(r"[.$]", dotted)
        inter = "net/minecraft/" + parts[2] + "".join("$" + inner for inner in parts[3:])
        mapped = self.classes.get(inter)
        if mapped is None:
            return None
        mapped = mapped.replace("/", ".")
        return mapped if keep_dollar else mapped.replace("$", ".")


class Report:
    def __init__(self):
        self.ambiguous = {}
        self.unmapped = {}
        self.collisions = []

    def lines(self):
        out = []
        for name, choices in sorted(self.ambiguous.items()):
            out.append(f"ambiguous: {name} -> {', '.join(choices)} (first one used)")
        for name, files in sorted(self.unmapped.items()):
            out.append(f"unmapped: {name} in {', '.join(sorted(files))}")
        for item in self.collisions:
            out.append(f"name clash: {item}")
        return out


def _simple(mojang_dotted):
    return mojang_dotted.rsplit(".", 1)[-1]


def remap_text(text, table, report=None, label="<text>"):
    report = report if report is not None else Report()

    # names the file already uses for other things: a Mojang class with the same simple name is written in full
    taken = set(JAVA_LANG)
    taken.update(m.group(1) for m in OTHER_IMPORT.finditer(text))
    taken.update(m.group(1) for m in DECLARED_TYPE.finditer(text))

    # 1. the imports decide which classes are written with their simple name
    imported = {}  # intermediary simple token -> Mojang dotted name
    for match in IMPORT.finditer(text):
        dotted = match.group("name")
        mojang = table.class_chain(dotted)
        if mojang:
            imported[dotted.rsplit(".", 1)[-1]] = mojang
    full = set()  # tokens written with their full name because the simple name is taken
    for token in sorted(imported, key=lambda t: int(t.split("_")[1])):
        simple = _simple(imported[token])
        if simple in taken:
            full.add(token)
            report.collisions.append(f"{label}: {imported[token]} is written in full ({simple} is taken)")
        else:
            taken.add(simple)

    def import_line(match):
        dotted = match.group("name")
        mojang = table.class_chain(dotted)
        if mojang is None:
            return match.group(0)
        if dotted.rsplit(".", 1)[-1] in full:
            return ""
        return f"{match.group('head')}{mojang};{match.group('eol')}"

    text = IMPORT.sub(import_line, text)

    # 2. fully qualified names in code and in strings (class literals in mixin targets use $ for inner classes)
    def fqn(match):
        written = match.group(0)
        mojang = table.class_chain(written, keep_dollar="$" in written)
        return mojang if mojang else written

    text = FQN.sub(fqn, text)

    def internal(match):
        return table.classes.get(match.group(0), match.group(0))

    text = INTERNAL.sub(internal, text)

    # 3. everything that is left: simple names, methods, fields
    def token(match):
        kind, number = match.group(1), match.group(2)
        name = f"{kind}_{number}"
        if kind == "class":
            mojang = table.class_internal(name)
            if mojang is None:
                report.unmapped.setdefault(name, set()).add(label)
                return name
            dotted = mojang.replace("/", ".").replace("$", ".")
            return dotted if name in full else _simple(dotted)
        names = (table.fields if kind == "field" else table.methods).get(name)
        if not names:
            report.unmapped.setdefault(name, set()).add(label)
            return name
        if len(names) > 1:
            report.ambiguous[name] = names
        return names[0]

    return TOKEN.sub(token, text)


def remap_tree(src, out, table, report=None):
    report = report if report is not None else Report()
    src, out = Path(src), Path(out)
    count = 0
    for path in sorted(src.rglob("*.java")):
        relative = path.relative_to(src)
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(remap_text(path.read_text(encoding="utf-8"), table, report, str(relative)), encoding="utf-8", newline="")
        count += 1
    return count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--table", required=True)
    parser.add_argument("--src", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--overrides")
    parser.add_argument("--allow-unmapped", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.table).read_text(encoding="utf-8"))
    overrides = json.loads(Path(args.overrides).read_text(encoding="utf-8")) if args.overrides else {}
    table = Table(data, overrides)
    report = Report()
    count = remap_tree(args.src, args.out, table, report)
    lines = report.lines()
    print(f"remapped {count} files -> {args.out}")
    for line in lines:
        print("  " + line)
    if args.report:
        Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if report.unmapped and not args.allow_unmapped:
        print(f"{len(report.unmapped)} symbol(s) have no Mojang name; the source will not compile until they are mapped (overrides) "
              f"or the mapping covers them", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
