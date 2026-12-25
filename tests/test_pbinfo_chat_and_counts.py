"""pbInfo's /mobinfo command, and the material counts in tooltips after a bag changes."""

from pathlib import Path
import unittest
import xml.etree.ElementTree as ElementTree

from lupa.lua51 import LuaRuntime


SOURCE = Path(__file__).resolve().parents[1] / "Interface/AddOns/CherrysKit/CherrysInfo"
CLIENT = r'''
target = { name = "Old Bear", class = "Warrior", sub = "", level = 50, sublevel = 0, hp = 40, npc = true }
function UnitName(unit) return unit == "target" and target and target.name or nil end
function UnitClass() return target.class, target.sub end
function UnitLevel() return target.level, target.sublevel end
function UnitHealth() return target.hp end
function UnitMaxHealth() return target.maxhp or 100 end
function UnitChangeHealth() return 777 end
function UnitExists() return target ~= nil end
function UnitIsPlayer() return not target.npc end
inParty = false
function UnitInParty() return inParty end
function UnitInRaid() return false end
sent, shown = {}, {}
function SendChatMessage(text, kind, language, to) sent[#sent + 1] = { text = text, kind = kind, to = to } end
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) shown[#shown + 1] = text end }
SlashCmdList = {}
pbInfo = { MobDB = { Mobs = {} }, Classes = {}, Hooked = {}, Tooltip = { Scripts = {} }, MatDBitemCount = {},
  Locale = { Tooltip = { HP = "HP" }, Messages = { NVT = "No valid target" } },
  Original = function(_, fn) return fn end, MarkOurs = function() end }
pbInfoSettings = { ENABLE = true, MATINFOITEMCOUNT = true }
bag, bank = {}, {}
function GetGoodsItemInfo(i) local x = bag[i]; if x then return "icon", x[1], x[2] end return "", "", 0 end
function GetBankItemInfo(i) local x = bank[i]; if x then return "icon", x[1], x[2] end return "", "", 0 end
function GetBagItemLink() end
function GetBankItemLink() end
'''


class PbInfoTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(CLIENT)
        for name in ("Libs/lib.pbTools.lua", "Includes/inc.MobDB.lua", "Includes/inc.Tooltip.lua", "Includes/inc.Chat.lua"):
            self.lua.execute((SOURCE / name).read_text(encoding="utf-8-sig"))
        self.g = self.lua.globals()

    def mobinfo(self, words=""):
        self.assertEqual(self.g.SLASH_pbInfoChat1, "/mobinfo")
        self.g.SlashCmdList.pbInfoChat(None, words)

    def test_mobinfo_shows_the_target(self):
        self.mobinfo()
        self.assertIn("Old Bear - HP: 777 (40%)", self.g.shown[1])
        # once seen at full health, its real health is worked out
        self.lua.execute('pbInfo.MobDB.Mobs["Old Bear"] = { [50] = { Warrior = { healthpoints = 20000 } } }')
        self.mobinfo()
        self.assertIn("Old Bear - HP: 8000 (40%)", self.g.shown[2])
        self.g.target = None
        self.mobinfo()
        self.assertIn("No valid target", self.g.shown[3])

    def test_mobinfo_tells_the_party_or_a_player(self):
        self.lua.execute('target = { name = "Cherry", class = "Druid", sub = "Scout", level = 70, sublevel = 60, hp = 900, maxhp = 1000 }')
        self.g.inParty = True
        self.mobinfo()
        self.assertEqual((self.g.sent[1].kind, self.g.sent[1].to), ("PARTY", None))
        self.assertIn("Cherry - HP: 900 (90%) - Druid (70) / Scout (60)", self.g.sent[1].text)
        self.mobinfo("Friend")
        self.assertEqual((self.g.sent[2].kind, self.g.sent[2].to), ("WHISPER", "Friend"))

    def test_counts_are_read_again_when_the_last_stack_leaves_the_bag(self):
        handler = None
        for element in ElementTree.parse(SOURCE / "Xml/pbInfo.xml").getroot().iter():
            if element.tag.endswith("OnEvent") and "BAG_ITEM_UPDATE" in (element.text or ""):
                handler = element.text
        self.assertIsNotNone(handler)
        self.lua.execute("function OnEvent(event, arg1) " + handler + " end")
        self.lua.execute('''
          bag[61], bag[62] = { "Zinc Ore", 30 }, { "Zinc Ore", 5 }
          count = function(name)
            if type(pbInfo.MatDBitemCount[name]) ~= "table" then pbInfo.MatDBitemCount[name] = pbInfo.Tooltip.getItemCount(name) end
            return pbInfo.MatDBitemCount[name][1], pbInfo.MatDBitemCount[name][2]
          end''')
        self.assertEqual(self.lua.eval('count("Zinc Ore")'), (35, 0))
        # to the bank: both slots are empty now, so neither can say whose count is old
        self.lua.execute('bank[3] = { "Zinc Ore", 35 }; bag = {}; OnEvent("BAG_ITEM_UPDATE", 61); OnEvent("BAG_ITEM_UPDATE", 62)')
        self.assertEqual(self.lua.eval('count("Zinc Ore")'), (0, 35))


if __name__ == "__main__":
    unittest.main()
