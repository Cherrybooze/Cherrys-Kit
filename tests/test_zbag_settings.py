"""zBag with all its windows: settings, quick delete, the quick sell window and its list, sorting, and how often it draws."""
import unittest

from zbag_client import Game

ORE = {"type": "Material", "price": 5}


def open_backpack(game):
    game.g.ToggleBackpack()
    game.pictures(4)


def one_bag(**saved):
    """A game with the one bag chosen in an earlier session, and its window open."""
    game = Game(saved={"zBag_SHARED": {"bagmode": "onebag", **saved}})
    open_backpack(game)
    assert game.g.zBag.visible
    return game


class StartTests(unittest.TestCase):
    def test_every_setting_has_a_value_from_the_start(self):
        for saved in ({}, {"zBag_SHARED": {}}, {"zBag_SHARED": {"bagmode": "onebag", "bag4": 1}}):
            game = Game(saved=saved)
            var = game.g.zBag_VAR
            for key, value in game.g.zBagKit.DEFAULTS.items():
                want = 1 if key == "bag4" and saved.get("zBag_SHARED") else value
                self.assertEqual(var[key], want, key)

    def test_a_choice_is_kept(self):
        game = Game(saved={"zBag_SHARED": {"allowaltrightclickdelete": 1, "bag3": 0, "bank6": 0, "quicksellendslotnumber": 60}})
        var = game.g.zBag_VAR
        self.assertEqual((var.allowaltrightclickdelete, var.bag3, var.bank6, var.quicksellendslotnumber), (1, 0, 0, 60))

    def test_only_the_kit_s_own_tables_are_saved(self):
        g = Game().g
        self.assertTrue({"zBag_SHARE", "zBag_SHARED"} <= set(g.saved.keys()))
        self.assertTrue({"zBag_LOCAL", "zBagQSItemFilter"} <= set(g.savedPerCharacter.keys()))
        # both names of a table would be written, and the copy per character came back over the shared one
        self.assertNotIn("zBag_VAR", set(g.saved.keys()) | set(g.savedPerCharacter.keys()))

    def test_every_settings_window_shows_the_version(self):
        g = Game().g
        for window in ("zBagConfigFrame", "zBagQuickSellConfigFrame", "zBagDeveloperConfigFrame"):
            self.assertEqual(g[window + "VersionText"].text, "v. " + g.zBagKit.version, window)


class LabelTests(unittest.TestCase):
    """The client draws a text in the size that the label had when the text came."""

    def test_slot_numbers_have_their_size_from_the_start_and_after_a_change(self):
        game = one_bag(slotnumbers=1, slothover=0)
        self.assertEqual(game.g.zBagItem1KitSlot.text, "1")
        self.assertEqual(game.g.zBagItem1KitSlot.drawn, 8)
        game.g.zBagKit.StepSlotFontSize(1)
        game.pictures(4)
        self.assertEqual(game.g.zBagItem1KitSlot.drawn, 9)

    def test_counts_and_button_letters_follow_the_scale(self):
        game = Game(saved={"zBag_SHARED": {"bagmode": "onebag", "scale": 1}})
        game.item(1, "Ore", count=5, **ORE)
        open_backpack(game)
        labels = ("zBagItem1TextItemCount", "zBagConfigzBText", "zBagSortFullSFText", "zBagQuickSellQSText")
        self.assertEqual([game.g[name].drawn for name in labels], [16, 14, 14, 14])
        game.g.zBagKit.ToggleConfig()
        game.g.zBagScaleSlider.SetValue(game.g.zBagScaleSlider, 1.5)
        game.pictures(4)
        self.assertEqual([game.g[name].drawn for name in labels], [24, 21, 21, 21])


