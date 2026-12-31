"""ZShop as a whole: logins, Reload UI, its window and its daily button, with the shop as the client's code runs it
(CMerchantFrame: the server's answer, a second and a half, then the link; 15 seconds at most, one page at a time)."""

from pathlib import Path
import re
import unittest

import rom_client
from font_widths import FontWidths, GAME_FONT
from rom_client import FRAMES, KIT, LAYOUT

SHOP = "https://eu-shop-runesofmagic.gameforge.com?sas=12345&c=ENEU&shopType=ingame&pid=678&sid=1"
DAILY = "https://eu-shop-runesofmagic.gameforge.com/dailies/display/5?sas=12345&c=ENEU&shopType=ingame&pid=678&sid=1"
CONFIG = "Interface/AddOns/CherrysKit/ZShop/config.lua"
BEAT = "Interface/GlobalBankHelper/GlobalBankHelperBeat.lua"
NEW_YEAR = 1798758000  # 2027-01-01 00:00 in Germany

CLIENT = FRAMES + LAYOUT + r'''
chat, opened, SlashCmdList = {}, {}, {}
FrameMethods.SetTexture = function(self, path) rawset(self, "texture", path) end

-- Each character's own save file. Reading one sets what it holds; the rest stays as the last character left it.
local perCharacter, files = {}, {}
function SaveVariablesPerCharacter(name) perCharacter[name] = true end
function SaveCharacter()
  files[myName] = {}
  for name in pairs(perCharacter) do files[myName][name] = _G[name] end
  perCharacter = {}
end
function ReadCharacter() for name, value in pairs(files[myName] or {}) do _G[name] = value end end

-- The character. Its figure gives name and level; at a login it comes after the saved data.
LEVELS = { Cherry = 100, Berry = 100, Young = 55 }
myName, figure = "Cherry", false
function UnitName(unit) return figure and unit == "player" and myName or nil end
function UnitLevel(unit) if figure and unit == "player" then return LEVELS[myName] end end
function IsShiftKeyDown() return shift end
function GetScreenWidth() return 1600 end
function GetScreenHeight() return 900 end
CherrysClock = { UTC = function() return clock and clock + now end } -- clock: nil while the time is unknown

-- The shop. answer: seconds until the server gives its session, false for never.
answer = 0.2
local waiting, wake, session, url
function OpenTopupPage(link)
  if waiting then return end
  waiting, wake, session, url = "session", now + 15, answer and now + answer, link
end
beforePicture[#beforePicture + 1] = function()
  if waiting == "session" and session and now >= session then
    waiting, wake = "open", now + 1.5
  elseif waiting and now >= wake then
    local open = waiting == "open"
    waiting = nil
    if open then
      SendEvent("WEBFRAM_URL", url)
      SendEvent("WEBFRAM_SHOW", url)
    end
  end
end
function OnClick_MinimapStoreButton() OpenTopupPage(LINK) end
function GC_OpenWebRadio(link) opened[#opened + 1] = link end
function Chat_CopyToClipboard(text) copied = text end
function SetOnTimeWebBagRequest(on) asking = on > 0 end -- the client asks the server for bought items every 3 seconds

local tip = {}
function TooltipText() return GameTooltip:IsVisible() and table.concat(tip, "\n") or "" end
function StockFiles()
  Frame("WorldFrame", nil, nil, true)
  WorldFrame.w, WorldFrame.h = 1600, 900
  Frame("UIParent", nil, WorldFrame, true)
  UIParent:SetAnchor("TOPLEFT", "TOPLEFT", "WorldFrame", 0, 0)
  UIParent:SetAnchor("BOTTOMRIGHT", "BOTTOMRIGHT", "WorldFrame", 0, 0)
  Frame("DEFAULT_CHAT_FRAME", nil, UIParent, true)
  Frame("GameTooltip", nil, UIParent, false)
  function GameTooltip:SetText(text) tip = { text } end
  function GameTooltip:AddLine(text) tip[#tip + 1] = text end
  Frame("WebXX", nil, UIParent, true)
  WebXX:RegisterEvent("WEBFRAM_URL")
  WebXX:RegisterEvent("WEBFRAM_SHOW")
  SetScript(WebXX, "OnEvent", function() stock = true end) -- the game's own way to the shop
  Frame("MoneyWebFrame", nil, UIParent, false)
  MallWeb = {}
end
StockFiles()
'''


