"""Cherry's Bar's bars, menus and mouse in the stand-in for the game (cbar_client): real places, loading screens."""
import unittest

from cbar_client import Bar


class BottomBarTest(unittest.TestCase):
    """The bottom bar lifts the whole interface and sits in the space below it."""

    def setUp(self):
        self.bar = Bar()
        self.bar.command("/cbar both")
        self.bar.seconds(2)

    def in_place(self):
        bar = self.bar
        self.assertEqual(bar.box("UIParent"), (0, 0, 1600, 876))
        self.assertEqual(bar.box("CBar_BarBottom"), (0, 876, 1600, 24))
        # lifted with the interface, not one by one
        self.assertEqual(bar.box("MainMenuFrame"), (550, 836, 500, 40))
        self.assertEqual(bar.eval("select(5, MainMenuFrame:GetAnchor())"), 0)

    def test_it_stays_lifted_through_loading_screens(self):
        self.in_place()
        for _ in range(3):
            self.bar.g.SendEvent("LOADING_END")
            self.bar.seconds(6)
            self.in_place()

    def test_it_is_lifted_at_the_next_login(self):
        other = Bar(saved={"settingsVersion": 2, "bars": {"bottom": {"show": True}}})
        other.seconds(6)
        self.bar = other
        self.in_place()

    def test_it_stays_lifted_through_reload_ui_and_a_character_change(self):
        self.bar.reload()
        self.bar.seconds(6)
        self.in_place()
        self.bar.switch("Berry")
        self.bar.seconds(6)
        self.in_place()

    def test_a_lift_that_the_game_undid_comes_back_after_loading(self):
        self.bar.run("UIParent:ClearAllAnchors(); UIParent:SetAnchor('TOPLEFT', 'TOPLEFT', 'WorldFrame', 0, 0) "
                     "UIParent:SetAnchor('BOTTOMRIGHT', 'BOTTOMRIGHT', 'WorldFrame', 0, 0)")
        self.bar.g.SendEvent("LOADING_END")
        self.bar.seconds(6)
        self.in_place()

    def test_the_interface_is_not_placed_again_while_it_is_right(self):
        self.bar.run("placed = 0; local set = UIParent.SetAnchor "
                     "function UIParent.SetAnchor(...) placed = placed + 1; return set(...) end")
        self.bar.run("CherrysBar.Refresh()")
        self.bar.g.SendEvent("LOADING_END")
        self.bar.seconds(6)
        self.assertEqual(self.bar.eval("placed"), 0)
        self.bar.run("CherrysBar.S().barHeight = 30; CherrysBar.Refresh()")
        self.assertEqual(self.bar.eval("placed"), 2)
        self.assertEqual(self.bar.box("UIParent"), (0, 0, 1600, 870))

    def test_it_works_at_every_interface_scale(self):
        for scale in (0.8, 1.1, 1.25):
            with self.subTest(scale=scale):
                bar = Bar(scale=scale)
                bar.command("/cbar both")
                for _ in range(2):
                    bar.g.SendEvent("LOADING_END")
                    bar.seconds(6)
                self.assertAlmostEqual(bar.box("UIParent")[3], 900 / scale - 24, places=3)
                self.assertEqual(bar.eval("select(5, MainMenuFrame:GetAnchor())"), 0)
                self.assertAlmostEqual(bar.box("CBar_BarBottom")[1], 900 / scale - 24, places=3)

    def test_a_client_that_ignores_the_lift_gets_its_frames_moved(self):
        bar = Bar(setup="local set = FrameMethods.SetAnchor "
                        "function FrameMethods.SetAnchor(self, point, relativePoint, to, x, y) "
                        "if self == UIParent then y = 0 end return set(self, point, relativePoint, to, x, y) end")
        bar.command("/cbar both")
        bar.seconds(2)
        self.assertEqual(bar.box("UIParent"), (0, 0, 1600, 900))
        self.assertEqual(bar.eval("select(5, MainMenuFrame:GetAnchor())"), -24)
        bar.g.SendEvent("LOADING_END")
        bar.seconds(6)
        self.assertEqual(bar.eval("select(5, MainMenuFrame:GetAnchor())"), -24)

    def test_a_client_that_tells_no_heights_is_lifted_too(self):
        bar = Bar(setup="local stock = StockFiles "
                        "function StockFiles() stock(); WorldFrame.GetHeight = function() end end StockFiles()")
        bar.command("/cbar both")
        self.assertEqual(bar.box("UIParent"), (0, 0, 1600, 876))

    def test_a_lift_that_is_not_the_bars_stays(self):
        bar = Bar()
        bar.run("UIParent:ClearAllAnchors(); UIParent:SetAnchor('TOPLEFT', 'TOPLEFT', 'WorldFrame', 0, 0) "
                "UIParent:SetAnchor('BOTTOMRIGHT', 'BOTTOMRIGHT', 'WorldFrame', 0, -50); CherrysBar.Refresh()")
        self.assertEqual(bar.box("UIParent"), (0, 0, 1600, 850))

    def test_turning_it_off_puts_the_interface_back(self):
        self.bar.command("/cbar top")
        self.assertEqual(self.bar.box("UIParent"), (0, 0, 1600, 900))
        self.assertEqual(self.bar.box("MainMenuFrame"), (550, 860, 500, 40))