class SharingTests(unittest.TestCase):
    """"Share bag settings" off: the character's own copy, which can be empty."""

    def test_the_own_copy_gets_a_value_for_every_setting(self):
        game = Game(saved={"zBag_SHARED": {"bagmode": "onebag"}, "zBag_LOCAL": {}})
        g = game.g
        g.zBagKit.ToggleConfig()
        game.tick("zBagKitConfigShare", False)
        self.assertTrue(g.rawequal(g.zBag_VAR, g.zBag_LOCAL))
        for key, value in g.zBagKit.DEFAULTS.items():
            self.assertEqual(g.zBag_VAR[key], value, key)

    def test_quick_delete_stays_off(self):
        game = one_bag()
        game.item(1, "Heirloom")
        game.lua.execute("zBag_LOCAL = {bagmode = 'onebag'}")
        game.g.zBagKit.SetSharing(False)
        game.g.alt = True
        game.click("zBagItem1", "RBUTTON")
        self.assertEqual(list(game.g.deleted.values()), [])
        self.assertIsNotNone(game.g.BAG[1])

    def test_open_windows_show_the_other_copy_and_keep_it(self):
        game = Game(saved={"zBag_SHARED": {"quicksellstartslotnumber": 1, "dontQuickSellLevel": 40, "dontQuickSellRarity3": 1},
                           "zBag_LOCAL": {"quicksellstartslotnumber": 31, "quicksellendslotnumber": 60, "displayDebugMessages": 1}})
        g = game.g
        g.zBagQuickSellConfigFrame.Show(g.zBagQuickSellConfigFrame)
        g.zBagDeveloperConfigFrame.Show(g.zBagDeveloperConfigFrame)
        g.zBagKit.SetSharing(False)
        frame = "zBagQuickSellConfigFrame"
        self.assertEqual(g[frame + "quicksellstartslotnumber"].text, "31")
        self.assertEqual(g[frame + "dontQuickSellLevel"].text, "0")
        self.assertFalse(g[frame + "dontQuickSellRarity3"].checked)
        self.assertTrue(g.zBagDeveloperConfigFrameDisplayDebugMessages.checked)
        for window in (g.zBagQuickSellConfigFrame, g.zBagDeveloperConfigFrame):
            window.Hide(window)  # closing saves what the boxes show
        g.zBagKit.SetSharing(True)
        self.assertEqual((g.zBag_VAR.quicksellstartslotnumber, g.zBag_VAR.dontQuickSellLevel, g.zBag_VAR.dontQuickSellRarity3,
                          g.zBag_VAR.displayDebugMessages), (1, 40, 1, 0))

    def test_each_copy_has_its_own_stat_colours(self):
        game = Game(saved={"zBag_SHARED": {"statcolors": {"str": "ff0000"}}, "zBag_LOCAL": {}})
        kit = game.g.zBagKit
        self.assertEqual(kit.StatColor("str"), "ff0000")
        kit.SetSharing(False)
        self.assertNotEqual(kit.StatColor("str"), "ff0000")
        kit.SetSharing(True)
        self.assertEqual(kit.StatColor("str"), "ff0000")


class QuickDeleteTests(unittest.TestCase):
    """Alt + right click on an item."""

    def click(self, game, slot=1):
        game.g.alt = True
        game.click("zBagItem%d" % slot, "RBUTTON")
        return list(game.g.deleted.values())

    def test_only_when_its_tick_is_on(self):
        for setting, want in ((None, []), (0, []), (1, ["Ore"])):
            game = one_bag(**({} if setting is None else {"allowaltrightclickdelete": setting}))
            game.item(1, "Ore", **ORE)
            with self.subTest(setting=setting):
                self.assertEqual(self.click(game), want)

    def test_a_setting_that_got_lost_counts_as_off(self):
        game = one_bag()
        game.item(1, "Ore", **ORE)
        game.g.zBag_VAR.allowaltrightclickdelete = None
        self.assertEqual(self.click(game), [])

    def test_never_what_was_on_the_cursor(self):
        for locked in (False, True):
            game = one_bag(allowaltrightclickdelete=1)
            game.item(1, "Ore", locked=locked, **ORE)
            game.item(2, "Heirloom")
            game.lua.execute("cursor = {index = 62}")  # the heirloom hangs on the cursor
            with self.subTest(locked=locked):
                self.assertEqual(self.click(game), [])
                self.assertEqual(game.g.cursor.index, 62)

    def test_a_locked_item_stays(self):
        game = one_bag(allowaltrightclickdelete=1)
        game.item(1, "In a trade", locked=True)
        self.assertEqual(self.click(game), [])


