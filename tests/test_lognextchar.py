"""LogNextChar in game: Next / Prev buttons, greying, the settings window, the hub and /lnc."""
import os
import unittest
import xml.etree.ElementTree as ET

from lua_env import ROOT, in_game, lua_list, run_file

HUB = """
hub_rows = {}
hub_enabled = true
CherrysKit = {
  Register = function(entry) hub_rows[entry.folder] = entry end,
  IsEnabled = function(folder) return hub_enabled end,
}
"""


XML = os.path.join(ROOT, "AddOns", "LogNextChar", "LogNextChar.xml")
NS = "{http://www.runewaker.com/}"


def script(lua, button, name, key="LBUTTON"):
    """Runs a button's handler the way its layout writes it"""
    template = next(f for f in ET.parse(XML).getroot() if f.get("name") == "LogNextCharButtonTemplate")
    code = template.find(f"{NS}Scripts/{NS}{name}").text
    lua.execute(f'local this, key = {button}, "{key}"; {code}')


def press(lua, button, key="LBUTTON", move=None):
    lua.execute(f'LogNextChar.OnMouseDown("{key}")')
    if move:
        lua.execute(f"LogNextCharBar.x = LogNextCharBar.x + {move}")
    lua.execute(f"LogNextChar.OnMouseUp({button})")


class LoginScreenHalfTest(unittest.TestCase):
    def test_saved_variables_reach_the_login_screen_half(self):
        lua = in_game("CherrysLoginxml_Live = {values = {character_sort = true}}")
        run_file(lua, "AddOns/LogNextChar/LoginScreen.lua")
        lua.execute('LogNextChar.OnEvent("VARIABLES_LOADED")')
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.character_sort"))

    def test_they_are_kept_with_the_addon_off_in_the_hub(self):
        # The login screen runs all the same, so its settings count
        lua = in_game(HUB + "hub_enabled = false; CherrysLoginxml_Live = {values = {character_sort = true}}")
        run_file(lua, "AddOns/LogNextChar/LoginScreen.lua")
        before = len(lua_list(lua.eval("chat")))
        lua.execute('CherrysLoginxml_Settings = {character_sort = false, old = 1}; LogNextChar.OnEvent("VARIABLES_LOADED")')
        self.assertEqual(lua.eval("tostring(CherrysLoginxml_Settings.character_sort) .. CherrysLoginxml_Settings.old"), "true1")
        self.assertEqual(len(lua_list(lua.eval("chat"))), before)  # and not a word about a missing login screen


class LayoutTest(unittest.TestCase):
    def test_prev_above_next_and_logout_at_their_left(self):
        # Prev on top counts down like the character list; Logout hangs at the left, halfway down
        ns = NS
        bar = next(f for f in ET.parse(XML).getroot() if f.get("name") == "LogNextCharBar")
        buttons = {b.get("name"): b.find(f"{ns}Anchors/{ns}Anchor").get("point") for b in bar.find(f"{ns}Frames")}
        self.assertEqual(buttons, {"$parentPrev": "TOPRIGHT", "$parentNext": "BOTTOMRIGHT", "$parentLogout": "LEFT"})
        size = bar.find(f"{ns}Size/{ns}AbsDimension")
        self.assertEqual((int(size.get("x")), int(size.get("y"))), (74, 74))  # two 36 tiles and a 2 gap each way
        anchor = bar.find(f"{ns}Anchors/{ns}Anchor")
        offset = anchor.find(f"{ns}Offset/{ns}AbsDimension")
        self.assertEqual((anchor.get("point"), offset.get("x"), offset.get("y")), ("TOPRIGHT", "21", "89"))

    def test_slot_number_drawn_behind_the_name(self):
        # Within a layer the client draws in the order listed, so the number comes before the name
        ns = NS
        template = next(f for f in ET.parse(XML).getroot() if f.get("name") == "LogNextCharButtonTemplate")
        overlay = next(layer for layer in template.iter(f"{ns}Layer") if layer.get("level") == "OVERLAY")
        texts = [s.get("name") for s in overlay.findall(f"{ns}FontString")]
        self.assertEqual(texts, ["$parentNumber", "$parentLetters"])
        height = {s.get("name"): int(s.find(f"{ns}FontHeight/{ns}AbsValue").get("val"))
                  for s in overlay.findall(f"{ns}FontString")}
        self.assertGreater(height["$parentNumber"], height["$parentLetters"])


