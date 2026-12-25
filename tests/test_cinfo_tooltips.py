"""Cherry's Info: unit tooltips, the quest lines and Ids in them, and the health numbers over heads."""
import re
import unittest

from cinfo_client import Game

BEAR = {"name": "Bear", "class": "Warrior", "level": 20, "hp": 20000, "hpMax": 20000, "attack": True}
NO_IDS = {"TooltipIds_Settings": {"Options": {i: False for i in range(1, 10)}}}


def plain(text):
    return re.sub(r"\|c[0-9A-Fa-f]{8}|\|r", "", text)


class UnitTooltipTests(unittest.TestCase):
    def game(self, settings=None, **options):
        game = Game(settings=settings, saved=NO_IDS, **options)
        game.run("""made = 0 -- how often the tooltip was put together
          local make = pbInfo.Tooltip.Scripts.OnUpdate
          function pbInfo.Tooltip.Scripts.OnUpdate() made = made + 1; make() end""")
        return game

    def test_a_monster(self):
        game = self.game()
        game.hover(**BEAR)
        self.assertEqual(plain(game.tooltip), "Bear\nWarrior (Level 20)\nHealth: 20.000 / 20.000 (100%)\nCritical 33.3%")
        game.g.UNITS.mouseover.hp = 5000
        game.seconds(0.2)
        self.assertIn("Health: 5.000 / 20.000 (25%)", plain(game.tooltip))
        # one of the same kind that was never seen unhurt
        game.hover(**dict(BEAR, level=21, hp=5000, last=6000))
        self.assertIn("Health: 25%", plain(game.tooltip))

    def test_a_player(self):
        game = self.game()
        game.hover(name="Bert", player=True, **{"class": "Knight"}, sub="Priest", level=72, subLevel=8, race="Human", hp=900,
                   hpMax=1000, mana=50, manaMax=200, manaType=1, skill=30, skillMax=100, skillType=2)
        self.assertEqual(plain(game.tooltip),
                         "Bert\nKnight (Level 72)\nPriest (Level 8)\nHuman\nHealth: 900 / 1.000 (90%)\nMana: 50 / 200 (25%)\nRage: 30 / 100")

    def test_elites_and_bosses_are_marked(self):
        game = self.game()
        game.hover(**dict(BEAR, sex=2))
        self.assertTrue(plain(game.tooltip).startswith("Bear - Elite\n"))
        game.hover(**dict(BEAR, sex=3))
        self.assertTrue(plain(game.tooltip).startswith("Bear - Boss\n"))

    def test_it_is_put_together_when_something_changes_and_once_a_second(self):
        game = self.game()
        game.hover(**BEAR)
        self.assertEqual(game.g.made, 1, "a new unit")
        game.seconds(0.9)
        self.assertEqual(game.g.made, 2, "and once when it is on the screen")
        for key, value in {"hp": 15000, "mana": 5, "skill": 3, "level": 21}.items():
            game.refreshed()  # the next one by itself is a second away
            game.g.UNITS.mouseover[key] = value
            game.g.made = 0
            game.seconds(0.14)
            self.assertEqual(game.g.made, 1, key)
        game.g.made = 0
        game.seconds(3)
        self.assertIn(game.g.made, (2, 3))

    def test_the_targets_target_when_wanted(self):
        game = self.game(settings={"SHOWMOUSEOVERTARGET": True})
        game.hover(**BEAR)
        game.seconds(0.2)
        game.run('UNITS.mouseovertarget = { name = "Aria" }')
        game.seconds(0.2)
        self.assertIn("Target: Aria", plain(game.tooltip))
        game = self.game()
        game.hover(**BEAR)
        game.run('UNITS.mouseovertarget = { name = "Aria" }')
        game.seconds(1.5)
        self.assertNotIn("Aria", plain(game.tooltip))

    def test_an_items_tooltip_stays_as_the_game_wrote_it(self):
        game = self.game()
        game.run("GameTooltip:SetOwner(UIParent, 'ANCHOR_LEFT'); GameTooltip:SetBagItem(61)")
        text = game.tooltip
        game.seconds(2.5)
        self.assertEqual(game.tooltip, text)

    def test_a_fixed_place_holds_while_nothing_changes(self):
        game = self.game(settings={"STICKYTOOLTIP": True, "GameTooltipPosition": {1: 700, 2: 500}})
        game.hover(**BEAR)
        for _ in range(20):  # the game moves it with the mouse
            game.run("GameTooltip:ClearAllAnchors() GameTooltip:SetAnchor('TOPLEFT', 'TOPLEFT', 'UIParent', 3, 4)")
            game.seconds(0.12)
            self.assertEqual(game.eval("table.concat({ unpack(GameTooltip.anchors[1], 4, 5) }, ' ')"), "700 500")
            self.assertEqual(game.eval("#GameTooltip.anchors"), 1)

    def test_materials_are_counted_again_after_a_change(self):
        game = self.game()
        name = game.eval("(function() for name, mat in pairs(pbInfo.MatDB) do if mat[2] == 'MINING' then return name end end end)()")
        item = game.eval("pbInfo.MatDB[...] and pbInfo.MatDB[...][3][1]".replace("...", f'"{name}"'))
        game.g.BAG[61] = game.lua.table_from([item, 7])
        game.g.BANK[1] = game.lua.table_from([item, 20])
        game.hover(name=name, level=1, hp=1, hpMax=1)
        self.assertIn(f"{item}:  7 | 20", plain(game.tooltip))
        game.refreshed()
        game.g.BAG[61] = game.lua.table_from([item, 9])
        game.g.SendEvent("BAG_ITEM_UPDATE", 61)
        game.seconds(0.2)
        self.assertIn(f"{item}:  9 | 20", plain(game.tooltip))

    def test_disabled_the_games_own_tooltip_stays(self):
        game = self.game(settings={"ENABLE": False})
        game.hover(**BEAR)
        game.seconds(1.5)
        self.assertEqual(game.tooltip, "Bear\nLevel 20")


class QuestLineTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(saved=NO_IDS)
        self.game.run('QUESTS = { { name = "Bears" }, { name = "Bears and Honey (daily)" }, { name = "50% off [a-z]" } }')

    def lines(self, quest, **unit):
        self.game.hover(**dict(BEAR, quest=quest, **unit))
        text = plain(self.game.tooltip)
        self.assertEqual(text.count("Health"), 1)
        return text.split("\n\n\n")[1].split("\n")

    def test_kills_name_the_monster(self):
        self.assertEqual(self.lines("Bears( 3 / 10 )"), ["Bears", " - Bear: 3/10"])

    def test_the_longest_title_counts_and_may_have_parentheses(self):
        self.assertEqual(self.lines("Bears and Honey (daily) Honey ( 1 / 5 ) Bear Paw ( 5 / 5 )"),
                         ["Bears and Honey (daily)", " - Honey: 1/5", " - Bear Paw: 5/5"])

    def test_the_order_of_the_quest_book_does_not_matter(self):
        self.game.run('QUESTS = { { name = "Bears and Honey (daily)" }, { name = "Bears" }, { name = "A Rare Bear and His Paw" } }')
        self.assertEqual(self.lines("Bears and Honey (daily) Honey ( 1 / 5 )"), ["Bears and Honey (daily)", " - Honey: 1/5"])

    def test_a_title_stands_at_the_start(self):
        self.game.run('QUESTS = { { name = "Bears" }, { name = "Rare Bear Paw" } }')
        self.assertEqual(self.lines("Bears Rare Bear Paw ( 1 / 2 )"), ["Bears", " - Rare Bear Paw: 1/2"])

    def test_signs_with_a_meaning_in_lua_patterns(self):
        self.assertEqual(self.lines("50% off [a-z] Price Tag ( 0 / 2 )"), ["50% off [a-z]", " - Price Tag: 0/2"])

    def test_a_quest_of_a_kind_of_its_own(self):
        """The quest book calls it "Wolves (Group)", a unit's text only "Wolves"."""
        self.game.run('QUESTS[4] = { name = "Wolves", kind = "Group" }')
        self.assertEqual(self.lines("Wolves( 3 / 10 )"), ["Wolves", " - Bear: 3/10"])

    def test_a_quest_with_nothing_to_count(self):
        self.assertEqual(self.lines("Bears"), ["Bears"])

    def test_several_quests(self):
        self.assertEqual(self.lines("Bears( 3 / 10 )\nBears and Honey (daily) Honey ( 0 / 5 )"),
                         ["Bears", " - Bear: 3/10", "Bears and Honey (daily)", " - Honey: 0/5"])

    def test_a_quest_that_is_not_in_the_book_stays_as_it_came(self):
        self.assertEqual(self.lines("Lost Key Rusty Key ( 0 / 1 )"), ["Lost Key Rusty Key (0/1)"])

    def test_colors_tell_how_far_it_is(self):
        self.lines("Bears and Honey (daily) A ( 0 / 5 ) B ( 2 / 5 ) C ( 5 / 5 )")
        text = self.game.tooltip
        self.assertIn("|cFFFF00000/5|r", text)
        self.assertIn("|cFFFFFF002/5|r", text)
        self.assertIn("|cFF00FF005/5|r", text)

    def test_the_count_goes_on_while_the_tooltip_is_open(self):
        self.lines("Bears( 3 / 10 )")
        self.game.g.UNITS.mouseover.quest = "Bears( 4 / 10 )"
        self.game.seconds(1.2)
        self.assertIn("Bear: 4/10", plain(self.game.tooltip))

    def test_the_same_text_from_another_unit(self):
        self.lines("Bears( 3 / 10 )")
        self.assertEqual(self.lines("Bears( 3 / 10 )", name="Old Bear"), ["Bears", " - Old Bear: 3/10"])

    def test_a_thing_without_a_level(self):
        self.game.hover(name="Honey Pot", level=0, hp=1, hpMax=1, quest="Bears and Honey (daily) Honey ( 1 / 5 )")
        self.assertEqual(plain(self.game.tooltip), "Honey Pot\nBears and Honey (daily)\n - Honey: 1/5")


