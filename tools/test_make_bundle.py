#!/usr/bin/env python3
"""Checks for what make_bundle.py does to the Mod Menu metadata of a jar.

Run:  python3 tools/test_make_bundle.py

Nothing here needs the network or a Minecraft install: the jars are tiny synthetic ones.
"""
import contextlib
import importlib.util
import io
import json
import shutil
import struct
import subprocess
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
    """registry: {slug: {minecraft version: [(version number, type, fabric.mod.json dict[, extra]), ...]}} (newest first).
    `extra` is merged into the Modrinth version (dependencies, loaders, ...). ids: {slug: project id}; the default
    project id of a slug is "id-<slug>"."""

    def __init__(self, registry, ids=None, manifests=None):
        self.registry = registry
        self.ids = ids or {}
        self.manifests = manifests or {}   # url -> json for anything that is not Modrinth's project/version API
        self.blobs = {}
        self.requested = []

    def project_id(self, slug):
        return self.ids.get(slug, f"id-{slug}")

    def slug_of(self, ref):
        if ref in self.registry:
            return ref
        return next((slug for slug in self.registry if self.project_id(slug) == ref), None)

    def version_json(self, slug, mc, entry):
        number, kind, meta = entry[:3]
        extra = entry[3] if len(entry) > 3 else {}
        blob_url = f"fake://{slug}/{mc}/{number}"
        self.blobs[blob_url] = make_jar(meta, extra.get("nested"))   # nested: {path in the jar: fabric.mod.json dict}
        version = {
            "id": f"{slug}-{mc}-{number}",
            "project_id": self.project_id(slug),
            "version_number": number,
            "version_type": kind,
            "game_versions": [mc],
            "loaders": ["fabric"],
            "dependencies": [],
            "files": [{"primary": True, "url": blob_url, "filename": f"{slug}-{number}.jar"}],
        }
        version.update({key: value for key, value in extra.items() if key != "nested"})
        return version

    def get_json(self, url):
        self.requested.append(url)
        if url in self.manifests:
            return self.manifests[url]
        parsed = urllib.parse.urlparse(url)
        parts = parsed.path.strip("/").split("/")   # v2 project <ref> [version]
        query = urllib.parse.parse_qs(parsed.query)
        if parts[:2] == ["v2", "project"] and len(parts) == 4 and parts[3] == "version":
            slug = self.slug_of(parts[2])
            if slug is None:
                raise urllib.error.HTTPError(url, 404, "not found", None, None)
            wanted_mc = json.loads(query["game_versions"][0]) if "game_versions" in query else list(self.registry[slug])
            wanted_loaders = json.loads(query["loaders"][0]) if "loaders" in query else None
            out = []
            for mc in wanted_mc:
                for entry in self.registry[slug].get(mc, []):
                    version = self.version_json(slug, mc, entry)
                    if wanted_loaders is None or set(wanted_loaders) & set(version["loaders"]):
                        out.append(version)
            return out
        if parts[:2] == ["v2", "project"] and len(parts) == 3:
            slug = self.slug_of(parts[2])
            if slug is None:
                raise urllib.error.HTTPError(url, 404, "not found", None, None)
            return {"slug": slug, "title": slug.title(), "id": self.project_id(slug)}
        if parts[:2] == ["v2", "version"] and len(parts) == 3:
            for slug, by_mc in self.registry.items():
                for mc, entries in by_mc.items():
                    for entry in entries:
                        version = self.version_json(slug, mc, entry)
                        if version["id"] == parts[2]:
                            return version
        if parts[:2] == ["v2", "version_file"]:
            slug, mc, entry = self.pinned_files[parts[2]]
            return self.version_json(slug, mc, entry)
        raise urllib.error.HTTPError(url, 404, "not found", None, None)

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


# ---- project ids and required dependencies ----------------------------------------------------------------------------

def dependency(slug, version_id=None, kind="required"):
    return {"project_id": f"id-{slug}", "version_id": version_id, "dependency_type": kind}


