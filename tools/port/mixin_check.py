#!/usr/bin/env python3
"""Checks, without starting Minecraft, that every mixin of the core still has something to hook into.

    mixin_check.py --src port26/src/main/java --jar minecraft.jar [--jar more.jar ...] [--json report.json] [--strict]

A mixin that cannot find its target is not an error for Mixin when the config says "required": false: the mixin is
skipped and the game starts. For the player that means a feature quietly stops working (and, worse, a pair of
injections, one at the start and one at the end of a method, may be half applied). So the CI job reads the compiled
classes of the new Minecraft version and looks for every injection point the source names:

  * @Inject / @Redirect / @ModifyArg(s) / @ModifyVariable / @ModifyConstant ...: does the target class have a method
    that the "method" string selects ("name", "name(desc)ret", "Lowner;name(desc)ret")?
  * @At("INVOKE" | "INVOKE_ASSIGN" | "INVOKE_STRING" | "FIELD" | "NEW"): does that method contain such an instruction,
    and are there enough of them for the "ordinal"?
  * @At("HEAD" | "RETURN" | "TAIL"): nothing more than the method.
  * @Shadow / @Accessor / @Invoker: does the member exist in the target class or one of its supertypes?

A target class that is not in the jars (a mixin with @Pseudo into another mod) is reported as "skipped". Anything the
tool does not understand is reported as "unchecked" and never counted as missing.

The report is printed and, with --json, written as {"mixins": [{"class", "targets", "ok", "missing": [...]}]}. With
--strict the exit code is 1 when anything is missing.
"""
import argparse
import fnmatch
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

# ------------------------------------------------------------------------------------------------ class files

# number of operand bytes of the opcodes with a fixed length (everything not listed here has none)
OPERANDS = {0x10: 1, 0x11: 2, 0x12: 1, 0x13: 2, 0x14: 2, 0x84: 2, 0xa9: 1,
            0xb2: 2, 0xb3: 2, 0xb4: 2, 0xb5: 2, 0xb6: 2, 0xb7: 2, 0xb8: 2, 0xb9: 4, 0xba: 4,
            0xbb: 2, 0xbc: 1, 0xbd: 2, 0xc0: 2, 0xc1: 2, 0xc5: 3, 0xc6: 2, 0xc7: 2, 0xc8: 4, 0xc9: 4}
for _op in list(range(0x15, 0x1a)) + list(range(0x36, 0x3b)):      # iload..aload, istore..astore
    OPERANDS[_op] = 1
for _op in range(0x99, 0xa9):                                       # if*, goto, jsr
    OPERANDS[_op] = 2

GETSTATIC, PUTSTATIC, GETFIELD, PUTFIELD = 0xb2, 0xb3, 0xb4, 0xb5
INVOKES = {0xb6: "invokevirtual", 0xb7: "invokespecial", 0xb8: "invokestatic", 0xb9: "invokeinterface"}
NEW, LDC, LDC_W = 0xbb, 0x12, 0x13