def plain(text):
    return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text)


class Shop(rom_client.Game):
    folder, client, layout = "ZShop", CLIENT, True

    def __init__(self, files=None, setup="", **given):
        self.files, self.reads = dict(files or {}), []
        super().__init__(None, True, setup, LINK=SHOP, **given)

    def _read(self, path):
        self.reads.append(path)
        return self.files.get(path) or super()._read(path)

    def start(self):
        self.g.SendEvent("VARIABLES_LOADED")
        self.run("figure = true")
        self.seconds(0.3)
        self.g.SendEvent("LOADING_END")
        self.seconds(0.1)

    def reload(self, read_only=False, character=None):
        """Reload UI, or a login with another character. read_only: the shared save file is, so nothing got into it."""
        self.g.SaveCharacter()
        if character:
            self.run(f"myName, figure = '{character}', false")
        self.g.Reload()
        self.load()
        self.g.ReadSaved()
        if read_only:
            self.run("ZShop_Settings = nil")
        self.g.ReadCharacter()
        self.start()

    def switch(self, character, **how):
        self.reload(character=character, **how)

    def text(self, name):
        return plain(self.eval(f"{name}:GetText()"))

    def shown(self, name):
        return self.eval(f"{name}:IsVisible(true)")

    @property
    def icon(self):
        return self.eval("ZShopDailyButtonIcon").texture.rsplit("/", 1)[-1]

    @property
    def opened(self):
        return list(self.g.opened.values())

    def to(self, name):
        self.g.MouseTo(*self.eval(f"Middle({name})"))
        assert self.eval("UnderMouse():GetName()") == name, self.eval("UnderMouse():GetName()")

    def press(self, name, key="LBUTTON"):
        self.to(name)
        self.g.MouseDown(key)
        self.g.MouseUp(key)