class ProjectsAndDependencies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bundle-test-"))
        make_bundle._stored.clear()

    def build(self, registry, mc="26.1.2", loader="fabric", ids=None, project_ids=None):
        fake = FakeModrinth(registry, ids=ids)
        args = fake_args(self.tmp)
        with mock.patch.object(make_bundle, "get_json", fake.get_json), \
                mock.patch.object(make_bundle, "get_bytes", fake.get_bytes), \
                mock.patch.dict(make_bundle._PROJECT_IDS, project_ids or {}, clear=True), \
                mock.patch.dict(make_bundle._PROJECT_NAMES, {}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            result = make_bundle.build_target(make_bundle.Target(mc, loader), args, "0.18.5")
        self.out = out.getvalue()
        return result, args

    def paths(self, args, mc="26.1.2"):
        with zipfile.ZipFile(args.out_dir / f"orange-client-{mc}.mrpack") as archive:
            return sorted(f["path"] for f in json.loads(archive.read("modrinth.index.json"))["files"])

    def test_a_project_published_under_another_name_is_found_by_the_id_the_pinned_build_gave(self):
        # PolyCrosshair is "crosshair" on Modrinth; the pinned build's version file told us the project id
        registry = {"crosshair": {"26.1.2": [("2.0.12", "release", mod("polycrosshair", ">=26"))]}}

        (entry, summary), args = self.build(registry)
        self.assertNotIn("mods/orange-crosshair.jar", self.paths(args) if entry else [])

        make_bundle._stored.clear()
        self.tmp = Path(tempfile.mkdtemp(prefix="bundle-test-"))
        (entry, summary), args = self.build(registry, ids={"crosshair": "P1"}, project_ids={"polycrosshair": "P1"})
        self.assertIn("mods/orange-crosshair.jar", self.paths(args))

    def test_the_pinned_lookup_remembers_the_project_id(self):
        version = {"project_id": "P1", "version_number": "2.0.11",
                   "files": [{"primary": True, "url": "fake://crosshair", "filename": "polycrosshair-2.0.11.jar"}]}

        with mock.patch.object(make_bundle, "get_json", lambda url: version), \
                mock.patch.object(make_bundle, "get_bytes", lambda url: b"jar"), \
                mock.patch.dict(make_bundle._PROJECT_IDS, {}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()):
            make_bundle.modrinth_file("polycrosshair", "2.0.11", "1.21.11")
            self.assertEqual(make_bundle._PROJECT_IDS["polycrosshair"], "P1")

    def test_a_required_dependency_is_bundled_as_a_hidden_library(self):
        needs_helper = mod("polyblur", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "helper-lib": "*"}})
        registry = {
            "polyblur": {"26.1.2": [("2.2.11", "release", needs_helper, {"dependencies": [dependency("helper")]})]},
            "helper": {"26.1.2": [("0.3.0", "release", mod("helper-lib", ">=26"))]},
        }

        (entry, summary), args = self.build(registry)

        self.assertEqual(self.paths(args), ["mods/helper.jar", "mods/orange-blur.jar", "mods/orange-client.jar"])
        helper = next(args.out_dir.glob("helper-26.1.2.jar"))
        self.assertEqual(mod_json_of(helper.read_bytes())["custom"]["modmenu"]["badges"], ["library"])
        self.assertIn("dependency helper: 0.3.0", self.out)

    def test_dependencies_of_dependencies_are_followed_and_nothing_is_fetched_twice(self):
        registry = {
            "polyblur": {"26.1.2": [("1", "release", mod("polyblur", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "lib-a": "*"}}),
                                    {"dependencies": [dependency("liba"), dependency("liba")]})]},
            "liba": {"26.1.2": [("1", "release", mod("lib-a", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "lib-b": "*"}}),
                                {"dependencies": [dependency("libb"), dependency("polyblur")]})]},
            "libb": {"26.1.2": [("1", "release", mod("lib-b", ">=26"))]},
        }

        (entry, summary), args = self.build(registry)

        self.assertEqual(self.paths(args), ["mods/liba.jar", "mods/libb.jar", "mods/orange-blur.jar", "mods/orange-client.jar"])
        self.assertEqual(self.out.count("dependency liba"), 1)

    def test_optional_and_incompatible_dependencies_are_not_bundled(self):
        registry = {
            "polyblur": {"26.1.2": [("1", "release", mod("polyblur", ">=26"),
                                    {"dependencies": [dependency("helper", kind="optional"), dependency("other", kind="incompatible")]})]},
            "helper": {"26.1.2": [("1", "release", mod("helper-lib", ">=26"))]},
            "other": {"26.1.2": [("1", "release", mod("other", ">=26"))]},
        }

        (entry, summary), args = self.build(registry)

        self.assertEqual(self.paths(args), ["mods/orange-blur.jar", "mods/orange-client.jar"])

    def test_a_dependency_without_any_build_costs_only_the_mod_that_needs_it(self):
        needs_helper = mod("polyblur", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "helper-lib": "*"}})
        registry = {
            "polyblur": {"26.1.2": [("1", "release", needs_helper, {"dependencies": [dependency("helper")]})]},
            "helper": {},
            "polytime": {"26.1.2": [("1", "release", mod("polytime", ">=26"))]},
        }

        (entry, summary), args = self.build(registry)

        self.assertEqual(self.paths(args), ["mods/orange-client.jar", "mods/orange-time.jar"])
        self.assertIn("no build for 26.1.2", self.out)
        self.assertIn("mods/orange-blur.jar", summary[0])

    def test_a_library_that_is_only_listed_for_other_minecraft_versions_is_still_taken(self):
        # Fabric Language Kotlin is not tied to a Minecraft version, so its newest build is used on any of them
        kotlin = mod("fabric-language-kotlin", "*")
        needs_kotlin = mod("polyblur", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "fabric-language-kotlin": "*"}})
        registry = {
            "polyblur": {"26.1.2": [("1", "release", needs_kotlin, {"dependencies": [dependency("flk")]})]},
            "flk": {"1.21.11": [("1.14.4", "release", kotlin)]},
        }

        (entry, summary), args = self.build(registry)

        self.assertIn("mods/flk.jar", self.paths(args))
        self.assertIn("mods/orange-blur.jar", self.paths(args))

    def test_the_version_a_dependency_names_is_used_when_it_fits(self):
        old = mod("helper-lib", ">=26", {"version": "0.2.0"})
        new = mod("helper-lib", ">=26", {"version": "0.3.0"})
        needs_helper = mod("polyblur", ">=26", {"depends": {"minecraft": ">=26", "fabricloader": ">=0.15", "helper-lib": "*"}})
        registry = {
            "polyblur": {"26.1.2": [("1", "release", needs_helper, {"dependencies": [dependency("helper", "helper-26.1.2-0.2.0")]})]},
            "helper": {"26.1.2": [("0.3.0", "release", new), ("0.2.0", "release", old)]},
        }

        (entry, summary), args = self.build(registry)

        helper = next(args.out_dir.glob("helper-26.1.2.jar"))
        self.assertEqual(mod_json_of(helper.read_bytes())["version"], "0.2.0")

    def test_pylon_is_bundled_for_ornithe_although_no_mod_lists_it(self):
        needs_pylon = mod("oneconfig", "1.8.9", {"depends": {"minecraft": "1.8.9", "fabricloader": ">=0.15", "pylon": ">=0.2.4"}})
        registry = {
            "oneconfig": {"1.8.9": [("1.12.1", "release", needs_pylon, {"loaders": ["ornithe"]})]},
            "pylon": {"1.8.9": [("0.2.5", "release", mod("pylon", "1.8.9", {"version": "0.2.5"}), {"loaders": ["ornithe"]})]},
        }

        (entry, summary), args = self.build(registry, mc="1.8.9", loader="ornithe")

        self.assertIn("mods/pylon.jar", self.paths(args, "1.8.9"))
        self.assertIn("mods/orange-config.jar", self.paths(args, "1.8.9"))
        pylon = next(args.out_dir.glob("pylon-1.8.9.jar"))
        self.assertEqual(mod_json_of(pylon.read_bytes())["custom"]["modmenu"]["badges"], ["library"])

    def test_the_universal_osl_jar_stays_although_one_of_its_modules_has_no_build_for_the_version(self):
        # one file for every Minecraft version; osl-datagen has builds for 1.13+ only, yet it loads on 1.8.9
        osl_nested = {"META-INF/jars/core-old.jar": mod("osl-core", ">=1.0 <=1.12"),
                      "META-INF/jars/core-new.jar": mod("osl-core", ">=1.13"),
                      "META-INF/jars/datagen.jar": mod("osl-datagen", ">=1.13 <=1.14.4")}
        needs = mod("oneconfig", "1.8.9", {"depends": {"minecraft": "1.8.9", "fabricloader": ">=0.15", "osl-core": ">=1.0", "pylon": ">=0.2.4"},
                                           })
        registry = {
            "oneconfig": {"1.8.9": [("1.12.1", "release", needs, {"loaders": ["ornithe"],
                                    "dependencies": [{"project_id": "id-osl", "dependency_type": "required"}]})]},
            "osl": {"1.8.9": [("0.27.0", "beta", mod("osl", ">=1.0"), {"loaders": ["ornithe"], "nested": osl_nested})]},
            "pylon": {"1.8.9": [("0.2.5", "release", mod("pylon", "1.8.9"), {"loaders": ["ornithe"]})]},
        }

        (entry, summary), args = self.build(registry, mc="1.8.9", loader="ornithe")

        paths = self.paths(args, "1.8.9")
        self.assertIn("mods/osl.jar", paths)
        self.assertIn("mods/orange-config.jar", paths)
        self.assertIn("1 nested module(s) have no build for 1.8.9 and are skipped by the loader: osl-datagen", self.out)
        self.assertNotIn("LEFT OUT", self.out)

    def test_without_pylon_oneconfig_on_ornithe_is_left_out(self):
        needs_pylon = mod("oneconfig", "1.8.9", {"depends": {"minecraft": "1.8.9", "fabricloader": ">=0.15", "pylon": ">=0.2.4"}})
        registry = {"oneconfig": {"1.8.9": [("1.12.1", "release", needs_pylon, {"loaders": ["ornithe"]})]}}

        (entry, summary), args = self.build(registry, mc="1.8.9", loader="ornithe")

        self.assertIsNone(entry)   # nothing that can load: no bundle for this version

    def test_fabric_bundles_do_not_get_pylon(self):
        registry = {"pylon": {"26.1.2": [("0.2.5", "release", mod("pylon", ">=26"))]},
                    "polyblur": {"26.1.2": [("1", "release", mod("polyblur", ">=26"))]}}

        (entry, summary), args = self.build(registry)

        self.assertNotIn("mods/pylon.jar", self.paths(args))

    def test_the_pinned_bundle_does_not_resolve_dependencies(self):
        core = self.tmp / "core-1.21.11.jar"
        core.write_bytes(make_jar({"schemaVersion": 1, "id": "orange", "version": "1.1.2", "name": "OrangeClient"}))
        args = fake_args(self.tmp)
        asked = []

        def pinned(slug, requested, mc):
            asked.append(slug)
            return make_jar(mod("polyblur", "1.21.11")), requested

        with mock.patch.object(make_bundle, "MODS", {"polyblur": ("2.2.11", "mods/orange-blur.jar", "OrangeBlur")}), \
                mock.patch.object(make_bundle, "LIBS", {}), mock.patch.object(make_bundle, "LOCAL_MODS", {}), \
                mock.patch.object(make_bundle, "modrinth_file", pinned), \
                mock.patch.object(make_bundle, "get_json", lambda url: self.fail(f"no lookup expected: {url}")), \
                contextlib.redirect_stdout(io.StringIO()):
            make_bundle.build_target(make_bundle.Target("1.21.11", "fabric", pinned=True), args, "0.18.4", check_loader="0.20.1")

        self.assertEqual(asked, ["polyblur"])

    def test_the_pinned_bundle_is_checked_against_the_loader_the_launcher_runs(self):
        # The mrpack asks for loader 0.18.4, but the launcher raises the cluster to the newest loader before it starts
        core = self.tmp / "core-1.21.11.jar"
        core.write_bytes(make_jar({"schemaVersion": 1, "id": "orange", "version": "1.1.2", "name": "OrangeClient"}))
        args = fake_args(self.tmp)
        needs_new_loader = make_jar(mod("polyblur", "1.21.11", {"depends": {"minecraft": "1.21.11", "fabricloader": ">=0.19.5"}}))
        out = io.StringIO()

        with mock.patch.object(make_bundle, "MODS", {"polyblur": ("2.2.11", "mods/orange-blur.jar", "OrangeBlur")}), \
                mock.patch.object(make_bundle, "LIBS", {}), mock.patch.object(make_bundle, "LOCAL_MODS", {}), \
                mock.patch.object(make_bundle, "modrinth_file", lambda slug, requested, mc: (needs_new_loader, requested)), \
                contextlib.redirect_stdout(out):
            make_bundle.build_target(make_bundle.Target("1.21.11", "fabric", pinned=True), args, "0.18.4", check_loader="0.20.1")

        self.assertNotIn("REPORT", out.getvalue())
        with zipfile.ZipFile(args.out_dir / "orange-client.mrpack") as archive:
            self.assertEqual(json.loads(archive.read("modrinth.index.json"))["dependencies"]["fabric-loader"], "0.18.4")


