#!/usr/bin/env python3
"""Checks for verify_bundle.py, the gate that runs before the launcher bundle is published.

Run:  python3 tools/test_verify_bundle.py

A small but complete dist/ is built with make_bundle.py against a pretend Modrinth, then damaged in
the ways that would break the launcher.
"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_bundle  # noqa: E402
import verify_bundle  # noqa: E402
from test_make_bundle import FakeModrinth, fake_args, make_jar, mod  # noqa: E402


def make_dist(tmp):
    """dist/ with the pinned 1.21.11 bundle (just the core) and a 26.1.2 bundle (fabric-api + stand-in core)."""
    make_bundle._stored.clear()
    core = tmp / "core-1.21.11.jar"
    core.write_bytes(make_jar({"schemaVersion": 1, "id": "orange", "version": "1.1.2", "name": "OrangeClient"}))
    args = fake_args(tmp)
    registry = {"fabric-api": {"26.1.2": [("0.150.0", "release", mod("fabric-api", ">=26"))]}}
    fake = FakeModrinth(registry)

    versions = {}
    with mock.patch.object(make_bundle, "get_json", fake.get_json), \
            mock.patch.object(make_bundle, "get_bytes", fake.get_bytes):
        with mock.patch.object(make_bundle, "MODS", {}), mock.patch.object(make_bundle, "LIBS", {}), \
                mock.patch.object(make_bundle, "LOCAL_MODS", {}), contextlib.redirect_stdout(io.StringIO()):
            entry, _ = make_bundle.build_target(make_bundle.Target("1.21.11", "fabric", pinned=True), args, "0.18.4")
        versions.setdefault("1.21.11", {}).setdefault("fabric", []).append(entry)
        with contextlib.redirect_stdout(io.StringIO()):
            entry, _ = make_bundle.build_target(make_bundle.Target("26.1.2", "fabric"), args, "0.18.5")
        versions.setdefault("26.1.2", {}).setdefault("fabric", []).append(entry)

    (args.out_dir / "metadata.json").write_text(json.dumps({"versions": versions}, indent=2), encoding="utf-8")
    return args.out_dir


def rewrite_mrpack(dist, name, change):
    """Open an mrpack, let change(index) edit its index, and keep metadata.json consistent with the new file."""
    path = dist / name
    with zipfile.ZipFile(path) as archive:
        index = json.loads(archive.read("modrinth.index.json"))
    change(index)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("modrinth.index.json", json.dumps(index))
    metadata_path = dist / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    for loaders in metadata["versions"].values():
        for entries in loaders.values():
            for entry in entries:
                if entry["path"] == "/" + name:
                    entry["sha1"] = hashlib.sha1(path.read_bytes()).hexdigest()
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")


class VerifyBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="verify-test-"))
        self.dist = make_dist(self.tmp)

    def run_verify(self):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["verify_bundle.py", str(self.dist)]), contextlib.redirect_stdout(out):
            try:
                verify_bundle.main()
            except SystemExit as stop:
                return str(stop.code), out.getvalue()
        return None, out.getvalue()

    def test_a_good_dist_passes_and_lists_every_bundle(self):
        stop, out = self.run_verify()

        self.assertIsNone(stop, out)
        self.assertIn("1.21.11/fabric", out)
        self.assertIn("26.1.2/fabric", out)
        self.assertIn("bundle check passed", out)

    def test_a_missing_bundle_file_stops_the_publish(self):
        (self.dist / "orange-client-26.1.2.mrpack").unlink()

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("is missing", out)

    def test_a_bundle_that_differs_from_the_catalog_hash_stops_the_publish(self):
        metadata_path = self.dist / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["versions"]["26.1.2"]["fabric"][0]["sha1"] = "0" * 40
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("does not match the hash", out)

    def test_a_jar_with_a_wrong_hash_stops_the_publish(self):
        asset = next(self.dist.glob("fabric-api*.jar"))
        asset.write_bytes(asset.read_bytes() + b"x")

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("hash differs", out)

    def test_a_jar_that_was_never_written_stops_the_publish(self):
        next(self.dist.glob("fabric-api*.jar")).unlink()

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("was not written", out)

    def test_a_catalog_without_the_pinned_version_stops_the_publish(self):
        metadata_path = self.dist / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        del metadata["versions"]["1.21.11"]
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("no bundle for 1.21.11", out)

    def test_an_index_for_another_minecraft_version_stops_the_publish(self):
        rewrite_mrpack(self.dist, "orange-client-26.1.2.mrpack",
                       lambda index: index["dependencies"].update({"minecraft": "26.2"}))

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("the index says Minecraft 26.2", out)

    def test_a_second_visible_mod_menu_entry_stops_the_publish(self):
        # A mod that did not get the library badge would show up next to OrangeClient
        loud = make_jar({"schemaVersion": 1, "id": "loud", "version": "1", "name": "Loud"})
        asset = self.dist / "loud-26.1.2.jar"
        asset.write_bytes(loud)

        def add(index):
            index["files"].append({
                "path": "mods/loud.jar",
                "hashes": {"sha1": hashlib.sha1(loud).hexdigest()},
                "downloads": ["https://example.invalid/bundle/loud-26.1.2.jar"],
                "fileSize": len(loud),
            })

        rewrite_mrpack(self.dist, "orange-client-26.1.2.mrpack", add)

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("Mod Menu would list", out)

    def test_a_visible_mod_nested_in_another_jar_stops_the_publish(self):
        # Mod Menu also lists mods that travel inside another mod's jar
        outer = make_jar({"schemaVersion": 1, "id": "outer", "version": "1", "name": "Outer",
                          "custom": {"modmenu": {"badges": ["library"]}}},
                         nested={"META-INF/jars/inner.jar": {"schemaVersion": 1, "id": "inner", "version": "1", "name": "Inner"}})
        asset = self.dist / "outer-26.1.2.jar"
        asset.write_bytes(outer)

        def add(index):
            index["files"].append({
                "path": "mods/outer.jar",
                "hashes": {"sha1": hashlib.sha1(outer).hexdigest()},
                "downloads": ["https://example.invalid/bundle/outer-26.1.2.jar"],
                "fileSize": len(outer),
            })

        rewrite_mrpack(self.dist, "orange-client-26.1.2.mrpack", add)

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("mods/outer.jar (inner)", out)

    def test_a_bundle_without_the_orange_entry_stops_the_publish(self):
        rewrite_mrpack(self.dist, "orange-client-26.1.2.mrpack",
                       lambda index: index.update(files=[f for f in index["files"] if f["path"] != "mods/orange-client.jar"]))

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)
        self.assertIn("Mod Menu would list []", out)

    def test_something_that_is_not_a_mod_stops_the_publish(self):
        junk = b"not a jar at all"
        (self.dist / "junk-26.1.2.jar").write_bytes(junk)

        def add(index):
            index["files"].append({
                "path": "mods/junk.jar",
                "hashes": {"sha1": hashlib.sha1(junk).hexdigest()},
                "downloads": ["https://example.invalid/bundle/junk-26.1.2.jar"],
                "fileSize": len(junk),
            })

        rewrite_mrpack(self.dist, "orange-client-26.1.2.mrpack", add)

        stop, out = self.run_verify()

        self.assertIsNotNone(stop)


if __name__ == "__main__":
    unittest.main()