class RoomTest(unittest.TestCase):
    """"Move frames" for the top bar."""

    def test_a_frame_at_a_place_with_decimals_moves_once(self):
        bar = Bar()
        # where a player dragged it to; the game keeps such numbers with fewer digits than Lua
        bar.run("PlayerFrame:ClearAllAnchors(); PlayerFrame:SetAnchor('TOPLEFT', 'TOPLEFT', 'UIParent', 3.3, 5.1)")
        bar.run("CherrysBar.Options.BarClick('top', 'room')")
        for _ in range(4):
            self.assertAlmostEqual(bar.box("PlayerFrame")[1], 29.1, places=4)
            bar.run("CherrysBar.Refresh()")
            bar.g.SendEvent("LOADING_END")
            bar.seconds(4)
        bar.run("CherrysBar.Options.BarClick('top', 'room')")
        self.assertAlmostEqual(bar.box("PlayerFrame")[1], 5.1, places=4)


class AutoHideTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar(saved={"settingsVersion": 2, "bars": {"top": {"autoHide": True}}})
        self.bar.away()
        self.bar.seconds(2)

    def out(self):
        return self.bar.shown("CBar_BarTop")

    def test_the_edge_brings_it_out_and_it_goes_a_second_after_the_mouse_left(self):
        self.assertFalse(self.out())
        self.bar.g.MouseTo(800, 1)
        self.assertTrue(self.out())
        self.bar.seconds(3)
        self.assertTrue(self.out())
        self.bar.away()
        self.bar.seconds(0.6)
        self.assertTrue(self.out())
        self.bar.seconds(1)
        self.assertFalse(self.out())

    def test_a_mouse_that_only_brushes_the_edge_does_not_leave_it_out(self):
        self.bar.g.MouseTo(800, 1)
        self.bar.g.MouseTo(800, 300)
        self.bar.seconds(1.6)
        self.assertFalse(self.out())
        self.assertIsNone(self.bar.text("Bag"))

    def test_it_stays_while_the_mouse_goes_along_the_displays(self):
        self.bar.g.MouseTo(800, 1)
        for key in ("Clock", "Perf", "Mail", "Money", "Bag"):
            self.bar.to(self.bar.frame(key))
            self.bar.seconds(1.5)
            self.assertTrue(self.out(), key)

    def test_turning_it_on_with_the_pin_waits_for_the_mouse_to_leave(self):
        bar = self.bar = Bar()
        bar.command("/cbar unlock")
        bar.click("CBar_PinTop")
        self.assertTrue(bar.eval("CherrysBar.S().bars.top.autoHide"))
        bar.seconds(3)
        self.assertTrue(self.out())
        bar.away()
        bar.seconds(1.6)
        self.assertFalse(self.out())

    def test_turning_it_on_in_the_options_window_hides_it_soon(self):
        bar = self.bar = Bar()
        bar.command("/cbar")
        bar.click("CBar_OptBarTopAuto")
        self.assertTrue(self.out())
        bar.seconds(1.6)
        self.assertFalse(self.out())

    def test_a_display_dragged_to_the_other_bar_lets_it_go(self):
        bar = self.bar
        bar.command("/cbar both")
        bar.command("/cbar unlock")
        bar.g.MouseTo(800, 1)
        bar.to(bar.frame("Bag"))
        bar.g.MouseDown("LBUTTON")
        for y in range(16, 888, 8):  # slowly, so that the display stays under the mouse
            bar.g.MouseTo(800, y)
        bar.g.MouseUp("LBUTTON")
        self.assertEqual(bar.eval("CherrysBar.S().displays.Bag.bar"), "bottom")
        bar.away()
        bar.seconds(1.6)
        self.assertFalse(self.out())

    def test_a_menu_that_is_never_visited_closes_and_lets_the_bar_go(self):
        self.bar.g.MouseTo(800, 1)
        self.bar.click(self.bar.frame("Bag"), "RBUTTON")
        self.bar.seconds(5)  # the mouse rests on the display
        self.assertTrue(self.bar.rows)
        self.bar.g.MouseTo(1200, 700)
        self.bar.seconds(1)
        self.assertEqual(self.bar.rows, [])
        self.bar.seconds(1.5)
        self.assertFalse(self.out())

    def test_a_visited_menu_holds_it(self):
        self.bar.g.MouseTo(800, 1)
        self.bar.click(self.bar.frame("Bag"), "RBUTTON")
        self.bar.to("CBar_MenuRow4")
        self.bar.seconds(5)
        self.assertTrue(self.bar.rows)
        self.assertTrue(self.out())


class MenuTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar()

    def test_the_bars_own_opens_beside_the_mouse(self):
        bar = self.bar
        bar.command("/cbar both")
        for y in (12, 888):
            bar.g.MouseTo(1200, y)
            bar.g.MouseDown("RBUTTON")
            bar.g.MouseUp("RBUTTON")
            x, top, width, height = self.menu_box()
            self.assertEqual((x + width, top if y < 450 else top + height), (1200, y + 4 if y < 450 else y - 4))

    def test_it_stays_when_the_mouse_comes_back_to_the_bar(self):
        bar = self.bar
        bar.click(bar.frame("Bag"), "RBUTTON")
        bar.away()
        bar.seconds(0.3)
        bar.to(bar.frame("Money"))
        bar.seconds(3)
        self.assertTrue(bar.rows)

    def menu_box(self):
        return self.bar.box("CBar_Menu")

    def test_it_opens_below_a_display_of_the_top_bar_and_above_one_of_the_bottom_bar(self):
        bar = self.bar
        bar.click(bar.frame("Bag"), "RBUTTON")
        left, top = bar.box(bar.frame("Bag"))[:2]
        self.assertEqual(self.menu_box()[:2], (left, top + 24))
        bar.click(bar.frame("Mail"), "RBUTTON")  # in the right half it reaches to the left
        self.assertAlmostEqual(self.menu_box()[0], bar.box(bar.frame("Mail"))[0] - 170, places=3)
        bar.command("/cbar both")
        bar.put("Zone", "bottom")
        bar.click(bar.frame("Zone"), "RBUTTON")
        x, y, _, height = self.menu_box()
        self.assertEqual((x, y + height), (10, bar.box(bar.frame("Zone"))[1]))

    def test_it_stays_under_the_mouse_while_its_rows_move_the_display(self):
        bar = self.bar
        bar.command("/cbar both")
        bar.click(bar.frame("Bag"), "RBUTTON")
        place = self.menu_box()
        for row in ("Move left", "Move right", "Move right", "Move to the bottom bar", "Move to the top bar", "Move left"):
            bar.pick(row)
            self.assertEqual(self.menu_box(), place, row)
            bar.seconds(1)
            self.assertIn("Move left", bar.rows, row)

    def test_it_never_leaves_the_screen(self):
        for screen, scale in (((1600, 900), 1), ((1024, 768), 1.25)):
            bar = Bar(screen=screen, scale=scale)
            bar.run("local top = CherrysBar.S().bars.top; top.leftGap, top.rightGap = 0, 0; CherrysBar.Refresh() "
                    "for _, name in ipairs({ 'PlayerFrame', 'HouseFrame', 'MinimapFrame', 'MinimapFrameBorder', "
                    "'PlayerBuffButton1' }) do _G[name]:Hide() end")
            width = screen[0] / scale
            bar.put("Clock", "top", " ")  # only its icon, at the screen's right edge
            for key in ("Menu", "Bag", "Mail", "Clock"):
                bar.click(bar.frame(key), "RBUTTON")
                x, y, w, h = bar.box("CBar_Menu")
                self.assertGreaterEqual(x, 0, key)
                self.assertLessEqual(x + w, width + 0.001, key)
                bar.away()
                bar.seconds(1)

    def test_opening_it_takes_the_tooltip_away(self):
        bar = self.bar
        for key, button in (("Menu", "LBUTTON"), ("Bag", "RBUTTON"), ("Friends", "LBUTTON"), ("Guild", "LBUTTON")):
            bar.put(key, "top")
            bar.to(bar.frame(key))
            self.assertTrue(bar.tooltip, key)
            bar.click(bar.frame(key), button)
            self.assertTrue(bar.rows, key)
            self.assertEqual(bar.tooltip, "", key)
            bar.away()
            bar.seconds(1)

    def test_a_menu_opened_from_a_row_works_with_the_mouse_still_there(self):
        bar = self.bar
        bar.click(bar.frame("Menu"), "RBUTTON")
        bar.pick("Game settings...")
        self.assertIn("Reload UI", bar.rows)
        bar.pick("Macros")
        self.assertEqual(bar.rows, [])