# ---- the loader version the launcher can resolve ----------------------------------------------------------------------

FABRIC_MANIFEST = {"gameVersions": [
    {"id": "${interfrost.gameVersion}", "stable": True, "loaders": [
        {"id": "0.20.1", "stable": True}, {"id": "0.20.0", "stable": True}, {"id": "0.19.5", "stable": True}]},
    {"id": "26.1.2", "stable": True, "loaders": []},
]}
ORNITHE_MANIFEST = {"gameVersions": [
    {"id": "1.14.4", "stable": True, "loaders": [{"id": "0.20.1", "stable": True}]},
    {"id": "1.8.9", "stable": True, "loaders": [{"id": "0.20.0", "stable": True}, {"id": "0.19.5", "stable": True}]},
]}


class LauncherLoader(unittest.TestCase):
    def manifests(self):
        return mock.patch.dict(make_bundle._launcher_manifests, {"fabric": FABRIC_MANIFEST, "ornithe": ORNITHE_MANIFEST}, clear=True)

    def test_a_placeholder_entry_applies_to_every_minecraft_version(self):
        with self.manifests():
            self.assertEqual(make_bundle.launcher_loader_versions("fabric", "26.1.2"), ["0.20.1", "0.20.0", "0.19.5"])
            self.assertEqual(make_bundle.launcher_loader_versions("fabric", "1.21.1"), ["0.20.1", "0.20.0", "0.19.5"])

    def test_an_entry_of_a_concrete_version_applies_to_that_version_only(self):
        with self.manifests():
            self.assertEqual(make_bundle.launcher_loader_versions("ornithe", "1.8.9"), ["0.20.0", "0.19.5"])
            self.assertEqual(make_bundle.launcher_loader_versions("ornithe", "1.14.4"), ["0.20.1"])
            self.assertEqual(make_bundle.launcher_loader_versions("ornithe", "1.7.10"), [])

    def test_fabrics_newest_loader_is_used_when_the_launcher_knows_it(self):
        with self.manifests():
            self.assertEqual(make_bundle.newest_loader(make_bundle.Target("26.1.2", "fabric"), "0.20.0", "0.18.4"), "0.20.0")

    def test_a_loader_the_launcher_does_not_list_is_not_asked_for(self):
        with self.manifests():
            self.assertEqual(make_bundle.newest_loader(make_bundle.Target("26.1.2", "fabric"), "0.20.2", "0.18.4"), "0.20.1")
            self.assertEqual(make_bundle.newest_loader(make_bundle.Target("1.8.9", "ornithe"), "0.20.1", "0.18.4"), "0.20.0")

    def test_without_an_answer_from_the_launcher_manifest_fabrics_loader_is_the_best_guess(self):
        def broken(url):
            raise urllib.error.URLError("offline")

        with mock.patch.dict(make_bundle._launcher_manifests, {}, clear=True), \
                mock.patch.object(make_bundle, "get_json", broken), contextlib.redirect_stdout(io.StringIO()):
            target = make_bundle.Target("26.1.2", "fabric")
            self.assertEqual(make_bundle.newest_loader(target, "0.20.1", "0.18.4"), "0.20.1")
            self.assertEqual(make_bundle.newest_loader(target, None, "0.18.4"), "0.18.4")