class LoadTest(unittest.TestCase):
    def test_both_buttons_ready_at_load(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C", "D", "E", "F", "G", "H"}; CHARACTER_SELECT = {selectedIndex = 1}')
        self.assertEqual((lua.eval("LogNextCharBarNext.mode"), lua.eval("LogNextCharBarPrev.mode")), ("next", "prev"))
        self.assertEqual(lua.eval("LogNextCharBarPrevIcon.path"), "Interface/AddOns/LogNextChar/gfx/button.tga")
        self.assertEqual(lua.eval("LogNextCharBarPrevLetters.text"), "Prev")
        self.assertEqual(lua.eval("LogNextCharBarPrevNumber.text"), "8")  # numbered before any hover

    def test_a_failing_step_leaves_the_other_button_working(self):
        lua = in_game('LogNextCharBarNextNumber = {SetText = function() error("broken") end}')
        self.assertEqual(lua.eval("LogNextCharBarPrev.mode"), "prev")
        self.assertEqual(lua.eval("LogNextCharBarPrevLetters.text"), "Prev")
        self.assertTrue(any("Next button failed" in line for line in lua_list(lua.eval("chat"))))

    def test_prev_from_the_first_character_goes_to_the_last(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C", "D", "E", "F", "G", "H"}; CHARACTER_SELECT = {selectedIndex = 1}')
        press(lua, "LogNextCharBarPrev")
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), ("prev", 1))
        self.assertFalse(any("Unknown mode" in line for line in lua_list(lua.eval("chat"))))