class QuickSellWindowTests(unittest.TestCase):
    BOXES = ("quicksellstartslotnumber", "quicksellendslotnumber", "dontQuickSellDurability", "dontQuickSellLevel")
    SAVED = {"quicksellstartslotnumber": 31, "quicksellendslotnumber": 90, "dontQuickSellDurability": 110,
             "dontQuickSellLevel": 55, "quickSellIgnoreOptions": 1, "dontQuickSellRarity0": 0, "dontQuickSellRarity5": 1}

    def open(self, **saved):
        game = Game(saved={"zBag_SHARED": {**self.SAVED, **saved}})
        self.window = game.g.zBagQuickSellConfigFrame
        self.window.Show(self.window)
        return game

    def settings(self, game):
        return {key: game.g.zBag_VAR[key] for key in self.SAVED}

    def test_opening_and_closing_changes_nothing(self):
        game = self.open()
        self.assertEqual([game.g["zBagQuickSellConfigFrame" + box].text for box in self.BOXES], ["31", "90", "110", "55"])
        self.assertEqual(self.settings(game), self.SAVED)
        self.window.Hide(self.window)
        self.window.Show(self.window)
        self.assertEqual(self.settings(game), self.SAVED)

    def test_a_typed_number_and_a_tick_are_saved_at_once(self):
        game = self.open()
        box = game.g.zBagQuickSellConfigFramedontQuickSellLevel
        box.SetText(box, "70")
        game.click("zBagQuickSellConfigFramedontQuickSellRarity5")
        game.click("zBagQuickSellConfigFramequickSellIgnoreOptions")
        self.assertEqual(self.settings(game), {**self.SAVED, "dontQuickSellLevel": 70, "dontQuickSellRarity5": 0,
                                               "quickSellIgnoreOptions": 0})

    def test_what_is_no_number_counts_as_none(self):
        game = self.open()
        box = game.g.zBagQuickSellConfigFramequicksellstartslotnumber
        for text in ("", "abc", "-5"):  # letters can be pasted
            box.SetText(box, text)
            self.assertEqual(game.g.zBag_VAR.quicksellstartslotnumber, 0, text)
        box.SetText(box, "7.9")
        self.assertEqual(game.g.zBag_VAR.quicksellstartslotnumber, 7)

    def test_the_last_rarity_tick_says_that_it_holds_for_the_rarer_ones_too(self):
        game = self.open()
        self.assertIn(" +", game.g.zBagQuickSellConfigFramedontQuickSellRarity5Txt1.text)

    def test_ticked_pages_decide_what_quick_sell_may_touch(self):
        game = one_bag(quicksellstartslotnumber=1, bag3=1, bag4=0)
        for slot in (1, 61, 91):
            game.item(slot, "slot %d" % slot, **ORE)
        self.assertEqual(game.quick_sell(), ["slot 1", "slot 61"])
        game.lua.execute("for _, item in pairs(BAG) do item.locked = false end")
        game.g.zBagKit.ToggleConfig()
        game.tick("zBagConfigFrameBagP3", False)
        game.tick("zBagConfigFrameBagP4", True)
        self.assertEqual(game.quick_sell(), ["slot 1", "slot 91"])


