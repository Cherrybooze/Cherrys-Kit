"""Cherry's Info: the display of all buffs, NPC tracking, the extra macro icons and the two quest trackers."""
import re
import unittest

from cinfo_client import Game


def plain(text):
    return re.sub(r"\|c[0-9A-Fa-f]{8}|\|r", "", text)


class BuffTests(unittest.TestCase):
    EFFECTS = """
      EFFECTS = {
        { name = "Might", id = 501, time = 600 },
        { name = "Curse", id = 502, bad = true, time = 30 },
        { name = "Secret", id = 503, hidden = true },
        { name = "Haste", id = 504, stacks = 3 },
        { name = "Shield", id = 505, time = 5 },
      }
      SendEvent("UNIT_BUFF_CHANGED", "player")"""

    def game(self, **settings):
        game = Game(saved={"CherrysQuests_DB": {"settings": {"allBuffs": True, **settings}}})
        game.run(self.EFFECTS)
        game.seconds(0.3)
        return game

    def icons(self, game):
        return [game.eval(f"CherrysQuests.AllBuffs.entries[{i}].name") for i in range(1, 97)
                if game.eval(f"CInfoBuff{i}:IsVisible()")]

    def test_every_effect_has_an_icon(self):
        game = self.game()
        self.assertEqual(self.icons(game), ["Might", "Haste", "Shield", "Curse"])
        self.assertEqual([game.eval(f"CInfoBuff{i}Time:GetText()") for i in range(1, 5)], ["10m", "", "5", "30"])
        self.assertEqual([game.eval(f"CInfoBuff{i}Count:GetText()") for i in range(1, 5)], ["", "3", "", ""])
        self.assertFalse(game.eval("PlayerBuffFrame:IsVisible()"))
        game.tick("target", "Include hidden effects")
        game.seconds(0.3)
        self.assertEqual(self.icons(game), ["Might", "Haste", "Shield", "Curse", "Secret"])
        game.tick("target", "Show all client buffs and debuffs")
        self.assertFalse(game.eval("CInfoBuffs:IsVisible()"))
        self.assertTrue(game.eval("PlayerBuffFrame:IsVisible()"))

    def test_a_right_click_cancels_the_buff_that_the_icon_shows(self):
        game = self.game()
        # Might ends; its icon is still there for a moment and all others have moved up in the game's list
        game.run("table.remove(EFFECTS, 1)")
        game.click("CInfoBuff2", "RBUTTON")  # Haste
        self.assertEqual([e.name for e in game.g.EFFECTS.values()], ["Curse", "Secret", "Shield"])
        game.click("CInfoBuff1", "RBUTTON")  # over already: nothing else is cancelled in its place
        self.assertEqual([e.name for e in game.g.EFFECTS.values()], ["Curse", "Secret", "Shield"])
        game.seconds(0.3)
        self.assertEqual(self.icons(game), ["Shield", "Curse"])

    def test_harmful_and_hidden_effects_cannot_be_cancelled(self):
        game = self.game(allBuffsHidden=True)
        for i in (4, 5):
            game.click(f"CInfoBuff{i}", "RBUTTON")
        self.assertEqual(game.eval("#EFFECTS"), 5)
        game.click("CInfoBuff1", "LBUTTON")
        self.assertEqual(game.eval("#EFFECTS"), 5)

    def hover(self, game, i):
        game.run(f'runScript(CInfoBuff{i}, "OnEnter")')

    def test_the_tooltip_follows_the_effects(self):
        game = self.game()
        self.hover(game, 3)
        self.assertTrue(game.tooltip.startswith("Shield\n"))
        game.seconds(5.5)  # Shield is over: its place is Curse's now
        self.assertTrue(game.tooltip.startswith("Curse\n"), game.tooltip)
        self.assertIn("Shift+drag", game.tooltip)
        self.assertNotIn("Right-click", game.tooltip)
        game.run('EFFECTS = {}; SendEvent("UNIT_BUFF_CHANGED", "player")')
        game.seconds(0.3)
        self.assertEqual(game.tooltip, "")

    def test_the_tooltip_belongs_to_the_effect_on_the_icon(self):
        game = self.game()
        game.run("table.remove(EFFECTS, 1)")
        self.hover(game, 2)
        self.assertTrue(game.tooltip.startswith("Haste\n"), game.tooltip)
        self.hover(game, 1)  # over, and the icon goes in a moment
        self.assertEqual(game.tooltip, "")
        game.seconds(0.3)
        self.assertTrue(game.tooltip.startswith("Haste\n"), "the icon under the mouse shows another one now")

    def test_many_events_in_a_fight_are_one_read(self):
        game = self.game()
        game.run("""reads = 0
          local read = CherrysQuests.AllBuffs.Read
          function CherrysQuests.AllBuffs.Read() reads = reads + 1; read() end""")
        for _ in range(50):  # one second with an event in every frame
            game.run('SendEvent("UNIT_BUFF_CHANGED", "player")')
            game.pictures()
        self.assertGreaterEqual(game.g.reads, 7, "events that go on must not put it off")
        self.assertLessEqual(game.g.reads, 11)

    def test_reload_ui(self):
        game = self.game()
        game.reload()
        game.seconds(0.3)
        self.assertEqual(self.icons(game), ["Might", "Haste", "Shield", "Curse"])