class SlotNumberTest(unittest.TestCase):
    def numbers(self, lua):
        return lua.eval("LogNextCharBarNextNumber.text"), lua.eval("LogNextCharBarPrevNumber.text")

    def name_spot(self, lua, button):
        return lua.eval(f"LogNextCharBar{button}Letters.anchor[1]")

    def test_next_and_prev_show_the_slots_they_log_into(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C", "D", "E", "F", "G", "H"}; CHARACTER_SELECT = {selectedIndex = 4}')
        self.assertEqual(self.numbers(lua), ("5", "3"))
        self.assertEqual((self.name_spot(lua, "Next"), self.name_spot(lua, "Prev")), ("TOP", "TOP"))

    def test_the_number_has_its_own_colour(self):
        lua = in_game()
        for button in ("Next", "Prev"):
            color = lua_list(lua.eval(f"LogNextCharBar{button}Number.color"))
            self.assertEqual(color, lua_list(lua.eval("LogNextChar.NUMBER_COLOR")))
            self.assertIsNone(lua.eval(f"LogNextCharBar{button}Letters.color"))  # the name keeps its font's gold

    def test_numbers_go_round_like_the_switch(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C"}; CHARACTER_SELECT = {selectedIndex = 3}')
        self.assertEqual(self.numbers(lua), ("1", "2"))
        lua.execute('CHARACTER_SELECT.selectedIndex = 1; LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(self.numbers(lua), ("2", "3"))

    def test_name_alone_in_the_middle_without_a_list_or_with_one_character(self):
        lua = in_game()
        self.assertEqual(self.numbers(lua), ("", ""))
        self.assertEqual(self.name_spot(lua, "Next"), "CENTER")
        lua.execute('LOGCHAR_ROSTER = {"A"}; CHARACTER_SELECT = {selectedIndex = 1}; LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(self.numbers(lua), ("", ""))
        self.assertEqual(self.name_spot(lua, "Prev"), "CENTER")

    def test_numbers_follow_the_character_screens_order(self):
        # Edit character order put D first: playing D (slot 4) is number 1, so Next is C (2), Prev is B (4)
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C", "D"}; LOGCHAR_ORDER = {"D", "C", "A", "B"};'
                      ' CHARACTER_SELECT = {selectedIndex = 4}')
        self.assertEqual(self.numbers(lua), ("2", "4"))
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertEqual(lua_list(lua.eval("tip"))[1], "C (2/4)")
        lua.execute('UnitName = function() return "A" end; LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(self.numbers(lua), ("4", "2"))  # by name first: A is number 3

    def test_an_order_that_doesnt_match_the_list_is_ignored(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B", "C"}; LOGCHAR_ORDER = {"C", "A"}; CHARACTER_SELECT = {selectedIndex = 2}')
        self.assertEqual(self.numbers(lua), ("3", "1"))

    def test_a_list_that_arrives_later_shows_on_hover(self):
        lua = in_game()
        lua.execute('LOGCHAR_ROSTER = {"A", "B"}; CHARACTER_SELECT = {selectedIndex = 1}')
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertEqual(self.numbers(lua), ("2", "2"))
        self.assertEqual(self.name_spot(lua, "Next"), "TOP")


class DefaultSpotTest(unittest.TestCase):
    def anchor(self, lua):
        return lua_list(lua.eval("LogNextCharBar.anchor"))

    def test_sits_under_the_minimap(self):
        point, x, y, relative_to, relative_point = self.anchor(in_game())
        # Right edge anchored where the old 36-wide bar's was (TOP at x 3), so Prev / Next stay put
        self.assertEqual((point, relative_to, relative_point), ("TOPRIGHT", "MinimapViewFrame", "CENTER"))
        self.assertEqual((x, y), (21, 89))

    def test_client_without_that_frame(self):
        point, x, y, relative_to, relative_point = self.anchor(in_game("MinimapViewFrame = nil"))
        self.assertEqual((point, relative_to, relative_point), ("TOPRIGHT", "UIParent", "TOPRIGHT"))

    def test_moved_buttons_stay_where_they_were_put(self):
        lua = in_game()
        lua.execute('LogNextChar.Set("position", {x = 0.5, y = 0.5}); LogNextChar.Place()')
        point, x, y, relative_to, relative_point = self.anchor(lua)
        self.assertEqual((point, relative_to), ("TOPLEFT", "UIParent"))
        self.assertEqual((x, y), (0.5 * (1920 - 74), 0.5 * (1080 - 74)))

    def test_they_hold_on_to_the_nearest_corner(self):
        lua = in_game()
        for x, y, corner in [(0.2, 0.3, "TOPLEFT"), (0.9, 0.3, "TOPRIGHT"), (0.2, 0.75, "BOTTOMLEFT"), (1, 1, "BOTTOMRIGHT")]:
            with self.subTest(corner=corner):
                lua.execute(f'LogNextChar.Set("position", {{x = {x}, y = {y}}}); LogNextChar.Place()')
                point, off_x, off_y, relative_to, relative_point = self.anchor(lua)
                self.assertEqual((point, relative_point, relative_to), (corner, corner, "UIParent"))
                # The same spot on the screen, whichever corner it is counted from
                self.assertAlmostEqual(off_x + (1920 - 74 if "RIGHT" in corner else 0), x * (1920 - 74))
                self.assertAlmostEqual(off_y + (1080 - 74 if "BOTTOM" in corner else 0), y * (1080 - 74))

    def test_a_new_screen_shape_places_them_again(self):
        lua = in_game()
        events = lua.eval("""(function() local list = {}
          LogNextCharBar.RegisterEvent = function(_, name) table.insert(list, name) end
          LogNextChar.OnLoad(LogNextCharBar); return table.concat(list, " ") end)()""")
        self.assertIn("SCREEN_RESIZE", events.split())
        lua.execute('LogNextChar.Set("position", {x = 0.75, y = 0.2}); LogNextChar.Place()')
        self.assertAlmostEqual(self.anchor(lua)[1], -0.25 * (1920 - 74))
        # A narrower window
        lua.execute('function GetScreenWidth() return 1024 end; LogNextChar.OnEvent("SCREEN_RESIZE")')
        self.assertAlmostEqual(self.anchor(lua)[1], -0.25 * (1024 - 74))
        # A new UI scale sends nothing: the next loading screen sets it right
        lua.execute('function GetUIScale() return 0.5 end; LogNextChar.OnEvent("LOADING_END")')
        self.assertAlmostEqual(self.anchor(lua)[1], -0.25 * (2048 - 74))
        # Not out of the hand of somebody who is moving them
        lua.execute('LogNextChar.SetLocked(false); LogNextChar.OnMouseDown("RBUTTON"); LogNextCharBar.anchor = nil')
        lua.execute('LogNextChar.OnEvent("SCREEN_RESIZE"); LogNextChar.OnEvent("LOADING_END")')
        self.assertIsNone(lua.eval("LogNextCharBar.anchor"))

    def test_probe_reports_without_switching(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "probe")')
        chat = lua_list(lua.eval("chat"))
        self.assertTrue(any("MinimapViewFrame: at 1000, 20" in line for line in chat))
        self.assertEqual(lua.eval("logouts"), 0)


class SwitchReportTest(unittest.TestCase):
    def test_says_once_why_the_login_screen_could_not_switch(self):
        lua = in_game('LOGCHAR_FAILED = "No character list 120 s after logging out"')
        lua.execute('LogNextChar.OnEvent("LOADING_END")')
        chat = lua_list(lua.eval("chat"))
        self.assertIn("The login screen couldn't switch: No character list 120 s after logging out.", chat[-1])
        self.assertIsNone(lua.eval("LOGCHAR_FAILED"))
        lua.execute('LogNextChar.OnEvent("LOADING_END")')  # the next zone
        self.assertEqual(len(lua_list(lua.eval("chat"))), len(chat))

    def test_quiet_after_a_switch_that_worked(self):
        lua = in_game()
        before = len(lua_list(lua.eval("chat")))
        lua.execute('LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(len(lua_list(lua.eval("chat"))), before)

    def test_probe_lists_the_login_screens_steps(self):
        lua = in_game('LOGCHAR_TRAIL = {"[CampNext] Armed mode=next from Bb", "[CampNext] Logging into 3 (Cc)"}')
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "probe")')
        chat = lua_list(lua.eval("chat"))
        self.assertTrue(any("Last switch on the login screen" in line for line in chat))
        self.assertTrue(any("Logging into 3 (Cc)" in line for line in chat))
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "probe")')
        self.assertTrue(any("No switch on the login screen" in line for line in lua_list(lua.eval("chat"))))


class ButtonTest(unittest.TestCase):
    def test_kitty_style_tiles(self):
        lua = in_game()
        self.assertEqual(lua.eval("LogNextCharBarPrevLetters.text"), "Prev")
        self.assertEqual(lua.eval("LogNextCharBarNextLetters.text"), "Next")
        self.assertEqual(lua.eval("LogNextCharBarNextIcon.path"), "Interface/AddOns/LogNextChar/gfx/button.tga")
        self.assertEqual(lua.eval("LogNextCharBarNext.glow.path"), "Interface/AddOns/LogNextChar/gfx/button_hl.tga")

    def test_textures_follow_the_kit_path(self):
        lua = in_game('CherrysKit_Paths = {LogNextChar = "Interface/AddOns/CherrysKit/LogNextChar/"}')
        self.assertEqual(lua.eval("LogNextCharBarNextIcon.path"), "Interface/AddOns/CherrysKit/LogNextChar/gfx/button.tga")

    def test_switching_closes_the_mailbox_first(self):
        lua = in_game()
        lua.execute('''
          order = {}
          function makeWindow(name) return {IsVisible=function(self) return self.open end, open=true, name=name} end
          UMMFrame, MailFrame = makeWindow("umm"), makeWindow("mail")
          function HideUIPanel(window) table.insert(order, window.name); window.open = false end
          function CloseMail() table.insert(order, "server") end
          local logout = CampOutStart or Logout
          if CampOutStart then CampOutStart = function() table.insert(order, "logout"); logout() end
          else Logout = function() table.insert(order, "logout"); logout() end end
        ''')
        press(lua, "LogNextCharBarPrev")
        self.assertEqual(lua.eval('table.concat(order, ",")'), "umm,mail,server,logout")
        self.assertEqual(lua.eval("LOGCHAR_MODE"), "prev")

    def test_switching_leaves_a_closed_mailbox_alone(self):
        lua = in_game()
        lua.execute('''
          closed = 0
          UMMFrame = {IsVisible=function() return false end}
          function CloseMail() closed = closed + 1 end
          function HideUIPanel() closed = closed + 1 end
        ''')
        press(lua, "LogNextCharBarNext")
        self.assertEqual(lua.eval("closed"), 0)
        self.assertEqual(lua.eval("LOGCHAR_MODE"), "next")

    def test_without_the_login_screen_it_says_it_only_logs_out(self):
        lua = in_game()
        lua.execute('''
          said = {}
          LOGCHAR_ROSTER = nil
          DEFAULT_CHAT_FRAME = {AddMessage = function(_, text) said[#said + 1] = text end}
        ''')
        press(lua, "LogNextCharBarNext")
        self.assertEqual(lua.eval("logouts"), 1)
        self.assertIn("only logs you out", " ".join(str(v) for v in lua.eval("said").values()))

    def test_click_switches(self):
        lua = in_game()
        press(lua, "LogNextCharBarNext")
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), (1, "next", 1))
        press(lua, "LogNextCharBarPrev")
        self.assertEqual(lua.eval("LOGCHAR_MODE"), "prev")

    def test_a_press_that_slides_off_the_button_does_nothing(self):
        # The client sends the release to the button that was pressed, wherever the mouse is by then
        lua = in_game()
        for button, done in [("LogNextCharBarNext", 1), ("LogNextCharBarLogout", 2)]:
            script(lua, button, "OnEnter")
            script(lua, button, "OnMouseDown")
            script(lua, button, "OnLeave")
            script(lua, button, "OnMouseUp")
            self.assertEqual(lua.eval("logouts"), done - 1, button)
            # Back on it before letting go counts
            script(lua, button, "OnMouseDown")
            script(lua, button, "OnEnter")
            script(lua, button, "OnMouseUp")
            self.assertEqual(lua.eval("logouts"), done, button)

    def test_logout_button_only_logs_out(self):
        lua = in_game('LOGCHAR_ROSTER = {"A", "B"}; CHARACTER_SELECT = {selectedIndex = 1}')
        self.assertEqual((lua.eval("LogNextCharBarLogout.mode"), lua.eval("LogNextCharBarLogoutLetters.text")),
                         ("logout", "Logout"))
        self.assertEqual(lua.eval("LogNextCharBarLogoutNumber.text"), "")
        press(lua, "LogNextCharBarLogout")
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), (0, None, 1))

    def test_logout_drops_a_queued_switch(self):
        lua = in_game()
        lua.execute("LOGCHAR_FLAG = 1; LOGCHAR_MODE = 'next'; LOGCHAR_FROM = 'Bb'")
        press(lua, "LogNextCharBarLogout")
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("LOGCHAR_MODE"), lua.eval("LOGCHAR_FROM")), (0, None, None))

    def test_logout_works_with_one_character(self):
        lua = in_game('LOGCHAR_ROSTER = {"A"}; CHARACTER_SELECT = {selectedIndex = 1}')
        self.assertNotEqual(lua.eval("LogNextCharBarLogout.alpha"), 0.4)
        press(lua, "LogNextCharBarLogout")
        self.assertEqual(lua.eval("logouts"), 1)

    def test_logout_closes_the_mailbox_first(self):
        lua = in_game()
        lua.execute('''
          order = {}
          MailFrame = {IsVisible=function(self) return self.open end, open=true, name="mail"}
          function HideUIPanel(window) table.insert(order, window.name); window.open = false end
          local logout = CampOutStart
          CampOutStart = function() table.insert(order, "logout"); logout() end
        ''')
        press(lua, "LogNextCharBarLogout")
        self.assertEqual(lua.eval('table.concat(order, ",")'), "mail,logout")

    def test_slash_logout(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "logout")')
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("logouts")), (0, 1))

    def test_logout_tooltip(self):
        lua = in_game()
        lua.execute("LogNextChar.OnEnter(LogNextCharBarLogout)")
        self.assertIn("log out to the character screen", " ".join(str(v) for v in lua_list(lua.eval("tip"))))

    def test_says_which_character_it_left(self):
        lua = in_game('function UnitName(unit) return unit == "player" and "Bb" or nil end')
        press(lua, "LogNextCharBarNext")
        self.assertEqual(lua.eval("LOGCHAR_FROM"), "Bb")

    def test_a_cancelled_logout_drops_the_switch(self):
        lua = in_game()
        press(lua, "LogNextCharBarPrev")
        lua.execute('LogNextChar.OnEvent("FORCE_DIALOG_HIDE")')  # cancelled, moved, or the client's 20 s
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("LOGCHAR_MODE")), (0, None))
        self.assertIn("cancelled", lua_list(lua.eval("chat"))[-1])
        press(lua, "LogNextCharBarNext")
        self.assertEqual((lua.eval("LOGCHAR_FLAG"), lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), (1, "next", 2))

    def test_other_dialogs_closing_leave_it_alone(self):
        lua = in_game()
        before = len(lua_list(lua.eval("chat")))
        lua.execute('LogNextChar.OnEvent("FORCE_DIALOG_HIDE")')
        self.assertEqual(len(lua_list(lua.eval("chat"))), before)
        self.assertNotEqual(lua.eval("LOGCHAR_FLAG"), 1)

    def test_locked_by_default(self):
        lua = in_game()
        press(lua, "LogNextCharBarNext", "RBUTTON", move=200)
        self.assertFalse(lua.eval("LogNextCharBar.moving"))
        self.assertIsNone(lua.eval("LogNextChar_Settings.position"))
        self.assertEqual(lua.eval("logouts"), 0)
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertIn("Unlock", lua_list(lua.eval("tip"))[-1])

    def test_dragging_moves_without_switching_once_unlocked(self):
        lua = in_game()
        lua.execute("LogNextChar.SetLocked(false)")
        press(lua, "LogNextCharBarNext", "RBUTTON", move=200)
        press(lua, "LogNextCharBarNext", "RBUTTON")  # right click without moving
        lua.execute("shift = true")
        press(lua, "LogNextCharBarPrev", "LBUTTON", move=50)
        self.assertEqual(lua.eval("logouts"), 0)
        self.assertEqual(lua.eval("LogNextCharBar.anchor[2]"), 750)
        self.assertIsNotNone(lua.eval("LogNextChar_Settings.position"))

    def test_tooltip_names_the_target(self):
        lua = in_game()
        lua.execute('LOGCHAR_ROSTER = {"Aa", "Bb", "Cc"}; CHARACTER_SELECT = {selectedIndex = 3}')
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertEqual(lua_list(lua.eval("tip"))[1], "Aa (1/3)")
        lua.execute("LogNextChar.OnEnter(LogNextCharBarPrev)")
        self.assertEqual(lua_list(lua.eval("tip"))[1], "Bb (2/3)")

    def test_tooltip_says_when_loginxml_is_missing(self):
        lua = in_game()
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertTrue(any("Without its login screen" in line for line in lua_list(lua.eval("tip"))))
        lua.execute('LOGCHAR_ROSTER = {"Aa", "Bb"}; LogNextChar.OnEnter(LogNextCharBarNext)')
        self.assertFalse(any("Without its login screen" in line for line in lua_list(lua.eval("tip"))))


