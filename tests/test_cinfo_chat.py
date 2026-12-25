"""Cherry's Info in chat: the history of whisper windows, timestamps, the clock tooltip and the players it remembers."""
import unittest

from cinfo_client import Game


class WhisperHistoryTests(unittest.TestCase):
    def game(self, settings=None, **options):
        game = Game(settings=settings, **options)
        self.w = game.g
        return game

    def test_a_closed_window_opens_with_everything_in_the_order_it_was_said(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "hi")
        self.w.WhisperFrom("Bert", "are you there?")
        self.assertEqual(self.w.WindowText("Bert"), "", "the window isn't open yet")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\nhi\nBert:\nare you there?")
        self.w.WhisperTo("Bert", "yes")
        self.w.WhisperFrom("Bert", "good")
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\nhi\nBert:\nare you there?\nAria:\nyes\nBert:\ngood")

    def test_a_window_closed_and_opened_again_shows_each_line_once(self):
        game = self.game()
        self.w.WhisperTo("Bert", "one")  # opens the window
        game.seconds(0.4)
        self.w.WhisperFrom("Bert", "two")
        self.w.CloseWindow("Bert")
        self.w.WhisperFrom("Bert", "three")  # a new window for the same player
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Aria:\none\nBert:\ntwo\nBert:\nthree")

    def test_a_window_made_small_and_large_again_shows_each_line_once(self):
        game = self.game()
        self.w.WhisperTo("Bert", "one")
        game.seconds(0.4)
        self.w.WhisperFrom("Bert", "two")
        for text in ("three", "four"):
            self.w.MinimizeWindow("Bert")  # it keeps what it shows
            self.w.WhisperFrom("Bert", text)
            self.w.OpenWindow("Bert")
            game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Aria:\none\nBert:\ntwo\nBert:\nthree\nBert:\nfour")

    def test_a_whisper_nobody_opened_is_there_the_next_time(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "one")
        game.seconds(20)  # the small window faded out
        self.w.WhisperFrom("Cleo", "hello")  # and Cleo gets its place
        self.w.OpenWindow("Cleo")
        self.w.WhisperFrom("Bert", "two")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Cleo"), "Cleo:\nhello")
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo")

    def test_the_same_words_twice_are_two_lines(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "hey")
        self.w.WhisperFrom("Bert", "hey")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\nhey\nBert:\nhey")

    def test_a_changed_setting_keeps_the_history(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "hi")
        game.tick("tooltips", "Show unit race in tooltips")
        game.command("/pbic")  # the settings window of the old addon
        game.click("pbInfoConfig_TabTooltip")
        game.click("pbInfoConfig_SettingShowMana")
        game.click("pbInfoConfig_SaveButton")
        self.assertFalse(game.eval("pbInfoSettings.TOOLTIPSHOWRACE or pbInfoSettings.SHOWMANA"))
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\nhi")

    def test_whispers_while_the_windows_are_switched_off_are_kept_too(self):
        game = self.game()
        self.w.MSN.on = False
        self.w.WhisperFrom("Bert", "before")
        self.w.WhisperFrom("Bert", "before")
        self.w.WhisperTo("Bert", "me too")
        self.w.MSN.on = True
        self.w.WhisperFrom("Bert", "after")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\nbefore\nBert:\nbefore\nAria:\nme too\nBert:\nafter")

    def test_lines_that_arrive_while_a_window_opens_are_shown_once(self):
        game = self.game()
        self.w.WhisperTo("Cleo", "hello Cleo")
        game.seconds(0.4)
        self.w.WhisperFrom("Bert", "one")
        self.w.OpenWindow("Bert")
        self.w.WhisperFrom("Bert", "two")  # its history comes 0.2 s after it opened
        self.w.WhisperFrom("Cleo", "hello")  # this window was open before
        self.assertEqual(self.w.WindowText("Cleo"), "Aria:\nhello Cleo\nCleo:\nhello")
        self.w.WhisperTo("Dora", "hi Dora")
        self.w.WhisperFrom("Dora", "hi")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo")
        self.assertEqual(self.w.WindowText("Cleo"), "Aria:\nhello Cleo\nCleo:\nhello")
        self.assertEqual(self.w.WindowText("Dora"), "Aria:\nhi Dora\nDora:\nhi")

    def test_a_window_closed_at_once_is_forgotten(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "one")
        self.w.OpenWindow("Bert")
        self.assertTrue(self.w.pbInfoChatLogTimer.visible)
        self.w.CloseWindow("Bert")
        game.seconds(0.5)
        self.assertFalse(self.w.pbInfoChatLogTimer.visible, "nothing left to wait for")
        self.w.WhisperFrom("Bert", "two")
        self.w.OpenWindow("Bert")
        game.seconds(0.5)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo")

    def test_a_client_that_can_not_clear_a_window(self):
        game = self.game(setup="Chat_ClearAllMsg = nil")
        self.w.WhisperFrom("Bert", "one")
        self.w.OpenWindow("Bert")
        self.w.WhisperFrom("Bert", "two")  # before its history came
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo")
        self.w.CloseWindow("Bert")
        self.w.WhisperFrom("Bert", "three")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo\nBert:\nthree")
        self.w.CloseWindow("Bert")
        self.w.WhisperFrom("Bert", "four")
        self.w.OpenWindow("Bert")
        self.w.CloseWindow("Bert")  # before its history came
        game.seconds(0.4)
        self.w.WhisperFrom("Bert", "five")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"), "Bert:\none\nBert:\ntwo\nBert:\nthree\nBert:\nfour\nBert:\nfive")

    def test_only_the_newest_lines_are_kept(self):
        game = self.game(settings={"ChatLogMaxLinesPerChat": 10})
        for i in range(30):
            self.w.WhisperFrom("Bert", f"line {i}")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        said = self.w.WindowText("Bert").split("\n")[1::2]
        self.assertEqual(said, [f"line {i}" for i in range(19, 30)])  # ten of before and the newest one
        # a setting that isn't a number counts as the default
        game.run('pbInfoSettings.ChatLogMaxLinesPerChat = ""')
        self.w.WhisperFrom("Bert", "still here")
        self.assertIn("still here", self.w.WindowText("Bert"))

    def test_switched_off_the_game_writes_its_own_lines(self):
        for setting in ("CHATLOG", "ENABLE"):
            with self.subTest(setting):
                game = self.game(settings={setting: False})
                self.w.WhisperFrom("Bert", "hi")
                self.w.OpenWindow("Bert")
                game.seconds(0.4)
                self.assertEqual(self.w.WindowText("Bert"), "Bert: hi", "as the game writes it")
                self.assertIsNone(game.eval('pbInfo.ChatLog.Data["Bert"]'))

    def test_the_time_stands_before_a_line_only_when_it_is_known(self):
        game = self.game(clock=(21, 7, 5))
        self.w.WhisperFrom("Bert", "hi")
        game.g.now = game.g.now + 60
        self.w.WhisperFrom("Bert", "hello?")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        self.assertEqual(self.w.WindowText("Bert"),
                         "[2026-12-25 21:07:05] bert:\nhi\n[2026-12-25 21:08:05] bert:\nhello?".replace("bert", "Bert"))

    def test_colors_tell_own_lines_and_history_apart(self):
        game = self.game()
        self.w.WhisperFrom("Bert", "old")
        self.w.WhisperFrom("Bert", "new")
        self.w.OpenWindow("Bert")
        game.seconds(0.4)
        colors = [line.color for line in self.w.WINDOWS[1].lines.values()]
        self.assertEqual(colors, ["0,221,255,170", "255,255,255,170", "0,221,255,255", "255,255,255,255"])
        game.run("WINDOWS[1].frame.info = { r = 1, g = 2, b = 3 }")
        self.w.WhisperTo("Bert", "mine")
        self.assertEqual([line.color for line in self.w.WINDOWS[1].lines.values()][-2:], ["221,255,0,255", "1,2,3,255"])

    def test_channel_windows_have_their_own_history(self):
        game = self.game()
        game.run('''
          for id, name in ipairs({ "trade", "raid" }) do
            WINDOWS[id].used, WINDOWS[id].type, WINDOWS[id].target, WINDOWS[id].channel = true, 5, "Channel", name
            WINDOWS[id].frame:Show()
          end
          CRF_TalkFrame_AddMessage(WINDOWS[1].frame, "Bert", "selling")
          CRF_TalkFrame_AddMessage(WINDOWS[2].frame, "Cleo", "ready?")
        ''')
        self.assertEqual(game.eval('pbInfo.ChatLog.Data.Channeltrade[1].text'), "selling")
        self.assertEqual(game.eval('#pbInfo.ChatLog.Data.Channelraid'), 1)

    def test_reload_ui_starts_over_and_keeps_working(self):
        game = self.game()
        self.w.WhisperTo("Bert", "one")
        for _ in range(2):  # the game closes its windows, too
            game.reload()
            self.assertEqual(self.w.WindowText("Bert"), "")
            self.w.WhisperFrom("Bert", "two")
            self.w.OpenWindow("Bert")
            game.seconds(0.4)
            self.w.WhisperTo("Bert", "three")
            self.assertEqual(self.w.WindowText("Bert"), "Bert:\ntwo\nAria:\nthree", "each line once, by one wrapper")