# ---- Polyfrost's logo pictures ----------------------------------------------------------------------------------------

def tiny_png(width, height):
    import zlib

    def chunk(kind, payload):
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + b"\x40\x40\xff\xff" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def jar_with(mod_json, files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as jar:
        jar.writestr("fabric.mod.json", json.dumps(mod_json))
        for name, data in files.items():
            jar.writestr(name, data)
    return out.getvalue()


def read_entry(jar_bytes, name):
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as jar:
        return jar.read(name)


class PolyfrostLogo(unittest.TestCase):
    def test_which_pictures_count_as_polyfrost_logos(self):
        for name in ("assets/oneconfig/brand/polyfrost.svg", "assets/oneconfig/polyfrost/logo.png",
                     "assets/x/Polyfrost_icon.PNG", "assets/oneconfig/ico/polyfrost-white.svg"):
            self.assertTrue(make_bundle._is_polyfrost_logo(name.lower()), name)
        for name in ("assets/oneconfig/images/polyfrosted_dark.svg", "assets/oneconfig/images/polyglass_light.svg",
                     "org/polyfrost/oneconfig/icon.png", "assets/polyfrost/lang/en_us.json",
                     "assets/oneconfig/brand/oneconfig.svg", "assets/polyfrosted/preview.png"):
            self.assertFalse(make_bundle._is_polyfrost_logo(name.lower()), name)

    def test_the_svg_logo_is_replaced_and_everything_else_is_left_alone(self):
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"}, {
            "assets/oneconfig/brand/polyfrost.svg": b"<svg>polyfrost blue</svg>",
            "assets/oneconfig/images/polyfrosted_dark.svg": b"<svg>preview</svg>",
            "assets/oneconfig/other.svg": b"<svg>other</svg>",
        })

        with contextlib.redirect_stdout(io.StringIO()) as out:
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        self.assertEqual(read_entry(patched, "assets/oneconfig/brand/polyfrost.svg"), make_bundle.orange_mark_svg("#FF7A00"))
        self.assertIn(b"<path", read_entry(patched, "assets/oneconfig/brand/polyfrost.svg"))
        self.assertEqual(read_entry(patched, "assets/oneconfig/other.svg"), b"<svg>other</svg>")
        self.assertIn(b"preview", read_entry(patched, "assets/oneconfig/images/polyfrosted_dark.svg"))
        self.assertIn("polyfrost.svg: replaced by the Orange logo", out.getvalue())

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert is needed to draw the PNG")
    def test_a_png_logo_is_replaced_by_a_picture_of_the_same_size(self):
        original = tiny_png(48, 32)
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"}, {"assets/oneconfig/polyfrost/logo.png": original})

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        logo = read_entry(patched, "assets/oneconfig/polyfrost/logo.png")
        self.assertNotEqual(logo, original)
        self.assertEqual(make_bundle._png_size(logo), (48, 32))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert is needed to draw the PNG")
    def test_the_png_logo_keeps_a_transparent_background(self):
        import zlib

        logo = make_bundle.orange_mark_png(64, 64)

        self.assertEqual(make_bundle._png_size(logo), (64, 64))
        self.assertEqual(logo[25], 6)   # colour type 6 = RGBA
        idat = b"".join(logo[i + 8:i + 8 + n] for i, n in self._chunks(logo, b"IDAT"))
        first_row = zlib.decompress(idat)[1:5]   # the first pixel of the first row, whatever the row filter
        self.assertEqual(first_row[3], 0)        # the corner is transparent

    @staticmethod
    def _chunks(png, kind):
        pos = 8
        while pos < len(png):
            length = struct.unpack(">I", png[pos:pos + 4])[0]
            if png[pos + 4:pos + 8] == kind:
                yield pos, length
            pos += 12 + length

    def test_the_svg_logo_takes_the_colour_it_is_asked_for(self):
        self.assertIn(b'fill="#FF7A00"', make_bundle.orange_mark_svg("#FF7A00"))
        self.assertNotIn(b'fill="#fff"', make_bundle.orange_mark_svg("#FF7A00"))

    def test_the_sprites_of_oneconfigs_own_buttons_count_as_logos(self):
        self.assertTrue(make_bundle._is_polyfrost_logo("assets/oneconfig/textures/gui/sprites/pause_menu.png"))
        self.assertTrue(make_bundle._is_polyfrost_logo("assets/oneconfig/textures/gui/sprites/title/home.png"))
        self.assertFalse(make_bundle._is_polyfrost_logo("assets/oneconfig/textures/gui/sprites/pause_menu.png.mcmeta"))
        self.assertFalse(make_bundle._is_polyfrost_logo("assets/other/textures/gui/sprites/pause_menu.png"))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert is needed to draw the PNG")
    def test_the_pause_menu_sprite_becomes_a_sprite_of_the_same_size(self):
        original = tiny_png(16, 16)
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"}, {
            "assets/oneconfig/textures/gui/sprites/pause_menu.png": original,
            "assets/oneconfig/textures/gui/sprites/pause_menu.png.mcmeta": b'{"gui": {}}'})

        with contextlib.redirect_stdout(io.StringIO()) as out:
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        sprite = read_entry(patched, "assets/oneconfig/textures/gui/sprites/pause_menu.png")
        self.assertNotEqual(sprite, original)
        self.assertEqual(make_bundle._png_size(sprite), (16, 16))
        self.assertEqual(read_entry(patched, "assets/oneconfig/textures/gui/sprites/pause_menu.png.mcmeta"), b'{"gui": {}}')
        self.assertIn("pause_menu.png: replaced by the Orange logo", out.getvalue())

    def test_a_wide_svg_logo_keeps_its_shape(self):
        wide = b'<svg xmlns="http://www.w3.org/2000/svg" width="300" height="48" viewBox="0 0 300 48"><path d="M0 0"/></svg>'

        logo = make_bundle._orange_logo_for("assets/oneconfig/brand/by-polyfrost.svg", wide).decode("utf-8")

        self.assertIn('width="300" height="48" viewBox="0 0 300 48"', logo)
        self.assertIn("translate(126 0) scale(0.375)", logo)   # 48 units high, centred: (300 - 48) / 2 = 126
        self.assertIn('fill="#FF7A00"', logo)

    def test_an_svg_without_a_viewbox_is_measured_by_width_and_height(self):
        self.assertEqual(make_bundle._svg_box(b'<svg width="40" height="20"><g/></svg>'), (0.0, 0.0, 40.0, 20.0))
        self.assertEqual(make_bundle._svg_box(b'<?xml version="1.0"?><svg viewBox="0 0 24 24"></svg>'), (0.0, 0.0, 24.0, 24.0))
        self.assertIsNone(make_bundle._svg_box(b"<svg>nothing to measure</svg>"))
        self.assertIsNone(make_bundle._svg_box(b"not an svg"))

    def test_a_png_that_cannot_be_read_is_left_alone(self):
        self.assertIsNone(make_bundle._orange_logo_for("assets/polyfrost.png", b"not a png"))

    def test_logos_in_nested_jars_are_replaced_too(self):
        inner = jar_with({"id": "ui", "name": "UI"}, {"assets/oneconfig/ico/polyfrost.svg": b"<svg>old</svg>"})
        outer = jar_with({"id": "oneconfig", "name": "OneConfig"}, {"META-INF/jars/ui.jar": inner})

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(outer, "OrangeConfig", None, "oneconfig", strict=False)

        nested = read_entry(patched, "META-INF/jars/ui.jar")
        self.assertEqual(read_entry(nested, "assets/oneconfig/ico/polyfrost.svg"), make_bundle.orange_mark_svg("#FF7A00"))