class SingleCharacterTest(unittest.TestCase):
    def test_greyed_out_and_ignored(self):
        lua = in_game()
        lua.execute('LOGCHAR_ROSTER = {"Aa"}; CHARACTER_SELECT = {selectedIndex = 1}')
        lua.execute('LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(lua.eval("LogNextCharBarNext.alpha"), 0.4)
        self.assertEqual(lua.eval("LogNextCharBarPrev.glow.alpha"), 0)
        press(lua, "LogNextCharBarNext")
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "")')
        lua.execute('SlashCmdList.LOGPREVCHAR(nil, "")')
        self.assertEqual(lua.eval("logouts"), 0)
        lua.execute("LogNextChar.OnEnter(LogNextCharBarNext)")
        self.assertIn("Only one character", lua_list(lua.eval("tip"))[1])

    def test_relog_still_works(self):
        lua = in_game()
        lua.execute('LOGCHAR_ROSTER = {"Aa"}; SlashCmdList.LOGNEXTCHAR(nil, "current")')
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), ("current", 1))

    def test_more_characters_or_unknown_stay_enabled(self):
        lua = in_game()
        self.assertEqual(lua.eval("LogNextCharBarNext.alpha"), 1)
        lua.execute('LOGCHAR_ROSTER = {"Aa", "Bb"}; LogNextChar.OnEvent("LOADING_END")')
        self.assertEqual(lua.eval("LogNextCharBarNext.alpha"), 1)
        self.assertEqual(lua.eval("LogNextCharBarNext.glow.alpha"), 1)