class IdTests(unittest.TestCase):
    NAMES = 'NAMES = { [100001] = "Bear", [100002] = "Tom", [115000] = "Bear", [560100] = "Zinc", [130500] = "Outside" }'

    def game(self, unit_ids=True, **options):
        saved = {"TooltipIds_Settings": {"Options": {1: unit_ids}}}
        return Game(saved=saved, setup=self.NAMES, **options)

    def scanned(self, game):
        for _ in range(100):
            game.pictures()
            if not game.eval("TooltipIdsUpdateFrame:IsVisible()"):
                return game
        self.fail("the scan never ends")

    def test_units_show_their_ids(self):
        game = self.scanned(self.game())
        game.hover(**BEAR)
        self.assertTrue(plain(game.tooltip).endswith("\nID: 100001\n115000"))
        game.hover(**dict(BEAR, name="Nobody"))
        self.assertNotIn("ID:", game.tooltip)
        self.assertIn("complete in", game.chat[-1])

    def test_a_tooltip_that_is_open_when_the_scan_ends(self):
        game = self.game()
        game.hover(name="Zinc", level=1, hp=1, hpMax=1)
        self.assertEqual(plain(game.tooltip), "Zinc\nID: Still scanning...")
        self.scanned(game)
        game.seconds(1.1)
        self.assertEqual(plain(game.tooltip), "Zinc\nID: 560100")

    def test_nothing_is_read_while_unit_ids_are_off(self):
        game = self.game(unit_ids=False)
        self.assertFalse(game.eval("TooltipIdsUpdateFrame:IsVisible()"))
        game.hover(**BEAR)
        game.seconds(1)
        self.assertNotIn("ID:", game.tooltip)
        self.assertIsNone(game.eval("TooltipIds.UnitNames"))
        game.tick("tooltips", "Show Unit IDs in tooltips")
        self.assertTrue(game.eval("TooltipIdsUpdateFrame:IsVisible()"))
        self.scanned(game)
        game.hover(**BEAR)
        self.assertIn("ID: 100001\n115000", game.tooltip)

    def test_other_addons_can_ask_for_names_and_ids(self):
        game = self.game(unit_ids=False)
        self.assertEqual(game.eval('GetNameIds("Bear")[1]'), "Still scanning...")  # and it starts the scan
        self.scanned(game)
        self.assertEqual(game.eval('table.concat(GetNameIds("Bear"), " ")'), "100001 115000")
        self.assertEqual(game.eval('table.concat(GetNameIds("Tom"), " ")'), "100002")
        self.assertIsNone(game.eval('GetNameIds("Nobody")'))
        self.assertEqual(game.eval("GetIdName(100002)"), "Tom")
        self.assertIsNone(game.eval("GetIdName(100003)"))

    def test_reload_ui_keeps_the_names(self):
        game = self.scanned(self.game())
        count = len([line for line in game.chat if "complete in" in line])
        game.reload()
        self.assertFalse(game.eval("TooltipIdsUpdateFrame:IsVisible()"))
        game.hover(**BEAR)
        self.assertIn("ID: 100001\n115000", game.tooltip)
        self.assertEqual(len([line for line in game.chat if "complete in" in line]), count)

    def test_reload_ui_during_the_scan_starts_it_again(self):
        game = self.game()
        self.assertTrue(game.eval("TooltipIdsUpdateFrame:IsVisible()"))
        game.reload()
        self.scanned(game)
        self.assertEqual(game.eval('table.concat(GetNameIds("Bear"), " ")'), "100001 115000")

    def test_many_ids_of_one_name_take_a_few_lines(self):
        many = "for id = 100100, 100199 do NAMES[id] = 'Guard' end"
        game = self.scanned(Game(saved={"TooltipIds_Settings": {"Options": {1: True}}}, setup=self.NAMES + " " + many))
        game.hover(**dict(BEAR, name="Guard"))
        ids = plain(game.tooltip).split("ID: ")[1].split("\n")
        self.assertEqual(len(ids), 25)
        self.assertEqual(ids[0], "100100 100101 100102 100103")
        self.assertEqual(ids[-1].split()[-1], "100199")

    def test_while_the_tooltips_are_disabled_the_ids_still_come(self):
        game = Game(settings={"ENABLE": False}, saved={"TooltipIds_Settings": {"Options": {1: True}}}, setup=self.NAMES)
        self.scanned(game)
        game.hover(**BEAR)
        self.assertEqual(plain(game.tooltip), "Bear\nLevel 20\nID: 100001\n115000")

    def test_each_kind_of_thing_follows_its_own_tick(self):
        things = {2: ("SetBagItem(5)", "ID: 200005"), 3: ("SetSkillItem(2, 3)", "ID: 490203"), 5: ("SetTitle(530001)", "ID: 530001"),
                  6: ("SetItemMall(9)", "ID: 220009  GUID: 9"), 7: ('SetStoreItem("BUYBACK", 2)', "ID: 240002"),
                  8: ('SetHyperLink("|Hitem:30d41 0|h[x]|h")', "ID: 200001")}
        for option, (call, line) in things.items():
            for on in (True, False):
                with self.subTest(call=call, on=on):
                    game = Game(saved={"TooltipIds_Settings": {"Options": {i: i == option and on for i in range(1, 10)}}})
                    game.run("GameTooltip:" + call)
                    self.assertEqual(plain(game.tooltip).split("\n")[1:], [line] if on else [])


