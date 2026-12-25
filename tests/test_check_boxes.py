"""Tick boxes read their state with IsChecked: the client's CheckButton has no GetChecked (uiluacheckbutton.cpp
registers only SetChecked and IsChecked), so a script that calls it stops with an error and changes nothing."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT / "Interface/AddOns"


def click_script(path, name):
    for node in ET.parse(path).getroot().iter():
        if node.tag.rsplit("}", 1)[-1] == "CheckButton" and node.get("name") == name:
            for script in node.iter():
                if script.tag.rsplit("}", 1)[-1] == "OnClick":
                    return script.text
    raise AssertionError(f"{path.name} has no {name} with an OnClick")


class CheckBoxTests(unittest.TestCase):
    def test_no_script_calls_getchecked(self):
        for path in sorted((ROOT / "Interface").rglob("*")):
            if path.suffix.lower() in (".lua", ".xml"):
                self.assertNotRegex(path.read_text(encoding="utf-8", errors="replace"), r"[:.]GetChecked\b", str(path))

    def click(self, path, name, checked, calls):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(calls)
        lua.execute("""
          this = setmetatable({}, { __index = { IsChecked = function() return checked end, SetChecked = function() end } })
        """)
        lua.globals().checked = checked
        lua.execute(click_script(path, name))
        return lua.eval("got")

    def test_each_box_passes_on_its_state(self):
        zshop = ADDONS / "CherrysKit/ZShop/ZShop.xml"
        lognextchar = ADDONS / "LogNextChar/LogNextChar.xml"
        for path, name, calls in (
            (zshop, "ZShopFrameShowButton", "ZShop = { Button = { SetShown = function(on) got = on end } }"),
            (zshop, "ZShopFrameLockButton", "ZShop = { Button = { SetLocked = function(on) got = on end } }"),
            (lognextchar, "LogNextCharFrameShow", "LogNextChar = { SetShown = function(on) got = on end }"),
        ):
            for checked in (True, False):
                with self.subTest(box=name, checked=checked):
                    self.assertIs(self.click(path, name, checked, calls), checked)


if __name__ == "__main__":
    unittest.main()