class CommandTest(unittest.TestCase):
    def test_client_passes_the_edit_box_first(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR({}, "")')
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), ("next", 1))
        lua.execute('SlashCmdList.LOGPREVCHAR({}, "")')
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), ("prev", 2))
        lua.execute('SlashCmdList.LOGNEXTCHAR({}, " Current ")')
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("logouts")), ("current", 3))

    def test_slot_and_change_char(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "4")')
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("LOGCHAR_TARGET")), ("index", 4))
        lua.execute("ChangeChar(2)")  # older login addons' call: the game's slot
        self.assertEqual((lua.eval("LOGCHAR_MODE"), lua.eval("LOGCHAR_TARGET")), ("slot", 2))

    def test_a_number_nobody_has_is_said_before_logging_out(self):
        lua = in_game()
        for number in ("0", "-1", "2.5"):
            lua.execute(f'SlashCmdList.LOGNEXTCHAR(nil, "{number}"); ChangeChar({number})')
            self.assertEqual(lua_list(lua.eval("chat"))[-1], f"|cff33ff99LogNextChar:|r There is no character number {number}.")
        lua.execute('LOGCHAR_ROSTER = {"Aa", "Bb", "Cc"}; SlashCmdList.LOGNEXTCHAR(nil, "4")')
        self.assertEqual(lua_list(lua.eval("chat"))[-1], "|cff33ff99LogNextChar:|r There is no character number 4 here: it goes up to 3.")
        lua.execute('ChangeChar("4")')
        self.assertEqual((lua.eval("logouts"), lua.eval("LOGCHAR_FLAG")), (0, None))
        # The last one has a number, and a list that is empty says nothing about it
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "3")')
        self.assertEqual((lua.eval("logouts"), lua.eval("LOGCHAR_TARGET")), (1, 3))
        lua.execute('LOGCHAR_ROSTER = {}; SlashCmdList.LOGNEXTCHAR(nil, "7")')
        self.assertEqual((lua.eval("logouts"), lua.eval("LOGCHAR_TARGET")), (2, 7))

    def test_button_commands(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "hide")')
        self.assertFalse(lua.eval("LogNextCharBar.shown"))
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "show"); SlashCmdList.LOGNEXTCHAR(nil, "reset")')
        self.assertTrue(lua.eval("LogNextCharBar.shown"))
        self.assertEqual(lua.eval("LogNextCharBar.anchor[1]"), "TOPRIGHT")
        self.assertEqual(lua.eval("logouts"), 0)
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "unlock")')
        self.assertFalse(lua.eval('LogNextChar.Get("lock")'))
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "lock")')
        self.assertTrue(lua.eval('LogNextChar.Get("lock")'))