class NpcTests(unittest.TestCase):
    NPCS = """NPCS = {
      { 110001, "Forest Guardian Elite", 1, 0.1, 0.2 }, { 110002, "Guardian", 1, 0.3, 0.4 },
      { 110003, "Old Guardian", 2, 0.5, 0.6 }, { 110004, "Guardian of the Forest", 2, 0.7, 0.8 },
      { 110005, "Anna", 3, 0.1, 0.1 } }"""

    def game(self, **settings):
        return Game(saved={"CherrysQuests_DB": {"settings": {**settings}}}, setup=self.NPCS)

    def trace(self, game):
        return {slot: target.id for slot, target in game.g.TRACE.items()}

    def test_a_typed_name(self):
        for typed, found in (("Guardian", 110002), ("guardian", 110002), ("old guardian", 110003),
                             ("GUARDIAN OF THE FOREST", 110004), ("Forest Guard", 110001)):
            with self.subTest(typed):
                game = self.game(slot=2)
                game.command("/cq track " + typed)
                self.assertEqual(self.trace(game), {2: found})
        game = self.game(slot=2)
        game.command("/cq track Nobody")
        self.assertEqual(self.trace(game), {})
        self.assertIn("no NPC named exactly", game.chat[-1])

    def test_a_place_above_the_games_five(self):
        game = self.game(slot=8)
        game.command("/cq track Anna")
        self.assertEqual(self.trace(game), {8: 110005})
        self.assertEqual(game.g.traceMax, 8)
        color = game.g.TRACE[8]
        for part in (color.r, color.g, color.b):
            self.assertTrue(0 <= part <= 1, "the game wants 0 to 1")

    def test_the_games_own_quick_track(self):
        game = self.game(slot=0)
        game.command("/cq track Anna")
        self.assertEqual(game.g.quick, 110005)

    def test_ctrl_click_goes_through_the_npcs_of_a_quest(self):
        game = self.game(slot=1)
        game.run("""QUESTS = { { name = "Letters", level = 20, lines = { "Speak to [Anna]" },
              summary = "Bring it to |cff00ff00Old Guardian|r or [Guardian].", turnIn = 110004 } }
          TRACKED = { 1 }
          SendEvent("RESET_QUESTTRACK")""")
        game.seconds(1)
        game.run("mods.ctrl = true")
        order = []
        for _ in range(5):
            game.click("CQ_Row1")
            order.append(game.g.TRACE[1].id)
        self.assertEqual(order, [110005, 110003, 110002, 110004, 110005])
        game.click("CQ_Row1", "RBUTTON")
        self.assertEqual(game.g.TRACE[1].id, 110004)
        self.assertEqual(plain(game.eval("CQ_Row1Npc:GetText()")), "> Guardian of the Forest")


