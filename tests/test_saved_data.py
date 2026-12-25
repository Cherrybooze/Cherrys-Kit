"""What the game keeps of each addon's saved tables, on the whole-kit stand-in client of test_addons_alone.

From the client source (Interface/interface.cpp): at logout and at Reload UI the save files are written anew with
only the names registered by SaveVariables or SaveVariablesPerCharacter since the game was started, so a table nobody
registered in that session is gone. The Lua state outlives a character change: the addon files run again and then the
new character's own save file, so a table that file doesn't have still holds the last character's.
"""
import os
import re
import unittest
from pathlib import Path

import test_addons_alone as kit

ROOT = Path(__file__).resolve().parents[1]

CLIENT = """
  saved_shared, saved_char = {}, {}
  SaveVariables = function(name) saved_shared[tostring(name)] = true end
  SaveVariablesPerCharacter = function(name) saved_char[tostring(name)] = true end
  who = "Aaa"
  UnitName = function(unit) if unit == "player" then return who end return nil end
  UnitLevel = function() return 50 end
  GetServerName = function() return "Srv" end
"""


class Session(kit.Install):
    """One game session. `saves` is Lua that stands for the save files: it runs after the addon files."""

    def __init__(self, folders, saves=""):
        super().__init__(folders, folders, before=CLIENT)
        self.saves = saves

    def fire(self):
        self.lua.execute(self.saves)
        super().fire()

    def next_character(self, name, saves=""):
        """Back to character selection and in again: the same Lua state, every addon file run anew."""
        self.saves = saves
        self.lua.execute(f'who = "{name}"')
        before = os.getcwd()
        os.chdir(self.game)
        try:
            self.scripts = []
            for entry in kit.manifest():
                self.load(f"{kit.KIT_PATH}/{entry}")
            self.fire()
        finally:
            os.chdir(before)

    def registered(self):
        g = self.lua.globals()
        return set(map(str, g.saved_shared.keys())), set(map(str, g.saved_char.keys()))


class SavedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folders = kit.packages()

    def session(self, saves=""):
        session = Session(self.folders, saves)
        self.addCleanup(session.close)
        session.run()
        return session

    def test_an_addon_that_is_off_keeps_its_saved_tables(self):
        shared, own = self.session().registered()
        self.assertIn("AAH_SavedHistoryTable", shared)
        self.assertIn("UMMConfig", shared)
        self.assertIn("zBagQSItemFilter", own)
        keys = [package.get("hub_key", package["folder"]) for package in kit.all_packages()]
        off = self.session("CherrysKit_DB = { disabled = { %s } }" % ", ".join(f'["{key}"] = true' for key in keys))
        self.assertFalse(off.lua.eval('CherrysKit.IsEnabled("AdvancedAuctionHouse") or CherrysKit.IsEnabled("zBag")'))
        shared_off, own_off = off.registered()
        self.assertEqual(sorted(shared - shared_off), [])
        self.assertEqual(sorted(own - own_off), [])

    def test_every_name_the_kit_saves_is_registered_without_opening_a_window(self):
        shared, own = self.session().registered()
        named = re.compile(r'SaveVariables(PerCharacter)?\("(\w+)"\)')
        # zBag_VAR is only read, from saves of older versions. pbInfoPlayers is kept only while its setting is on.
        optional = {"zBag_VAR", "pbInfoPlayers"}
        for folder in (kit.KIT, *kit.BESIDE.values()):
            for path in sorted(folder.rglob("*")):
                if path.suffix.lower() not in (".lua", ".xml") or "Libs" in path.parts or "Library" in path.parts:
                    continue
                for per_character, name in named.findall(path.read_text(encoding="utf-8", errors="replace")):
                    if name in optional:
                        continue
                    with self.subTest(file=path.name, name=name):
                        self.assertIn(name, own if per_character else shared)

    def test_a_new_character_does_not_start_with_the_last_ones_tables(self):
        session = self.session("""
          ZShop_Char = { claimed = 1700000000, x = 10, y = 20 }
          zBagQSItemFilter = { { Name = "Zinc Ore", StoreAction = 2, EntryType = 2 } }
        """)
        lua = session.lua
        self.assertEqual(lua.eval("ZShop_Char.claimed"), 1700000000)
        self.assertEqual(lua.eval("zBagQSItemFilter[1].Name"), "Zinc Ore")
        session.next_character("Bbb")
        self.assertIsNone(lua.eval("ZShop_Char.claimed"))
        self.assertEqual(lua.eval("#zBagQSItemFilter"), 0)
        # and one with its own save file gets its own back
        session.next_character("Aaa", """
          ZShop_Char = { claimed = 1700000000, owner = "Aaa" }
          zBagQSItemFilter = { { Name = "Zinc Ore", StoreAction = 2, EntryType = 2 }, owner = "Aaa" }
        """)
        self.assertEqual(lua.eval("ZShop_Char.claimed"), 1700000000)
        self.assertEqual(lua.eval("zBagQSItemFilter[1].Name"), "Zinc Ore")

    def test_reload_ui_keeps_a_table_whose_save_file_could_not_be_written(self):
        session = self.session("""
          ZShop_Char = { claimed = 1700000000 }
          zBagQSItemFilter = { { Name = "Zinc Ore", StoreAction = 3, EntryType = 2 } }
        """)
        session.next_character("Aaa")
        self.assertEqual(session.lua.eval("ZShop_Char.claimed"), 1700000000)
        self.assertEqual(session.lua.eval("zBagQSItemFilter[1].Name"), "Zinc Ore")


if __name__ == "__main__":
    unittest.main()
