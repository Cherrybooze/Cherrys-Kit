"""Cherry's Chat with Cherry's Info's chat timestamps and filters (pbInfo inside Cherry's Chat's wrapper).

In game (2027-01-01) pbInfo had wrapped the chat frame first. While Cherry's Chat drew the window, real lines
never reached pbInfo (no stamps), and the blank lines Cherry's Chat pushes into the game's window got stamps
and showed under the chat as rows of times.
"""

from pathlib import Path
import unittest

from test_chat_copy import CopyClient

KIT = Path(__file__).resolve().parents[1] / "Interface" / "AddOns" / "CherrysKit"
PBINFO_CHAT = KIT / "CherrysInfo" / "Includes" / "inc.ChatFrame.lua"


class PbInfoInsideChatTests(unittest.TestCase):
    def setUp(self):
        self.client = CopyClient()
        self.lua = self.client.lua
        self.lua.execute("""
          gameLines = {}
          ChatFrame1 = { GetID = function() return 1 end }
          function ChatFrame1:AddMessage(msg) table.insert(gameLines, msg) end
          function pbIsEmpty(s) return s == nil or s == "" end
          pbInfoSettings = { TIMESTAMP = true, CHATFRAMEHIDEXPTP = true }
          pbInfo = { ChatFrame = { Scripts = {}, XPTP = { "^You gain", "^XP" }, XPTPDebt = { "x^", "x^" },
                                   Progress = { "x^" } },
                     Hooked = {}, MarkOurs = function(f) return f end,
                     Original = function(_, f) return f end }
          ChatFrame_OnEvent = function() end
          UnitPopupButtons, UnitPopupMenus = {}, { LOOT_THRESHOLD = {} }
          DEFAULT_CHAT_CHANNEL = {}
        """)
        self.lua.execute(PBINFO_CHAT.read_text(encoding="utf-8"))
        self.lua.execute("""
          pbInfo.ChatFrame.TimeStamp = function() return "[12:00] " end
          ChatFrame_OnEvent(ChatFrame1, "CHAT_MSG_SAY") -- pbInfo wraps the frame first
          CherrysChat.InstallHooks()
        """)
        self.chat = self.lua.globals().CherrysChat

    def own(self, on):
        self.lua.globals().owning = on
        self.lua.execute("CherrysChat.Win.Owns = function() return owning end")

    def game_lines(self):
        t = self.lua.globals().gameLines
        return [t[k] for k in range(1, len(t) + 1)]

    def logged(self):
        t = self.chat.log[1]
        return [t[k] for k in range(1, len(t) + 1)] if t else []

    def test_drawn_lines_keep_the_timestamp(self):
        self.own(True)
        self.lua.execute("ChatFrame1:AddMessage('hello')")
        self.assertEqual(self.logged(), ["[12:00] hello"])
        self.assertEqual(self.game_lines(), [])

    def test_pbinfo_filters_hide_drawn_lines(self):
        self.own(True)
        self.lua.execute("ChatFrame1:AddMessage('You gain 10 XP')")
        self.assertEqual(self.logged(), [])

    def test_game_drawn_lines_get_one_stamp(self):
        self.own(False)
        self.lua.execute("ChatFrame1:AddMessage('hello')")
        self.assertEqual(self.game_lines(), ["[12:00] hello"])
        self.assertEqual(self.logged(), ["[12:00] hello"])

    def test_flush_lines_stay_blank(self):
        self.lua.execute("CherrysChat.Win.flushed = nil; CherrysChat.Win.WINDOWS = 1; CherrysChat.Win.FlushGameText()")
        lines = self.game_lines()
        self.assertEqual(len(lines), self.lua.eval("CherrysChat.Win.FLUSH_LINES"))
        self.assertTrue(all(line.strip() == "" for line in lines), lines[:3])

    def test_pbinfo_stamps_no_blank_line(self):
        self.lua.execute("pbInfo.ChatFrame.AddMessage(ChatFrame1, ' ')")
        self.assertEqual(self.game_lines(), [" "])


if __name__ == "__main__":
    unittest.main()