def class_with_constants(*texts):
    """A class file that is nothing but a constant pool of Utf8 entries (enough for the reports)."""
    pool = b"".join(b"\x01" + len(t).to_bytes(2, "big") + t for t in texts)
    return b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + (len(texts) + 1).to_bytes(2, "big") + pool


class Reports(unittest.TestCase):
    def test_the_picture_report_lists_logo_like_pictures_of_nested_jars(self):
        inner = jar_with({"id": "ui", "name": "UI"}, {"assets/oneconfig/ico/polyfrost.svg": b"<svg/>", "assets/x/stone.png": tiny_png(2, 2)})
        outer = jar_with({"id": "oneconfig", "name": "OneConfig"}, {
            "META-INF/jars/ui.jar": inner, "assets/oneconfig/brand/logo.png": tiny_png(16, 8)})

        with contextlib.redirect_stdout(io.StringIO()) as out:
            make_bundle.report_pictures("mods/orange-config.jar", outer)

        text = out.getvalue()
        self.assertIn("mods/orange-config.jar!META-INF/jars/ui.jar: assets/oneconfig/ico/polyfrost.svg", text)
        self.assertIn("assets/oneconfig/brand/logo.png [16x8]", text)
        self.assertNotIn("stone.png", text)

    def test_the_pause_screen_report_finds_the_class_and_its_picture_texts(self):
        button = class_with_constants(b"net/minecraft/client/gui/screens/PauseScreen", b"oneconfig:textures/gui/polyfrost.png", b"unrelated")
        other = class_with_constants(b"net/minecraft/client/gui/screens/TitleScreen", b"logo.png")
        outer = jar_with({"id": "oneconfig", "name": "OneConfig"}, {
            "org/polyfrost/Button.class": button, "org/polyfrost/Title.class": other,
            "x.mixins.json": json.dumps({"client": ["PauseScreenMixin", "ChatMixin"]})})

        with contextlib.redirect_stdout(io.StringIO()) as out:
            make_bundle.report_pause_hooks("mods/orange-config.jar", outer)

        text = out.getvalue()
        self.assertIn("org/polyfrost/Button.class: oneconfig:textures/gui/polyfrost.png", text)
        self.assertNotIn("Title.class", text)
        self.assertIn("PauseScreenMixin", text)
        self.assertNotIn("ChatMixin", text)

    def test_intermediary_named_pause_screens_are_found_too(self):
        button = class_with_constants(b"net/minecraft/class_433", b"icon.png")
        outer = jar_with({"id": "x", "name": "X"}, {"a/B.class": button})

        with contextlib.redirect_stdout(io.StringIO()) as out:
            make_bundle.report_pause_hooks("mods/x.jar", outer)

        self.assertIn("a/B.class: icon.png", out.getvalue())

    def test_the_brand_text_report_shows_the_language_lines_that_still_name_a_brand(self):
        lang = json.dumps({"oneconfig.title": "Welcome to OneConfig!", "oneconfig.ok": "Fine", "nested": {"by": "Made by Polyfrost"}})
        outer = jar_with({"id": "oneconfig", "name": "OneConfig"}, {"assets/oneconfig/lang/en_us.json": lang})

        with contextlib.redirect_stdout(io.StringIO()) as out:
            make_bundle.report_brand_text("mods/orange-config.jar", outer)

        text = out.getvalue()
        self.assertIn("assets/oneconfig/lang/en_us.json: oneconfig.title = 'Welcome to OneConfig!'", text)
        self.assertIn("nested.by = 'Made by Polyfrost'", text)
        self.assertNotIn("oneconfig.ok", text)   # the KEY names the brand, the value does not
        self.assertNotIn("fabric.mod.json", text)   # ids and package names are not player-visible

    def test_the_brand_text_report_reads_old_lang_files_too(self):
        lines = make_bundle._brand_texts_of_file(
            "assets/x/en_default.lang", b"# Polyfrost comment\nbutton.discord=Join the Polyfrost Discord\nbutton.ok=OK\n")

        self.assertEqual(lines, ["button.discord = 'Join the Polyfrost Discord'"])

    def test_a_language_file_with_many_brand_lines_is_cut_short(self):
        lang = json.dumps({f"k{i}": f"OneConfig {i}" for i in range(10)}).encode("utf-8")

        lines = make_bundle._brand_texts_of_file("a.json", lang)

        self.assertEqual(len(lines), 7)
        self.assertEqual(lines[-1], "(+4 more)")

    def test_a_broken_class_does_not_stop_the_report(self):
        outer = jar_with({"id": "x", "name": "X"}, {"a/B.class": b"\xca\xfe\xba\xbe PauseScreen but not a class"})

        with contextlib.redirect_stdout(io.StringIO()):
            make_bundle.report_pause_hooks("mods/x.jar", outer)


