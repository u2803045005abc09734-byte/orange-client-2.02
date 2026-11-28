#!/usr/bin/env python3
"""Extracts OneConfig's nested jars into libs/oneconfig so OrangeGamma can be compiled against its Config API."""
import io, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_bundle

raw, version = make_bundle.modrinth_file("oneconfig", make_bundle.MODS["oneconfig"][0])
out = Path("libs/oneconfig")
out.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    for name in z.namelist():
        if name.startswith("META-INF/jars/") and name.endswith(".jar"):
            (out / Path(name).name).write_bytes(z.read(name))
print("OneConfig", version, "->", sorted(p.name for p in out.glob("*.jar"))[:6], "...")
