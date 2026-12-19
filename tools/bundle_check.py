#!/usr/bin/env python3
"""Static checks for a set of Fabric mod jars, without starting Minecraft.

Used by make_bundle.py (to leave out a mod that cannot load on a version) and by
verify_bundle.py (as the gate before anything is published). The rules follow what
Fabric Loader checks at startup: every mod's `depends` must be satisfied by the
Minecraft version, the loader, or another mod of the set (nested jars included). A nested mod that cannot
load is skipped, which only matters to the mods that need it.
"""
import io
import json
import re
import zipfile

# Ids Fabric itself provides. `java` is not checked here: the launcher picks the Java.
BUILTIN_IDS = {"minecraft", "java", "fabricloader", "fabric-loader"}


# ---- version predicates ---------------------------------------------------------------------------------------------

def parse_version(text):
    """(numbers, is_pre_release) for 1.21.11, 26.1.2, 0.141.6+1.21.11, 2.0.0-beta.1 ... or None."""
    if not isinstance(text, str):
        return None
    text = text.strip().split("+", 1)[0]
    core, dash, _ = text.partition("-")
    numbers = []
    for part in core.split("."):
        if not part.isdigit():
            return None
        numbers.append(int(part))
    if not numbers:
        return None
    return tuple(numbers), bool(dash)


def _padded(a, b):
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)), b + (0,) * (size - len(b))


def _compare(left, right):
    """-1, 0, 1 for two parsed versions (a pre-release sorts below its release)."""
    a, b = _padded(left[0], right[0])
    if a != b:
        return -1 if a < b else 1
    if left[1] != right[1]:
        return -1 if left[1] else 1
    return 0


def _comparator_holds(token, version):
    """One comparator such as `>=1.21`, `~1.21.1`, `1.21.x`, `*`. Unreadable ones count as satisfied."""
    token = token.strip()
    if token in ("", "*"):
        return True
    for operator in (">=", "<=", ">", "<", "=", "~", "^"):
        if token.startswith(operator):
            break
    else:
        operator = ""
    wanted_text = token[len(operator):]

    if re.search(r"(^|\.)[xX*]($|\.)", wanted_text):
        prefix = []
        for part in wanted_text.split("."):
            if part in ("x", "X", "*"):
                break
            if not part.isdigit():
                return True
            prefix.append(int(part))
        return version[0][: len(prefix)] == tuple(prefix)

    wanted = parse_version(wanted_text)
    if wanted is None:
        return True
    order = _compare(version, wanted)
    if operator == ">=":
        return order >= 0
    if operator == "<=":
        return order <= 0
    if operator == ">":
        return order > 0
    if operator == "<":
        return order < 0
    if operator in ("", "="):
        return order == 0
    numbers = wanted[0]
    if operator == "~":
        # ~1.21.1 -> >=1.21.1 <1.22.0 ; ~1 -> >=1 <2
        upper = (numbers[0], numbers[1] + 1) if len(numbers) >= 2 else (numbers[0] + 1,)
    else:
        # ^1.21.1 -> >=1.21.1 <2.0.0
        upper = (numbers[0] + 1,)
    return order >= 0 and _compare(version, (upper, False)) < 0


def satisfies(predicate, version_text):
    """Does `version_text` satisfy a Fabric `depends` value (a string, or a list of strings meaning "or")?"""
    version = parse_version(version_text)
    if version is None:
        return True
    options = predicate if isinstance(predicate, list) else [predicate]
    for option in options:
        if not isinstance(option, str):
            continue
        if all(_comparator_holds(token, version) for token in option.split()) or option.strip() in ("", "*"):
            return True
    return False if any(isinstance(o, str) for o in options) else True


# ---- reading jars ---------------------------------------------------------------------------------------------------

def _provided_ids(meta):
    ids = {meta.get("id")}
    for item in meta.get("provides", []) or []:
        if isinstance(item, str):
            ids.add(item)
        elif isinstance(item, dict):
            ids.add(item.get("id"))
    ids.discard(None)
    return ids


def read_mods(jar_bytes):
    """All mods inside a jar, the jar's own first, then nested jars at any depth.
    Each is {"meta": the fabric.mod.json dict, "nested": True/False}. A jar that is not a mod gives []."""
    mods = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(jar_bytes))
    except zipfile.BadZipFile:
        return mods
    with archive:
        try:
            meta = json.loads(archive.read("fabric.mod.json").decode("utf-8"))
            mods.append({"meta": meta, "nested": False})
        except (KeyError, ValueError):
            pass
        for name in archive.namelist():
            if name.lower().endswith(".jar"):
                for inner in read_mods(archive.read(name)):
                    mods.append({"meta": inner["meta"], "nested": True})
    return mods