def parse_class(data):
    """{'name', 'super', 'interfaces', 'fields': [(name, desc, access)], 'methods': [{'name', 'desc', 'access',
    'invokes': [(owner, name, desc)], 'fields': [(opcode, owner, name, desc)], 'news': [class], 'strings': [text]}]}"""
    if struct.unpack_from(">I", data, 0)[0] != 0xCAFEBABE:
        raise ValueError("not a class file")
    count = struct.unpack_from(">H", data, 8)[0]
    pos, i = 10, 1
    utf8, classes, refs, nat, strings = {}, {}, {}, {}, {}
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
        elif tag == 8:
            strings[i] = struct.unpack_from(">H", data, pos + 1)[0]
            pos += 3
        elif tag in (16, 19, 20):
            pos += 3
        elif tag in (9, 10, 11):
            refs[i] = struct.unpack_from(">HH", data, pos + 1)
            pos += 5
        elif tag == 12:
            nat[i] = struct.unpack_from(">HH", data, pos + 1)
            pos += 5
        elif tag in (17, 18):
            pos += 5
        elif tag == 15:
            pos += 4
        else:
            raise ValueError(f"unknown constant pool tag {tag}")
        i += 1

    def class_name(index):
        return utf8[classes[index]]

    def member_ref(index):
        owner_index, nat_index = refs[index]
        name_index, desc_index = nat[nat_index]
        return class_name(owner_index), utf8[name_index], utf8[desc_index]

    _access, this_index, super_index, interface_count = struct.unpack_from(">HHHH", data, pos)
    pos += 8
    interfaces = []
    for _ in range(interface_count):
        interfaces.append(class_name(struct.unpack_from(">H", data, pos)[0]))
        pos += 2

    def scan_code(code):
        invokes, fields, news, texts = [], [], [], []
        p = 0
        while p < len(code):
            op = code[p]
            if op in INVOKES:
                invokes.append(member_ref(struct.unpack_from(">H", code, p + 1)[0]))
            elif op in (GETSTATIC, PUTSTATIC, GETFIELD, PUTFIELD):
                fields.append((op,) + member_ref(struct.unpack_from(">H", code, p + 1)[0]))
            elif op == NEW:
                news.append(class_name(struct.unpack_from(">H", code, p + 1)[0]))
            elif op in (LDC, LDC_W):
                index = code[p + 1] if op == LDC else struct.unpack_from(">H", code, p + 1)[0]
                if index in strings:
                    texts.append(utf8[strings[index]])
            if op == 0xaa:                                      # tableswitch
                p += 1 + (-(p + 1)) % 4
                low, high = struct.unpack_from(">ii", code, p + 4)
                p += 12 + 4 * (high - low + 1)
            elif op == 0xab:                                    # lookupswitch
                p += 1 + (-(p + 1)) % 4
                (npairs,) = struct.unpack_from(">i", code, p + 4)
                p += 8 + 8 * npairs
            elif op == 0xc4:                                    # wide
                p += 6 if code[p + 1] == 0x84 else 4
            else:
                p += 1 + OPERANDS.get(op, 0)
        return invokes, fields, news, texts

    def members(pos, with_code):
        (n,) = struct.unpack_from(">H", data, pos)
        pos += 2
        found = []
        for _ in range(n):
            access, name_index, desc_index, attribute_count = struct.unpack_from(">HHHH", data, pos)
            pos += 8
            entry = {"name": utf8[name_index], "desc": utf8[desc_index], "access": access,
                     "invokes": [], "fields": [], "news": [], "strings": []}
            for _ in range(attribute_count):
                attribute_name = utf8[struct.unpack_from(">H", data, pos)[0]]
                (length,) = struct.unpack_from(">I", data, pos + 2)
                if with_code and attribute_name == "Code":
                    (code_length,) = struct.unpack_from(">I", data, pos + 6 + 4)
                    code = data[pos + 6 + 8:pos + 6 + 8 + code_length]
                    entry["invokes"], entry["fields"], entry["news"], entry["strings"] = scan_code(code)
                pos += 6 + length
            found.append(entry)
        return found, pos

    fields, pos = members(pos, False)
    methods, pos = members(pos, True)
    return {"name": class_name(this_index), "super": class_name(super_index) if super_index else None,
            "interfaces": interfaces, "fields": [(f["name"], f["desc"], f["access"]) for f in fields],
            "methods": methods}


class Classes:
    """The classes of a set of jars, parsed when asked for."""

    def __init__(self, paths):
        self.zips = [zipfile.ZipFile(p) for p in paths]
        self.where = {}
        for archive in self.zips:
            for name in archive.namelist():
                if name.endswith(".class"):
                    self.where.setdefault(name[:-6], archive)
        self.cache = {}

    def get(self, name):
        if name not in self.where:
            return None
        if name not in self.cache:
            self.cache[name] = parse_class(self.where[name].read(name + ".class"))
        return self.cache[name]

    def chain(self, name):
        """The class and its supertypes that are in the jars, subclass first."""
        seen, queue = [], [name]
        while queue:
            current = queue.pop(0)
            info = self.get(current)
            if info is None or current in seen:
                continue
            seen.append(current)
            queue += ([info["super"]] if info["super"] else []) + info["interfaces"]
        return seen

    def resolve(self, dotted):
        """Internal name of a class written with dots ('a.b.Outer.Inner' or 'a.b.Outer$Inner'), or None."""
        name = dotted.replace(".", "/")
        while True:
            if name in self.where:
                return name
            head, slash, tail = name.rpartition("/")
            if not slash:
                return None
            name = head + "$" + tail


# ------------------------------------------------------------------------------------------------ Java source

