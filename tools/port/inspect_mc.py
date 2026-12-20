#!/usr/bin/env python3
"""Looks things up in the Minecraft and Fabric API jars that a Gradle build in port26/ has downloaded.

    inspect_mc.py <queries file>

The shell of the development session cannot download Minecraft, so the CI job runs this after a failed compile and the
answers come back through the job log. One query per line, '#' starts a comment:

    find <text>        classes whose simple name contains the text (case-insensitive)
    pkg <package>      classes of a package, e.g. net.minecraft.client.gui
    javap <class>      public members of a class (javap -public), fully qualified, inner classes with $
    javapp <class>     like javap, including protected and package-private members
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


def main(argv):
    queries = [l.strip() for l in Path(argv[1]).read_text(encoding="utf-8").splitlines()]
    classes, useful = index(find_jars())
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
            flag = "-public" if kind == "javap" else "-protected"
            result = subprocess.run(["javap", flag, "-cp", classpath, arg], capture_output=True, text=True)
            print(result.stdout.rstrip() or result.stderr.rstrip())
        else:
            print("  unknown query")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
