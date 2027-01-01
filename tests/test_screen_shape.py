"""What a player moved stays on the screen when the game's window gets another shape.

The client's screen is always 768 pixels high and as wide as the window's shape makes it: 1365 in a 16:9 window, 1024 in a
4:3 one (CRuneDev::AdjustWindow). SCREEN_RESIZE comes after the new size is set. Places are saved in those pixels, so one at
the right side of a wide window is beyond the edge of a narrow one. The whole addons run here, with their windows' real sizes.
"""
import unittest

from test_window_texts import BAGS, KITTY
from window_texts import Windows

WIDE, NARROW = 1365, 1024

CLIENT = """
width, uiScale = 1365, 1
function GetScreenWidth() return width end
-- The screen gets this wide and the interface this scale. Nothing tells addons about a new scale.
function Screen(wide, scale)
  local resized = wide ~= width
  width, uiScale = wide, scale or uiScale
  for _, screen in ipairs({ WorldFrame, UIParent }) do
    screen.w, screen.h = width / uiScale, 768 / uiScale
    screen.givenW, screen.givenH = screen.w, screen.h
  end
  if resized then SendEvent("SCREEN_RESIZE") end
end
-- left, top, width and height in pixels
function Box(name)
  local x, y, w, h = Rect(assert(FrameNamed(name), name))
  return x * uiScale, y * uiScale, w * uiScale, h * uiScale
end
-- Takes a frame at some pixels from its top left corner and lets it go with that corner at x, y.
function Drag(name, x, y, grabX, grabY, key)
  local left, top = Box(name)
  MouseTo(left + grabX, top + grabY)
  MouseDown(key or "LBUTTON")
  MouseTo(x + grabX, y + grabY)
  MouseTo(x + grabX, y + grabY)
  MouseUp(key or "LBUTTON")
end
"""


class ScreenCase(unittest.TestCase):
    folder, game = None, ""

    def open(self, width=WIDE, scale=1, saved="", code=""):
        """The addon after a login in a window that gives this width. saved: Lua code that makes the saved settings."""
        client = f"{self.game} {CLIENT} {code} Screen({width}, {scale}) AddonSaved = function() {saved} end"
        windows = Windows(self.folder, client=client + """
          local send = SendEvent
          function SendEvent(name, ...) if name == "VARIABLES_LOADED" then AddonSaved() end return send(name, ...) end""")
        self.assertEqual([line for line in windows.chat if "attempt" in line], [], "errors while loading")
        return windows

    def box(self, windows, name):
        return tuple(round(value, 1) for value in windows.g.Box(name))

    def left(self, windows, name):
        return self.box(windows, name)[0]

    def assertOnScreen(self, windows, name):
        left, top, wide, tall = self.box(windows, name)
        self.assertGreaterEqual(left, 0, name)
        self.assertLessEqual(left + wide, windows.g.width + 0.1, name)