class SellListTests(unittest.TestCase):
    """The Always/Never sell list and the box that takes items dragged onto the Q button."""

    def setUp(self):
        self.game = one_bag()
        self.g = self.game.g

    def entries(self):
        return [(e.Name, e.StoreAction, e.EntryType, e.Char) for e in self.g.zBagQSItemFilter.values()
                if not isinstance(e, str)]

    def drop(self, slot, cell, key="LBUTTON"):
        """Drags the item of a slot onto the Q button and clicks a field: action (0-2) and kind (0-2)."""
        self.g.PickupBagItem(slot + 60)
        self.g.QSDropTab.Show(self.g.QSDropTab)
        self.assertTrue(self.g.QSDropTab.visible)
        self.game.click("QSDropTab_" + cell, key)
        self.assertFalse(self.g.QSDropTab.visible)
        self.assertIsNone(self.g.cursor)

    def test_dragged_items(self):
        self.game.item(1, "Ore", **ORE)
        self.game.item(2, "Heirloom", type="Sword")
        self.drop(1, "11")
        self.drop(2, "21", "RBUTTON")
        self.drop(2, "22")
        self.assertEqual(sorted(self.entries(), key=str),
                         [("Heirloom", 3, 2, "Aria"), ("Ore", 2, 2, None), ("Sword", 3, 3, None)])
        self.drop(1, "00")
        self.assertEqual(len(self.entries()), 2)

    def test_an_item_without_a_type_adds_no_type(self):
        self.game.item(1, "Ore", **ORE)
        self.game.item(2, "Thing", price=3)
        self.drop(1, "12")
        self.drop(2, "22")
        self.assertEqual(self.entries(), [("Material", 2, 3, None)])
        self.assertIn("Cannot determine", self.game.chat[-1])

    def test_a_kind_is_not_needed(self):
        # before, such an entry stood in the list and never held for anything
        self.game.item(1, "Ore", **ORE)
        self.drop(1, "20")
        self.assertEqual(self.entries(), [("Ore", 3, 2, None)])

    def test_a_name_with_a_percent_sign(self):
        self.game.item(1, "100% Luck", **ORE)
        self.drop(1, "21")
        self.assertIn("100% Luck", self.game.chat[-1])
        self.assertEqual(self.entries(), [("100% Luck", 3, 2, None)])
        self.drop(1, "00")
        self.assertIn("100% Luck", self.game.chat[-1])
        self.assertEqual(self.entries(), [])

    def test_the_two_menus_offer_what_there_is(self):
        self.g.zBagQuickSellConfigFrame.Show(self.g.zBagQuickSellConfigFrame)
        texts = lambda menu: [button.text for button in menu.buttons.values()]
        self.assertEqual(texts(self.g.QSItemFilterFrame_Looting), ["", "Always Sell", "Never Sell"])
        self.assertEqual(texts(self.g.QSItemFilterFrame_Rolling), ["", "Item", "Item Type"])

    def test_the_list_window(self):
        g = self.g
        g.zBagQuickSellConfigFrame.Show(g.zBagQuickSellConfigFrame)
        self.game.click("AlwaysNeverSellConfigButton")
        self.assertTrue(g.QSItemFilterFrame.visible)
        g.QSItemFilterFrame_Itemname.SetText(g.QSItemFilterFrame_Itemname, "Ore")
        g.QSItemFilterFrame_Looting.buttons[3].func()
        self.game.click("QSItemFilterFrame_ItemAdd")
        self.assertEqual(self.entries(), [("Ore", 3, 2, None)])
        self.assertEqual(g.QSItemFilterFrame_Filterlist_Item1_Name.text, "Ore")
        g.QSItemFilterFrame_Looting.buttons[2].func()  # the chosen entry changes at once
        self.assertEqual(self.entries(), [("Ore", 2, 2, None)])
        self.game.click("QSItemFilterFrame_ItemRemove")
        self.assertEqual(self.entries(), [])

    def test_removing_another_entry_leaves_the_chosen_one_chosen(self):
        for slot, name in enumerate(("Bread", "Cheese", "Meat"), 1):
            self.game.item(slot, name, **ORE)
            self.drop(slot, "21")
        self.g.zBagQuickSellConfigFrame.Show(self.g.zBagQuickSellConfigFrame)
        self.game.click("AlwaysNeverSellConfigButton")
        self.game.click("QSItemFilterFrame_Filterlist_Item2")  # Cheese
        self.drop(3, "00")
        self.drop(1, "00")
        self.g.QSItemFilterFrame_Looting.buttons[2].func()  # Always Sell for the chosen entry
        self.assertEqual(self.entries(), [("Cheese", 2, 2, None)])
        self.assertEqual(self.g.QSItemFilterFrame_Itemname.text, "Cheese")
        self.drop(2, "00")
        self.assertEqual((self.entries(), self.g.QSData.ListSelect), ([], None))

    def test_the_game_s_own_bag_has_no_leftover_button(self):
        self.assertIsNone(self.g.QS_DropTab_Button)


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.g = self.game.g

    def command(self, text):
        self.g.chat = self.game.lua.table()
        self.g.SlashCmdList.ZBAG(self.g.DEFAULT_CHAT_FRAME, text)
        return self.game.chat

    def test_alone_it_opens_and_closes_the_settings(self):
        for text in ("", "  ", None):
            self.assertEqual(self.command(text), [])
            self.assertTrue(self.g.zBagConfigFrame.visible)
            self.command(text)
            self.assertFalse(self.g.zBagConfigFrame.visible)

    def test_help_and_what_it_does_not_know(self):
        for text in ("help", "?", "nonsense"):
            self.assertIn("commands:", self.command(text)[0])
            self.assertFalse(self.g.zBagConfigFrame.visible)

    def test_capitals_and_spaces_do_not_matter(self):
        self.command(" ALL ")
        self.assertTrue(self.g.zBagKitAll.visible)
        self.command("Color  str  FF8800 ")
        self.assertEqual(self.g.zBagKit.StatColor("str"), "ff8800")