def is_visible_in_mod_menu(meta):
    """True when Mod Menu lists this mod by default: no `library` badge and no parent entry."""
    modmenu = (meta.get("custom") or {}).get("modmenu") or {}
    badges = modmenu.get("badges") or []
    return "library" not in badges and not modmenu.get("parent")


# ---- the dependency check -------------------------------------------------------------------------------------------

def _problems_for(mods, provided, minecraft, loader_version):
    problems = []
    for entry in mods:
        meta = entry["meta"]
        name = meta.get("id", "?")
        for dep_id, predicate in (meta.get("depends") or {}).items():
            if dep_id == "minecraft":
                if minecraft and not satisfies(predicate, minecraft):
                    problems.append(f"{name} needs minecraft {predicate}, this is {minecraft}")
            elif dep_id in ("fabricloader", "fabric-loader"):
                if loader_version and not satisfies(predicate, loader_version):
                    problems.append(f"{name} needs fabricloader {predicate}, this is {loader_version}")
            elif dep_id == "java":
                continue
            elif dep_id not in provided:
                problems.append(f"{name} needs {dep_id} {predicate}, which is not in the bundle")
            else:
                have = provided[dep_id]
                if have and not satisfies(predicate, have):
                    problems.append(f"{name} needs {dep_id} {predicate}, the bundle has {have}")
        for dep_id, predicate in (meta.get("breaks") or {}).items():
            have = provided.get(dep_id)
            if have is not None and dep_id not in BUILTIN_IDS and have and satisfies(predicate, have):
                problems.append(f"{name} breaks with {dep_id} {have}")
    return problems


def check_set(jars, minecraft, loader_version=None, skipped=None):
    """jars: {path: bytes}. Returns (kept, dropped): kept is a list of paths that can load together,
    dropped is {path: [reasons]} for the jars that cannot (their dependents are dropped as well).

    Several mods with the same id are alternatives, as in Fabric Loader: the Ornithe Standard Libraries carry
    one build of every module per Minecraft range, and only the one that fits is used. A mod id works when
    at least one of its builds can load.

    A jar is dropped when its own mod cannot load. A mod nested inside it that has no build that can load is
    only skipped: the Ornithe Standard Libraries are one file for every Minecraft version from a1.0.4 to 1.14.4,
    and a module such as osl-datagen has builds for 1.13 and 1.14 only, yet the file loads on 1.8.9. Whatever
    needs a skipped module is dropped, because nothing provides it any more.

    `skipped`, when given, is a list that receives (path, mod id) for every nested mod that is skipped."""
    infos = {path: read_mods(data) for path, data in jars.items()}
    kept = [path for path in jars if infos[path]]
    dropped = {path: ["not a Fabric mod (no fabric.mod.json)"] for path in jars if not infos[path]}

    while True:
        candidates = [(path, index, entry) for path in kept for index, entry in enumerate(infos[path])]
        valid = list(candidates)
        problems_of = {}
        while True:   # what a build needs may only be provided by builds that can load themselves
            provided = {}
            for _path, _index, entry in valid:
                for provided_id in _provided_ids(entry["meta"]):
                    provided.setdefault(provided_id, entry["meta"].get("version"))
            problems_of = {}
            still = []
            for path, index, entry in candidates:
                problems = _problems_for([entry], provided, minecraft, loader_version)
                if problems:
                    problems_of[(path, index)] = problems
                else:
                    still.append((path, index, entry))
            if len(still) == len(valid):
                break
            valid = still
        working_ids = {entry["meta"].get("id") for _path, _index, entry in valid}

        newly = {}
        for path in kept:
            reasons = []
            for index, entry in enumerate(infos[path]):
                if entry["nested"] or entry["meta"].get("id") in working_ids:
                    continue
                reasons += problems_of.get((path, index)) or [f"{entry['meta'].get('id')} cannot load"]
            if reasons:
                newly[path] = reasons
        if not newly:
            if skipped is not None:
                for path in kept:
                    for entry in infos[path]:
                        mod_id = entry["meta"].get("id")
                        if entry["nested"] and mod_id not in working_ids and (path, mod_id) not in skipped:
                            skipped.append((path, mod_id))
            return kept, dropped
        for path, reasons in newly.items():
            dropped[path] = reasons
        kept = [path for path in kept if path not in newly]