class MacroIconTests(unittest.TestCase):
    EXTRA = 1000001  # the first icon of the first extra category

    def game(self, **options):
        return Game(**options)

    def pictures(self, game):
        return [game.eval(f"CEMI_MacroPopupIconButton{i}.path") for i in range(1, 46)
                if game.eval(f"CEMI_MacroPopupIconButton{i}:IsVisible()")]

    def test_the_games_own_icons_start_at_0(self):
        game = self.game()
        game.run("CEMI_MacroFrame:Show(); CEMI_MacroPopupFrame:Show(); CEMI_MacroPopupIconFrame:Show()")
        self.assertEqual(self.pictures(game)[:3], ["interface/icons/stock0", "interface/icons/stock1", "interface/icons/stock2"])
        self.assertEqual(game.eval("CherrysEMI.Count(1)"), 200)
        self.assertEqual(game.eval("CherrysEMI.IconNumber(1, 200)"), 199, "the last one has a picture, too")
        # saving takes the ticked one
        game.click("CEMI_MacroPopupIconButton1")
        game.click("CEMI_MacroPopupIconFrameOkayButton" if game.g.CEMI_MacroPopupIconFrameOkayButton else self.okay(game))
        game.run("CherrysEMI.SaveMacro()")
        self.assertEqual(game.eval("MACROS[1].icon"), 0)

    def okay(self, game):
        for name in game.eval("""(function() local out = {}
              for name, frame in pairs(_G) do
                if type(name) == 'string' and string.find(name, '^CEMI_') and type(frame) == 'table' and rawget(frame, 'OnClick') then
                  out[#out + 1] = name
                end
              end
              return table.concat(out, ' ') end)()""").split():
            if "Okay" in name or "OK" in name:
                return name
        raise AssertionError("no okay button")

    def test_a_macro_with_an_extra_icon_has_it_on_the_bar(self):
        game = self.game(setup=f'MACROS = {{ [3] = {{ name = "Mend", icon = {self.EXTRA}, text = "/cast Mend" }} }}; ACTIONS = {{ [7] = 3 }}')
        game.seconds(1)
        picture = game.eval("(GetActionInfo(7))")
        self.assertEqual(picture, game.eval(f"GetMacroIconInfo({self.EXTRA})"))
        self.assertNotIn("default", picture.lower())

    def test_macros_that_the_game_loads_late(self):
        game = self.game(setup='ACTIONS = { 1, [7] = 3 }; MACROS = { { name = "No picture", icon = STOCK_ICONS, text = "" } }')
        self.assertIn("default", game.eval("string.lower((GetActionInfo(1)))"))  # looks for the pictures the first time
        game.seconds(1)
        game.run(f'MACROS[3] = {{ name = "Mend", icon = {self.EXTRA}, text = "/cast Mend" }}')  # comes without an event
        for _ in range(8):
            game.seconds(1)
            game.run("GetActionInfo(7)")
        self.assertNotIn("default", game.eval("string.lower((GetActionInfo(7)))"))

    def loaded(self, game):
        return game.eval("""(function() local n = 0
          for _, c in ipairs(CherrysEMI.categories) do if c.code and rawget(c, 'paths') then n = n + 1 end end
          return n end)()""")

    def test_the_icon_lists_go_when_nobody_needs_them(self):
        game = self.game(setup=f'MACROS = {{ {{ name = "Mend", icon = {self.EXTRA}, text = "" }} }}; ACTIONS = {{ 1 }}')
        self.assertEqual(self.loaded(game), 0, "nothing at the start")
        game.run("GetActionInfo(1)")
        self.assertEqual(self.loaded(game), 0, "the bar keeps only the picture")
        game.run("CherrysEMI.Toggle(); CEMI_MacroPopupFrame:Show(); CEMI_MacroPopupIconFrame:Show(); CherrysEMI.StepCategory(1)")
        self.assertGreater(self.loaded(game), 0)
        game.run("CherrysEMI.Toggle()")
        game.seconds(0.1)
        self.assertEqual(self.loaded(game), 0)

    def test_a_question_keeps_its_macro(self):
        game = self.game()
        game.run("""MACROS = { { name = "50% heal", icon = 1, text = "a" }, { name = "Second", icon = 2, text = "b" } }
          CherrysEMI.Toggle()
          CherrysEMI.AskReset()""")
        self.assertIn("1: 50% heal", game.eval("popups[1].text"))
        game.click("CEMI_MacroButton2")  # another one is selected before the answer
        game.g.Answer(True)
        self.assertEqual({i: m.name for i, m in game.g.MACROS.items()}, {2: "Second"})
        game.run("CherrysEMI.AskReset()")
        game.g.Answer(False)
        self.assertEqual({i: m.name for i, m in game.g.MACROS.items()}, {2: "Second"})

    def test_reload_ui_runs_the_new_files_and_wraps_once(self):
        game = self.game(setup=f'MACROS = {{ {{ name = "Mend", icon = {self.EXTRA}, text = "" }} }}; ACTIONS = {{ 1 }}')
        game.run("real, first = CherrysEMI_Hooks.GetActionInfo.original, GetActionInfo")
        for _ in range(3):
            game.reload()
            self.assertTrue(game.eval("CherrysEMI_Hooks.GetActionInfo.original == real"), "never a wrapper of its own")
            self.assertFalse(game.eval("GetActionInfo == first"))
            self.assertNotIn("default", game.eval("string.lower((GetActionInfo(1)))"))
        game.tick("chat", "Extended Macro Icons (10,500+ icons)")
        game.reload()
        self.assertTrue(game.eval("GetActionInfo == real"))
        self.assertIn("default", game.eval("string.lower((GetActionInfo(1)))"))


