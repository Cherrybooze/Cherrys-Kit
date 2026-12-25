"""Every Lua file and every script in an XML file compiles, and pictures named in XML files are there.

A file with a syntax error does nothing in the game: a language falls back to English, a command is missing. The
client says so only in its error log, so this is the place that notices."""

from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ElementTree

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1] / "Interface"
BOM = b"\xef\xbb\xbf"


class LoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lua = LuaRuntime(encoding=None)
        cls.load = staticmethod(lua.eval(
            b"function(code, name) local ok, why = loadstring(code, name) if not ok then return why end end"))

    def test_every_lua_file_compiles(self):
        files = sorted(ROOT.rglob("*.lua"))
        self.assertGreater(len(files), 300)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                code = path.read_bytes()
                why = self.load(code[len(BOM):] if code.startswith(BOM) else code, b"=" + path.name.encode())
                self.assertIsNone(why)

    def test_every_script_in_an_xml_file_compiles(self):
        files = sorted(ROOT.rglob("*.xml"))
        self.assertGreater(len(files), 50)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                for element in ElementTree.fromstring(path.read_bytes()).iter():
                    tag = element.tag.split("}")[-1]
                    if tag.startswith("On") and element.text:
                        self.assertIsNone(self.load(element.text.encode("utf-8"), b"=" + tag.encode()))

    def test_pictures_named_in_xml_files_of_the_kit_are_there(self):
        kit = ROOT / "AddOns/CherrysKit"
        have = {str(p.relative_to(ROOT / "AddOns")).replace("\\", "/").lower() for p in kit.rglob("*") if p.is_file()}
        have |= {name.rsplit(".", 1)[0] for name in have}
        for path in sorted(kit.rglob("*.xml")):
            with self.subTest(file=str(path.relative_to(ROOT))):
                for element in ElementTree.fromstring(path.read_bytes()).iter():
                    match = re.match(r"(?i)interface[\\/]+addons[\\/]+(.+)$", element.get("file") or "")
                    if match:
                        self.assertIn(re.sub(r"[\\/]+", "/", match.group(1)).lower(), have)


if __name__ == "__main__":
    unittest.main()