class OneConfigSentences(unittest.TestCase):
    """OneConfig 1.12 keeps some player-visible sentences in its classes, not in the language file."""

    def jar_with_class(self, class_path, texts, meta=None):
        pool = b""
        for text in texts:
            raw = text.encode("utf-8")
            pool += b"\x01" + len(raw).to_bytes(2, "big") + raw
        data = b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + (len(texts) + 1).to_bytes(2, "big") + pool
        return jar_with(meta or {"id": "oneconfig", "name": "OneConfig"}, {class_path: data})

    def texts_of(self, patched, class_path):
        raw = read_entry(patched, class_path)
        return [entry[1].decode("utf-8") for entry in make_bundle._class_pool(raw).values() if entry[0] == 1]

    def test_sentences_are_renamed_but_bare_names_and_identifiers_are_not(self):
        path = "org/polyfrost/oneconfig/impl/Welcome.class"
        jar = self.jar_with_class(path, ["Welcome to OneConfig!", "OneConfig", "oneconfig.json", "org.polyfrost.oneconfig.api",
                                         "Failed to arm the OneConfig keybind handlers"])

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        self.assertEqual(self.texts_of(patched, path), ["Welcome to OrangeConfig!", "OneConfig", "oneconfig.json",
                                                        "org.polyfrost.oneconfig.api", "Failed to arm the OrangeConfig keybind handlers"])

    def test_the_pinned_build_keeps_its_classes_as_they_are(self):
        path = "org/polyfrost/oneconfig/impl/Welcome.class"
        jar = self.jar_with_class(path, ["Welcome to OneConfig!"])

        patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=True)

        self.assertEqual(self.texts_of(patched, path), ["Welcome to OneConfig!"])

    def test_other_mods_are_not_touched_by_the_oneconfig_rule(self):
        path = "org/polyfrost/chatting/Hello.class"
        jar = self.jar_with_class(path, ["Powered by OneConfig here"], {"id": "chatting", "name": "Chatting"})

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(jar, "OrangeChatting", None, "chatting", strict=False)

        self.assertEqual(self.texts_of(patched, path), ["Powered by OneConfig here"])