class BagTests(ScreenCase):
    folder, game = "zBag", BAGS + """
      function GetBagPageLetTime() return false, 0 end
    """
    CHERRY = 'zBag_VAR.bagmode, zBag_VAR.bagauto = "cherry", 1 zBagKit.Freeze("settings") zBagKit.OpenCherry()'
    BAG = 226  # a separate bag of 6 x 5 slots

    def cherry(self, *places, **options):
        """The separate bags, the first ones dragged to these places."""
        bags = self.open(**options)
        bags.show(self.CHERRY)
        for page, (x, y) in enumerate(places, 1):
            bags.run(f'Drag("zBagKitCB{page}", {x}, {y}, 3, 90)')
            self.assertEqual(self.box(bags, f"zBagKitCB{page}")[:2], (x, y))
        return bags

    def bags(self, windows, count=3):
        return [self.left(windows, f"zBagKitCB{page}") for page in range(1, count + 1)]

    def test_bags_side_by_side_stay_side_by_side_at_the_edge_where_they_were(self):
        row = [WIDE - 30 - 3 * self.BAG, WIDE - 20 - 2 * self.BAG, WIDE - 10 - self.BAG]
        bags = self.cherry(*((x, 300) for x in row))
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.bags(bags), [x - (WIDE - NARROW) for x in row])
        for page in (1, 2, 3):
            self.assertOnScreen(bags, f"zBagKitCB{page}")
        # nothing was saved: back in the wide window they are where they were
        bags.run(f"Screen({WIDE})")
        self.assertEqual(self.bags(bags), row)

    def test_bags_at_the_left_side_stay_there(self):
        bags = self.cherry((20, 100), (20 + self.BAG, 100))
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.bags(bags, 2), [20, 20 + self.BAG])

    def test_a_wider_window_keeps_the_distance_to_the_right_edge(self):
        bags = self.cherry((NARROW - self.BAG, 300), width=NARROW)
        bags.run(f"Screen({WIDE})")
        self.assertEqual(self.bags(bags, 1), [WIDE - self.BAG])

    def test_closed_bags_are_placed_when_they_open(self):
        bags = self.cherry((WIDE - self.BAG, 300))
        bags.run(f"zBagKit.CloseCherry() Screen({NARROW}) zBagKit.OpenCherry()")
        self.assertEqual(self.bags(bags, 1), [NARROW - self.BAG])

    def test_places_from_before_get_the_width_of_the_screen_they_fit_on(self):
        saved = 'zBag_VAR = { allpos = { cherry1 = { 900, 300 }, cherry2 = { 1130, 300 } } }'
        bags = self.open(saved=saved)
        bags.show(self.CHERRY)
        self.assertEqual(self.bags(bags, 2), [900, 1130])
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.bags(bags, 2), [900 - 341, 1130 - 341])

    def test_places_from_before_that_do_not_fit_go_to_the_edge_and_are_kept(self):
        saved = 'zBag_VAR = { allpos = { cherry1 = { 500, 300 }, cherry2 = { 1130, 300 } } }'
        bags = self.open(NARROW, saved=saved)
        bags.show(self.CHERRY)
        self.assertEqual(self.bags(bags, 2), [500, NARROW - self.BAG])
        self.assertEqual(bags.eval("zBag_VAR.allpos.cherry2[1]"), 1130)
        self.assertIsNone(bags.eval("zBag_VAR.allpos.cherry2[3]"))
        bags = self.open(NARROW, scale=0.8, saved=saved)
        bags.show(self.CHERRY)
        self.assertEqual(self.bags(bags, 2), [500, round(NARROW - 0.8 * self.BAG, 1)])

    def test_a_bag_that_hangs_over_the_edge_a_little_stays_as_the_player_left_it(self):
        bags = self.cherry((WIDE - 130, 300))
        self.assertEqual(self.bags(bags, 1), [WIDE - 130])
        bags.run("zBagKit.CloseCherry() zBagKit.OpenCherry()")
        self.assertEqual(self.bags(bags, 1), [WIDE - 130])
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.bags(bags, 1), [NARROW - 130])

    def test_at_another_scale(self):
        bags = self.cherry((WIDE - 0.8 * self.BAG, 300), scale=0.8)
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.bags(bags, 1), [round(NARROW - 0.8 * self.BAG, 1)])

    def test_the_money_box_and_all_bags(self):
        bags = self.open(saved="zBag_VAR = { showmoney = 1 }")
        bags.run("zBagKitAll:Show() zBagKit.ApplyAllPositions()")
        bags.run(f'Drag("zBagKitMoney", {WIDE - 180}, 200, 3, 3) Drag("zBagKitAllChrome", {WIDE - 700}, 250, 100, 5)')
        self.assertEqual(self.left(bags, "zBagKitMoney"), WIDE - 180)
        self.assertEqual(self.left(bags, "zBagKitAllChrome"), WIDE - 700)
        bags.run(f"Screen({NARROW})")
        self.assertEqual(self.left(bags, "zBagKitMoney"), NARROW - 180)
        self.assertEqual(self.left(bags, "zBagKitAllChrome"), NARROW - 700)
        self.assertEqual(self.left(bags, "zBagKitAllPage1"), NARROW - 700 + 8)

    def test_all_bags_open_beside_the_backpack_where_there_is_room(self):
        for backpack, expected in ((100, 100 + 200 + 4), (1100, 1100 - 4 - 698), (600, 0)):
            with self.subTest(backpack=backpack):
                bags = self.open()
                bags.run(f'BagFrame:ClearAllAnchors() BagFrame:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", {backpack}, 50)')
                bags.show("BagFrame:Show() zBagKit.OpenAllBags(true)")
                self.assertEqual(self.box(bags, "zBagKitAllChrome")[:2], (expected, 50))

    def test_the_one_bag_and_the_one_bank(self):
        bags = self.open(saved='zBag_VAR = { bagmode = "onebag", bankmode = "onebank" }')
        bags.show("zBag:Show() zBagB:Show()")
        # the bank at the right side, where a narrow window ends; the bag at the left, where it hangs from the right edge
        bags.run('Drag("zBagBBackground", 1000, 150, 5, 5) Drag("zBagBackground", 20, 150, 5, 5)')
        self.assertEqual((self.left(bags, "zBagBBackground"), self.left(bags, "zBagBackground")), (1000, 20))
        saved = [bags.eval(f"zBag_VAR.{key}") for key in ("bx", "by", "bbx", "bby")]
        bags.run(f"Screen({NARROW})")
        bank, bag = self.box(bags, "zBagBBackground"), self.box(bags, "zBagBackground")
        self.assertEqual((bank[0], bag[0]), (NARROW - bank[2], 0))
        bags.run(f"Screen({WIDE})")
        self.assertEqual((self.left(bags, "zBagBBackground"), self.left(bags, "zBagBackground")), (1000, 20))
        # the same after a login in a narrow window
        places = "zBag_VAR = { bagmode = 'onebag', bankmode = 'onebank', bx = %s, by = %s, bbx = %s, bby = %s }" % tuple(saved)
        again = self.open(NARROW, saved=places)
        again.show("zBag:Show() zBagB:Show()")
        self.assertEqual(self.box(again, "zBagBBackground"), bank)
        self.assertEqual(self.box(again, "zBagBackground"), bag)


    def test_the_games_own_bag_comes_back_onto_the_screen(self):
        # the one bag had put it out of sight; the place it had before is from a wide window
        bags = self.open(NARROW, saved="zBag_VAR = { bagpos = { 1100, 200 } } PutAway()", code="""
          function PutAway() BagFrame:ClearAllAnchors() BagFrame:SetAnchor("TOPLEFT", "TOPRIGHT", "UIParent", 300, 0) end""")
        self.assertEqual(self.box(bags, "BagFrame"), (NARROW - 200, 200, 200, 200))