class TrackerTests(unittest.TestCase):
    QUESTS = """QUESTS = { { name = "Bears", level = 20, daily = true, lines = { "Bears killed: 3 / 10" } },
                           { name = "Wolves", level = 21, lines = { "Wolves killed: 10 / 10" } } }
                TRACKED = { 1, 2 }"""

    def test_the_head_explains_the_daily_count(self):
        game = Game(setup=self.QUESTS)
        game.seconds(1)
        self.assertIn("Daily 7/10", plain(game.eval("CQ_HeadTitle:GetText()")))
        game.run('runScript(CQ_Head, "OnEnter")')
        self.assertIn("Daily: how many daily quests you can still do today", game.tooltip)

    def drawn(self, game, *labels):
        return [game.eval(f"CQ_{label}.drawn") for label in labels]

    def test_a_new_font_size_shows_at_once(self):
        game = Game(setup=self.QUESTS)
        game.seconds(1)
        labels = ("HeadTitle", "Row1Title", "Row2Title", "Row1Text", "Row2Text")
        self.assertEqual(self.drawn(game, *labels), [13, 13, 13, 11, 11])
        options = game.g.CherrysQuests.Options
        options.Click(game.option("quests", "Quest name size"), "plus")
        options.Click(game.option("quests", "Objective size"), "minus")
        self.assertEqual(self.drawn(game, *labels), [14, 14, 14, 10, 10])

    def test_a_quest_taken_later_has_the_chosen_size_too(self):
        game = Game(saved={"CherrysQuests_DB": {"settings": {"titleSize": 20, "textSize": 15}}}, setup=self.QUESTS + "; TRACKED = { 1 }")
        game.seconds(1)
        game.run("TRACKED = { 1, 2 }; SendEvent('RESET_QUESTTRACK')")
        game.seconds(1)
        self.assertEqual(self.drawn(game, "Row1Title", "Row2Title", "Row2Text"), [20, 20, 15])

    def test_the_older_tracker(self):
        game = Game(settings={"QUESTTRACKER": True}, saved={"CherrysQuests_DB": {"settings": {"shown": False}}}, setup=self.QUESTS)
        game.seconds(2)
        self.assertTrue(game.eval("pbInfoQuestTracker:IsVisible()"))
        for i in range(1, 21):
            with self.subTest(row=i):  # a row without a quest is nothing to click
                if game.g[f"pbInfoQuestTrackerQuest{i}"]:
                    for key in ("LBUTTON", "RBUTTON"):
                        for click in ("OnClick", "OnMouseUp", "OnEnter", "OnLeave"):
                            game.run(f'runScript(pbInfoQuestTrackerQuest{i}, "{click}", "{key}")')

    OLDER = {"settings": {"QUESTTRACKER": True}, "saved": {"CherrysQuests_DB": {"settings": {"shown": False}}}}

    def test_the_older_tracker_names_the_quests_group(self):
        game = Game(**self.OLDER, setup="""TRACKED = { 1, 2, 3 }
          QUESTS = { { name = "Bears Paw", level = 3, group = 7 }, { name = "Bears", kind = "Raid", level = 2, group = 8 },
                     { name = "50% off (daily)", level = 1, group = 9 } }""")
        for row, (name, group) in enumerate([("Bears Paw", 7), ("Bears", 8), ("50% off (daily)", 9)], 1):
            game.run(f'runScript(pbInfoQuestTrackerQuest{row}, "OnEnter")')
            self.assertEqual(game.tooltip.split("\n")[:2], [name, f"Group {group}"])

    def test_the_older_tracker_shows_where_to_hand_a_quest_in(self):
        game = Game(**self.OLDER, setup="""TRACKED = { 1, 2 }; NPCS = { { 110003, "Old Guardian", 2, 0.5, 0.25 } }
          QUESTS = { { name = "Bears", level = 2, turnIn = 110003 }, { name = "Wolves", level = 1 } }""")
        game.run("mods.ctrl = true; WorldMapViewFrame:SetSize(800, 600)")
        game.click("pbInfoQuestTrackerQuest2")  # the game names no NPC for this one
        self.assertFalse(game.eval("WorldMapFrame:IsVisible()"))
        game.click("pbInfoQuestTrackerQuest1")
        self.assertTrue(game.eval("WorldMapFrame:IsVisible() and pbInfoQuestTracker_Worldmap:IsVisible()"))
        self.assertEqual(game.g.mapShown, 2)
        self.assertEqual(list(game.eval("pbInfoQuestTracker_Worldmap.anchors[1]").values()),
                         ["BOTTOMLEFT", "TOPLEFT", "WorldMapViewFrame", 396, 150])

    def test_the_older_tracker_reads_nothing_while_it_is_off(self):
        game = Game(settings={"QUESTTRACKER": False}, setup=self.QUESTS)
        game.run("""read = 0
          local request = GetQuestRequest
          function GetQuestRequest(...) read = read + 1; return request(...) end
          function CherrysQuests.ReadTracked() return {} end
          arg1 = "Bears killed: 4 / 10"; SendEvent("CHAT_MSG_SYSTEM", arg1)""")
        self.assertEqual(game.g.read, 0)


if __name__ == "__main__":
    unittest.main()