class SessionTests(unittest.TestCase):
    def test_the_question_for_bought_items_ends_whatever_comes_between(self):
        for between in (lambda shop: shop.reload(), lambda shop: shop.switch("Berry"), lambda shop: None):
            shop = Shop()
            shop.command("/zshop daily")
            shop.seconds(2)
            self.assertTrue(shop.g.asking)
            between(shop)
            shop.seconds(200, 1)
            self.assertTrue(shop.g.asking)
            shop.seconds(120, 1)
            self.assertFalse(shop.g.asking)

    def test_the_picture_is_right_once_the_character_is_there(self):
        shop = Shop(clock=NEW_YEAR + 3600)
        self.assertEqual(shop.icon, "daily.tga")
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        self.assertEqual(shop.icon, "daily_done.tga")
        for name, icon in (("Berry", "daily.tga"), ("Young", "daily_locked.tga"), ("Berry", "daily.tga"), ("Cherry", "daily_done.tga")):
            shop.switch(name)
            self.assertEqual(shop.icon, icon, name)
            shop.seconds(40, 1)
            self.assertEqual(shop.icon, icon, name)

    def test_the_picture_follows_the_level_and_the_day(self):
        shop = Shop(clock=NEW_YEAR - 100 - 100)  # the stand-in's clock starts at 100
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        self.assertEqual(shop.icon, "daily_done.tga")
        shop.seconds(80, 1)
        self.assertEqual(shop.icon, "daily_done.tga")
        shop.seconds(40, 1)
        self.assertEqual(shop.icon, "daily.tga")
        shop.switch("Young")
        shop.run("LEVELS.Young = 100")
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily.tga")

    def test_a_probe_is_saved_for_its_own_character_only(self):
        shop = Shop()
        shop.command("/zshop probe")
        self.assertIn("version", shop.g.ZShop_Probe[1])
        for character, there in (("Berry", False), ("Cherry", True), ("Young", False)):
            shop.switch(character)
            self.assertEqual(shop.g.ZShop_Probe is not None, there, character)

    def test_a_page_opened_before_the_time_is_known_is_marked_later(self):
        shop = Shop()
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        self.assertEqual((len(shop.opened), shop.icon), (1, "daily.tga"))
        self.assertIn("the mark waits for a clock", shop.g.TooltipText())
        shop.switch("Berry")
        self.assertNotIn("waits", plain(shop.eval("ZShop.Button.StatusText()")))
        shop.g.clock = NEW_YEAR + 3600
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily.tga")
        shop.switch("Cherry")
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily_done.tga")
        opened = shop.g.ZShop_Char.claimed - NEW_YEAR - 3600  # when it was opened, not when the time came
        self.assertTrue(100 < opened < 104, opened)

    def test_a_page_opened_yesterday_is_not_marked_for_today(self):
        shop = Shop()
        shop.press("ZShopDailyButton")
        shop.seconds(60, 1)
        shop.g.clock = NEW_YEAR - shop.g.now + 30
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily.tga")
        self.assertLess(shop.g.ZShop_Char.claimed, NEW_YEAR)

    def test_a_late_mark_is_made_once(self):
        shop = Shop()
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        shop.g.clock = NEW_YEAR + 3600
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily_done.tga")
        shop.run("now = now + 86400")  # the next day
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily.tga")
        self.assertIn("not marked as opened today", shop.eval("ZShop.Button.StatusText()"))

    def test_a_mark_stays_while_the_time_is_unknown_again(self):
        shop = Shop(clock=NEW_YEAR + 3600)
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        shop.g.clock = None
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        self.assertAlmostEqual(shop.g.ZShop_Char.claimed, NEW_YEAR + 3702, delta=1)

    def test_a_removed_mark_does_not_come_back(self):
        shop = Shop()
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        shop.command("/zshop unmark")
        shop.g.clock = NEW_YEAR + 3600
        shop.seconds(16, 1)
        self.assertEqual(shop.icon, "daily.tga")

    def test_the_helpers_time_is_read_seldom(self):
        shop = Shop({BEAT: f"GlobalBank_HelperBeat = {NEW_YEAR + 60}"})
        shop.switch("Young")  # a character without a daily page needs the time for nothing, the next one does
        shop.reads.clear()
        shop.run("drawn = 0; local set = FrameMethods.SetTexture; "
                 "FrameMethods.SetTexture = function(...) drawn = drawn + 1; return set(...) end")
        shop.seconds(120, 0.1)
        self.assertLessEqual(shop.reads.count(BEAT), 9)
        self.assertEqual(shop.g.drawn, 0)
        self.assertIsNone(shop.eval("ZShop.Button.Now()"))  # it could be days old
        shop.files[BEAT] = f"GlobalBank_HelperBeat = {NEW_YEAR + 90}"
        shop.seconds(16, 1)
        shop.reads.clear()
        self.assertAlmostEqual(shop.eval("ZShop.Button.Now()"), NEW_YEAR + 90, delta=17)
        self.assertEqual(shop.reads, [])

    def test_the_window_counts_down(self):
        shop = Shop(clock=NEW_YEAR + 3600)
        shop.command("/zshop")
        before = shop.text("ZShopFrameStatus")
        self.assertRegex(before, r"Resets in 22 h 5\d min \(00:00 German time\)")
        shop.seconds(80, 1)
        self.assertNotEqual(shop.text("ZShopFrameStatus"), before)

    def test_before_the_character_is_there_its_level_is_unknown(self):
        shop = Shop()
        shop.run("figure = false")
        shop.command("/zshop daily")
        self.assertIn("this one is ?", shop.chat[-1])
        self.assertIn("this character ?", shop.eval("ZShop.Button.StatusText()"))

    def test_german_days_start_at_midnight_also_when_the_clocks_change(self):
        shop = Shop()
        hour = 3600
        spring = 1806188400  # 2027-03-28 00:00 CET, the day with 23 hours
        autumn = 1824933600  # 2027-10-31 00:00 CEST, the day with 25
        for start, hours in ((NEW_YEAR, 24), (spring, 23), (autumn, 25), (spring + 23 * hour, 24), (autumn + 25 * hour, 24)):
            for at in (0, 0.5, 1.5, 2.5, 3.5, 12, hours - 0.01):
                self.assertEqual(shop.eval(f"ZShop.Button.ResetTimes({start + int(at * hour)})"), (start, start + hours * hour))