class GridTests(ScreenCase):
    folder = "CherrysGrid"

    def test_frames_from_the_right_side(self):
        for scale in (1, 0.8):
            grid = self.open(scale=scale)
            wide = self.box(grid, "CGrid_Layout")[2]
            self.assertGreater(wide, 40)
            place = WIDE - wide - 5
            for corner in ("TOPLEFT", "TOPRIGHT", "BOTTOMRIGHT"):
                with self.subTest(corner=corner, scale=scale):
                    grid.run(f'Screen({WIDE}) CherrysGrid.P.anchor = "{corner}" CherrysGrid.Layout.Apply()')
                    grid.run(f"""local left, top = Box("CGrid_Layout") local x, y = Box("CGrid_Tab")
                      Drag("CGrid_Layout", {place}, 300, x - left + 2, y - top + 2)""")
                    self.assertAlmostEqual(self.left(grid, "CGrid_Layout"), place, 1)
                    saved = grid.eval("CherrysGrid.P.x")
                    grid.run(f"Screen({NARROW})")
                    self.assertAlmostEqual(self.left(grid, "CGrid_Layout"), NARROW - wide, 1)
                    self.assertEqual(grid.eval("CherrysGrid.P.x"), saved)
                    grid.run(f"Screen({WIDE})")
                    self.assertAlmostEqual(self.left(grid, "CGrid_Layout"), place, 1)

    def test_frames_that_fit_stay(self):
        grid = self.open()
        grid.run("CherrysGrid.P.x = 700 CherrysGrid.Layout.Apply()")
        before = self.box(grid, "CGrid_Layout")
        grid.run(f"Screen({NARROW})")
        self.assertEqual(self.box(grid, "CGrid_Layout"), before)