class ChatLineTests(unittest.TestCase):
    def lines(self, game, frame=1):
        return list(game.g.printed[frame].values())

    def test_timestamps_start_switched_off_once(self):
        # up to 1.0.4 the option was on and did nothing
        game = Game(settings={"TIMESTAMP": True}, clock=(21, 7, 5))
        self.assertFalse(game.eval("pbInfoSettings.TIMESTAMP"))
        game.g.Say("hello")
        self.assertEqual(self.lines(game)[-1], "hello")
        game.tick("chat", "Show timestamps in chat")
        game.g.Say("hello again")
        self.assertEqual(self.lines(game)[-1], "[|cffffffff21|r:|cffffffff07|r:|cffffffff05|r] hello again")
        for _ in range(2):  # the choice stays
            game.reload()
            self.assertTrue(game.eval("pbInfoSettings.TIMESTAMP"))

    def test_the_four_formats(self):
        for clock, stamps in {(0, 5, 9): ("00:05:09", "00:05", "12:05:09 am", "12:05 am"),
                              (12, 0, 0): ("12:00:00", "12:00", "12:00:00 pm", "12:00 pm"),
                              (23, 59, 7): ("23:59:07", "23:59", "11:59:07 pm", "11:59 pm")}.items():
            game = Game(settings={"TIMESTAMP": True, "CLOCKTIMESTAMPS": True}, clock=clock)
            for form, stamp in zip(("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"), stamps):
                with self.subTest(clock=clock, form=form):  # chosen within the same second
                    game.g.pbInfoSettings.TimeStampFormat = form
                    game.g.Say("hello")
                    self.assertEqual(self.lines(game)[-1].replace("|cffffffff", "").replace("|r", ""), f"[{stamp}] hello")

    def test_no_time_no_stamp(self):
        game = Game(settings={"TIMESTAMP": True, "CLOCKTIMESTAMPS": True})
        game.g.Say("hello")
        self.assertEqual(self.lines(game)[-1], "hello")
        game.set_clock((9, 0, 0))  # Chrome has started
        game.g.Say("hello")
        self.assertIn("hello", self.lines(game)[-1])
        self.assertIn("09", self.lines(game)[-1])

    def test_the_combat_log_has_none_unless_wanted(self):
        game = Game(settings={"TIMESTAMP": True, "CLOCKTIMESTAMPS": True}, clock=(9, 0, 0))
        game.g.Say("You hit Bear", 2)
        self.assertEqual(self.lines(game, 2)[-1], "You hit Bear")
        game.tick("chat", "No timestamps in combat log")
        game.g.Say("You hit Bear", 2)
        self.assertIn("] You hit Bear", self.lines(game, 2)[-1])

    def test_a_stamp_is_made_once_a_second(self):
        game = Game(settings={"TIMESTAMP": True, "CLOCKTIMESTAMPS": True}, clock=(9, 0, 0))
        game.run('''made = 0
          local date = pbDate
          pbDate = function(...) made = made + 1; return date(...) end''')
        for _ in range(50):
            game.g.Say("hello")
        self.assertEqual(game.g.made, 1)
        game.g.now = game.g.now + 1
        game.g.Say("hello")
        self.assertIn("01", self.lines(game)[-1])

    def test_disabled_every_line_passes_untouched(self):
        game = Game(settings={"ENABLE": False, "TIMESTAMP": True, "CLOCKTIMESTAMPS": True, "CHATFRAMEHIDEXPTP": True}, clock=(9, 0, 0))
        game.g.Say("anything")
        self.assertEqual(self.lines(game)[-1], "anything")

    def test_class_and_level_of_known_players(self):
        game = Game()
        game.run('FOUND = { { "Bert", "Knight", 72, "Priest", 55, "Duke", "Friends", 1, 1 }, { "Cleo", "Mage", 8, "", 0, "", "", 1, 1 } } '
                 'SendEvent("SEARCH_GROUP_RESULT")')
        game.g.Say("|Hplayer:Bert|h[Bert]|h: hi")
        self.assertIn("72|r", self.lines(game)[-1].split("] ")[0])
        game.g.Say("|Hplayer:Cleo|h[Cleo]|h: hi")
        self.assertIn("08|r/|cffffffff--|r", self.lines(game)[-1])
        game.g.Say("|Hplayer:Nobody|h[Nobody]|h: hi")
        self.assertEqual(self.lines(game)[-1], "|Hplayer:Nobody|h[Nobody]|h: hi")