def strip_comments(text):
    """The text without // and /* */ comments; string and character literals are kept as they are."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            out.append(" ")
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


class ClassRef(str):
    """A class literal (Foo.class) in an annotation; the text is the name as written."""


class Annotation:
    def __init__(self, name, args):
        self.name, self.args = name, args

    def get(self, key, default=None):
        return self.args.get(key, default)


class Reader:
    """A small parser for the arguments of an annotation: strings, arrays, class literals, nested annotations and
    anything else as plain text."""

    def __init__(self, text, pos):
        self.text, self.pos = text, pos

    def skip(self):
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1

    def peek(self):
        self.skip()
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def string(self):
        out, self.pos = [], self.pos + 1
        while self.pos < len(self.text) and self.text[self.pos] != '"':
            if self.text[self.pos] == "\\":
                self.pos += 1
                out.append({"n": "\n", "t": "\t"}.get(self.text[self.pos], self.text[self.pos]))
            else:
                out.append(self.text[self.pos])
            self.pos += 1
        self.pos += 1
        return "".join(out)

    def value(self):
        c = self.peek()
        if c == '"':
            first = self.string()
            while self.peek() == "+":                      # "a" + "b"
                self.pos += 1
                self.skip()
                first += self.string() if self.peek() == '"' else ""
            return first
        if c == "{":
            self.pos += 1
            items = []
            while self.peek() not in ("}", ""):
                items.append(self.value())
                if self.peek() == ",":
                    self.pos += 1
            self.pos += 1
            return items
        if c == "@":
            return self.annotation()
        start, depth = self.pos, 0
        while self.pos < len(self.text):
            ch = self.text[self.pos]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                if depth == 0:
                    break
                depth -= 1
            elif ch == "," and depth == 0:
                break
            self.pos += 1
        raw = self.text[start:self.pos].strip()
        return ClassRef(raw[:-6]) if raw.endswith(".class") else raw

    def annotation(self):
        self.skip()
        self.pos += 1                                           # '@'
        start = self.pos
        while self.pos < len(self.text) and (self.text[self.pos].isalnum() or self.text[self.pos] in "_."):
            self.pos += 1
        name = self.text[start:self.pos].rsplit(".", 1)[-1]
        args = {}
        if self.peek() == "(":
            self.pos += 1
            while self.peek() not in (")", ""):
                match = re.match(r"([A-Za-z_]\w*)\s*=(?!=)", self.text[self.pos:])
                if match:
                    self.pos += match.end()
                    args[match.group(1)] = self.value()
                else:
                    args["value"] = self.value()
                if self.peek() == ",":
                    self.pos += 1
            self.pos += 1
        return Annotation(name, args)


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


INJECTORS = {"Inject", "Redirect", "ModifyArg", "ModifyArgs", "ModifyVariable", "ModifyConstant",
             "ModifyExpressionValue", "WrapOperation", "WrapWithCondition", "WrapMethod", "ModifyReturnValue",
             "ModifyReceiver"}
MEMBERS = {"Shadow", "Accessor", "Invoker"}
ANNOTATION = re.compile(r"@(" + "|".join(sorted(INJECTORS | MEMBERS | {"Mixin", "Pseudo", "Overwrite"})) + r")\b")


def next_member(text, pos):
    """(kind, name) of the field or method declared after an annotation: the annotations in between are skipped."""
    annotation_ahead = re.compile(r"\s*(?=@)")
    while True:
        match = annotation_ahead.match(text, pos)
        if not match:
            break
        reader = Reader(text, match.end())
        reader.annotation()
        pos = reader.pos
    end = re.search(r"[;{=]", text[pos:])
    head = text[pos:pos + (end.start() if end else 200)]
    if "(" in head:
        found = re.findall(r"([A-Za-z_$][\w$]*)\s*\(", head)
        return "method", found[0] if found else None
    found = re.findall(r"[A-Za-z_$][\w$]*", head)
    return "field", found[-1] if found else None


def parse_source(text):
    """[{'targets': [class literal or name], 'pseudo': bool, 'string_targets': [...], 'injectors': [Annotation + member]}] for every
    @Mixin class of a Java file, plus its imports as {simple name: dotted name}."""
    text = strip_comments(text)
    imports = {m.group(2): m.group(1) + "." + m.group(2)
               for m in re.finditer(r"^\s*import\s+(?!static\b)([\w.]+)\.(\w+)\s*;", text, re.M)}
    marks = [m for m in ANNOTATION.finditer(text) if m.group(1) == "Mixin"]
    mixins = []
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        reader = Reader(text, mark.start())
        mixin = reader.annotation()
        start = marks[index - 1].end() if index else 0
        declaration = re.compile(r"\bclass\b").search(text, reader.pos)
        entry = {"mixin": mixin, "pseudo": "@Pseudo" in text[start:declaration.start() if declaration else reader.pos],
                 "injectors": []}
        for found in ANNOTATION.finditer(text, reader.pos, end):
            if found.group(1) in ("Mixin", "Pseudo"):
                continue
            annotation = Reader(text, found.start()).annotation()
            kind, name = next_member(text, found.start())
            entry["injectors"].append({"annotation": annotation, "member_kind": kind, "member_name": name})
        mixins.append(entry)
    return mixins, imports


# ------------------------------------------------------------------------------------------------ the checks

SELECTOR = re.compile(r"^(?:L(?P<owner>[^;()]+);)?(?P<name>[^(]*)(?P<desc>\(.*)?$")
TARGET = re.compile(r"^(?:L(?P<owner>[^;()]+);|(?P<dot>[\w/$]+)\.)?(?P<name>[^(:;]+)(?:(?P<desc>\(.*)|:(?P<fdesc>.+))?$")


def select_methods(info, selector):
    """The methods of a class a Mixin "method" string selects."""
    match = SELECTOR.match(selector)
    if not match:
        return []
    owner, name, desc = match.group("owner"), match.group("name"), match.group("desc")
    if owner and owner != info["name"]:
        return []
    return [m for m in info["methods"]
            if fnmatch.fnmatchcase(m["name"], name) and (not desc or m["desc"] == desc or m["desc"].startswith(desc))]


def count_sites(methods, at_kind, target, classes):
    """How many instructions of the methods an @At of the given kind with that target would match."""
    match = TARGET.match(target or "")
    if not match:
        return None
    owner = match.group("owner") or match.group("dot")
    name, desc, fdesc = match.group("name"), match.group("desc"), match.group("fdesc")
    sites = 0
    for method in methods:
        if at_kind in ("INVOKE", "INVOKE_ASSIGN"):
            for o, n, d in method["invokes"]:
                if n == name and (not owner or o == owner) and (not desc or d == desc or d.startswith(desc)):
                    sites += 1
        elif at_kind == "FIELD":
            for _op, o, n, d in method["fields"]:
                if n == name and (not owner or o == owner) and (not fdesc or d == fdesc):
                    sites += 1
        elif at_kind == "NEW":
            sites += sum(1 for c in method["news"] if c == (target or "").replace(".", "/"))
        elif at_kind == "INVOKE_STRING":
            sites += sum(1 for s in method["strings"] if s == name or s == target)
    return sites


def check_injector(item, target, classes):
    """[(status, text)] for one injector or member annotation against the target class; status is ok, MISSING or
    unchecked."""
    annotation, label = item["annotation"], "@" + item["annotation"].name
    info = classes.get(target)
    if annotation.name in MEMBERS:
        return check_member(item, target, classes)
    results = []
    for selector in as_list(annotation.get("method")):
        methods = select_methods(info, selector)
        if not methods:
            results.append(("MISSING", f"{label} {selector}: the class has no such method"))
            continue
        ats = [a for a in as_list(annotation.get("at")) if isinstance(a, Annotation)]
        if annotation.name == "ModifyConstant" or not ats:
            results.append(("ok", f"{label} {selector}"))
            continue
        for at in ats:
            kind = str(at.get("value", "")).split(".")[-1]
            target_text = at.get("target")
            ordinal = at.get("ordinal")
            if kind in ("HEAD", "RETURN", "TAIL"):
                results.append(("ok", f"{label} {selector} at {kind}"))
            elif kind in ("INVOKE", "INVOKE_ASSIGN", "INVOKE_STRING", "FIELD", "NEW"):
                sites = count_sites(methods, kind, target_text, classes)
                try:
                    wanted = int(ordinal) if ordinal is not None else -1
                except ValueError:
                    wanted = -1
                if sites is None:
                    results.append(("unchecked", f"{label} {selector} at {kind} {target_text}: target not understood"))
                elif sites == 0:
                    results.append(("MISSING", f"{label} {selector} at {kind} {target_text}: no such instruction in the method"))
                elif wanted >= sites:
                    results.append(("MISSING", f"{label} {selector} at {kind} {target_text}: ordinal {wanted} but {sites} site(s)"))
                else:
                    results.append(("ok", f"{label} {selector} at {kind} {target_text} ({sites} site(s))"))
            else:
                results.append(("unchecked", f"{label} {selector} at {kind}"))
    if not as_list(annotation.get("method")):
        results.append(("unchecked", f"{label} on {item['member_name']}: no method string (name derived by Mixin)"))
    return results


def check_member(item, target, classes):
    annotation, label = item["annotation"], "@" + item["annotation"].name
    name = item["member_name"]
    if annotation.name == "Accessor" or annotation.name == "Invoker":
        explicit = annotation.get("value")
        if explicit:
            name = explicit
        else:
            name = re.sub(r"^(get|set|is|call|invoke)(?=[A-Z])", "", name or "")
            name = name[:1].lower() + name[1:]
    prefix = annotation.get("prefix")
    if annotation.name == "Shadow" and prefix and name and name.startswith(prefix):
        name = name[len(prefix):]
    if not name:
        return [("unchecked", f"{label}: no member name found")]
    for owner in classes.chain(target):
        info = classes.get(owner)
        if any(f[0] == name for f in info["fields"]) or any(m["name"] == name for m in info["methods"]):
            return [("ok", f"{label} {name}")]
    return [("MISSING", f"{label} {name}: no such field or method in {target.replace('/', '.')} or its supertypes")]


def mixin_targets(entry, imports, classes):
    """(internal names found in the jars, names that are not in the jars) of a mixin's targets."""
    found, absent = [], []
    mixin = entry["mixin"]
    names = []
    for ref in as_list(mixin.get("value")):
        if isinstance(ref, ClassRef):
            head, _, rest = str(ref).partition(".")
            names.append(imports[head] + ("." + rest if rest else "") if head in imports else str(ref))
    for text in as_list(mixin.get("targets")):
        names.append(str(text))
    for dotted in names:
        internal = classes.resolve(dotted)
        (found if internal else absent).append(internal or dotted)
    return found, absent