class DrawingTests(unittest.TestCase):
    """The game sends one or two events for each changed slot, and BAG_UPDATE_COOLDOWN for every skill used."""

    def count(self, game, name):
        game.lua.execute("local old = %s; drawn = 0; %s = function(...) drawn = drawn + 1; return old(...) end" % (name, name))

    def change(self, game, slots=30):
        for slot in range(1, slots + 1):
            game.g.SendEvent("BAG_ITEM_UPDATE", slot + 60)
            game.g.SendEvent("PLAYER_BAG_CHANGED")

    def test_many_changes_draw_an_open_bag_once(self):
        for name, game in (("zBag_Update", one_bag()), ("zBagKit.UpdateAll", Game())):
            if name != "zBag_Update":
                game.g.zBagKit.ToggleAllBags(False)
            self.count(game, name)
            self.change(game)
            self.assertEqual(game.g.drawn, 0)
            game.pictures(1)
            with self.subTest(name):
                self.assertEqual(game.g.drawn, 1)
                game.pictures(5)
                self.assertEqual(game.g.drawn, 1)

    def test_a_change_shows_within_a_twentieth_of_a_second(self):
        for game, item in ((one_bag(), "zBagItem1"), (Game(), "zBagKitAllItem1")):
            if item == "zBagKitAllItem1":
                game.g.zBagKit.ToggleAllBags(False)
            game.item(1, "Ore", count=12, **ORE)
            game.g.SendEvent("BAG_ITEM_UPDATE", 61)
            game.pictures(1, 0.05)
            with self.subTest(item):
                self.assertEqual((game.g[item].icon, game.g[item + "TextItemCount"].text), ("icon", "12"))
                game.g.PickupBagItem(61)
                game.g.BAG[1].locked = True  # the game sends no PLAYER_BAG_CHANGED for this
                game.g.SendEvent("BAG_ITEM_UPDATE", 61)
                game.pictures(1, 0.05)
                self.assertTrue(game.g[item].dark)

    def test_a_skill_costs_closed_bags_nothing(self):
        for game in (Game(), Game(saved={"zBag_SHARED": {"bagmode": "onebag"}}), Game(saved={"zBag_SHARED": {"bagmode": "cherry"}})):
            open_backpack(game)
            open_backpack(game)  # open and closed again
            self.count(game, "zBag_Update")
            game.g.asked, game.g.equipmentAsked = 0, 0
            for _ in range(10):
                game.g.SendEvent("BAG_UPDATE_COOLDOWN")
                game.g.SendEvent("EQUIPMENT_UPDATE_COOLDOWN")
                game.pictures(20)
            with self.subTest(game.g.zBag_VAR.bagmode):
                self.assertEqual((game.g.asked, game.g.equipmentAsked, game.g.drawn), (0, 0, 0))

    def test_a_buff_costs_a_closed_bag_nothing(self):
        """Each buff that comes or goes sends PLAYER_INVENTORY_CHANGED for every piece of equipment."""
        game = one_bag()
        self.count(game, "zEqItem_Update")
        slots = [game.g["zEqItem%d" % i].id for i in range(1, 22)]
        for slot in slots:
            game.g.SendEvent("PLAYER_INVENTORY_CHANGED", slot)
        self.assertEqual(game.g.drawn, 21)  # each slot itself
        open_backpack(game)
        game.g.drawn = 0
        for slot in slots:
            game.g.SendEvent("PLAYER_INVENTORY_CHANGED", slot)
        self.assertEqual(game.g.drawn, 0)
        open_backpack(game)
        self.assertGreaterEqual(game.g.drawn, 21)  # what changed meanwhile shows when it opens

    def test_open_bags_follow_cooldowns_without_a_redraw(self):
        cherry = Game(saved={"zBag_SHARED": {"bagmode": "cherry"}})
        open_backpack(cherry)
        everything = Game()
        everything.g.zBagKit.ToggleAllBags(False)
        for game, item, slots in ((one_bag(), "zBagItem2", 90), (cherry, "zBagKitCBItem2", 180), (everything, "zBagKitAllItem2", 180)):
            for name in ("zBag_Update", "zBagKit.UpdateAll", "zBagKit.UpdateCherry"):
                self.count(game, name)
            game.item(2, "Potion", type="Potion", price=3)
            game.lua.execute("COOLDOWN[62] = {30, 29}")
            game.g.asked = 0
            for _ in range(4):
                game.g.SendEvent("BAG_UPDATE_COOLDOWN")
            game.pictures(3)
            with self.subTest(item):
                self.assertEqual((game.g[item + "Cooldown"].duration, game.g[item + "Cooldown"].remaining), (30, 29))
                self.assertEqual((game.g.drawn, game.g.asked), (0, slots))

    def test_equipment_slots_follow_cooldowns_while_the_bag_is_open(self):
        game = one_bag()
        game.g.equipmentAsked = 0
        game.g.SendEvent("EQUIPMENT_UPDATE_COOLDOWN")
        self.assertEqual(game.g.equipmentAsked, 21)

    def test_item_buttons_ask_for_no_events(self):
        game = Game()
        game.lua.execute("asks = 0; for _, prefix in ipairs({'zBagItem', 'zBagKitAllItem', 'zBagKitCBItem'}) do for i = 1, 180 do "
                         "if rawget(_G[prefix .. i], 'OnEvent') then asks = asks + 1 end end end")
        self.assertEqual(game.g.asks, 0)

    def test_only_a_page_without_rent_is_not_open(self):
        game = Game()
        game.lua.execute("RENT[4], RENT[6] = -1, 0")
        game.g.zBagKit.ToggleAllBags(False)
        titles = [game.g["zBagKitAllPage%dTitle" % page].text for page in range(1, 7)]
        self.assertEqual(["not open" in title for title in titles], [False, False, False, True, False, False])
        self.assertFalse(game.g.zBagKitAllItem91.enabled)
        self.assertTrue(game.g.zBagKitAllItem61.enabled)