class BrowserChoiceTests(unittest.TestCase):
    def label(self, shop):
        if not shop.shown("ZShopFrame"):
            shop.command("/zshop")
        return shop.text("ZShopFrameBrowser")

    def ways(self, shop, count):
        found = []
        for _ in range(count):
            shop.press("ZShopFrameBrowser")
            found.append(self.label(shop))
        return found

    def test_the_choice_is_kept_for_every_character(self):
        shop = Shop()
        self.assertEqual(self.label(shop), "Opens in: web browser")
        self.assertEqual(self.ways(shop, 1), ["Opens in: game window"])
        for step in (shop.reload, lambda: shop.switch("Berry")):
            step()
            self.assertEqual(self.label(shop), "Opens in: game window")
            shop.press("ZShopFrameShop")
            shop.seconds(2)
            self.assertEqual((shop.opened, shop.g.MallWeb.link), ([], SHOP))
            self.assertTrue(shop.shown("MoneyWebFrame"))
        # Chosen again on this character, it holds on the other one too, whatever that one chose before.
        self.assertEqual(self.ways(shop, 1), ["Opens in: web browser"])
        shop.switch("Cherry")
        self.assertEqual(self.label(shop), "Opens in: web browser")
        shop.press("ZShopFrameShop")
        shop.seconds(2)
        self.assertEqual(shop.opened, [SHOP])

    def test_with_a_read_only_shared_file_each_character_keeps_its_own(self):
        shop = Shop()
        self.label(shop)
        self.ways(shop, 1)
        shop.reload(read_only=True)
        self.assertEqual(self.label(shop), "Opens in: game window")
        shop.switch("Berry", read_only=True)
        self.assertEqual(self.label(shop), "Opens in: web browser")
        shop.switch("Cherry", read_only=True)
        self.assertEqual(self.label(shop), "Opens in: game window")

    def test_a_later_change_of_config_lua_wins(self):
        own = (KIT / "ZShop/config.lua").read_text(encoding="utf-8")
        shop = Shop()
        self.label(shop)
        self.ways(shop, 1)
        shop.files[CONFIG] = own.replace('link = "home"', 'link = "daily"')
        shop.command("/zshop config")
        self.assertEqual(self.label(shop), "Opens in: game window")
        shop.files[CONFIG] = own.replace("browser = true", 'browser = "copy"')
        shop.command("/zshop config")
        self.assertEqual(self.label(shop), "Copies the shop link")
        shop.reload()
        self.assertEqual(self.label(shop), "Copies the shop link")
        self.assertEqual(shop.g.ZShop.config.link, "home")

    def test_lines_taken_out_of_config_lua_go_back_to_their_default(self):
        shop = Shop({CONFIG: 'return { browser = false, link = "daily", open = 20, shop_host = "https://shop.example.test" }'})
        self.assertEqual((shop.g.ZShop.config.link, shop.eval("ZShop.ShopHost()")), ("daily", "https://shop.example.test"))
        shop.files[CONFIG] = "return { link = '%1?%2' }"
        shop.command("/zshop config")
        config = shop.g.ZShop.config
        self.assertEqual((config.browser, config.link, config.open, config.shop_host), (True, "home", 300, None))
        self.assertEqual(shop.eval("ZShop.ShopHost()"), "https://eu-shop-runesofmagic.gameforge.com")
        # A file with a mistake in it changes nothing.
        shop.files[CONFIG] = "return { link = "
        shop.command("/zshop config")
        self.assertIn("could not load config.lua", shop.chat[-1])
        self.assertEqual(shop.g.ZShop.config.link, "home")
        self.assertEqual(Shop({CONFIG: "return 5"}).g.ZShop.config.browser, True)

    def test_shift_and_copy_have_their_own_place_among_the_ways(self):
        for own, name in (("shift", "Opens in: game (Shift: browser)"), ("copy", "Copies the shop link")):
            shop = Shop({CONFIG: 'return { browser = "%s" }' % own})
            self.assertEqual(self.label(shop), name)
            self.assertEqual(self.ways(shop, 4), ["Opens in: web browser", "Opens in: game window", name, "Opens in: web browser"])
            shop.command("/zshop browser")
            shop.reload()
            self.assertEqual(self.label(shop), "Opens in: game window")
            shop.command("/zshop browser")
            shop.reload()
            self.assertEqual(self.label(shop), name)
        shop.press("ZShopFrameDaily")
        shop.seconds(2)
        self.assertEqual((shop.opened, shop.g.copied), ([], DAILY))

    def test_a_config_that_says_game_window_can_be_left_too(self):
        shop = Shop({CONFIG: "return { browser = false }"})
        self.assertEqual(self.label(shop), "Opens in: game window")
        self.assertEqual(self.ways(shop, 3), ["Opens in: web browser", "Opens in: game window", "Opens in: web browser"])
        shop.reload()
        self.assertEqual(self.label(shop), "Opens in: web browser")

    def test_shift_opens_the_browser(self):
        shop = Shop({CONFIG: 'return { browser = "shift" }'})
        shop.command("/zshop shop")
        shop.seconds(2)
        self.assertEqual((shop.opened, shop.shown("MoneyWebFrame")), ([], True))
        shop.run("MoneyWebFrame:Hide(); shift = true")
        shop.command("/zshop shop")
        shop.seconds(2)
        self.assertEqual((shop.opened, shop.shown("MoneyWebFrame")), ([SHOP], False))

    def test_steam_says_when_the_choice_counts(self):
        shop = Shop(setup="CherrysKit = { IsSteam = function() return true end }")
        self.label(shop)
        self.ways(shop, 1)
        self.assertIn("overlay turned off", shop.chat[-1])
        shop.press("ZShopFrameDaily")
        shop.press("ZShopFrameDaily")  # a double click
        self.assertEqual(len(shop.opened), 1)
        shop.seconds(3)
        shop.press("ZShopFrameDaily")
        self.assertEqual(len(shop.opened), 2)


