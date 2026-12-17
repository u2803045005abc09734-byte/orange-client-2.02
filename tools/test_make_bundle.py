#!/usr/bin/env python3
"""Checks for what make_bundle.py does to the Mod Menu metadata of a jar.

Run:  python3 tools/test_make_bundle.py

Nothing here needs the network or a Minecraft install: the jars are tiny synthetic ones.
"""
import importlib.util
import io
import json
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("make_bundle", HERE / "make_bundle.py")
make_bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_bundle)


def make_jar(mod_json, nested=None):
    """A jar holding one fabric.mod.json, plus optional nested jars {path: mod_json}."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as jar:
        jar.writestr("fabric.mod.json", json.dumps(mod_json))
        for path, nested_json in (nested or {}).items():
            jar.writestr(path, make_jar(nested_json))
    return out.getvalue()


def mod_json_of(jar_bytes, name="fabric.mod.json"):
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as jar:
        return json.loads(jar.read(name).decode("utf-8"))


def nested_json_of(jar_bytes, path):
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as jar:
        return mod_json_of(jar.read(path))


class ModMenuMetadata(unittest.TestCase):
    def test_a_normal_mod_is_hidden_and_has_no_parent_entry(self):
        jar = make_jar({"schemaVersion": 1, "id": "polycrosshair", "name": "PolyCrosshair"})

        meta = mod_json_of(make_bundle.patch_zip(jar, "OrangeCrosshair", None, "polycrosshair"))

        self.assertEqual(meta["name"], "OrangeCrosshair")
        self.assertEqual(meta["custom"]["modmenu"]["badges"], ["library"])
        self.assertNotIn("parent", meta["custom"]["modmenu"])

    def test_existing_badges_stay_and_library_is_added_once(self):
        jar = make_jar({"id": "a", "name": "A", "custom": {"modmenu": {"badges": ["client", "library"]}}})

        meta = mod_json_of(make_bundle.patch_zip(jar, "A", None, "a"))

        self.assertEqual(meta["custom"]["modmenu"]["badges"], ["client", "library"])

    def test_other_custom_data_is_kept(self):
        jar = make_jar({
            "id": "a",
            "name": "A",
            "custom": {"other": {"x": 1}, "modmenu": {"links": {"modmenu.discord": "x"}}},
        })

        meta = mod_json_of(make_bundle.patch_zip(jar, "A", None, "a"))

        self.assertEqual(meta["custom"]["other"], {"x": 1})
        self.assertEqual(meta["custom"]["modmenu"]["links"], {"modmenu.discord": "x"})

    def test_a_malformed_badge_list_does_not_break_the_patch(self):
        jar = make_jar({"id": "a", "name": "A", "custom": {"modmenu": {"badges": "client"}}})

        meta = mod_json_of(make_bundle.patch_zip(jar, "A", None, "a"))

        self.assertEqual(meta["custom"]["modmenu"]["badges"], ["library"])

    def test_nested_jars_are_hidden_but_keep_a_parent_they_declare_themselves(self):
        jar = make_jar(
            {"id": "fabric-api", "name": "Fabric API"},
            nested={
                "META-INF/jars/fabric-api-base.jar": {
                    "id": "fabric-api-base",
                    "name": "Fabric API Base",
                    "custom": {"modmenu": {"parent": "fabric-api", "badges": ["library"]}},
                },
                "META-INF/jars/other.jar": {"id": "other", "name": "Other"},
            },
        )

        out = make_bundle.patch_zip(jar, "Fabric API", None, None)

        base = nested_json_of(out, "META-INF/jars/fabric-api-base.jar")
        self.assertEqual(base["custom"]["modmenu"]["parent"], "fabric-api")
        self.assertEqual(base["custom"]["modmenu"]["badges"], ["library"])
        other = nested_json_of(out, "META-INF/jars/other.jar")
        self.assertEqual(other["custom"]["modmenu"]["badges"], ["library"])
        self.assertNotIn("parent", other["custom"]["modmenu"])

    def test_the_visible_entry_is_a_root_entry_without_library_badge(self):
        jar = make_jar({
            "id": "orange",
            "name": "OrangeClient",
            "custom": {"modmenu": {"parent": "somebody", "badges": ["library", "client"]}},
        })

        meta = mod_json_of(make_bundle.patch_zip(jar, "OrangeClient", None, "orangegamma", visible=True))

        self.assertEqual(meta["name"], "OrangeClient")
        self.assertNotIn("parent", meta["custom"]["modmenu"])
        self.assertEqual(meta["custom"]["modmenu"]["badges"], ["client"])

    def test_the_visible_entry_without_any_badge_has_no_badge_list(self):
        jar = make_jar({"id": "orange", "name": "OrangeClient"})

        meta = mod_json_of(make_bundle.patch_zip(jar, "OrangeClient", None, "orangegamma", visible=True))

        self.assertNotIn("badges", meta["custom"]["modmenu"])

    def test_jars_nested_in_the_visible_entry_are_still_hidden(self):
        jar = make_jar({"id": "orange", "name": "OrangeClient"}, nested={"META-INF/jars/lib.jar": {"id": "lib", "name": "Lib"}})

        out = make_bundle.patch_zip(jar, "OrangeClient", None, "orangegamma", visible=True)

        self.assertNotIn("library", mod_json_of(out)["custom"].get("modmenu", {}).get("badges", []))
        self.assertEqual(nested_json_of(out, "META-INF/jars/lib.jar")["custom"]["modmenu"]["badges"], ["library"])

    def test_exactly_one_entry_of_a_whole_bundle_is_visible(self):
        mods = {
            "orange": ("OrangeClient", True),
            "oneconfig": ("OrangeConfig", False),
            "polyblur": ("OrangeBlur", False),
            "modmenu": ("Mod Menu", False),
            "fabric-api": ("Fabric API", False),
        }
        visible = []
        for mod_id, (name, is_visible) in mods.items():
            jar = make_jar({"id": mod_id, "name": name})
            meta = mod_json_of(make_bundle.patch_zip(jar, name, None, None, visible=is_visible))
            modmenu = meta["custom"]["modmenu"] if "modmenu" in meta.get("custom", {}) else {}
            if "library" not in modmenu.get("badges", []) and "parent" not in modmenu:
                visible.append(mod_id)

        self.assertEqual(visible, ["orange"])


# ---- a whole build, with a pretend Modrinth ---------------------------------------------------------------------------

import tempfile
import urllib.error
import urllib.parse
from unittest import mock


class FakeModrinth:
    """registry: {slug: {minecraft version: [(version number, type, fabric.mod.json dict), ...]}} (newest first)."""

    def __init__(self, registry):
        self.registry = registry
        self.blobs = {}

    def get_json(self, url):
        parsed = urllib.parse.urlparse(url)
        slug = parsed.path.split("/")[3]
        if slug not in self.registry:
            raise urllib.error.HTTPError(url, 404, "not found", None, None)
        query = urllib.parse.parse_qs(parsed.query)
        mc = json.loads(query["game_versions"][0])[0]
        out = []
        for number, kind, meta in self.registry[slug].get(mc, []):
            blob_url = f"fake://{slug}/{mc}/{number}"
            self.blobs[blob_url] = make_jar(meta)
            out.append({
                "version_number": number,
                "version_type": kind,
                "files": [{"primary": True, "url": blob_url, "filename": f"{slug}-{number}.jar"}],
            })
        return out

    def get_bytes(self, url):
        return self.blobs[url]


def mod(mod_id, minecraft, extra=None):
    meta = {"schemaVersion": 1, "id": mod_id, "version": "1.0.0", "name": mod_id,
            "depends": {"minecraft": minecraft, "fabricloader": ">=0.15"}}
    meta.update(extra or {})
    return meta


def fake_args(tmp, cores=None):
    args = make_bundle.Args()
    args.jar = str(tmp / "core-1.21.11.jar")
    args.base_url = "https://example.invalid/bundle"
    args.out_dir = tmp / "dist"
    args.out_dir.mkdir()
    args.version_id = "1.1.2+1"
    args.cores = cores
    args.core_version = "1.1.2"
    return args


class MultiVersionBuild(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bundle-test-"))
        make_bundle._stored.clear()

    def build(self, registry, mc="26.1.2", cores=None, loader="fabric"):
        fake = FakeModrinth(registry)
        args = fake_args(self.tmp, cores)
        with mock.patch.object(make_bundle, "get_json", fake.get_json), \
                mock.patch.object(make_bundle, "get_bytes", fake.get_bytes):
            return make_bundle.build_target(make_bundle.Target(mc, loader), args, "0.18.5"), args

    def index_of(self, args, mc):
        with zipfile.ZipFile(args.out_dir / f"orange-client-{mc}.mrpack") as archive:
            return json.loads(archive.read("modrinth.index.json"))

    def test_mods_without_a_build_are_left_out_and_the_core_is_a_stand_in(self):
        registry = {
            "fabric-api": {"26.1.2": [("0.150.0", "release", mod("fabric-api", ">=26", {"provides": ["fabric"]}))]},
            "modmenu": {"26.1.2": [("20.0.0", "release", mod("modmenu", ">=26", {"depends": {
                "minecraft": ">=26", "fabricloader": ">=0.15", "fabric-api": "*"}}))]},
            "polycrosshair": {"1.21.1": [("2.0.0", "release", mod("polycrosshair", "1.21.1"))]},
        }

        (entry, summary), args = self.build(registry)

        self.assertEqual(entry["path"], "/orange-client-26.1.2.mrpack")
        index = self.index_of(args, "26.1.2")
        paths = sorted(f["path"] for f in index["files"])
        self.assertEqual(paths, ["mods/fabric-api.jar", "mods/mod-menu.jar", "mods/orange-client.jar"])
        self.assertEqual(index["dependencies"], {"minecraft": "26.1.2", "fabric-loader": "0.18.5"})
        self.assertIn("stand-in", summary[0])
        self.assertIn("polycrosshair", summary[0])
        # Every asset the index points at exists, with the hash the index states
        for item in index["files"]:
            asset = args.out_dir / item["downloads"][0].rsplit("/", 1)[1]
            self.assertEqual(make_bundle.hashlib.sha1(asset.read_bytes()).hexdigest(), item["hashes"]["sha1"])

    def test_a_mod_built_for_another_minecraft_version_is_dropped(self):
        registry = {
            "fabric-api": {"26.1.2": [("0.150.0", "release", mod("fabric-api", ">=26"))]},
            "polyblur": {"26.1.2": [("2.2.11", "release", mod("polyblur", "1.21.11"))]},
        }

        (entry, summary), args = self.build(registry)

        paths = sorted(f["path"] for f in self.index_of(args, "26.1.2")["files"])
        self.assertNotIn("mods/orange-blur.jar", paths)
        self.assertIn("mods/orange-blur.jar", summary[0])

    def test_a_beta_is_used_only_when_there_is_no_release(self):
        registry = {
            "fabric-api": {"26.1.2": [("0.151.0-beta", "beta", mod("fabric-api", ">=26")),
                                      ("0.150.0", "release", mod("fabric-api", ">=26"))]},
            "modmenu": {"26.1.2": [("20.0.0-beta.1", "beta", mod("modmenu", ">=26", {"depends": {
                "minecraft": ">=26", "fabricloader": ">=0.15"}}))]},
        }

        (entry, summary), args = self.build(registry)

        files = {f["path"]: f for f in self.index_of(args, "26.1.2")["files"]}
        api = mod_json_of((args.out_dir / files["mods/fabric-api.jar"]["downloads"][0].rsplit("/", 1)[1]).read_bytes())
        self.assertEqual(api["version"], "1.0.0")
        self.assertIn("mods/mod-menu.jar", files)

    def test_identical_jars_of_two_versions_are_stored_once(self):
        kotlin = mod("fabric-language-kotlin", "*")
        registry = {
            "fabric-language-kotlin": {"26.1.2": [("1.13.0", "release", kotlin)], "26.2": [("1.13.0", "release", kotlin)]},
        }
        fake = FakeModrinth(registry)
        args = fake_args(self.tmp)
        with mock.patch.object(make_bundle, "get_json", fake.get_json), \
                mock.patch.object(make_bundle, "get_bytes", fake.get_bytes):
            make_bundle.build_target(make_bundle.Target("26.1.2", "fabric"), args, "0.18.5")
            make_bundle.build_target(make_bundle.Target("26.2", "fabric"), args, "0.18.5")

        kotlin_assets = [p.name for p in args.out_dir.glob("fabric-language-kotlin*.jar")]
        self.assertEqual(len(kotlin_assets), 1)
        # both mrpacks point at the one asset
        one = self.index_of(args, "26.1.2")["files"]
        two = self.index_of(args, "26.2")["files"]
        self.assertEqual({f["downloads"][0] for f in one if "kotlin" in f["path"]},
                         {f["downloads"][0] for f in two if "kotlin" in f["path"]})

    def test_nothing_available_gives_no_bundle(self):
        (entry, summary), args = self.build({})

        self.assertIsNone(entry)
        self.assertFalse(list(args.out_dir.glob("*.mrpack")))
        self.assertIn("no bundle", summary[0])

    def test_a_built_core_is_used_when_it_fits_and_replaced_by_the_stand_in_when_it_does_not(self):
        cores = self.tmp / "cores"
        cores.mkdir()
        core_meta = {"schemaVersion": 1, "id": "orange", "version": "1.1.2", "name": "OrangeClient",
                     "depends": {"minecraft": "26.1.2", "oneconfigv1": ">=1.8.0"}}
        (cores / "orange-client-26.1.2.jar").write_bytes(make_jar(core_meta))
        registry = {
            "fabric-api": {"26.1.2": [("0.150.0", "release", mod("fabric-api", ">=26"))]},
        }

        # OneConfig is not available here: the core needs it, so the stand-in entry takes its place
        (entry, summary), args = self.build(registry, cores=cores)
        self.assertIn("stand-in", summary[0])

        # With OneConfig it is the built core
        registry["oneconfig"] = {"26.1.2": [("1.9.6", "release", mod("oneconfigv1", ">=26", {"version": "1.9.6"}))]}
        make_bundle._stored.clear()
        self.tmp = Path(tempfile.mkdtemp(prefix="bundle-test-"))
        (entry, summary), args = self.build(registry, cores=cores)
        self.assertIn("core built", summary[0])

    def test_the_pinned_bundle_is_reported_on_but_never_trimmed(self):
        # A mod that would not pass the check is still shipped in the pinned bundle (it is known to work there).
        core = self.tmp / "core-1.21.11.jar"
        core.write_bytes(make_jar({"schemaVersion": 1, "id": "orange", "version": "1.1.2", "name": "OrangeClient"}))
        args = fake_args(self.tmp)
        odd = make_jar(mod("odd", "1.21.11", {"depends": {"minecraft": "1.21.11", "not-there": "*"}}))

        with mock.patch.object(make_bundle, "MODS", {"polyblur": ("2.2.11", "mods/orange-blur.jar", "OrangeBlur")}), \
                mock.patch.object(make_bundle, "LIBS", {}), \
                mock.patch.object(make_bundle, "LOCAL_MODS", {}), \
                mock.patch.object(make_bundle, "modrinth_file", lambda slug, requested, mc: (odd, requested)):
            entry, summary = make_bundle.build_target(make_bundle.Target("1.21.11", "fabric", pinned=True), args, "0.18.4")

        self.assertEqual(entry["path"], "/orange-client.mrpack")
        with zipfile.ZipFile(args.out_dir / "orange-client.mrpack") as archive:
            paths = sorted(f["path"] for f in json.loads(archive.read("modrinth.index.json"))["files"])
        self.assertEqual(paths, ["mods/orange-blur.jar", "mods/orange-client.jar"])
        self.assertTrue((args.out_dir / "orange-blur.jar").is_file())


if __name__ == "__main__":
    unittest.main()