class SortWindowTests(unittest.TestCase):
    def setUp(self):
        self.game = one_bag()
        self.g = self.game.g
        self.g.shift = True
        self.game.click("zBagSortFull")
        self.g.shift = False
        self.assertTrue(self.g.BagSortConfigFrame.visible)

    def test_the_menus_show_what_is_chosen(self):
        for number, chosen in ((1, 2), (2, 1)):
            menu = self.g["BagSortConfigFrameSortType%d" % number]
            menu.selected = chosen
        self.game.pictures(3)
        names = self.g.BagSort.SortModeDisplayNames
        self.assertEqual(self.g.BagSortConfigFrameSortType1Text.text, names[2])

    def test_its_update_frame_only_runs_while_something_waits(self):
        self.assertTrue(self.g.BagSortUpdateFrame.visible)
        self.game.pictures(3)
        self.assertFalse(self.g.BagSortUpdateFrame.visible)

    def test_a_second_sort_ends_the_first(self):
        self.game.pictures(3)
        self.game.item(5, "Ore", **ORE)
        self.g.BagSort_Settings.SortMode[1] = 2
        self.game.click("zBagSortFull")
        first = self.g.BagSort.timer
        self.assertTrue(first)
        self.g.BagSort.RefreshBag()  # Save in the options starts one, too
        timers = [timer for timer in self.g.SolTimers["BagSort"].timers.values()]
        self.assertEqual(len(timers), 1)