class AccentColours(unittest.TestCase):
    """OneConfig 1.12 keeps its Polyfrost-blue accent in a few classes as ARGB numbers."""

    def class_with(self, *numbers):
        pool, slots = b"", 1
        for kind, value in numbers:
            if kind == "int":
                pool += b"\x03" + (value & 0xFFFFFFFF).to_bytes(4, "big")
                slots += 1
            elif kind == "long":
                pool += b"\x05" + value.to_bytes(8, "big")
                slots += 2
            else:
                raw = value.encode("utf-8")
                pool += b"\x01" + len(raw).to_bytes(2, "big") + raw
                slots += 1
        return b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + slots.to_bytes(2, "big") + pool

    def test_the_blue_accent_numbers_become_orange_and_nothing_else_changes(self):
        data = self.class_with(("utf8", "keep"), ("int", 0xFF2B4BFF), ("long", 0xFF405DFF), ("int", 0xFF3B54F6),
                               ("long", 0xFF2F41E3), ("int", 0xFF123456), ("long", 5), ("utf8", "end"))

        out = make_bundle._recolor_constants(data, make_bundle.ORANGE_ACCENT_ARGB)

        self.assertEqual(len(out), len(data))
        self.assertEqual(make_bundle._numeric_constants(out), [(3, 0xFFFF7A00), (5, 0xFFFF7A00), (3, 0xFFF26D00),
                                                              (5, 0xFFE06400), (3, 0xFF123456), (5, 5)])
        self.assertEqual(out[:10], data[:10])

    def test_a_class_without_those_numbers_is_returned_as_it_is(self):
        data = self.class_with(("int", 0xFF123456), ("utf8", "x"))

        self.assertIs(make_bundle._recolor_constants(data, make_bundle.ORANGE_ACCENT_ARGB), data)

    def test_something_that_is_not_a_class_is_left_alone(self):
        self.assertEqual(make_bundle._recolor_constants(b"not a class", make_bundle.ORANGE_ACCENT_ARGB), b"not a class")

    def jar_with_numbers(self, class_path, *numbers):
        return jar_with({"id": "oneconfig", "name": "OneConfig"}, {class_path: self.class_with(*numbers)})

    def test_the_accent_of_the_design_system_is_recoloured_in_unpinned_builds_only(self):
        path = "org/polyfrost/design/ui/host/PolyAccent.class"
        jar = self.jar_with_numbers(path, ("int", 0xFF2B4BFF))

        with contextlib.redirect_stdout(io.StringIO()):
            unpinned = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)
        pinned = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=True)

        self.assertEqual(make_bundle._numeric_constants(read_entry(unpinned, path)), [(3, 0xFFFF7A00)])
        self.assertEqual(make_bundle._numeric_constants(read_entry(pinned, path)), [(3, 0xFF2B4BFF)])

    def string_class(self, text):
        raw = text.encode("utf-8")
        pool = b"\x01" + len(raw).to_bytes(2, "big") + raw + b"\x08\x00\x01"
        return b"\xca\xfe\xba\xbe\x00\x00\x00\x41\x00\x03" + pool

    def test_the_design_system_gets_the_same_theme_names_as_oneconfig(self):
        # OneConfig stores the chosen theme by name and the design system defines the themes under their names:
        # both sides must call "Polyfrosted Dark" the same thing.
        design = "org/polyfrost/design/ui/ImplsKt.class"
        internal = "org/polyfrost/oneconfig/internal/ThemeConfig.class"
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"},
                       {design: self.string_class("Polyfrosted Dark"), internal: self.string_class("Polyfrosted Dark")})

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        self.assertIn(b"OrangeLava Dark", read_entry(patched, design))
        self.assertIn(b"OrangeLava Dark", read_entry(patched, internal))

    def test_a_pinned_build_leaves_the_design_system_alone(self):
        design = "org/polyfrost/design/ui/ImplsKt.class"
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"}, {design: self.string_class("Polyfrosted Dark")})

        patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=True)

        self.assertNotIn(b"OrangeLava Dark", read_entry(patched, design))


