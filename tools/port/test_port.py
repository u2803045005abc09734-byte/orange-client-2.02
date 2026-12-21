#!/usr/bin/env python3
"""Tests for the intermediary -> Mojang source port tools (no network: the mapping files are small fakes)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import api_drift
import mojang_map
import prepare_26
import remap_source

TINY = "\n".join([
    "tiny\t2\t0\tofficial\tintermediary",
    "c\taaa\tnet/minecraft/class_310",
    "\tf\tLaaa;\ta\tfield_1700",
    "\tf\tLaab;\tb\tfield_1724",
    "\tm\t()Laaa;\tc\tmethod_1551",
    "\tm\t(Laab;[I)V\td\tmethod_1234",
    "\tm\t()V\te\tmethod_1235",
    "\tm\t()V\t<init>\t<init>",
    "c\taab\tnet/minecraft/class_746",
    "\tm\t()F\tf\tcomp_656",
    "c\taab$a\tnet/minecraft/class_746$class_9001",
    "c\taac\tnet/minecraft/class_12079",
    "c\taac$a\tnet/minecraft/class_12079$class_12081",
    "c\taad\tnet/minecraft/class_2960",
    "c\taae\tnet/minecraft/class_9999",
    "c\taaf\tnet/minecraft/class_9998",
    "",
])

PROGUARD = "\n".join([
    "# compiler: R8",
    "net.minecraft.client.Minecraft -> aaa:",
    "    net.minecraft.client.Minecraft instance -> a",
    "    net.minecraft.client.player.LocalPlayer player -> b",
    "    1:1:net.minecraft.client.Minecraft getInstance() -> c",
    "    12:14:void doThing(net.minecraft.client.player.LocalPlayer,int[]):30:32 -> d",
    "    void tickAll() -> e",
    "    void <init>() -> <init>",
    "    # {\"id\":\"com.android.tools.r8.synthesized\"}",
    "net.minecraft.client.player.LocalPlayer -> aab:",
    "    float ambientLight() -> f",
    "net.minecraft.client.player.LocalPlayer$Inner -> aab$a:",
    "net.minecraft.core.ClientAsset -> aac:",
    "net.minecraft.core.ClientAsset$Texture -> aac$a:",
    "net.minecraft.resources.Identifier -> aad:",
    "net.minecraft.world.item.Item -> aae:",
    "net.minecraft.world.level.Item -> aaf:",
    "",
])


def table(overrides=None):
    return remap_source.Table(mojang_map.build(TINY, PROGUARD), overrides)


class MojangMapTest(unittest.TestCase):
    def setUp(self):
        self.built = mojang_map.build(TINY, PROGUARD)

    def test_classes_and_inner_classes(self):
        classes = self.built["classes"]
        self.assertEqual(classes["net/minecraft/class_310"], "net/minecraft/client/Minecraft")
        self.assertEqual(classes["net/minecraft/class_746$class_9001"], "net/minecraft/client/player/LocalPlayer$Inner")
        self.assertEqual(classes["net/minecraft/class_12079$class_12081"], "net/minecraft/core/ClientAsset$Texture")

    def test_methods_fields_and_record_accessors(self):
        self.assertEqual(self.built["methods"]["method_1551"], ["getInstance"])
        self.assertEqual(self.built["methods"]["comp_656"], ["ambientLight"])
        self.assertEqual(self.built["fields"]["field_1700"], ["instance"])
        self.assertEqual(self.built["fields"]["field_1724"], ["player"])

    def test_descriptors_with_arrays_and_mojang_types_are_joined(self):
        # doThing(LocalPlayer, int[]) has the official descriptor (Laab;[I)V
        self.assertEqual(self.built["methods"]["method_1234"], ["doThing"])
        self.assertEqual(self.built["methods"]["method_1235"], ["tickAll"])

    def test_constructors_and_metadata_lines_are_ignored(self):
        self.assertNotIn("<init>", self.built["methods"])

    def test_names_that_do_not_change_are_left_out(self):
        tiny = "tiny\t2\t0\tofficial\tintermediary\nc\tx\tnet/minecraft/class_1\n\tm\t()V\tfoo\tmethod_1\n"
        proguard = "net.minecraft.A -> x:\n    void foo() -> foo\n"
        built = mojang_map.build(tiny, proguard)
        self.assertEqual(built["methods"], {"method_1": ["foo"]})

    def test_several_mojang_names_for_one_intermediary_name_are_all_kept(self):
        tiny = "tiny\t2\t0\tofficial\tintermediary\nc\tx\tnet/minecraft/class_1\n\tm\t()V\ta\tmethod_7\nc\ty\tnet/minecraft/class_2\n\tm\t()V\ta\tmethod_7\n"
        proguard = "net.minecraft.A -> x:\n    void one() -> a\nnet.minecraft.B -> y:\n    void two() -> a\n"
        built = mojang_map.build(tiny, proguard)
        self.assertEqual(sorted(built["methods"]["method_7"]), ["one", "two"])


class RemapTextTest(unittest.TestCase):
    def remap(self, text, overrides=None, report=None):
        return remap_source.remap_text(text, table(overrides), report, "Test.java")

    def test_imports_simple_names_methods_and_fields(self):
        source = ("import net.minecraft.class_310;\nimport net.minecraft.class_746;\n\n"
                  "class A {\n    void f() {\n        class_310 mc = class_310.method_1551();\n"
                  "        class_746 p = mc.field_1724;\n        float a = p.comp_656();\n    }\n}\n")
        expected = ("import net.minecraft.client.Minecraft;\nimport net.minecraft.client.player.LocalPlayer;\n\n"
                    "class A {\n    void f() {\n        Minecraft mc = Minecraft.getInstance();\n"
                    "        LocalPlayer p = mc.player;\n        float a = p.ambientLight();\n    }\n}\n")
        self.assertEqual(self.remap(source), expected)

    def test_inner_class_chain_import_and_use(self):
        source = ("import net.minecraft.class_12079;\nimport net.minecraft.class_12079.class_12081;\n"
                  "class A {\n    class_12079.class_12081 a;\n    class_12081 b;\n}\n")
        out = self.remap(source)
        self.assertIn("import net.minecraft.core.ClientAsset;\n", out)
        self.assertIn("import net.minecraft.core.ClientAsset.Texture;\n", out)
        self.assertIn("    ClientAsset.Texture a;\n    Texture b;\n", out)

    def test_inner_class_without_its_own_import(self):
        out = self.remap("import net.minecraft.class_746;\nclass A { class_746.class_9001 x; }\n")
        self.assertIn("LocalPlayer.Inner x;", out)

    def test_names_in_strings_for_mixins(self):
        source = ('@Redirect(method = {"method_1551"}, at = @At(value = "INVOKE", '
                  'target = "Lnet/minecraft/class_746;comp_656()F"))\n'
                  '@Mixin(targets = "net.minecraft.class_746$class_9001")\n')
        out = self.remap(source)
        self.assertIn('method = {"getInstance"}', out)
        self.assertIn('target = "Lnet/minecraft/client/player/LocalPlayer;ambientLight()F"', out)
        self.assertIn('targets = "net.minecraft.client.player.LocalPlayer$Inner"', out)

    def test_inline_full_names(self):
        out = self.remap("Object o = net.minecraft.class_310.method_1551();\n")
        self.assertEqual(out, "Object o = net.minecraft.client.Minecraft.getInstance();\n")

    def test_two_classes_with_the_same_simple_name_one_is_written_in_full(self):
        source = ("import net.minecraft.class_9999;\nimport net.minecraft.class_9998;\n"
                  "class A { class_9999 a; class_9998 b; }\n")
        report = remap_source.Report()
        out = self.remap(source, report=report)
        self.assertIn("import net.minecraft.world.level.Item;\n", out)      # the lower number keeps the import
        self.assertNotIn("import net.minecraft.world.item.Item;", out)
        self.assertIn("class A { net.minecraft.world.item.Item a; Item b; }", out.replace("\n", " ").replace("  ", " "))
        self.assertEqual(len(report.collisions), 1)

    def test_a_name_the_file_already_uses_is_not_taken_over(self):
        source = "import net.minecraft.class_2960;\nimport other.Identifier;\nclass A { class_2960 a; Identifier b; }\n"
        out = self.remap(source)
        self.assertNotIn("import net.minecraft.resources.Identifier;", out)
        self.assertIn("net.minecraft.resources.Identifier a; Identifier b;", out)

    def test_overrides_rename_without_touching_the_table(self):
        overrides = {"classes": {"net/minecraft/class_310": "net/minecraft/client/Minecraft26"},
                     "methods": {"method_1551": "instance"}}
        out = self.remap("import net.minecraft.class_310;\nclass A { Object o = class_310.method_1551(); }\n", overrides)
        self.assertIn("import net.minecraft.client.Minecraft26;", out)
        self.assertIn("Minecraft26.instance()", out)

    def test_unmapped_and_ambiguous_symbols_are_reported(self):
        built = mojang_map.build(TINY, PROGUARD)
        built["methods"]["method_77"] = ["one", "two"]
        report = remap_source.Report()
        out = remap_source.remap_text("a.method_77(); b.method_4242(); class_5555 c;", remap_source.Table(built), report, "F.java")
        self.assertEqual(out, "a.one(); b.method_4242(); class_5555 c;")
        lines = report.lines()
        self.assertTrue(any(l.startswith("ambiguous: method_77 -> one, two") for l in lines))
        self.assertTrue(any(l.startswith("unmapped: method_4242 in F.java") for l in lines))
        self.assertTrue(any(l.startswith("unmapped: class_5555 in F.java") for l in lines))

    def test_words_that_only_look_similar_are_left_alone(self):
        text = "int subclass_1 = 0; String s = \"my_method_1\"; superclass_5 x;\n"
        self.assertEqual(self.remap(text), text)


class RemapTreeTest(unittest.TestCase):
    def test_tree_and_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "src/de/orange").mkdir(parents=True)
            (tmp / "src/de/orange/A.java").write_text("import net.minecraft.class_310;\nclass A { Object o = class_310.method_1551(); }\n", encoding="utf-8")
            (tmp / "table.json").write_text(json.dumps(mojang_map.build(TINY, PROGUARD)), encoding="utf-8")
            code = remap_source.main(["--table", str(tmp / "table.json"), "--src", str(tmp / "src"), "--out", str(tmp / "out"),
                                      "--report", str(tmp / "report.txt")])
            self.assertEqual(code, 0)
            self.assertIn("Minecraft.getInstance()", (tmp / "out/de/orange/A.java").read_text(encoding="utf-8"))

    def test_unmapped_symbols_fail_the_run_unless_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "src").mkdir()
            (tmp / "src/A.java").write_text("class A { void f() { x.method_4242(); } }\n", encoding="utf-8")
            (tmp / "table.json").write_text(json.dumps(mojang_map.build(TINY, PROGUARD)), encoding="utf-8")
            args = ["--table", str(tmp / "table.json"), "--src", str(tmp / "src"), "--out", str(tmp / "out")]
            self.assertEqual(remap_source.main(args), 1)
            self.assertEqual(remap_source.main(args + ["--allow-unmapped"]), 0)


class PatchTest(unittest.TestCase):
    def run_patches(self, patches, text):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "patches_26.json").write_text(json.dumps(patches), encoding="utf-8")
            java = tmp / "java"
            (java / "de").mkdir(parents=True)
            (java / "de" / "A.java").write_text(text, encoding="utf-8")
            original, prepare_26.HERE = prepare_26.HERE, tmp
            try:
                prepare_26.apply_patches(java)
            finally:
                prepare_26.HERE = original
            return (java / "de" / "A.java").read_text(encoding="utf-8")

    def test_a_patch_replaces_its_text_once(self):
        out = self.run_patches([{"file": "de/A.java", "old": "afterRender(x)", "new": "afterExtract(x)"}], "a.afterRender(x);\n")
        self.assertEqual(out, "a.afterExtract(x);\n")

    def test_a_patch_that_matches_nothing_or_twice_stops_the_build(self):
        for text in ("nothing here\n", "afterRender(x) afterRender(x)\n"):
            with self.assertRaises(SystemExit):
                self.run_patches([{"file": "de/A.java", "old": "afterRender(x)", "new": "y"}], text)


FAKE_NEW_MINECRAFT = {
    "net/minecraft/client/gui/Font.java": "package net.minecraft.client.gui; public class Font {}",
    "net/minecraft/client/gui/GuiGraphicsExtractor.java": """package net.minecraft.client.gui;
        public class GuiGraphicsExtractor {
            public void text(Font font, String text, int x, int y, int color, boolean shadow) {}
            public void fill(int a, int b, int c, int d, int e) {}
        }""",
    "net/minecraft/client/gui/components/Renderable.java": """package net.minecraft.client.gui.components;
        public interface Renderable {
            void extractRenderState(net.minecraft.client.gui.GuiGraphicsExtractor g, int a, int b, float c);
        }""",
    "net/minecraft/client/gui/screens/Screen.java": """package net.minecraft.client.gui.screens;
        public abstract class Screen implements net.minecraft.client.gui.components.Renderable {
            public int width;
            public int guiWidth() { return width; }
        }""",
    "net/minecraft/client/renderer/Lightmap.java": "package net.minecraft.client.renderer; public class Lightmap {}",
}

OLD_TABLE = {
    "classes": {
        "net/minecraft/class_332": "net/minecraft/client/gui/GuiGraphics",
        "net/minecraft/class_327": "net/minecraft/client/gui/Font",
        "net/minecraft/class_437": "net/minecraft/client/gui/screens/Screen",
        "net/minecraft/class_765": "net/minecraft/client/renderer/LightTexture",
    },
    "methods": {}, "fields": {},
}
OLD_SIGS = {
    "msig": {
        "method_51433": [["net/minecraft/client/gui/GuiGraphics", "drawString",
                          "(Lnet/minecraft/client/gui/Font;Ljava/lang/String;IIIZ)V"]],
        "method_25394": [["net/minecraft/client/gui/screens/Screen", "render",
                          "(Lnet/minecraft/client/gui/GuiGraphics;IIF)V"]],
        "method_25368": [["net/minecraft/client/gui/screens/Screen", "gone",
                          "()V"]],
    },
    "fsig": {"field_22789": [["net/minecraft/client/gui/screens/Screen", "width", "I"]]},
}


@unittest.skipUnless(shutil.which("javac"), "needs a JDK to build a fake Minecraft jar")
class ApiDriftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        sources = []
        for name, text in FAKE_NEW_MINECRAFT.items():
            path = root / "src" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            sources.append(str(path))
        subprocess.run(["javac", "-d", str(root / "classes")] + sources, check=True, capture_output=True)
        cls.jar_path = root / "new.jar"
        with zipfile.ZipFile(cls.jar_path, "w") as archive:
            for path in sorted((root / "classes").rglob("*.class")):
                archive.write(path, path.relative_to(root / "classes").as_posix())
        (root / "mod").mkdir()
        (root / "mod" / "A.java").write_text(
            "class A { class_332 g; class_327 f; class_437 s; class_765 l; void m() { g.method_51433(); s.method_25394();"
            " s.method_25368(); int w = s.field_22789; } }\n", encoding="utf-8")
        cls.src = root / "mod"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_class_file_parser_reads_members_and_supertypes(self):
        jar = api_drift.Jar(self.jar_path)
        info = jar.get("net/minecraft/client/gui/screens/Screen")
        self.assertEqual(info["super"], "java/lang/Object")
        self.assertEqual(info["interfaces"], ["net/minecraft/client/gui/components/Renderable"])
        self.assertIn(("guiWidth", "()I", 1), info["methods"])
        self.assertIn(("width", "I", 1), info["fields"])
        self.assertEqual(jar.chain("net/minecraft/client/gui/screens/Screen"),
                         ["net/minecraft/client/gui/screens/Screen", "net/minecraft/client/gui/components/Renderable"])

    def test_a_renamed_class_is_found_by_its_name(self):
        lines, suggestions = api_drift.drift(OLD_TABLE, OLD_SIGS, self.src, api_drift.Jar(self.jar_path))
        text = "\n".join(lines)
        self.assertIn("class net.minecraft.client.gui.GuiGraphics (class_332) is gone", text)
        self.assertEqual(suggestions["classes"]["net/minecraft/class_332"], "net/minecraft/client/gui/GuiGraphicsExtractor")
        self.assertIn("class net.minecraft.client.renderer.LightTexture (class_765) is gone", text)
        self.assertIn("net.minecraft.client.renderer.Lightmap", text)
        self.assertNotIn("class net.minecraft.client.gui.Font (class_327) is gone", text)

    def test_members_are_checked_against_the_renamed_class(self):
        overrides = {"classes": {"net/minecraft/class_332": "net/minecraft/client/gui/GuiGraphicsExtractor"}}
        lines, suggestions = api_drift.drift(OLD_TABLE, OLD_SIGS, self.src, api_drift.Jar(self.jar_path), overrides)
        text = "\n".join(lines)
        self.assertIn("same signature, other name: text", text)
        self.assertEqual(suggestions["methods"]["method_51433"], "text")
        # Screen.render(GuiGraphics, ...) is looked up with the new GuiGraphicsExtractor in its signature
        self.assertEqual(suggestions["methods"]["method_25394"], "extractRenderState")
        # a method nothing in the new class resembles is reported without a suggestion
        self.assertIn("Screen.gone ()V", text)
        self.assertNotIn("method_25368", json.dumps(suggestions))
        # members that still exist are not reported
        self.assertNotIn("field_22789", text)

    def test_overrides_for_members_are_honoured(self):
        overrides = {"classes": {"net/minecraft/class_332": "net/minecraft/client/gui/GuiGraphicsExtractor"},
                     "methods": {"method_51433": "text", "method_25394": "extractRenderState", "method_25368": "guiWidth"}}
        lines, _ = api_drift.drift(OLD_TABLE, OLD_SIGS, self.src, api_drift.Jar(self.jar_path), overrides)
        text = "\n".join(lines)
        self.assertNotIn("method_51433", text)
        self.assertNotIn("method_25394", text)


if __name__ == "__main__":
    unittest.main()