class ShopAnswerTests(unittest.TestCase):
    def test_a_slow_shop_gets_no_hint(self):
        shop = Shop()
        shop.run("answer = 2")
        shop.command("/zshop daily")
        shop.seconds(4)
        self.assertEqual((shop.opened, shop.chat), ([DAILY], []))

    def test_no_answer_and_no_way_in_say_what_to_do(self):
        shop = Shop()
        shop.run("answer = false")
        shop.command("/zshop daily")
        shop.seconds(4)
        self.assertEqual(shop.chat, [])
        shop.seconds(2)
        self.assertIn("no answer from the shop yet", shop.chat[0])
        self.assertIn("opens on the daily page", shop.chat[0])
        shop.seconds(20, 0.5)
        shop.run("answer = 0.2; OnClick_MinimapStoreButton()")  # the player's own press
        shop.seconds(2)
        self.assertEqual((shop.opened, len(shop.chat)), ([DAILY], 1))
        shop.run("OnClick_MinimapStoreButton = nil")
        shop.command("/zshop depot")
        shop.seconds(0.1)
        self.assertIn("press the item shop button now; it opens on the depot page", shop.chat[1])

    def test_a_link_that_is_not_used_says_so_and_shows_no_empty_window(self):
        shop = Shop({CONFIG: "return { browser = false }"})
        for link, said in (("not a link", "can't be opened"), ("https://shop.example.test/", "no login in it")):
            shop.run(f"LINK = '{link}'")
            shop.command("/zshop daily")
            shop.seconds(2)
            self.assertIn(said, shop.chat[-1])
            self.assertFalse(shop.shown("MoneyWebFrame"))
            self.assertIsNone(shop.g.ZShop_Char.claimed)

    def test_the_games_own_web_frame_stays_out_of_it(self):
        shop = Shop()
        shop.command("/zshop daily")
        shop.seconds(2)
        self.assertIsNone(shop.g.stock)