class ClockTooltipTests(unittest.TestCase):
    def open(self, game):
        game.run("OnEnter_MinimapTimeIcon(MinimapFrame)")
        return game.tooltip

    def test_the_time_and_how_long_you_are_online(self):
        game = Game(settings={"SHOWCLOCKTOOLTIP": True}, clock=(21, 7, 5))
        text = self.open(game)
        self.assertTrue(text.startswith("21:07:05\n"), text)
        self.assertIn(": Day", text)
        self.assertTrue(text.endswith(": 0:00"), text)
        game.g.now = game.g.now + 3 * 3600 + 7 * 60
        self.assertTrue(self.open(game).endswith(": 3:07"))
        # Reload UI keeps counting
        game.reload()
        self.assertTrue(self.open(game).endswith(": 3:07"))

    def test_the_games_own_while_the_time_is_unknown_or_it_is_off(self):
        self.assertEqual(self.open(Game(settings={"SHOWCLOCKTOOLTIP": True})), "Day")
        self.assertEqual(self.open(Game(clock=(9, 0, 0))), "Day")
        self.assertEqual(self.open(Game(settings={"SHOWCLOCKTOOLTIP": True, "ENABLE": False}, clock=(9, 0, 0))), "Day")


class PlayerListTests(unittest.TestCase):
    def test_a_player_keeps_guild_and_title_after_the_next_look(self):
        game = Game(settings={"TOOLTIPSHOWPLAYERINFO": True})
        bert = {"name": "Bert", "player": True, "class": "Knight", "sub": "Priest", "level": 72, "subLevel": 55, "hp": 900,
                "hpMax": 1000}
        game.hover(**bert)
        self.assertEqual(len(game.g.searches), 1)
        self.assertNotIn("Friends", game.tooltip)
        game.refreshed()
        game.run('FOUND = { { "Bert", "Knight", 72, "Priest", 55, "Duke", "Friends", 1, 1 } } SendEvent("SEARCH_GROUP_RESULT")')
        game.seconds(0.2)  # the tooltip is still open
        self.assertIn("Friends", game.tooltip)
        self.assertIn("Duke", game.tooltip)
        game.hover()
        game.hover(**dict(bert, hp=500))
        self.assertIn("Friends", game.tooltip)

    def test_the_list_starts_over_at_its_limit(self):
        game = Game()
        game.run('for i = 1, 1000 do pbInfo.PlayerDB.Learn("P" .. i, "Mage", 50, "", 0) end')
        self.assertIsNotNone(game.eval("pbInfo.PlayerDB.Players.Aruna.P1"))
        game.run('pbInfo.PlayerDB.Learn("P5", "Mage", 51, "", 0)')  # a known one takes no new place
        self.assertIsNotNone(game.eval("pbInfo.PlayerDB.Players.Aruna.P1"))
        game.run('pbInfo.PlayerDB.Learn("New", "Mage", 50, "", 0)')
        self.assertIsNone(game.eval("pbInfo.PlayerDB.Players.Aruna.P1"))
        self.assertEqual(game.eval("pbInfo.PlayerDB.Players.Aruna.New.mL"), 50)
        game.g.Say("|Hplayer:New|h[New]|h: hi")

    def test_a_saved_list_is_used_without_its_old_times(self):
        saved = {"pbInfoPlayers": {"Aruna": {
            "Bert": {"mC": "Knight", "mL": 72, "sC": "Priest", "sL": 55, "guild": "Friends", "title": "", "_time": 99999, "zone": 3},
            "Broken": {"guild": "x"}, "Worse": 5}}}
        game = Game(settings={"PLAYERINFOSAVEDATA": True, "TOOLTIPSHOWPLAYERINFO": True}, saved=saved)
        self.assertEqual(game.eval("pbInfo.PlayerDB.Players.Aruna.Bert.guild"), "Friends")
        self.assertIsNone(game.eval("pbInfo.PlayerDB.Players.Aruna.Bert._time"))
        self.assertIsNone(game.eval("pbInfo.PlayerDB.Players.Aruna.Broken"))
        self.assertIsNone(game.eval("pbInfo.PlayerDB.Players.Aruna.Worse"))
        self.assertTrue(game.eval("saved.pbInfoPlayers"))
        game.run('FOUND = { { "Dora", "Mage", 10, "", 0, "", "", 1, 1 } } SendEvent("SEARCH_GROUP_RESULT")')
        self.assertEqual(game.eval("pbInfoPlayers.Aruna.Dora.mL"), 10)
        self.assertEqual(game.eval("pbInfoPlayers.Aruna.Bert.mL"), 72)

    def test_nothing_is_saved_unless_wanted(self):
        game = Game(settings={"PLAYERINFOSAVEDATA": False})
        game.run('FOUND = { { "Dora", "Mage", 10, "", 0, "", "", 1, 1 } } SendEvent("SEARCH_GROUP_RESULT")')
        self.assertIsNone(game.eval("pbInfoPlayers"))


if __name__ == "__main__":
    unittest.main()
