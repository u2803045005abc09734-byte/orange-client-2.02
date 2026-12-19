#!/usr/bin/env python3
"""Checks for bundle_check.py.  Run:  python3 tools/test_bundle_check.py"""
import importlib.util
import io
import json
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("bundle_check", HERE / "bundle_check.py")
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)


def jar(meta, nested=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("fabric.mod.json", json.dumps(meta))
        for path, inner in (nested or {}).items():
            archive.writestr(path, inner)
    return out.getvalue()


class Predicates(unittest.TestCase):
    def test_exact_and_comparisons(self):
        self.assertTrue(bc.satisfies("1.21.11", "1.21.11"))
        self.assertFalse(bc.satisfies("1.21.11", "1.21.1"))
        self.assertTrue(bc.satisfies(">=1.21", "1.21.11"))
        self.assertTrue(bc.satisfies(">=1.21", "26.1.2"))
        self.assertFalse(bc.satisfies(">=1.21.2", "1.21.1"))
        self.assertTrue(bc.satisfies("<=1.21.1", "1.21.1"))
        self.assertTrue(bc.satisfies(">1.21", "1.21.1"))
        self.assertFalse(bc.satisfies("<1.21.11", "1.21.11"))

    def test_missing_trailing_zero_is_equal(self):
        self.assertTrue(bc.satisfies("1.21", "1.21.0"))
        self.assertTrue(bc.satisfies("26.2", "26.2.0"))

    def test_wildcards(self):
        self.assertTrue(bc.satisfies("1.21.x", "1.21.11"))
        self.assertFalse(bc.satisfies("1.21.x", "1.22.1"))
        self.assertTrue(bc.satisfies("26.*", "26.4"))
        self.assertTrue(bc.satisfies("*", "1.8.9"))

    def test_tilde_and_caret(self):
        self.assertTrue(bc.satisfies("~1.21.1", "1.21.11"))
        self.assertFalse(bc.satisfies("~1.21.1", "1.22.0"))
        self.assertTrue(bc.satisfies("^1.21.1", "1.99"))
        self.assertFalse(bc.satisfies("^1.21.1", "2.0"))
        self.assertFalse(bc.satisfies("~26.1", "26.2"))
        self.assertTrue(bc.satisfies("~26.1", "26.1.2"))

    def test_and_within_a_string_and_or_between_strings(self):
        self.assertTrue(bc.satisfies(">=1.21.2 <=1.21.4", "1.21.3"))
        self.assertFalse(bc.satisfies(">=1.21.2 <=1.21.4", "1.21.11"))
        self.assertTrue(bc.satisfies([">=1.20 <1.21", "26.x"], "26.3"))
        self.assertFalse(bc.satisfies([">=1.20 <1.21", "26.x"], "1.21.1"))

    def test_build_metadata_and_pre_release(self):
        self.assertTrue(bc.satisfies(">=0.141.6", "0.141.6+1.21.11"))
        self.assertTrue(bc.satisfies("<2.0.0", "2.0.0-beta.1"))
        self.assertFalse(bc.satisfies(">=2.0.0", "2.0.0-beta.1"))

    def test_unreadable_versions_do_not_block(self):
        self.assertTrue(bc.satisfies(">=1.0", "${version}"))
        self.assertTrue(bc.satisfies(">=abc", "1.2"))


class DependencySet(unittest.TestCase):
    def test_a_complete_set_is_kept(self):
        jars = {
            "mods/api.jar": jar({"id": "fabric-api", "version": "0.141.6+1.21.11", "provides": ["fabric"]}),
            "mods/a.jar": jar({"id": "a", "version": "1.0", "depends": {
                "minecraft": "~1.21", "fabricloader": ">=0.16", "fabric-api": "*", "java": ">=21"}}),
        }

        kept, dropped = bc.check_set(jars, "1.21.11", "0.18.4")

        self.assertEqual(sorted(kept), ["mods/a.jar", "mods/api.jar"])
        self.assertEqual(dropped, {})

    def test_wrong_minecraft_version_drops_the_mod(self):
        jars = {"mods/a.jar": jar({"id": "a", "version": "1", "depends": {"minecraft": "1.21.11"}})}

        kept, dropped = bc.check_set(jars, "26.1.2", "0.18.4")

        self.assertEqual(kept, [])
        self.assertIn("needs minecraft 1.21.11", dropped["mods/a.jar"][0])

    def test_missing_dependency_drops_the_mod_and_what_needs_it(self):
        jars = {
            "mods/b.jar": jar({"id": "b", "version": "1", "depends": {"missing-lib": "*"}}),
            "mods/c.jar": jar({"id": "c", "version": "1", "depends": {"b": "*"}}),
            "mods/d.jar": jar({"id": "d", "version": "1"}),
        }

        kept, dropped = bc.check_set(jars, "1.21.1", "0.18.4")

        self.assertEqual(kept, ["mods/d.jar"])
        self.assertIn("missing-lib", dropped["mods/b.jar"][0])
        self.assertIn("needs b", dropped["mods/c.jar"][0])

    def test_loader_too_old_drops_the_mod(self):
        jars = {"mods/a.jar": jar({"id": "a", "version": "1", "depends": {"fabricloader": ">=0.19.0"}})}

        kept, dropped = bc.check_set(jars, "1.21.11", "0.18.4")

        self.assertEqual(kept, [])
        self.assertIn("fabricloader", dropped["mods/a.jar"][0])

    def test_nested_jars_provide_their_ids(self):
        inner = jar({"id": "inner-module", "version": "1.2.3"})
        jars = {
            "mods/outer.jar": jar({"id": "outer", "version": "1"}, nested={"META-INF/jars/inner.jar": inner}),
            "mods/user.jar": jar({"id": "user", "version": "1", "depends": {"inner-module": ">=1.0"}}),
        }

        kept, dropped = bc.check_set(jars, "1.21.11")

        self.assertEqual(sorted(kept), ["mods/outer.jar", "mods/user.jar"])

    def test_nested_mod_with_unmet_dependency_is_skipped_and_the_jar_stays(self):
        inner = jar({"id": "inner", "version": "1", "depends": {"nothing-provides-this": "*"}})
        jars = {"mods/outer.jar": jar({"id": "outer", "version": "1"}, nested={"META-INF/jars/inner.jar": inner})}

        kept, dropped = bc.check_set(jars, "1.21.11")

        self.assertEqual(kept, ["mods/outer.jar"])
        self.assertEqual(dropped, {})

    def test_whatever_needs_a_skipped_nested_mod_is_dropped(self):
        inner = jar({"id": "inner", "version": "1", "depends": {"nothing-provides-this": "*"}})
        jars = {
            "mods/outer.jar": jar({"id": "outer", "version": "1"}, nested={"META-INF/jars/inner.jar": inner}),
            "mods/user.jar": jar({"id": "user", "version": "1", "depends": {"inner": "*"}}),
        }

        kept, dropped = bc.check_set(jars, "1.21.11")

        self.assertEqual(kept, ["mods/outer.jar"])
        self.assertIn("user needs inner *, which is not in the bundle", dropped["mods/user.jar"])

    def test_the_jars_own_mod_still_decides_when_it_needs_a_skipped_nested_mod(self):
        inner = jar({"id": "inner", "version": "1", "depends": {"minecraft": "<=1.7"}})
        outer = jar({"id": "outer", "version": "1", "depends": {"inner": "*"}}, nested={"META-INF/jars/inner.jar": inner})

        kept, dropped = bc.check_set({"mods/outer.jar": outer}, "1.21.11")

        self.assertEqual(kept, [])
        self.assertIn("outer needs inner *, which is not in the bundle", dropped["mods/outer.jar"])

    def test_provider_version_too_old(self):
        jars = {
            "mods/lib.jar": jar({"id": "lib", "version": "1.0.0"}),
            "mods/a.jar": jar({"id": "a", "version": "1", "depends": {"lib": ">=2.0.0"}}),
        }

        kept, dropped = bc.check_set(jars, "1.21.11")

        self.assertEqual(kept, ["mods/lib.jar"])
        self.assertIn("the bundle has 1.0.0", dropped["mods/a.jar"][0])

    def test_a_jar_without_fabric_mod_json_is_reported(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("readme.txt", "hi")

        kept, dropped = bc.check_set({"mods/x.jar": out.getvalue()}, "1.21.11")

        self.assertEqual(kept, [])
        self.assertIn("mods/x.jar", dropped)


class Visibility(unittest.TestCase):
    def test_visible_only_without_library_badge_and_parent(self):
        self.assertTrue(bc.is_visible_in_mod_menu({"id": "a"}))
        self.assertTrue(bc.is_visible_in_mod_menu({"custom": {"modmenu": {"badges": ["client"]}}}))
        self.assertFalse(bc.is_visible_in_mod_menu({"custom": {"modmenu": {"badges": ["library"]}}}))
        self.assertFalse(bc.is_visible_in_mod_menu({"custom": {"modmenu": {"parent": "x"}}}))


class Alternatives(unittest.TestCase):
    """The Ornithe Standard Libraries carry one build of every module per Minecraft range; only the one that fits loads."""

    def osl(self, *ranges):
        nested = {f"META-INF/jars/net-{i}.jar": jar({"schemaVersion": 1, "id": "osl-net", "version": f"0.{i}",
                                                     "depends": {"minecraft": predicate}})
                  for i, predicate in enumerate(ranges)}
        return jar({"schemaVersion": 1, "id": "osl", "version": "1"}, nested)

    def test_the_build_that_fits_the_minecraft_version_is_enough(self):
        kept, dropped = bc.check_set({"mods/osl.jar": self.osl(">=1.0 <=1.7", ">=1.8 <=1.8.9", ">=1.9 <=1.12")}, "1.8.9", "0.20.1")

        self.assertEqual(kept, ["mods/osl.jar"])
        self.assertEqual(dropped, {})

    def test_the_skipped_modules_can_be_listed(self):
        skipped = []

        bc.check_set({"mods/osl.jar": self.osl(">=1.13 <=1.13.2", ">=1.14 <=1.14.4")}, "1.8.9", "0.20.1", skipped)

        self.assertEqual(skipped, [("mods/osl.jar", "osl-net")])   # once per module, not once per build

    def test_nothing_is_listed_when_a_build_fits(self):
        skipped = []

        bc.check_set({"mods/osl.jar": self.osl(">=1.0 <=1.7", ">=1.8 <=1.8.9")}, "1.8.9", "0.20.1", skipped)

        self.assertEqual(skipped, [])

    def test_a_module_without_a_fitting_build_is_skipped_and_the_jar_stays(self):
        # osl-datagen has builds for 1.13 and 1.14 only, and the universal jar still loads on 1.8.9
        kept, dropped = bc.check_set({"mods/osl.jar": self.osl(">=1.13 <=1.13.2", ">=1.14 <=1.14.4")}, "1.8.9", "0.20.1")

        self.assertEqual(kept, ["mods/osl.jar"])
        self.assertEqual(dropped, {})

    def test_a_mod_that_needs_the_module_is_served_by_the_fitting_build(self):
        needs = jar({"schemaVersion": 1, "id": "oneconfig", "version": "1", "depends": {"osl-net": "*"}})

        kept, dropped = bc.check_set({"mods/osl.jar": self.osl(">=1.0 <=1.7", ">=1.8 <=1.8.9"), "mods/oneconfig.jar": needs}, "1.8.9", "0.20.1")

        self.assertEqual(sorted(kept), ["mods/oneconfig.jar", "mods/osl.jar"])

    def test_a_build_that_does_not_fit_provides_nothing(self):
        needs = jar({"schemaVersion": 1, "id": "oneconfig", "version": "1", "depends": {"osl-net": "*"}})

        kept, dropped = bc.check_set({"mods/osl.jar": self.osl(">=1.0 <=1.7"), "mods/oneconfig.jar": needs}, "1.8.9", "0.20.1")

        self.assertEqual(kept, ["mods/osl.jar"])
        self.assertEqual(list(dropped), ["mods/oneconfig.jar"])
        self.assertIn("oneconfig needs osl-net *, which is not in the bundle", dropped["mods/oneconfig.jar"])

    def test_builds_of_one_mod_in_different_jars_are_alternatives_too(self):
        old = jar({"schemaVersion": 1, "id": "lib", "version": "1", "depends": {"minecraft": "<=1.7"}})
        new = jar({"schemaVersion": 1, "id": "lib", "version": "2", "depends": {"minecraft": ">=1.8"}})

        kept, dropped = bc.check_set({"mods/lib-old.jar": old, "mods/lib-new.jar": new}, "1.8.9", "0.20.1")

        self.assertEqual(sorted(kept), ["mods/lib-new.jar", "mods/lib-old.jar"])

    def test_a_working_build_inside_a_dropped_jar_no_longer_counts(self):
        # the jar that carries the fitting build needs something that is missing, so nothing provides the module
        carrier = jar({"schemaVersion": 1, "id": "carrier", "version": "1", "depends": {"missing": "*"}},
                      {"META-INF/jars/net.jar": jar({"schemaVersion": 1, "id": "osl-net", "version": "1"})})
        needs = jar({"schemaVersion": 1, "id": "oneconfig", "version": "1", "depends": {"osl-net": "*"}})

        kept, dropped = bc.check_set({"mods/carrier.jar": carrier, "mods/oneconfig.jar": needs}, "1.8.9", "0.20.1")

        self.assertEqual(kept, [])
        self.assertIn("carrier needs missing *, which is not in the bundle", dropped["mods/carrier.jar"])
        self.assertIn("oneconfig needs osl-net *, which is not in the bundle", dropped["mods/oneconfig.jar"])


if __name__ == "__main__":
    unittest.main()