class ThemeColorReport(unittest.TestCase):
    def class_with(self, *constants):
        """A minimal class file whose constant pool holds the given ("int", v) / ("long", v) / ("utf8", text) entries."""
        pool = b""
        slots = 1
        for kind, value in constants:
            if kind == "int":
                pool += b"\x03" + (value & 0xFFFFFFFF).to_bytes(4, "big")
                slots += 1
            elif kind == "long":
                pool += b"\x05" + value.to_bytes(8, "big")
                slots += 2
            else:
                raw = value.encode("utf-8")
                pool += b"\x01" + len(raw).to_bytes(2, "big") + raw
                slots += 1
        return b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + slots.to_bytes(2, "big") + pool

    def test_numeric_constants_are_read_in_order(self):
        data = self.class_with(("utf8", "x"), ("int", -13939713), ("long", 0xFFFF7A00), ("utf8", "y"), ("int", 7))

        self.assertEqual(make_bundle._numeric_constants(data), [(3, 0xFF2B4BFF), (5, 0xFFFF7A00), (3, 7)])

    def test_opaque_colours_of_theme_classes_are_logged(self):
        brand = self.class_with(("int", -13939713), ("long", 0xFFFF7A00), ("int", 7), ("int", 0x00112233))
        other = self.class_with(("int", -13939713))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as jar:
            jar.writestr("org/polyfrost/design/tokens/BrandColors.class", brand)
            jar.writestr("org/polyfrost/design/tokens/Other.class", other)

        with contextlib.redirect_stdout(io.StringIO()) as printed:
            make_bundle.report_theme_colors("mods/orange-config.jar", out.getvalue())

        text = printed.getvalue()
        self.assertIn("BrandColors: #FF2B4BFF #FFFF7A00", text)
        self.assertNotIn("Other", text)
        self.assertNotIn("00112233", text)


class BrandTextSwap(unittest.TestCase):
    def test_words_are_renamed_but_web_addresses_are_left_alone(self):
        raw = b'{"baseUrl": "https://raw.githubusercontent.com/Polyfrost/OneConfig/v1/sounds/", "title": "Welcome to OneConfig!"}'

        out = make_bundle._swap_brand_text(raw)

        self.assertIn(b'"https://raw.githubusercontent.com/Polyfrost/OneConfig/v1/sounds/"', out)
        self.assertIn(b'"Welcome to OrangeConfig!"', out)

    def test_several_addresses_and_words_in_one_line(self):
        raw = b"OneClient: see https://github.com/Polyfrost/OneClient and (https://polyfrost.org/OneConfig) or One Config"

        out = make_bundle._swap_brand_text(raw)

        self.assertEqual(out, b"OrangeClient: see https://github.com/Polyfrost/OneClient and (https://polyfrost.org/OneConfig) or Orange Config")

    def test_a_patched_language_file_keeps_its_addresses(self):
        lang = json.dumps({"sounds.url": "https://raw.githubusercontent.com/Polyfrost/OneConfig/v1/", "welcome": "Hi from OneConfig"})
        jar = jar_with({"id": "oneconfig", "name": "OneConfig"}, {"assets/oneconfig/lang/en_us.json": lang.encode("utf-8")})

        with contextlib.redirect_stdout(io.StringIO()):
            patched = make_bundle.patch_zip(jar, "OrangeConfig", None, "oneconfig", strict=False)

        text = json.loads(read_entry(patched, "assets/oneconfig/lang/en_us.json"))
        self.assertEqual(text["sounds.url"], "https://raw.githubusercontent.com/Polyfrost/OneConfig/v1/")
        self.assertEqual(text["welcome"], "Hi from OrangeConfig")

    def test_text_without_any_address_is_unchanged_in_length_logic(self):
        self.assertEqual(make_bundle._swap_brand_text(b""), b"")
        self.assertEqual(make_bundle._swap_brand_text(b"nothing here"), b"nothing here")



if __name__ == "__main__":
    unittest.main()
