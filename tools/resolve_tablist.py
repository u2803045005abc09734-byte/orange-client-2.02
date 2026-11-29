#!/usr/bin/env python3
"""Writes tablist_uuids.json (names shown in the VanillaHUD tab list preview) with real Mojang UUIDs."""
import json, sys, urllib.request

NAMES = ["CleanOrange", "Kiwi_og7", "yi1x"]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "orange-client-bundle"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())

def dashed(h):
    h = h.replace("-", "")
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"

def lookup(name):
    try:
        return dashed(fetch(f"https://api.mojang.com/users/profiles/minecraft/{name}")["id"]), name
    except Exception as exc:
        print(f"mojang lookup failed for {name}: {exc}", file=sys.stderr)
    try:
        pl = fetch(f"https://playerdb.co/api/player/minecraft/{name}")["data"]["player"]
        return dashed(pl["id"]), pl.get("username", name)
    except Exception as exc:
        print(f"playerdb lookup failed for {name}: {exc}", file=sys.stderr)
    return None

entries = []
for n in NAMES:
    r = lookup(n)
    if r:
        entries.append({"name": "Yi1x" if n == "yi1x" else r[1], "id": r[0]})
if len(entries) < 2:
    print("Could not resolve enough names; leaving tablist_uuids.json untouched", file=sys.stderr)
    sys.exit(0)
with open("tablist_uuids.json", "w", encoding="utf-8") as f:
    json.dump(entries, f, indent=2)
    f.write("\n")
print(json.dumps(entries, indent=2))
