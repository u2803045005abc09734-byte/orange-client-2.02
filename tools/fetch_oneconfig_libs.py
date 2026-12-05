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
# LegacyHud (used by the Keystrokes HUD) lives in OneConfig's own jar, not in one of the nested jars.
(out / "oneconfig-main.jar").write_bytes(raw)
print("OneConfig", version, "->", sorted(p.name for p in out.glob("*.jar"))[:6], "...")

# PolyCompose carries the Compose runtime that OneConfig's Hud classes reference in their signatures.
try:
    raw, version = make_bundle.modrinth_file("polycompose", None)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        (out / "polycompose-main.jar").write_bytes(raw)
        for name in z.namelist():
            if name.startswith("META-INF/jars/") and name.endswith(".jar"):
                (out / ("pc-" + Path(name).name)).write_bytes(z.read(name))
    print("PolyCompose", version)
except Exception as exc:
    print("PolyCompose not fetched:", exc)