class DailyButtonTests(unittest.TestCase):
    def test_a_press_that_ends_off_the_button_opens_nothing(self):
        shop = Shop()
        shop.to("ZShopDailyButton")
        x, y = shop.eval("Middle(ZShopDailyButton)")
        shop.g.MouseDown("LBUTTON")
        shop.g.MouseTo(x + 200, y)
        shop.g.MouseUp("LBUTTON")
        shop.seconds(2)
        self.assertEqual(shop.opened, [])
        shop.press("ZShopDailyButton")
        shop.seconds(2)
        self.assertEqual(shop.opened, [DAILY])

    def test_a_drag_moves_it_and_the_place_is_kept(self):
        for key, shift in (("RBUTTON", "false"), ("LBUTTON", "true")):
            shop = Shop()
            shop.run(f"shift = {shift}")
            x, y = shop.eval("Middle(ZShopDailyButton)")
            shop.to("ZShopDailyButton")
            shop.g.MouseDown(key)
            shop.g.MouseTo(x - 300, y + 150)
            shop.g.MouseUp(key)
            shop.seconds(2)
            self.assertEqual(shop.opened, [])
            for step in (lambda: None, shop.reload, lambda: shop.switch("Berry")):
                step()
                there = shop.eval("Middle(ZShopDailyButton)")
                self.assertAlmostEqual(there[0], x - 300, delta=0.1)
                self.assertAlmostEqual(there[1], y + 150, delta=0.1)

    def test_a_right_click_and_a_locked_buttons_drag_open_nothing(self):
        shop = Shop()
        shop.press("ZShopDailyButton", "RBUTTON")
        shop.run("ZShop.Button.SetLocked(true); shift = true")
        shop.press("ZShopDailyButton")
        shop.press("ZShopDailyButton", "RBUTTON")
        shop.seconds(2)
        self.assertEqual(shop.opened, [])

    def test_the_tooltip_follows_the_mark(self):
        shop = Shop(clock=NEW_YEAR + 3600)
        shop.press("ZShopDailyButton")
        self.assertIn("not marked as opened today", shop.g.TooltipText())
        shop.seconds(2)
        self.assertIn("Daily page opened today", shop.g.TooltipText())
        shop.g.MouseTo(20, 20)
        shop.command("/zshop unmark")
        self.assertEqual(shop.g.TooltipText(), "")

    def test_its_tick_box_follows_the_command(self):
        shop = Shop()
        shop.command("/zshop")
        self.assertTrue(shop.eval("ZShopFrameShowButton:IsChecked()"))
        shop.command("/zshop button")
        self.assertFalse(shop.shown("ZShopDailyButton"))
        self.assertFalse(shop.eval("ZShopFrameShowButton:IsChecked()"))
        shop.press("ZShopFrameShowButton")
        self.assertTrue(shop.shown("ZShopDailyButton"))
        shop.press("ZShopFrameLockButton")
        self.assertTrue(shop.eval("ZShop.Button.Get('lock')"))


class TextTests(unittest.TestCase):
    def test_every_text_of_the_window_fits(self):
        font = FontWidths(KIT / "UltimateMailMod/Fonts/FiraSans-Medium.ttf")
        shop = Shop()
        width, height = shop.eval("ZShopFrameStatus.w"), shop.eval("ZShopFrameStatus.h")
        size = shop.eval("ZShopFrameStatus.fontSize")
        seen = set()
        for clock in ("nil", str(NEW_YEAR + 30)):
            for character, act in (("Young", ""), ("Cherry", ""), ("Cherry", "ZShop.Button.MarkClaimed()"), ("Berry", "")):
                shop.switch(character)
                shop.run(f"clock = {clock}; {act}")
                text = plain(shop.eval("ZShop.Button.StatusText()"))
                seen.update(text.split("\n"))
                for line in text.split("\n"):
                    self.assertLessEqual(font.width(line, size * GAME_FONT), width, line)
                self.assertLessEqual(len(text.split("\n")), int(height / size + 0.1), text)
        self.assertEqual(len(seen), 7, seen)
        for _, way in shop.g.ZShop.WAYS.items():
            self.assertLessEqual(font.width(way[1], 14 * GAME_FONT), shop.eval("ZShopFrameBrowser.w") - 20, way[1])


if __name__ == "__main__":
    unittest.main()