class OverheadNumberTests(unittest.TestCase):
    def game(self, settings=None, **bear):
        game = Game(settings=settings, saved=NO_IDS)
        game.run("mob = { name = 'Bear', class = 'Warrior', level = 20, hp = 20000, hpMax = 20000, attack = true, title = 'Beasts' }")
        for key, value in bear.items():
            game.g.mob[key] = value
        game.run("BARS[40] = mob")
        return game

    def seen(self, game, bar=40):
        game.seconds(0.5)
        return game.g.SeenOnBar(bar)

    def test_the_games_percentage_until_the_health_is_known(self):
        game = self.game()
        self.assertEqual(self.seen(game), "100")
        game.run("Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.g.mob.hp = 9950
        self.assertEqual(self.seen(game), "10000 / 20000")  # the game only tells whole percent
        # another bar of the same kind of monster
        game.run("BARS[39] = { name = 'Bear', class = 'Warrior', level = 20, hp = 5000, hpMax = 20000 }")
        self.assertEqual(self.seen(game, 39), "5000 / 20000")

    def test_a_target_teaches_it_too(self):
        game = self.game()
        game.run("UNITS.target = mob; SendEvent('UNIT_TARGET_CHANGED', 'player')")
        self.assertEqual(self.seen(game), "20000 / 20000")

    def test_big_numbers_are_shortened(self):
        for health, shown in ((99999, "99999"), (100000, "100k"), (123456, "123k"), (999999, "999k"), (1000000, "1.00M"),
                              (12345678, "12.35M")):
            with self.subTest(health):
                game = self.game(hp=health, hpMax=health)
                game.run("Hover(mob)")
                self.assertEqual(self.seen(game), f"{shown} / {shown}")

    def test_a_bar_that_goes_to_another_unit(self):
        game = self.game()
        game.run("Hover(mob)")
        self.seen(game)
        game.run("BARS[40] = { name = 'Wolf', level = 20, hp = 30, hpMax = 100 }")
        self.assertEqual(self.seen(game), "30")
        game.run("BARS[40] = mob")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.run("BARS[40] = nil")
        self.assertEqual(self.seen(game), "")

    def test_titles_under_the_names(self):
        game = self.game()
        game.run("titles = true; Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")

    def test_the_same_name_on_another_level_is_another_monster(self):
        game = self.game()
        game.run("Hover(mob); BARS[1] = { name = 'Bear', level = 21, hp = 1, hpMax = 2 }")
        self.assertEqual(self.seen(game, 1), "50")

    def test_colors_from_green_to_red(self):
        game = self.game(settings={"BLOODBARSCOLORFADE": True, "MODIFYBLOODBARS": False})
        color = "table.concat({ pbInfoBloodBarText40:GetColor() }, ' ')"
        self.assertEqual(self.seen(game), "100%")
        full = game.eval(color)
        game.g.mob.hp = 1000
        self.assertEqual(self.seen(game), "5%")
        low = game.eval(color)
        r, g, b = (float(part) for part in full.split())
        self.assertTrue(g > 0.9 and r < 0.2, full)
        r, g, b = (float(part) for part in low.split())
        self.assertTrue(r > 0.9 and g < 0.2, low)

    def test_the_colors_can_be_switched_on_and_off_alone(self):
        game = self.game(hp=1000)
        game.run("mob.hp = 20000; Hover(mob); mob.hp = 1000")
        self.assertEqual(self.seen(game), "1000 / 20000")
        self.assertEqual(game.eval("table.concat({ pbInfoBloodBarText40:GetColor() }, ' ')"), "1 1 1")
        game.tick("target", "Overhead numbers fade green to red")
        self.assertEqual(self.seen(game), "1000 / 20000")
        self.assertNotEqual(game.eval("table.concat({ pbInfoBloodBarText40:GetColor() }, ' ')"), "1 1 1")
        game.tick("target", "Overhead numbers fade green to red")
        self.seen(game)
        self.assertEqual(game.eval("table.concat({ pbInfoBloodBarText40:GetColor() }, ' ')"), "1 1 1")

    def test_switched_off_the_games_number_is_back(self):
        game = self.game()
        game.run("Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.tick("target", "HP numbers on overhead health bars")
        self.assertEqual(self.seen(game), "100")
        game.tick("target", "HP numbers on overhead health bars")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.tick("tooltips", "Enable pbInfo tooltips & features")
        self.assertEqual(self.seen(game), "100")

    def test_a_number_the_game_hides_stays_hidden(self):
        game = self.game()
        game.run("OBloodBar40BarValue:Hide()")  # an option of the game
        self.assertEqual(self.seen(game), "")
        game.run("Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.tick("target", "HP numbers on overhead health bars")
        self.assertEqual(self.seen(game), "")

    def test_reload_ui(self):
        game = self.game()
        game.run("Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")
        game.reload()
        self.assertEqual(self.seen(game), "100")
        game.run("Hover(mob)")
        self.assertEqual(self.seen(game), "20000 / 20000")

    def test_nothing_is_written_while_nothing_changes(self):
        game = self.game()
        game.run("Hover(mob)")
        self.seen(game)
        game.run("""written = 0
          local set = pbInfoBloodBarText40.SetText
          function pbInfoBloodBarText40:SetText(text) written = written + 1; set(self, text) end""")
        game.seconds(3)
        self.assertEqual(game.g.written, 0)
        game.g.mob.hp = 10
        game.seconds(0.4)
        self.assertEqual(game.g.written, 1)


if __name__ == "__main__":
    unittest.main()