class SettingsWindowTest(unittest.TestCase):
    def test_lock_button_says_what_it_will_do(self):
        lua = in_game()
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "settings")')
        self.assertTrue(lua.eval("LogNextCharFrame.shown"))
        self.assertEqual(lua.eval("LogNextCharFrameLock.text"), "Unlock login next char buttons")
        lua.execute('LogNextChar.SetLocked(not LogNextChar.Get("lock"))')
        self.assertEqual(lua.eval("LogNextCharFrameLock.text"), "Lock login next char buttons")

    def test_show_box_and_reset(self):
        lua = in_game()
        lua.execute("LogNextChar.SetShown(false)")
        self.assertFalse(lua.eval("LogNextCharBar.shown"))
        self.assertFalse(lua.eval("LogNextCharFrameShow.checked"))
        lua.execute('LogNextChar.Set("position", {x = 0.5, y = 0.5}); LogNextChar.Place()')
        self.assertEqual(lua.eval("LogNextCharBar.anchor[1]"), "TOPLEFT")
        lua.execute("LogNextChar.ResetPlace()")
        self.assertEqual(lua.eval("LogNextCharBar.anchor[1]"), "TOPRIGHT")


class HubTest(unittest.TestCase):
    def test_row_opens_the_settings(self):
        lua = in_game(HUB)
        self.assertEqual(lua.eval("hub_rows.LogNextChar.version"), lua.eval("LogNextChar.version"))
        self.assertTrue(lua.eval("hub_rows.LogNextChar.installed()"))
        self.assertTrue(lua.eval("hub_rows.LogNextChar.open()"))
        self.assertTrue(lua.eval("LogNextCharFrame.shown"))

    def test_turned_off_in_the_hub(self):
        lua = in_game(HUB + "hub_enabled = false")
        self.assertFalse(lua.eval("LogNextCharBar.shown"))
        lua.execute('SlashCmdList.LOGNEXTCHAR(nil, "next")')
        self.assertEqual(lua.eval("logouts"), 0)


if __name__ == "__main__":
    unittest.main()