class PressTest(unittest.TestCase):
    """A button that goes down on something and comes up elsewhere does nothing, as on the game's own buttons."""

    def setUp(self):
        self.bar = Bar()

    def slide_off(self, name, key="LBUTTON"):
        self.bar.to(name)
        self.bar.g.MouseDown(key)
        self.bar.away()
        self.bar.g.MouseUp(key)

    def test_on_a_display(self):
        for key in ("LBUTTON", "RBUTTON"):
            self.slide_off(self.bar.frame("Bag"), key)
            self.assertEqual(list(self.bar.g.opened.values()), [])
            self.assertEqual(self.bar.rows, [])
        self.bar.click(self.bar.frame("Bag"))
        self.assertEqual(list(self.bar.g.opened.values()), ["BagFrame"])

    def test_on_a_menu_row(self):
        bar = self.bar
        bar.click(bar.frame("Menu"), "RBUTTON")
        bar.pick("Game settings...")
        row = "CBar_MenuRow%d" % (bar.rows.index("Log out") + 1)
        self.slide_off(row)
        self.assertEqual(list(bar.g.opened.values()), [])
        bar.click(bar.frame("Menu"), "RBUTTON")
        bar.pick("Game settings...")
        bar.pick("Log out")
        self.assertEqual(list(bar.g.opened.values()), ["logout"])

    def test_on_the_bar_itself(self):
        self.bar.g.MouseTo(1200, 12)
        self.bar.g.MouseDown("RBUTTON")
        self.bar.away()
        self.bar.g.MouseUp("RBUTTON")
        self.assertEqual(self.bar.rows, [])
        self.bar.g.MouseTo(1200, 12)
        self.bar.g.MouseDown("RBUTTON")
        self.bar.g.MouseUp("RBUTTON")
        self.assertEqual(self.bar.rows[0], "Top bar")

    def test_on_the_pin_and_the_lock(self):
        self.bar.command("/cbar unlock")
        self.slide_off("CBar_PinTop")
        self.assertFalse(self.bar.eval("CherrysBar.S().bars.top.autoHide"))
        self.slide_off("CBar_LockTop")
        self.assertFalse(self.bar.eval("CherrysBar.S().locked"))
        self.bar.click("CBar_LockTop")
        self.assertTrue(self.bar.eval("CherrysBar.S().locked"))

    def test_a_display_that_is_dragged_and_dropped(self):
        bar = self.bar
        bar.command("/cbar unlock")
        bar.to(bar.frame("Bag"))
        bar.g.MouseDown("LBUTTON")
        x, y = bar.eval(f"Middle({bar.frame('Menu')})")
        bar.g.MouseTo(x - 40, y + 3)
        bar.g.MouseUp("LBUTTON")
        self.assertEqual(list(bar.g.opened.values()), [])
        self.assertLess(bar.box(bar.frame("Bag"))[0], bar.box(bar.frame("Menu"))[0])
        bar.click(bar.frame("Bag"))
        self.assertEqual(list(bar.g.opened.values()), ["BagFrame"])


class TooltipTest(unittest.TestCase):
    def test_the_pins_says_what_the_next_click_does(self):
        bar = Bar()
        bar.command("/cbar unlock")
        bar.click("CBar_PinTop")
        self.assertIn("keep this bar showing", bar.tooltip)
        bar.click("CBar_PinTop")
        self.assertIn("Click to auto-hide", bar.tooltip)
        bar.away()
        self.assertEqual(bar.tooltip, "")

    def test_the_volumes_follows_the_wheel_and_a_click(self):
        bar = Bar()
        bar.put("Volume", "top")
        bar.to(bar.frame("Volume"))
        self.assertIn("Master volume 80%", bar.tooltip)
        bar.g.Roll(-1)
        self.assertEqual(bar.text("Volume"), "75%")
        self.assertIn("Master volume 75%", bar.tooltip)
        bar.click(bar.frame("Volume"))
        self.assertIn("Master volume 0%", bar.tooltip)


if __name__ == "__main__":
    unittest.main()
