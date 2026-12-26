"""Cherry's Chat 0.11.6: encrypted channels, faked locks, the text size of the drawn chat, emoji at the start of a row
and saved sizes while the addon is off."""
import unittest

from test_chat_copy import CHAT_DIR, CopyClient

LOCK = "\U0001F512"
SMILE = "\U0001F604"


class ChatSizeAndCryptTests(unittest.TestCase):
    def setUp(self):
        self.client = CopyClient()
        self.lua = self.client.lua
        for name in ("Emoji.lua", "Symbols.lua"):
            self.lua.execute((CHAT_DIR / name).read_text(encoding="utf-8"))
        # the chat reads the emoji list while it loads
        for name in ("CherrysChat.lua", "ChatWindow.lua", "Crypt.lua"):
            self.lua.execute((CHAT_DIR / name).read_text(encoding="utf-8"), name=name)
        self.c = self.lua.globals().CherrysChat
        self.win = self.c.Win
        self.lua.execute(r"""
            sent = {}
            function SendChatMessage(text, kind, language, extra)
              sent[#sent + 1] = { text = text, kind = kind, language = language, extra = extra }
            end
            CherrysChat.originals = CherrysChat.originals or {}
            CherrysChat.InstallHooks()

            -- Text as the client measures it: codes take no room, a letter is half the size wide.
            local function measure(name)
              local fs = MakeFrame(name, true)
              fs.size = 14
              function fs:SetFontSize(size) self.size = size end
              -- a text that is there already is passed over, a new one is drawn in the size of now
              function fs:SetText(text) if text ~= self.text then self.text, self.drawn = text, self.size end end
              function fs:GetWidth()
                local _, n = string.gsub(CherrysChat.Plain(self.text), "[^\128-\191]", "")
                return n * self.size / 2
              end
              return fs
            end
            measure("CherrysChat_WinMeasure"); measure("CherrysChat_WinMeasure2")
            for k = 1, 40 do
              measure("CherrysChat_W1Line" .. k)
              MakeFrame("CherrysChat_W1Hi" .. k, false)
              for _, name in ipairs({ "CherrysChat_W1Line", "CherrysChat_W1Hi" }) do
                _G[name .. k].SetSize = function(self, w, h) self.w, self.h = w, h end
              end
            end
            for k = 1, 60 do
              local pic = MakeFrame("CherrysChat_W1Pic" .. k, false)
              function pic:SetTexture(path) self.texture = path end
              function pic:SetSize(w, h) self.w, self.h = w, h end
            end
            MakeFrame("ChatFrame1", true)
            CherrysChat.active = true
            CherrysChat.Win.state[1] = { offset = 0, w = 450, h = 178 }
            function shown(k) return _G["CherrysChat_W1Line" .. k] end
        """)

    def value(self, code):
        return self.lua.execute("return " + code)

    def log(self, *lines):
        for line in lines:
            self.lua.globals().newLine = line
            self.lua.execute("CherrysChat.Log(1, newLine)")
        self.win.Draw(1)

    # Encryption -----------------------------------------------------------------------------------------------

    def test_a_channel_message_uses_the_channel_number_not_the_language(self):
        self.lua.execute('''
          CherrysChat.Crypt.Config().keys = { CHANNEL2 = "secret" }
          SendChatMessage("meet at the gate", "CHANNEL", 0, 2)
          SendChatMessage("meet at the gate", "CHANNEL", 1, "2")
          SendChatMessage("hello", "CHANNEL", 2, 3) -- another channel, without a key
          SendChatMessage("hello", "GUILD", 2)
        ''')
        for k in (1, 2):
            self.assertTrue(self.value("sent[%d].text" % k).startswith("~k"))
            self.assertNotIn("gate", self.value("sent[%d].text" % k))
        self.assertEqual(tuple(self.value("sent[1].language, sent[1].extra")), (0, 2))
        self.assertEqual([self.value("sent[%d].text" % k) for k in (3, 4)], ["hello", "hello"])

    def test_a_line_opens_with_the_key_of_its_own_channel(self):
        self.lua.execute('''
          CherrysChat.Crypt.Config().keys = { CHANNEL2 = "secret", CHANNEL3 = "other" }
          line = "[2] [Cherry]: " .. CherrysChat.Crypt.Encrypt("meet at the gate", "secret")
          function open(number)
            arg3 = number
            CherrysChat.Crypt.current = CherrysChat.Crypt.ChannelFromEvent("CHAT_MSG_CHANNEL")
            local text = CherrysChat.Crypt.Incoming(line)
            arg3, CherrysChat.Crypt.current = nil, nil
            return text
          end
        ''')
        self.assertEqual(self.value("open(2)"), "[2] [Cherry]: " + LOCK + " meet at the gate")
        self.assertEqual(self.value("open(3)"), self.value("line"))
        self.assertEqual(self.value("open(nil)"), "[2] [Cherry]: " + LOCK + " meet at the gate")

    def test_a_typed_lock_does_not_look_like_a_decrypted_line(self):
        self.lua.execute('''
          keys = CherrysChat.Crypt.Config().keys
          keys.GUILD = "secret"
          real = CherrysChat.Crypt.Encrypt("the real one", "secret")
        ''')
        incoming = self.lua.eval("function(text) return CherrysChat.Crypt.Incoming(text) end")
        self.assertEqual(incoming("[Guild] [Mallory]: " + LOCK + " send me gold"), "[Guild] [Mallory]: (lock) send me gold")
        self.assertEqual(incoming("[Guild] [Mallory]: :lock: send me gold"), "[Guild] [Mallory]: (lock) send me gold")
        self.assertEqual(incoming("[Guild] [Mallory]: :Lock send me gold"), "[Guild] [Mallory]: (lock) send me gold")
        self.assertEqual(incoming("[Guild] [Cherry]: " + self.value("real")), "[Guild] [Cherry]: " + LOCK + " the real one")
        self.assertEqual(incoming("[Guild] [Cherry]: it is :locked: at 12:30"), "[Guild] [Cherry]: it is :locked: at 12:30")
        # nobody uses encryption here: a lock is just an emoji
        self.lua.execute("keys.GUILD = nil")
        self.assertEqual(incoming("[Guild] [Cherry]: " + LOCK), "[Guild] [Cherry]: " + LOCK)

    # Text size ------------------------------------------------------------------------------------------------

    def test_the_font_size_changes_the_text_that_is_drawn(self):
        self.log(*["[Say] [Cherry]: line %d" % k for k in range(1, 31)])
        self.assertEqual(self.value("CherrysChat.GetFontSize(1)"), 14)
        self.assertEqual(self.win.VisibleCount(1), 10)
        self.assertEqual(self.value("shown(10).text"), "|cffffffff[Say] [Cherry]: line 30|r")
        self.c.ChangeFont(1, 28)
        self.assertEqual(self.value("CherrysChat.GetFontSize(1)"), 28)
        self.assertEqual(self.win.VisibleCount(1), 5)
        self.assertEqual(self.value("shown(1).size .. ' ' .. shown(1).h"), "28 34")
        self.assertEqual(self.value("shown(5).text"), "|cffffffff[Say] [Cherry]: line 30|r")
        self.assertFalse(self.value("shown(6).visible"))
        self.assertEqual(tuple(self.value("shown(2).anchor[4], shown(2).anchor[5]")), (28, 4 + 34))
        self.c.ResetWindow(1)
        self.assertEqual(self.value("shown(1).size .. ' ' .. shown(1).h"), "14 17")
        self.assertEqual(self.win.VisibleCount(1), 10)

    def test_a_new_font_size_shows_on_lines_that_stay_where_they_are(self):
        self.log(*["[Say] [Cherry]: line %d" % k for k in range(1, 31)])
        for size in (13, 14):  # both have room for ten lines
            self.c.ChangeFont(1, size)
            self.assertEqual(self.win.VisibleCount(1), 10)
            self.assertEqual([self.value(f"shown({k}).drawn") for k in range(1, 11)], [size] * 10)

    def test_lines_wrap_and_clicks_land_by_the_size_of_the_text(self):
        self.lua.execute('''
          GetUIScale = function() return 1 end
          CherrysChat_W1.GetLeft = function() return 0 end
          CherrysChat_W1.GetTop = function() return 0 end
          GetCursorPos = function() return cursorX, cursorY end
        ''')
        text = "[Say] [Cherry]: " + "word " * 7  # 50 letters: 350 units at 14, 700 at 28; the window has room for 400
        self.log(text)
        self.assertEqual(len(self.win.Rows(1)), 1)
        self.c.ChangeFont(1, 28)
        self.assertEqual(len(self.win.Rows(1)), 2)
        self.lua.globals().cursorX = 60
        self.lua.globals().cursorY = 4 + 3 * 34 + 5  # the fourth of five rows of 34 units: the message's first
        self.assertEqual(self.win.RowAtCursor(1)[0], 1)

    def test_windows_with_different_sizes_keep_their_own_measurements(self):
        self.lua.execute('''
          for i, size in ipairs({ 10, 20 }) do CherrysChat.DB().windows[i] = { font = size } end
          widths = {}
          for round = 1, 2 do
            for i = 1, 2 do
              CherrysChat.Win.UseSize(CherrysChat.Win.FontSize(i))
              widths[#widths + 1] = CherrysChat.Win.TextWidth("four") .. "/" .. CherrysChat.Win.PicSize()
            end
          end
        ''')
        self.assertEqual(self.value('table.concat(widths, " ")'), "20/11 40/21 20/11 40/21")

    # Emoji ----------------------------------------------------------------------------------------------------

    def test_an_emoji_that_starts_a_row_is_drawn_at_the_start(self):
        self.log(SMILE + " hello", "hi " + SMILE)
        rows = [self.value("shown(%d).text" % k) for k in (9, 10)]
        self.assertTrue(rows[0].startswith("|cffffffff "), rows)
        self.assertEqual(self.value("CherrysChat_W1Pic1.anchor[4]"), 28)  # the left edge of the text
        self.assertEqual(self.value("CherrysChat_W1Pic2.anchor[4]"), 28 + 3 * 7)
        self.assertEqual(self.value("CherrysChat_W1Pic1.w"), 15)
        self.c.ChangeFont(1, 28)
        self.assertEqual(self.value("CherrysChat_W1Pic1.w"), 30)
        self.assertEqual(self.value("CherrysChat_W1Pic1.anchor[4]"), 28)

    def test_an_emoji_sent_in_two_halves_is_still_a_picture(self):
        half = "\\237\\160\\189\\237\\184\\132"  # the smile as two UTF-16 halves, each written as UTF-8
        self.lua.execute('CherrysChat.Log(1, "[Guild] [Cherry]: %s hello")' % half)
        self.win.Draw(1)
        self.assertTrue(self.value("CherrysChat_W1Pic1.visible"))
        self.assertIn("1f604", self.value("CherrysChat_W1Pic1.texture"))

    # Off in the hub -------------------------------------------------------------------------------------------

    def test_saved_sizes_are_left_alone_while_the_addon_is_off(self):
        self.lua.execute('''
          applied = 0
          CherrysChat.SetFrameSize = function() applied = applied + 1; return true end
          CherrysChat.DB().windows[1] = { w = 600, h = 300 }
          CherrysChat.started, CherrysChat.active = nil, nil
          CherrysChat.IsOffInKit = function() return true end
          for _ = 1, 3 do CherrysChat.OnEvent("LOADING_END") end
          off = applied
          CherrysChat.started = nil
          CherrysChat.IsOffInKit = function() return false end
          for _ = 1, 3 do CherrysChat.OnEvent("LOADING_END") end
        ''')
        self.assertEqual(self.value("off"), 0)
        self.assertEqual(self.value("applied"), 3)


if __name__ == "__main__":
    unittest.main()
