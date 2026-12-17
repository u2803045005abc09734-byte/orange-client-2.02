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


if __name__ == "__main__":
    unittest.main()