class SortTests(unittest.TestCase):
    """A whole sort by name, with a server that takes its time, puts stacks together and rents out some pages."""

    def sort(self, items, delay=0.3, closed=()):
        game = one_bag()
        g = game.g
        g.SERVER.delay = delay
        for page in closed:
            g.RENT[page] = -1
        for slot, (name, fields) in items.items():
            game.item(slot, name, **fields)
        g.BagSort_Settings.SortMode = game.lua.table_from([2, 1, 1, 1, 1])
        game.click("zBagSortFull")
        for _ in range(35):
            if g.BagSort.timer is None:
                break
            game.pictures(20)
        game.pictures(int(delay / 0.05) + 2)
        self.assertIsNone(g.BagSort.timer)
        self.assertIsNone(g.cursor)
        self.assertIn("Sorting finished", game.chat[-1])
        return {slot: (item.name, item.count) for slot, item in g.BAG.items()}

    def test_full_bags_end_in_order_and_nothing_is_lost(self):
        kinds = [("Ore", 999), ("Wood", 999), ("Red Potion", 99), ("Axe", 1), ("Bow", 1), ("Sword", 1)]
        pages = [1, 2, 4]
        slots = [(page - 1) * 30 + i for page in pages for i in range(1, 31)]
        items = {}
        for number, slot in enumerate(slots):
            if number % 7 != 3:
                name, stack = kinds[number * 5 % 6]
                items[slot] = (name, {"stack": stack, "count": 1 + number % stack, "made": number + 1})
        for delay in (0.05, 1.4):  # an answer before and after the next step of the sort
            with self.subTest(delay=delay):
                after = self.sort(items, delay, closed=(3, 5, 6))
                self.assertEqual(sorted(after), slots[:len(items)])
                names = [after[slot][0] for slot in sorted(after)]
                self.assertEqual(names, sorted(names))
                self.assertEqual(sorted(after.values()),
                                 sorted((name, fields["count"]) for name, fields in items.values()))

    def test_two_single_pieces_leave_no_gap(self):
        """In full bags they would change places at the end, and the server would put one onto the other."""
        items = {slot: ("Zinc %02d" % slot, {}) for slot in range(4, 61)}
        items.update({1: ("Ore", {"stack": 99, "made": 7}), 2: ("Ore", {"stack": 99, "made": 8}), 3: ("Axe", {})})
        after = self.sort(items, closed=(3, 4, 5, 6))
        self.assertEqual([after.get(slot, ("empty",))[0] for slot in range(1, 5)], ["Axe", "Ore", "Ore", "Zinc 04"])
        self.assertEqual(len(after), 60)

    def test_two_different_pieces_of_gear_do_change_places(self):
        """Same name, other stats: sorted by attack, both have to move."""
        game = one_bag()
        for slot, attack in ((1, 9), (2, 7)):
            # the third number in the link of gear is its quality
            game.item(slot, "Sword", tier=1, dura=60, type="Sword", position="Main Hand", patk=attack, made=attack)
        game.g.BagSort_Settings.SortMode = game.lua.table_from([7, 1, 1, 1, 1])
        game.click("zBagSortFull")
        game.pictures(60)
        self.assertEqual([game.g.BAG[slot].patk for slot in (1, 2)], [7, 9])


class PlaceTests(unittest.TestCase):
    def test_a_dragged_window_saves_its_place_the_kit_s_way(self):
        game = one_bag()
        for window, keys in (("zBagBackground", ("bx", "by")), ("zBagBBackground", ("bbx", "bby"))):
            frame = game.g[window]
            game.lua.execute("saved = {}; savedPerCharacter = {}")
            frame.x, frame.y = 310, 220
            game.g.runScript(frame, "OnMouseUp", "LBUTTON")
            self.assertEqual([game.g.zBag_VAR[key] for key in keys], [300, 200])
            self.assertEqual(set(game.g.saved.keys()) | set(game.g.savedPerCharacter.keys()),
                             {"zBag_SHARE", "zBag_SHARED", "zBag_LOCAL"})


if __name__ == "__main__":
    unittest.main()
