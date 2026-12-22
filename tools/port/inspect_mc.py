#!/usr/bin/env python3
"""Looks things up in the Minecraft and Fabric API jars that a Gradle build in port26/ has downloaded.

    inspect_mc.py <queries file>

The shell of the development session cannot download Minecraft, so the CI job runs this after a failed compile and the
answers come back through the job log. One query per line, '#' starts a comment:

    find <text>        classes whose simple name contains the text (case-insensitive)
    pkg <package>      classes of a package, e.g. net.minecraft.client.gui
    javap <class>      public members of a class (javap -public), fully qualified, inner classes with $
    javapp <class>     like javap, including private members
    code <class> <text>    the bytecode of the methods of a class whose header contains the text
    uses <text>        Minecraft classes whose constant pool holds the text (a method or string they call or contain)
    calls <class> <text>   the methods of a class (javap -c -p) with the instructions that mention the text
    grep <class> <regex>   lines of javap -p of a class that match the regular expression
    resfind <text>     resource files (not classes) in the jars whose path contains the text
    res <text>         the content of up to three such files (shaders, json, ...)
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOTS = [Path.home() / ".gradle" / "caches", Path("port26") / ".gradle"]
WANTED = re.compile(r"^(net/minecraft/|com/mojang/|net/fabricmc/fabric/)")


def find_jars():
    jars = []
    for root in ROOTS:
        if root.exists():
            jars += [p for p in root.rglob("*.jar") if p.stat().st_size > 20_000]
    return sorted(set(jars))


def index(jars):
    """({internal class name: jar}, [jars that hold Minecraft or Fabric classes])"""
    classes, useful = {}, []
    for jar in jars:
        try:
            with zipfile.ZipFile(jar) as archive:
                names = [n[:-6] for n in archive.namelist() if n.endswith(".class") and WANTED.match(n)]
        except (zipfile.BadZipFile, OSError):
            continue
        if names:
            useful.append(jar)
            for name in names:
                classes.setdefault(name, jar)
    return classes, useful


def jars_for(argv):
    """The jars of the compile classpath (port26/build/compile-classpath.txt) plus the Minecraft jar of --mc; without
    them every jar in the Gradle caches, which may include older Minecraft or Fabric API versions."""
    options = dict(zip(argv[2::2], argv[3::2]))
    listed = Path(options.get("--classpath", "port26/build/compile-classpath.txt"))
    jars = []
    if listed.exists():
        jars = [Path(l.strip()) for l in listed.read_text(encoding="utf-8").splitlines() if l.strip().endswith(".jar")]
    if "--mc" in options:
        jar = Path.home() / ".gradle" / "caches" / "fabric-loom" / options["--mc"] / "minecraft-client.jar"
        if jar.exists() and jar not in jars:
            jars.append(jar)
    return [j for j in jars if j.exists()] or find_jars()


def main(argv):
    queries = [l.strip() for l in Path(argv[1]).read_text(encoding="utf-8").splitlines()]
    classes, useful = index(jars_for(argv))
    minecraft = [j for j in useful if any(n == "net/minecraft/client/Minecraft" for n, jar in classes.items() if jar == j)]
    print(f"{len(classes)} classes in {len(useful)} jars; Minecraft jar: {[str(j) for j in minecraft]}")
    classpath = ":".join(str(j) for j in useful)
    for query in queries:
        if not query or query.startswith("#"):
            continue
        kind, _, arg = query.partition(" ")
        arg = arg.strip()
        print(f"\n### {query}")
        if kind == "find":
            term = arg.lower()
            hits = sorted(n for n in classes if term in n.rsplit("/", 1)[-1].lower())
            for name in hits[:80]:
                print("  " + name.replace("/", "."))
            if len(hits) > 80:
                print(f"  ... {len(hits) - 80} more")
            if not hits:
                print("  (nothing)")
        elif kind == "pkg":
            prefix = arg.replace(".", "/") + "/"
            hits = sorted(n for n in classes if n.startswith(prefix) and "/" not in n[len(prefix):] and "$" not in n)
            for name in hits:
                print("  " + name.rsplit("/", 1)[-1])
            if not hits:
                print("  (nothing)")
        elif kind in ("javap", "javapp"):
            flag = "-public" if kind == "javap" else "-private"
            result = subprocess.run(["javap", flag, "-cp", classpath, arg], capture_output=True, text=True)
            print(result.stdout.rstrip() or result.stderr.rstrip())
        elif kind == "uses":
            needle = arg.encode("utf-8")
            hits = []
            for jar in minecraft:
                with zipfile.ZipFile(jar) as archive:
                    for name, owner in sorted(classes.items()):
                        if owner == jar and name.startswith("net/minecraft/client/") and needle in archive.read(name + ".class"):
                            hits.append(name)
            for name in hits[:60]:
                print("  " + name.replace("/", "."))
            print("  (nothing)" if not hits else f"  {len(hits)} class(es)")
        elif kind == "code":
            target, _, text = arg.partition(" ")
            result = subprocess.run(["javap", "-c", "-p", "-cp", classpath, target], capture_output=True, text=True)
            show = False
            for line in result.stdout.splitlines():
                if re.match(r"^  \S", line):
                    show = text in line
                if show:
                    print(line)
            if not result.stdout:
                print(result.stderr.rstrip())
        elif kind == "calls":
            target, _, text = arg.partition(" ")
            result = subprocess.run(["javap", "-c", "-p", "-cp", classpath, target], capture_output=True, text=True)
            header = None
            shown = False
            for line in result.stdout.splitlines():
                if re.match(r"^  \S.*\);?$|^  \S.*;$", line) and not line.startswith("   "):
                    header, shown = line, False
                elif text in line:
                    if header and not shown:
                        print(header)
                        shown = True
                    print("    " + line.strip())
            if not result.stdout:
                print(result.stderr.rstrip())
        elif kind == "grep":
            target, _, pattern = arg.partition(" ")
            result = subprocess.run(["javap", "-p", "-cp", classpath, target], capture_output=True, text=True)
            hits = [l.strip() for l in result.stdout.splitlines() if re.search(pattern or ".", l)]
            for line in hits[:120]:
                print("  " + line)
            print(result.stderr.rstrip() if not result.stdout else f"  ({len(hits)} line(s))")
        elif kind in ("resfind", "res"):
            hits = []
            for jar in useful:
                with zipfile.ZipFile(jar) as archive:
                    hits += [(jar, n) for n in archive.namelist() if arg in n and not n.endswith((".class", "/"))]
            if not hits:
                print("  (nothing)")
            for jar, name in hits[: 80 if kind == "resfind" else 3]:
                if kind == "resfind":
                    print(f"  {name}")
                    continue
                print(f"--- {name}")
                with zipfile.ZipFile(jar) as archive:
                    print("\n".join(archive.read(name).decode("utf-8", "replace").splitlines()[:250]))
        else:
            print("  unknown query")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