class KittyComboTests(ScreenCase):
    folder, game = "KittyCombo", KITTY

    def kitty(self, **options):
        kitty = self.open(**options)
        kitty.show("local basic = Kitty.SettingManager.setting.basic basic.showModeButton, basic.showModeText = true, true Kitty.ModeUI.refresh()")
        return kitty

    def test_the_mode_button_and_the_current_mode(self):
        kitty = self.kitty()
        kitty.run(f'Drag("KittyModeButton", {WIDE - 50}, 400, 5, 5, "RBUTTON") Drag("KittyModeText", {WIDE - 150}, 440, 5, 5, "RBUTTON")')
        places = (WIDE - 50, WIDE - 150)
        names = ("KittyModeButton", "KittyModeText")
        self.assertEqual(tuple(self.left(kitty, name) for name in names), places)
        kitty.run(f"Screen({NARROW})")
        self.assertEqual(tuple(self.left(kitty, name) for name in names), (NARROW - 36, NARROW - 140))
        mode = kitty.g.Kitty.SettingManager.setting.mode
        self.assertEqual((mode.x, mode.y, mode.tx, mode.ty), (places[0], 400, places[1], 440))
        kitty.run(f"Screen({WIDE})")
        self.assertEqual(tuple(self.left(kitty, name) for name in names), places)

    def test_a_bigger_scale_does_not_push_them_out(self):
        # they are saved in the interface's units, which a scale of 1 makes bigger
        kitty = self.kitty(scale=0.7)
        kitty.run(f'Drag("KittyModeButton", {WIDE - 60}, 700, 5, 5, "RBUTTON")')
        kitty.run(f"Screen({WIDE}, 1) Kitty.ModeUI.afterLoad()")
        self.assertEqual(self.box(kitty, "KittyModeButton"), (WIDE - 36, 768 - 36, 36, 36))


