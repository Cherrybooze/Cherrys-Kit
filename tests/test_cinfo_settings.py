"""Cherry's Info: its settings window (/cinfo), the older one of pbInfo (/pbic), and what they save."""
import unittest

from cinfo_client import Game

TABS = ("quests", "tooltips", "target", "chat")


class NewWindowTests(unittest.TestCase):
    def rows(self, game, tab):
        """(number, kind, what the row shows) of every row on a tab."""
        game.g.CherrysQuests.Options.OpenTab(tab)
        out = []
        for i in range(1, 21):
            if game.eval(f"CQ_OptRow{i}:IsVisible()"):
                kind = next(part for part in ("Check", "Plus", "Choice") if game.eval(f"CQ_OptRow{i}{part}:IsVisible()"))
                out.append((i, kind))
        return out

    def shows(self, game, i, kind):
        if kind == "Check":
            return game.eval(f"CQ_OptRow{i}Check:IsChecked()")
        return game.eval(f"CQ_OptRow{i}{'Value' if kind == 'Plus' else 'Choice'}:GetText()")

    def test_every_tick_box_goes_off_and_on(self):
        for tab in TABS:
            game = Game()
            for i, kind in self.rows(game, tab):
                if kind == "Check":
                    label = game.eval(f"CQ_OptRow{i}Label:GetText()")
                    with self.subTest(tab=tab, option=label):
                        before = self.shows(game, i, kind)
                        game.click(f"CQ_OptRow{i}Check")
                        self.assertEqual(self.shows(game, i, kind), not before)
                        game.seconds(0.3)
                        game.click(f"CQ_OptRow{i}Check")
                        self.assertEqual(self.shows(game, i, kind), before)
                        game.seconds(0.3)

    def test_every_number_stops_at_its_ends_and_every_choice_comes_round(self):
        for tab in TABS:
            game = Game()
            for i, kind in self.rows(game, tab):
                label = game.eval(f"CQ_OptRow{i}Label:GetText()")
                if kind == "Plus":
                    with self.subTest(tab=tab, option=label):
                        seen = []
                        for button in ("Minus", "Plus"):
                            for _ in range(60):
                                game.click(f"CQ_OptRow{i}{button}")
                            seen.append(self.shows(game, i, kind))
                            game.click(f"CQ_OptRow{i}{button}")
                            self.assertEqual(self.shows(game, i, kind), seen[-1])
                        self.assertNotEqual(*seen)
                elif kind == "Choice" and game.eval(f"CherrysQuests.Options.CurrentList()[{i}].kind") == "choice":
                    with self.subTest(tab=tab, option=label):
                        first, seen = self.shows(game, i, kind), []
                        for _ in range(30):
                            game.click(f"CQ_OptRow{i}Choice")
                            seen.append(self.shows(game, i, kind))
                            if seen[-1] == first:
                                break
                        self.assertEqual(seen[-1], first)
                        self.assertEqual(len(set(seen)), len(seen), "each choice once")

    def test_the_settings_are_there_after_the_next_start(self):
        game = Game()
        game.tick("tooltips", "Show unit race in tooltips")
        game.tick("quests", "Progress bar under each quest")
        game.tick("tooltips", "Show Item IDs in tooltips")
        saved = {name: game.g[name] for name in ("pbInfoSettings", "CherrysQuests_DB", "TooltipIds_Settings")
                 if game.g.saved[name]}
        self.assertEqual(len(saved), 3)
        game.reload()
        self.assertFalse(game.eval("pbInfoSettings.TOOLTIPSHOWRACE"))
        self.assertFalse(game.eval("TooltipIds_Settings.Options[2]"))
        i = game.option("quests", "Progress bar under each quest")
        self.assertFalse(self.shows(game, i, "Check"))

    def test_the_outline_that_never_showed_becomes_none(self):
        # up to 1.0.4 "Outline" gave the game a word it doesn't know, so no outline was drawn
        game = Game(saved={"CherrysQuests_DB": {"settings": {"outline": "OUTLINE"}}})
        i = game.option("quests", "Font outline")
        self.assertEqual(self.shows(game, i, "Choice"), "None")
        self.assertEqual(game.eval("CherrysQuests_DB.settings.outline"), "NONE")
        words = []
        for _ in range(3):
            game.click(f"CQ_OptRow{i}Choice")
            words.append(game.eval("CherrysQuests_DB.settings.outline"))
        self.assertEqual(words, ["NORMAL", "THICK", "NONE"], "the three words that the game's SetFont knows")