def check_tree(src, classes):
    """The report for every .java file under src: [{'class', 'file', 'targets', 'ok', 'missing', 'lines'}]."""
    report = []
    for path in sorted(Path(src).rglob("*.java")):
        text = path.read_text(encoding="utf-8")
        if "@Mixin" not in text:
            continue
        mixins, imports = parse_source(text)
        for entry in mixins:
            found, absent = mixin_targets(entry, imports, classes)
            record = {"class": path.stem, "file": path.relative_to(src).as_posix(), "targets": [t.replace("/", ".") for t in found + absent],
                      "lines": [], "missing": [], "ok": True, "skipped": False}
            if not found:
                record["skipped"] = True
                record["lines"].append(("skipped", "target is not in the Minecraft jars" + (" (@Pseudo: another mod)" if entry["pseudo"] else "")))
                if not entry["pseudo"]:
                    record["missing"].append("target class " + ", ".join(absent) + " is not in the Minecraft jars")
                    record["ok"] = False
            for target in found:
                for item in entry["injectors"]:
                    for status, line in check_injector(item, target, classes):
                        record["lines"].append((status, line))
                        if status == "MISSING":
                            record["missing"].append(line)
                            record["ok"] = False
            report.append(record)
    return report


def format_report(report):
    lines, counts = [], {"ok": 0, "MISSING": 0, "unchecked": 0, "skipped": 0}
    for record in report:
        lines.append(f"{record['class']} -> {', '.join(record['targets']) or '?'}")
        for status, text in record["lines"]:
            counts[status] = counts.get(status, 0) + 1
            lines.append(f"  {status:9} {text}")
    broken = [r["class"] for r in report if not r["ok"]]
    lines.append("")
    lines.append(f"{len(report)} mixin(s): {counts['ok']} injection(s) ok, {counts['MISSING']} MISSING, "
                 f"{counts['unchecked']} unchecked, {counts['skipped']} skipped")
    lines.append("mixins that will not work: " + (", ".join(broken) if broken else "none"))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", required=True, help="Java source tree with the mixins (Mojang names)")
    parser.add_argument("--jar", action="append", required=True, help="Minecraft jar (and others that hold mixin targets)")
    parser.add_argument("--json", help="write the report as JSON")
    parser.add_argument("--strict", action="store_true", help="exit 1 when a mixin has something missing")
    args = parser.parse_args(argv)
    classes = Classes([Path(j) for j in args.jar if Path(j).exists()])
    report = check_tree(args.src, classes)
    print("\n".join(format_report(report)))
    if args.json:
        Path(args.json).write_text(json.dumps({"mixins": [
            {"class": r["class"], "file": r["file"], "targets": r["targets"], "ok": r["ok"], "missing": r["missing"]}
            for r in report]}, indent=2), encoding="utf-8")
    return 1 if args.strict and any(not r["ok"] for r in report) else 0


if __name__ == "__main__":
    sys.exit(main())