class CherrysInfoTests(ScreenCase):
    folder = "CherrysInfo"
    LIST = 240  # the quest list's width

    def quests(self, *args, **options):
        """With one quest in the list: it has no size before."""
        info = self.open(*args, code="""function GetNumQuestBookButton_QuestBook() return 1 end""", **options)
        info.seconds(1)
        info.run("""CherrysQuests.ReadTracked = function()
          return { { name = "A quest", level = 50, index = 1, objectives = {} } } end CherrysQuests.Tracker.Refresh(true)""")
        return info

    def test_the_quest_list(self):
        info = self.quests()
        self.assertEqual(self.box(info, "CQ_Tracker")[2], self.LIST)
        info.run(f'Drag("CQ_Tracker", {WIDE - self.LIST}, 200, 60, 8)')
        self.assertEqual(self.left(info, "CQ_Tracker"), WIDE - self.LIST)
        info.run(f"Screen({NARROW})")
        self.assertEqual(self.left(info, "CQ_Tracker"), NARROW - self.LIST)
        self.assertEqual(info.eval("CherrysQuests.S().x"), WIDE - self.LIST)
        info.run(f"Screen({WIDE})")
        self.assertEqual(self.left(info, "CQ_Tracker"), WIDE - self.LIST)

    def test_the_quest_list_after_a_login_in_a_narrow_window_goes_by_its_own_width(self):
        # its short lines may hang over the edge: half of the 400 that this player gave it is in sight
        for width, expected in ((400, 800), (240, 800), (600, NARROW - 600)):
            with self.subTest(width=width):
                info = self.quests(NARROW, saved=f"CherrysQuests_DB = {{ settings = {{ x = 800, y = 200, width = {width} }} }}")
                self.assertEqual(self.box(info, "CQ_Tracker")[2], width)
                self.assertEqual(self.left(info, "CQ_Tracker"), expected)
                # the same when the player changes the width
                info.run("CherrysQuests.S().width = 240 CherrysQuests.Tracker.StyleChanged()")
                self.assertEqual(self.left(info, "CQ_Tracker"), 800)
                info.run("CherrysQuests.S().width = 600 CherrysQuests.Tracker.StyleChanged()")
                self.assertEqual(self.left(info, "CQ_Tracker"), NARROW - 600)

    def test_the_buffs_stay_in_sight_as_a_whole(self):
        # a row fills from the right: the first buff would be the first one out of sight
        info = self.open()
        info.seconds(1)
        info.run("CherrysQuests.S().allBuffs = true CherrysQuests.S().allBuffsY = 12 CherrysQuests.AllBuffs.Apply()")
        info.seconds(1)
        wide = self.box(info, "CInfoBuffs")[2]
        for place in (NARROW - wide, NARROW - wide + 20, WIDE - wide):
            with self.subTest(place=place):
                info.run(f"Screen({WIDE}) CherrysQuests.S().allBuffsX = {place} CherrysQuests.AllBuffs.Position()")
                self.assertEqual(self.left(info, "CInfoBuffs"), place)
                info.run(f"Screen({NARROW})")
                self.assertEqual(self.left(info, "CInfoBuffs"), NARROW - wide)
                self.assertEqual(info.eval("CherrysQuests.S().allBuffsX"), place)
        # smaller icons make longer rows
        info.run('CherrysQuests.S().allBuffsSize = "small" CherrysQuests.AllBuffs.Restyle()')
        info.seconds(1)
        left, _, longer, _ = self.box(info, "CInfoBuffs")
        self.assertGreater(longer, wide)
        self.assertEqual(left, NARROW - longer)

    def test_the_older_quest_list_at_a_login(self):
        for place, expected in ((700, 700), (1000, NARROW - 175)):
            saved = f"pbInfoSettings.QUESTTRACKER, pbInfoSettings.QuestTrackerPosition = true, {{ {place}, 230 }}"
            info = self.open(NARROW, saved=saved, code="function Daily_count() return 3, 10 end")
            self.assertEqual(self.box(info, "pbInfoQuestTracker")[:3], (expected, 230, 175))

    def test_the_cast_bar_and_the_fixed_tooltip(self):
        saved = """pbInfoSettings.CASTINGBARMOVEONLOAD, pbInfoSettings.STICKYTOOLTIP, pbInfoSettings.STICKYALLTOOLTIPS = true, true, true
          pbInfoSettings.CastingBarPosition = { 1150, 600 } pbInfoSettings.GameTooltipPosition = { 1100, 500 }"""
        code = 'Place(Frame("CastingBarFrame", nil, UIParent, true), "Frame", 200, 40, "MEDIUM", 0, false, 12)'
        info = self.open(saved=saved, code=code)
        self.assertEqual(self.box(info, "CastingBarFrame")[:2], (1150, 600))
        info.run("pbInfo.Tooltip.Stick(true, 1)")
        self.assertEqual(self.box(info, "GameTooltip")[:2], (1100, 500))
        self.assertEqual(self.box(info, "pbInfoTooltipBorder")[:3], (1100, 500, 250))
        info.run(f"Screen({NARROW}) pbInfo.Tooltip.Stick(true, 1)")
        self.assertEqual(self.box(info, "CastingBarFrame")[:2], (NARROW - 200, 600))
        self.assertEqual(self.box(info, "GameTooltip")[:2], (NARROW - 250, 500))
        self.assertEqual(list(info.g.pbInfoSettings.CastingBarPosition.values()), [1150, 600])
        # without the setting the game's own place stays
        info.run(f"pbInfoSettings.CASTINGBARMOVEONLOAD = false Screen({WIDE})")
        self.assertEqual(self.left(info, "CastingBarFrame"), NARROW - 200)


if __name__ == "__main__":
    unittest.main()