class OldWindowTests(unittest.TestCase):
    TABS = ("General", "Tooltip", "Tooltip2", "QuestTracker", "QuestTracker2", "ChatLog", "ChatFrame", "CastingBar")

    def boxes(self, game):
        """The tick boxes on the screen."""
        return sorted(game.eval("""(function() local out = {}
          for name, frame in pairs(_G) do
            if type(frame) == "table" and rawget(frame, "ticks") and string.find(name, "^pbInfoConfig_") and frame:IsVisible(true) then
              out[#out + 1] = name
            end
          end
          return table.concat(out, " ") end)()""").split())

    def switches(self, game):
        return {key: value for key, value in game.g.pbInfoSettings.items() if isinstance(value, bool)}

    def test_every_box_shows_and_changes_its_own_setting(self):
        game = Game(settings={"SHOWMANA": False})
        game.command("/pbic")
        changed = set()
        for tab in self.TABS:
            game.click("pbInfoConfig_Tab" + tab)
            for box in self.boxes(game):
                with self.subTest(box):
                    before, ticked = self.switches(game), game.eval(box + ":IsChecked()")
                    game.click(box)
                    game.click("pbInfoConfig_SaveButton")
                    after = self.switches(game)
                    (key,) = [key for key in before if before[key] != after[key]]
                    self.assertEqual(before[key], ticked)
                    self.assertNotIn(key, changed)
                    changed.add(key)
                    game.click(box)
                    game.click("pbInfoConfig_SaveButton")
                    self.assertEqual(self.switches(game), before)
        self.assertEqual(len(changed), 38)

    def test_boxes_without_a_usable_number_change_nothing(self):
        game = Game(settings={"GameTooltipAlpha": 0.7, "ChatLogMaxLinesPerChat": 50})
        for alpha, lines in (("", ""), ("x", "-"), ("-5", "0"), ("101", "-3")):
            with self.subTest(alpha=alpha, lines=lines):
                game.command("/pbic")
                game.g.pbInfoConfig_SettingGameTooltipAlpha.SetText(game.g.pbInfoConfig_SettingGameTooltipAlpha, alpha)
                game.g.pbInfoConfig_SettingChatLogMaxLinesPerChat.SetText(game.g.pbInfoConfig_SettingChatLogMaxLinesPerChat, lines)
                game.click("pbInfoConfig_SaveButton")
                self.assertAlmostEqual(game.eval("pbInfoSettings.GameTooltipAlpha"), 0.7)
                self.assertEqual(game.eval("pbInfoSettings.ChatLogMaxLinesPerChat"), 50)
        game.g.pbInfoConfig_SettingGameTooltipAlpha.SetText(game.g.pbInfoConfig_SettingGameTooltipAlpha, "40")
        game.g.pbInfoConfig_SettingChatLogMaxLinesPerChat.SetText(game.g.pbInfoConfig_SettingChatLogMaxLinesPerChat, "12.6")
        game.click("pbInfoConfig_SaveButton")
        self.assertAlmostEqual(game.eval("pbInfoSettings.GameTooltipAlpha"), 0.6)
        self.assertEqual(game.eval("pbInfoSettings.ChatLogMaxLinesPerChat"), 12)

    def test_a_slider_saves_a_round_number(self):
        game = Game()
        game.command("/pbic")
        game.run("pbInfoConfig_SettingBloodBarsDelay:SetValue(0.30000001192093)")  # the game counts in single precision
        game.click("pbInfoConfig_SaveButton")
        self.assertEqual(game.eval("pbInfoSettings.BloodBarsDelay"), 0.3)

    def test_saving_twice_gives_the_same(self):
        game = Game()
        game.command("/pbic")
        same = """(function()
          local out = {}
          for k, v in pairs(pbInfoSettings) do out[#out + 1] = k .. '=' .. (type(v) == 'table' and #v or tostring(v)) end
          table.sort(out)
          return table.concat(out, ' ')
        end)()"""
        before = game.eval(same)
        game.click("pbInfoConfig_SaveButton")
        self.assertEqual(game.eval(same), before)
        game.click("pbInfoConfig_SaveButton")
        self.assertEqual(game.eval(same), before)

    def test_reset_gives_the_defaults_and_leaves_them_alone(self):
        game = Game(settings={"SHOWMANA": False, "TIMESTAMP": True, "CLOCKTIMESTAMPS": True})
        game.command("/pbic")
        game.click("pbInfoConfig_ResetButton")
        self.assertTrue(game.eval("pbInfoSettings.SHOWMANA"))
        self.assertFalse(game.eval("pbInfoSettings.TIMESTAMP"))
        self.assertTrue(game.eval("pbInfoSettings.CLOCKTIMESTAMPS"))
        # a changed setting is not a changed default
        game.run("pbInfoSettings.QuestTrackerFontSizes[1] = 9; pbInfoSettings.GameTooltipPosition[1] = 7")
        game.run("pbInfoSettings.QuestTrackerColors[1] = { 1, 1, 1 }")
        self.assertEqual(game.eval("pbInfo.DefaultSettings.QuestTrackerFontSizes[1]"), 14)
        self.assertEqual(game.eval("pbInfo.DefaultSettings.GameTooltipPosition[1]"), 400)
        self.assertAlmostEqual(game.eval("pbInfo.DefaultSettings.QuestTrackerColors[1][1]"), 0.8)

    def test_old_settings_get_what_is_new_and_keep_what_was_set(self):
        game = Game(settings={"CHATLOG": False, "BloodBarsDelay": 0.7, "QuestTrackerFontSizes": {1: 10, 2: 9, 3: 8}})
        self.assertFalse(game.eval("pbInfoSettings.CHATLOG"))
        self.assertAlmostEqual(game.eval("pbInfoSettings.BloodBarsDelay"), 0.7)
        self.assertEqual(game.eval("table.concat(pbInfoSettings.QuestTrackerFontSizes, ' ')"), "10 9 8")
        self.assertTrue(game.eval("pbInfoSettings.MODIFYTOOLTIP"))
        self.assertEqual(game.eval("pbInfoSettings.ThousandsSeparatorFormat"), ".")

    def test_the_older_quest_tracker_can_be_switched_on(self):
        game = Game(settings={"QUESTTRACKER": False})
        game.run('QUESTS = { { name = "Bears", level = 20, lines = { "Bears killed: 3 / 10" } } }; TRACKED = { 1 }')
        self.assertFalse(game.eval("pbInfoQuestTracker:IsVisible()"))
        game.command("/pbic")
        game.click("pbInfoConfig_TabQuestTracker")
        game.click("pbInfoConfig_SettingQuestTracker")
        game.click("pbInfoConfig_SaveButton")
        game.seconds(1)
        self.assertFalse(game.eval("pbInfoQuestTracker:IsVisible()"), "the new one takes its place")
        game.tick("quests", "Replace the game's tracker")
        game.click("pbInfoConfig_SaveButton")
        game.seconds(1)
        self.assertTrue(game.eval("pbInfoQuestTracker:IsVisible()"))
        game.click("pbInfoConfig_SettingQuestTracker")
        game.click("pbInfoConfig_SaveButton")
        self.assertFalse(game.eval("pbInfoQuestTracker:IsVisible()"))


class RepairTests(unittest.TestCase):
    def test_a_store_repairs_everything_when_wanted(self):
        game = Game()
        game.g.SendEvent("STORE_OPEN")
        self.assertEqual(game.g.repairs, 1)
        game.tick("target", "Auto-repair when opening a store")
        game.g.SendEvent("STORE_OPEN")
        self.assertEqual(game.g.repairs, 1)


if __name__ == "__main__":
    unittest.main()
