"""Login screen: CampNext switching, stock CHARACTER_SELECT, arrow keys, server list retry and settings toggles."""
import os
import re
import unittest

from lupa.lua51 import LuaRuntime

from lua_env import ROOT, login_screen, lua_list, run_file


def tick(lua, seconds, step=0.25):
    for _ in range(int(round(seconds / step))):
        lua.execute(f"login.charselect.onUpdate({{}}, {step})")


class CampNextTest(unittest.TestCase):
    # As the client does it on the way back: the last played character selected, then the list event.
    # order: the names in number order, as Edit character order saves them
    def relog(self, mode, start, target="nil", seconds=10, order=None):
        lua = login_screen()
        if order:
            listed = ", ".join(f'"{name}"' for name in order)
            lua.execute(f"login.config.character_order = {{Server = {{{listed}}}}}")
        lua.execute(f'LOGCHAR_FLAG = 1; LOGCHAR_MODE = "{mode}"; LOGCHAR_TARGET = {target}')
        tick(lua, 0.5)
        lua.execute(f"login.charselect.UPDATE_SELECTED_CHARACTER({start})")
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, seconds)
        return lua, lua_list(lua.eval("entered"))

    def test_waits_for_the_whole_list_before_picking(self):
        # The screen still holds an older selection (1), and the client adds characters
        # one at a time before it selects the last played one (3) and sends the list.
        lua = login_screen()
        lua.execute("full = chars; chars = {full[1], full[2]}; login.charselect.selected = 1")
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        tick(lua, 2)
        self.assertEqual(lua.eval("login.campnext.targetIndex"), None)
        lua.execute("chars = full; login.charselect.UPDATE_SELECTED_CHARACTER(3)")
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [1])  # after 3 comes 1

    def test_a_late_selection_from_the_client_does_not_stop_the_login(self):
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1); login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 2)
        self.assertEqual(lua.eval("login.campnext.entering"), "Bb")
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1)")  # the client selecting on its own
        tick(lua, 3)
        self.assertEqual(lua_list(lua.eval("entered")), [2])
        self.assertEqual(lua.eval("login.campnext.armed"), 0)

    def test_starts_from_the_character_it_left_by_name(self):
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "prev"; LOGCHAR_FROM = "Cc"')
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1); login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [2])
        self.assertIsNone(lua.eval("LOGCHAR_FROM"))

    def test_a_list_without_the_character_it_left_cancels(self):
        # another server's or account's list: the player went elsewhere while it waited
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"; LOGCHAR_FROM = "Gone"')
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(2); login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [])
        self.assertEqual(lua.eval("login.campnext.armed"), 0)
        self.assertEqual(lua.eval("LOGCHAR_FAILED"), "Gone is not in this character list")

    def test_never_picks_from_the_list_on_screen_before_the_new_one(self):
        # Back from the game the screen still shows the old list (or none) for the 3 s the client waits before
        # it connects again, and longer with a second password or a queue
        lua = login_screen()
        lua.execute("login.charselect.updateCharacterList(); login.charselect.UPDATE_SELECTED_CHARACTER(1)")
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"; LOGCHAR_FROM = "Aa"')
        tick(lua, 60)
        self.assertEqual(lua_list(lua.eval("entered")), [])
        self.assertEqual(lua.eval("login.campnext.armed"), 1)
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [2])
        self.assertIsNone(lua.eval("LOGCHAR_FAILED"))

    def test_a_list_filling_in_is_not_picked_from(self):
        # the client adds the characters one at a time; Prev from the first (Aa) must find the last (Cc)
        lua = login_screen()
        lua.execute('full = chars; chars = {}; login.charselect.selected = 1')
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "prev"; LOGCHAR_FROM = "Aa"')
        tick(lua, 8)
        for count in (1, 2):
            lua.execute(f"chars[{count}] = full[{count}]")
            tick(lua, 4)
        self.assertEqual(lua.eval("login.campnext.targetIndex"), None)
        lua.execute("chars = full; login.charselect.UPDATE_SELECTED_CHARACTER(1)")
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [3])

    def test_a_slow_list_still_leaves_time_to_switch(self):
        for seconds in (5.5, 20, 100):
            with self.subTest(seconds=seconds):
                lua = login_screen()
                lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"; chars_backup = chars; chars = {}')
                tick(lua, seconds)
                lua.execute("chars = chars_backup")
                lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(2); login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
                tick(lua, 9)
                self.assertEqual(lua_list(lua.eval("entered")), [3])

    def test_gives_up_when_no_list_comes(self):
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"; chars = {}')
        tick(lua, 119)
        self.assertEqual(lua.eval("login.campnext.armed"), 1)
        tick(lua, 2)
        self.assertEqual(lua.eval("login.campnext.armed"), 0)
        self.assertEqual(lua.eval("LOGCHAR_FAILED"), "No character list 120 s after logging out")

    def test_a_failing_list_handler_still_lets_it_switch(self):
        lua = login_screen()
        lua.execute("login.charselect.autoLogin = function() error('broken') end")
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1)")
        ok = lua.eval("(pcall(login.charselect.UPDATE_CHARACTER_SELECT_LIST))")
        self.assertFalse(ok)  # the screen's own error still shows in the DEBUG log
        tick(lua, 5)
        self.assertEqual(lua_list(lua.eval("entered")), [2])

    def test_a_broken_debug_log_cannot_stop_a_switch(self):
        lua = login_screen()
        lua.execute("function lprint() error('the DEBUG list broke') end")
        self.assertEqual(self.relog_in(lua, "next", 3), [1])

    def test_leaves_its_steps_for_the_game(self):
        lua, entered = self.relog("next", 2)
        trail = lua_list(lua.eval("LOGCHAR_TRAIL"))
        self.assertTrue(trail[0].startswith("[CampNext] Armed mode=next"))
        self.assertIn("[CampNext] Logging into 3 (Cc)", trail)
        self.assertIsNone(lua.eval("LOGCHAR_FAILED"))
        lua.execute("for i = 1, 40 do login.campnext.activate('next') end")
        self.assertLessEqual(len(lua_list(lua.eval("LOGCHAR_TRAIL"))), 12)

    def relog_in(self, lua, mode, start):
        lua.execute(f'LOGCHAR_FLAG = 1; LOGCHAR_MODE = "{mode}"')
        tick(lua, 0.5)
        lua.execute(f"login.charselect.UPDATE_SELECTED_CHARACTER({start})")
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 10)
        return lua_list(lua.eval("entered"))

    def test_a_click_while_it_waits_to_log_in_wins(self):
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1); login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 2)
        lua.execute("login.charselect.charactersOnClick(LoginCharSelectFrame_chars, false, 3)")
        tick(lua, 3)
        self.assertEqual(lua_list(lua.eval("entered")), [])
        self.assertEqual(lua.eval("login.charselect.selected"), lua.eval("login.charselect.charlist[3].index"))
        self.assertEqual(lua.eval("login.campnext.armed"), 0)

    def test_the_debug_command_needs_no_list_event(self):
        lua = login_screen()
        lua.execute("login.charselect.updateCharacterList(); login.charselect.UPDATE_SELECTED_CHARACTER(3)")
        lua.execute('login.campnext.activate("prev")')
        tick(lua, 3)
        self.assertEqual(lua_list(lua.eval("entered")), [2])

    def test_next_and_prev_wrap_around(self):
        self.assertEqual(self.relog("next", 2)[1], [3])
        self.assertEqual(self.relog("next", 3)[1], [1])
        self.assertEqual(self.relog("prev", 1)[1], [3])

    def test_current_and_slot(self):
        self.assertEqual(self.relog("current", 2)[1], [2])
        self.assertEqual(self.relog("index", 3, target=1)[1], [1])

    def test_slot_is_the_games_own(self):
        self.assertEqual(self.relog("slot", 3, target=1)[1], [1])
        self.assertEqual(self.relog("slot", 3, target=1, order=["Cc", "Bb", "Aa"])[1], [1])
        lua, entered = self.relog("slot", 1, target=4)
        self.assertEqual((entered, lua.eval("login.campnext.armed")), ([], 0))

    def test_next_prev_and_numbers_follow_the_character_order(self):
        order = ["Cc", "Aa", "Bb"]  # numbers 1, 2, 3 for slots 3, 1, 2
        self.assertEqual(self.relog("next", 1, order=order)[1], [2])  # Aa (2) -> Bb (3)
        self.assertEqual(self.relog("next", 2, order=order)[1], [3])  # Bb, the last -> Cc, the first
        self.assertEqual(self.relog("prev", 3, order=order)[1], [2])  # Cc, the first -> Bb, the last
        self.assertEqual(self.relog("prev", 1, order=order)[1], [3])
        self.assertEqual(self.relog("index", 2, target=1, order=order)[1], [3])
        self.assertEqual(self.relog("index", 2, target=3, order=order)[1], [2])

    def test_order_with_other_accounts_and_new_characters(self):
        # names from another account are skipped, characters the order lacks come after, in slot order
        order = ["Zz", "Bb", "Yy"]
        self.assertEqual(self.relog("next", 2, order=order)[1], [1])  # Bb (1) -> Aa (2)
        self.assertEqual(self.relog("next", 3, order=order)[1], [2])  # Cc (3), the last -> Bb
        lua, _ = self.relog("current", 1, order=order)
        self.assertEqual(lua_list(lua.eval("LOGCHAR_ORDER")), ["Bb", "Aa", "Cc"])
        self.assertEqual(lua_list(lua.eval("LOGCHAR_ROSTER")), ["Aa", "Bb", "Cc"])

    def test_missing_slot_cancels_instead_of_looping(self):
        lua, entered = self.relog("index", 2, target=9)
        self.assertEqual(entered, [])
        self.assertEqual(lua.eval("login.campnext.armed"), 0)

    def test_gives_up_after_timeout(self):
        lua = login_screen()
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        for _ in range(64):  # 16 s after the list with nothing selected
            lua.execute("login.charselect.onUpdate({}, 0.25)")
        self.assertEqual(lua.eval("login.campnext.armed"), 0)
        self.assertEqual(lua.eval("LOGCHAR_FAILED"), "Not logged in 15 s after the character list came")

    def test_picking_by_hand_cancels(self):
        lua = login_screen()
        lua.execute("login.charselect.updateCharacterList(); login.charselect.UPDATE_SELECTED_CHARACTER(1)")
        lua.execute('login.campnext.activate("next")')
        lua.execute("login.charselect.charactersOnClick(LoginCharSelectFrame_chars, false, 2)")
        self.assertEqual(lua.eval("login.campnext.armed"), 0)
        lua.execute('login.campnext.activate("next")')
        lua.execute('login.charselect.onKeyDown("DOWN")')
        self.assertEqual(lua.eval("login.campnext.armed"), 0)

    def test_roster_is_in_slot_order_even_when_sorted(self):
        lua = login_screen()
        lua.execute("login.config.character_sort = true; login.charselect.updateCharacterList()")
        shown = lua.eval("login.charselect.charlist")
        self.assertEqual([shown[i].name for i in range(1, 4)], ["Bb", "Cc", "Aa"])
        self.assertEqual(lua_list(lua.eval("LOGCHAR_ROSTER")), ["Aa", "Bb", "Cc"])
        self.assertEqual(lua_list(lua.eval("LOGCHAR_ORDER")), ["Aa", "Bb", "Cc"])  # no order of its own: slots


class RelogTimingTest(unittest.TestCase):
    """The whole login screen (tests/login_ui.py) through the client's own way back from the game: the old list
    cleared, 3 s before it connects again, the character screen, the characters one at a time, the last played
    selected by name, then the list event (CGameMain::ReturnCharacterSelect, CAccountLogin::UpdateRealmList).
    The selection lives in the client (EnterWorld logs in that one) and SelectCharacter only reports a change."""

    CLIENT = r"""
    FULL = {}
    for i, name in ipairs({'Aa', 'Bb', 'Cc', 'Dd', 'Ee', 'Ff'}) do
      FULL[i] = {name, 1, 60, 'Mage', 50, 'Priest', 'Varanas', nil, 0}
    end
    CLIENT.characters = {}
    for i, c in ipairs(FULL) do CLIENT.characters[i] = c end
    CLIENT.selected, CLIENT.connected = 0, true
    function SelectCharacter(i)
      i = math.min(math.max(1, i), #CLIENT.characters)
      if CLIENT.selected ~= i then
        CLIENT.selected = i
        UI.event('UPDATE_SELECTED_CHARACTER', i)
      end
    end
    function EnterWorld()
      table.insert(CLIENT.entered, CLIENT.connected and (GetCharacterInfo(CLIENT.selected)) or 'not connected')
    end
    """

    def relog(self, mode, start, list_at, step=0.25):
        from login_ui import LoginUI

        ui = LoginUI()
        ui.lua.execute(self.CLIENT)
        ui.character_screen()
        ui.lua.execute(f"SelectCharacter({start}); login.charselect.login(); CLIENT.entered = {{}}")
        ui.lua.execute("CLIENT.selected = 0")  # entering the world closes the selection
        name = ui.lua.eval(f"FULL[{start}][1]")
        ui.lua.execute(f'LOGCHAR_FLAG = 1; LOGCHAR_MODE = "{mode}"; LOGCHAR_FROM = "{name}"')
        ui.lua.execute("CLIENT.characters = {}; CLIENT.connected = false")
        ui.event("SHOW_LOGIN")
        ui.event("OPEN_LOGIN_DIALOG", "WAITING_QUEUE", "connecting")
        t, stage = 0.0, 0
        while t < list_at + 20:
            if stage == 0 and t >= 3:
                ui.lua.execute("CLIENT.connected = true")
                ui.event("CLOSE_LOGIN_DIALOG")
                ui.event("SET_LOGIN_SCREEN", "charselect")
                stage = 1
            if stage == 1 and t >= list_at - 1:
                count = min(6, int((t - (list_at - 1)) * 6) + 1)  # one character every 1/6 s
                ui.lua.execute(f"for i = 1, {count} do CLIENT.characters[i] = FULL[i] end")
            if stage == 1 and t >= list_at:
                ui.lua.execute(f"for i = 1, 6 do CLIENT.characters[i] = FULL[i] end; SelectCharacter({start})")
                ui.event("UPDATE_CHARACTER_SELECT_LIST")
                ui.lua.execute("SelectCharacter(CLIENT.selected)")
                stage = 2
            ui.update(step)
            t += step
        entered = ui.lua.eval("CLIENT.entered")
        return [entered[i] for i in range(1, len(entered) + 1)], ui

    def test_next_and_prev_however_long_the_way_back_takes(self):
        for list_at in (4.5, 14, 40):
            for mode, start, want in (("next", 3, "Dd"), ("prev", 1, "Ff"), ("next", 6, "Aa")):
                with self.subTest(list_at=list_at, mode=mode, start=start):
                    entered, ui = self.relog(mode, start, list_at)
                    self.assertEqual(entered, [want])
                    self.assertIsNone(ui.lua.eval("LOGCHAR_FAILED"))
                    self.assertEqual(ui.errors(), [])


class StockGlobalTest(unittest.TestCase):
    def test_character_select_follows_selection_and_login(self):
        lua = login_screen()
        lua.execute("login.charselect.updateCharacterList()")
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(2)")
        self.assertEqual(lua.eval("CHARACTER_SELECT.selectedIndex"), 2)
        lua.execute("login.charselect.selected = 3; login.charselect.login()")
        self.assertEqual(lua.eval("CHARACTER_SELECT.selectedIndex"), 3)
        self.assertEqual(lua_list(lua.eval("entered")), [3])


class ArrowKeyTest(unittest.TestCase):
    def test_characters_follow_the_shown_order_and_stop_at_the_ends(self):
        lua = login_screen()
        lua.execute("login.config.character_sort = true; login.charselect.updateCharacterList()")
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1)")  # Aa, shown last
        name = lambda: lua.eval("(GetCharacterInfo(login.charselect.selected))")
        lua.execute('login.charselect.onKeyDown("UP")')
        self.assertEqual(name(), "Cc")
        for _ in range(3):
            lua.execute('login.charselect.onKeyDown("UP")')
        self.assertEqual(name(), "Bb")
        lua.execute('login.charselect.onKeyDown("DOWN")')
        self.assertEqual(name(), "Cc")
        lua.execute('login.charselect.onKeyDown("LEFT")')
        self.assertEqual(name(), "Cc")
        self.assertEqual(lua_list(lua.eval("scrolled"))[-1], 2)

    def test_servers(self):
        lua = login_screen()
        lua.execute('login.server.servers = {{name = "One"}, {name = "Two"}, {name = "Three"}}')
        lua.execute('login.server.selected = "Two"; login.server.onKeyDown("DOWN")')
        self.assertEqual(lua.eval("login.server.selected"), "Three")
        lua.execute('login.server.onKeyDown("DOWN"); login.server.onKeyDown("UP"); login.server.onKeyDown("UP")')
        self.assertEqual(lua.eval("login.server.selected"), "One")


class GlobalBankOnLoginScreenTest(unittest.TestCase):
    FILES = '''
      FILES = {
        ['interface/GlobalBankHelper/GlobalBankDatabase.lua'] = function()
          GlobalBank_Import = {made = 'x',
            {saved = '2026-10-28 15:07', s = 'GB1~Alpha~Rogue~1~1234567~60~0~0~`B~1~1~201843~Thing~icon'},
            {saved = '2026-10-29 09:00', s = 'GB1~Beta~Mage~5~100~60~0~1~2026-10-30 10:00'},
            {saved = 'x', s = 'not a snapshot'}}
        end,
      }
      TICK = 5000000
      function GetTickCount() return TICK end
      function loadfile(path) return FILES[path] end
    '''

    def screen(self):
        lua = login_screen()
        lua.execute(self.FILES)
        return lua

    def test_the_same_name_on_two_servers_keeps_its_own_gold(self):
        lua = self.screen()
        lua.execute("""
          FILES['interface/GlobalBankHelper/GlobalBankDatabase.lua'] = function()
            GlobalBank_Import = {
              {saved = 'x', s = 'GB1~Same~Rogue~1~111~60~0~0~a`S~Server'},
              {saved = 'y', s = 'GB1~Same~Rogue~1~222~60~0~0~b`S~Elsewhere'},
              {saved = 'z', s = 'GB1~Away~Rogue~1~333~60~0~0~c`S~Elsewhere'}}
          end
          login.globalbank.read()
        """)
        self.assertEqual(lua.eval("login.globalbank.character('same').gold"), 111)
        self.assertFalse(lua.eval("login.globalbank.character('same').unsure"))
        self.assertIsNone(lua.eval("login.globalbank.character('away')"))

    def test_one_saved_without_a_server_says_it_is_unsure(self):
        lua = self.screen()
        lua.execute('login.globalbank.read()')
        self.assertTrue(lua.eval("login.globalbank.character('alpha').unsure"))

    def charges_screen(self):
        lua = self.screen()
        lua.execute("""
          FILES['interface/GlobalBankHelper/GlobalBankDatabase.lua'] = function()
            GlobalBank_Import = {
              {saved = 'x', s = 'GB1~Has~Rogue~1~1234567~60~0~0~when`S~Server`M~12~345~Honor`M~transmutor~1250~'},
              {saved = 'y', s = 'GB1~None~Rogue~1~5~60~0~0~when`S~Server`M~12~345~Honor'},
              {saved = 'z', s = 'GB1~Old~Rogue~1~5~60~0~0~when'}}
          end
          login.globalbank.read()
        """)
        return lua

    def describe(self, lua, name):
        return lua.eval(f"login.globalbank.describe(login.globalbank.character('{name}'))")

    def test_charges_sit_under_the_gold(self):
        self.assertEqual(self.describe(self.charges_screen(), "has"), "1,234,567 gold\nCharges: 1,250\nwhen")

    def test_a_character_recorded_without_any_has_none(self):
        self.assertEqual(self.describe(self.charges_screen(), "none"), "5 gold\nCharges: 0\nwhen")

    def test_one_saved_before_currencies_never_claims_zero(self):
        self.assertEqual(self.describe(self.charges_screen(), "old"), "5 gold ?\nwhen")

    def test_reads_gold_and_the_saved_time(self):
        lua = self.screen()
        self.assertTrue(lua.eval("login.globalbank.read()"))
        self.assertEqual(lua.eval("login.globalbank.character('ALPHA').gold"), 1234567)
        self.assertEqual(lua.eval("login.globalbank.character('alpha').saved"), "2026-10-28 15:07")
        self.assertEqual(lua.eval("login.globalbank.character('Beta').saved"), "2026-10-30 10:00")
        self.assertIsNone(lua.eval("login.globalbank.character('Nobody')"))
        self.assertEqual(lua.eval("login.globalbank.formatGold(1234567)"), "1,234,567")
        self.assertEqual(lua.eval("login.globalbank.formatGold(999)"), "999")

    def test_a_row_shows_gold_only_with_the_data(self):
        lua = self.screen()
        lua.execute('''
          chars = {{"Alpha", 0, 10, "Warrior", 0, "", "Zone", nil, 0}, {"Other", 0, 10, "Mage", 0, "", "Zone", nil, 0}}
          login.charselect.goldColumn = login.globalbank.read()
          login.charselect.updateCharacterList()
          rows = login.charselect.charactersCallback()
        ''')
        self.assertEqual(lua.eval("rows[1][3].text"), "1,234,567 gold ?\n2026-10-28 15:07")
        self.assertEqual(lua.eval("rows[2][3]"), "")
        lua.execute("FILES = {}; login.charselect.goldColumn = login.globalbank.read(); login.charselect.updateCharacterList(); rows = login.charselect.charactersCallback()")
        self.assertIsNone(lua.eval("rows[1][3]"))

    def test_says_when_the_helper_is_not_set_up(self):
        lua = login_screen()
        lua.execute("function loadfile() return nil end")
        self.assertEqual(lua.eval("login.globalbank.check(5)"), "setup")

    def test_helper_state_with_the_real_time(self):
        lua = self.screen()
        lua.execute('''
          FILES['interface/GlobalBankHelper/CherrysClockStamp.lua'] = function() return {utc = 1000000, tick = 1000000, offset = 0} end
          local beat = {}
          function setBeat(value) beat.value = value end
          setBeat(1003990)
          FILES['interface/GlobalBankHelper/GlobalBankHelperBeat.lua'] = function() GlobalBank_HelperBeat = beat.value end
        ''')
        self.assertEqual(lua.eval("login.globalbank.check(5)"), "running")
        lua.execute("setBeat(1003000)")
        self.assertEqual(lua.eval("login.globalbank.check(5)"), "stopped")
        # After a Windows restart the stamp says nothing, so it watches the beat
        lua.execute("TICK = 500; setBeat(2000)")
        self.assertEqual(lua.eval("login.globalbank.check(5)"), "checking")
        lua.execute("setBeat(2030)")
        self.assertEqual(lua.eval("login.globalbank.check(30)"), "running")
        for _ in range(3):
            state = lua.eval("login.globalbank.check(30)")
        self.assertEqual(state, "stopped")

    def test_a_broken_file_is_ignored(self):
        lua = self.screen()
        lua.execute("FILES['interface/GlobalBankHelper/GlobalBankDatabase.lua'] = function() error('broken') end")
        self.assertFalse(lua.eval("login.globalbank.read()"))

    def test_odd_entries_are_skipped(self):
        lua = self.screen()
        lua.execute("""
          FILES['interface/GlobalBankHelper/GlobalBankDatabase.lua'] = function()
            GlobalBank_Import = {7, "text", {s = "GB1~Aa~Warrior~10~1234~0~0~0~today`S~Server"}}
          end
        """)
        self.assertTrue(lua.eval("login.globalbank.read()"))
        self.assertEqual(lua.eval("login.globalbank.character('Aa').gold"), 1234)


class ServerListRetryTest(unittest.TestCase):
    def wait(self, lua, seconds):
        for _ in range(int(seconds * 10)):
            lua.execute("login.account.retryOnUpdate(LoginAccountButton, 0.1)")

    def test_retries_three_times_then_waits_for_a_click(self):
        lua = login_screen()
        lua.execute("login.account.show()")
        self.wait(lua, 4.5)
        self.assertEqual(lua.eval("LoginAccountButton.text"), "Retry (6)")
        self.wait(lua, 55)
        self.assertEqual(lua.eval("accepted"), 3)
        self.assertEqual(lua.eval("LoginAccountButton.text"), "Retry")
        lua.execute("login.account.retryNow()")
        self.assertEqual(lua.eval("accepted"), 4)

    def test_waits_while_a_dialog_is_open(self):
        lua = login_screen()
        lua.execute("login.account.show(); LoginDialogFrame.visible = true")
        self.wait(lua, 30)
        self.assertEqual(lua.eval("accepted"), 0)

    def test_zero_means_by_hand_only(self):
        lua = login_screen()
        lua.execute("login.config.server_list_retry = 0; login.account.show()")
        self.wait(lua, 30)
        self.assertEqual(lua.eval("accepted"), 0)
        self.assertEqual(lua.eval("LoginAccountButton.text"), "Retry")


class SettingsTest(unittest.TestCase):
    CONFIG = "{channel = 2, character_sort = false, character_login_single = true, debug = false}"

    def setup_screen(self, saved=None):
        lua = login_screen()
        if saved:
            lua.execute(f"CherrysLoginxml_Settings = {saved}")
        lua.execute(f"login.config = {self.CONFIG}")
        lua.execute(f"login.loadFile = function() return {self.CONFIG} end")
        lua.execute("""
          login.settings.load()
          login.account.initPageSlider = function() page_redraws = (page_redraws or 0) + 1 end
          login.account.initPageList = function() end
          login.account.updateAccountList = function() end
          login.settings.onLoad({SetHeight = function() end})
        """)
        return lua

    def click(self, lua, index, on):
        lua.execute(f"LoginServerFrame_options_{index}.checked = {str(on).lower()}")
        lua.execute(f"login.settings.onClick(LoginServerFrame_options_{index})")

    def index_of(self, lua, key):
        toggles = lua.eval("login.settings.toggles")
        return next(i for i in range(1, len(toggles) + 1) if toggles[i].key == key)

    def test_every_on_off_setting_has_a_toggle(self):
        lua = self.setup_screen()
        toggles = lua.eval("login.settings.toggles")
        keys = {toggles[i].key for i in range(1, len(toggles) + 1)}
        self.assertLessEqual(len(keys), lua.eval("login.settings.max"))
        path = os.path.join(ROOT, "loginxml", "data", "config.lua")
        with open(path, encoding="utf-8") as handle:
            on_off = set(re.findall(r"^\s*(\w+) = (?:true|false),", handle.read(), re.M))
        self.assertIn("character_login_first", on_off)
        self.assertEqual(on_off - keys, set())

    def test_boxes_show_the_settings(self):
        lua = self.setup_screen()
        single = self.index_of(lua, "character_login_single")
        sort = self.index_of(lua, "character_sort")
        self.assertTrue(lua.eval(f"LoginServerFrame_options_{single}.checked"))
        self.assertFalse(lua.eval(f"LoginServerFrame_options_{sort}.checked"))
        self.assertTrue(lua.eval(f"LoginServerFrame_options_{self.index_of(lua, 'server_list_retry')}.checked"))
        self.assertEqual(lua.eval(f"LoginServerFrame_options_{single}.text"), "Log in if only one character")

    def test_click_applies_and_keeps_it(self):
        lua = self.setup_screen()
        self.click(lua, self.index_of(lua, "character_login_first"), True)
        self.assertTrue(lua.eval("login.config.character_login_first"))
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.character_login_first"))
        self.assertTrue(lua.eval("CherrysLoginxml_Live.values.character_login_first"))

    def test_retry_toggle_is_a_number(self):
        lua = self.setup_screen()
        index = self.index_of(lua, "server_list_retry")
        self.click(lua, index, False)
        self.assertEqual(lua.eval("login.config.server_list_retry"), 0)
        self.assertFalse(lua.eval(f"LoginServerFrame_options_{index}.checked"))
        self.click(lua, index, True)
        self.assertEqual(lua.eval("login.config.server_list_retry"), 10)

    def test_redraws_what_shows_right_away(self):
        lua = self.setup_screen()
        self.click(lua, self.index_of(lua, "show_account_info"), False)
        self.assertFalse(lua.eval("LoginAccount.shown"))
        self.click(lua, self.index_of(lua, "debug"), True)
        self.assertTrue(lua.eval("LoginFrame_debug.shown"))
        self.click(lua, self.index_of(lua, "debug"), False)
        self.assertFalse(lua.eval("LoginFrame_debug.shown"))
        self.assertFalse(lua.eval("LoginDebugFrame.shown"))
        self.click(lua, self.index_of(lua, "account_use_list"), False)
        self.assertEqual(lua.eval("page_redraws"), 1)

    def test_saved_toggles_win_over_config(self):
        lua = self.setup_screen("{character_sort = true, character_login_single = false}")
        self.assertTrue(lua.eval("login.config.character_sort"))
        self.assertFalse(lua.eval("login.config.character_login_single"))
        self.assertEqual(lua.eval("login.config.channel"), 2)
        self.assertEqual(lua.eval("login.settings.source"), "saved settings")

    def test_use_config_forgets_the_toggles(self):
        lua = self.setup_screen("{character_sort = true}")
        lua.execute("login.settings.reset()")
        self.assertFalse(lua.eval("login.config.character_sort"))
        self.assertIsNone(lua.eval("next(CherrysLoginxml_Settings)"))
        self.assertTrue(lua.eval("CherrysLoginxml_Live.reset"))
        self.assertEqual(lua.eval("login.settings.source"), "config.lua")


class SavingHelperTest(unittest.TestCase):
    def helper(self, before):
        lua = LuaRuntime()
        lua.execute("registered = {}; function SaveVariables(name) registered[name] = true end")
        lua.execute(before)
        run_file(lua, "AddOns/LogNextChar/LoginScreen.lua")
        return lua

    def test_registers_the_settings(self):
        self.assertTrue(self.helper("").eval("registered.CherrysLoginxml_Settings"))

    def test_login_screen_changes_go_back_over_the_saved_copy(self):
        lua = self.helper("CherrysLoginxml_Live = {values = {character_sort = true}}")
        lua.execute('CherrysLoginxml_Settings = {character_sort = false, debug = true}')
        lua.execute('LogNextChar.AfterSavedVariables()')
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.character_sort"))
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.debug"))

    def test_first_save_has_no_copy_on_disk(self):
        lua = self.helper("CherrysLoginxml_Live = {values = {character_sort = true}}")
        lua.execute('LogNextChar.AfterSavedVariables()')
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.character_sort"))

    def test_use_config_clears_the_saved_copy(self):
        lua = self.helper("CherrysLoginxml_Live = {values = {}, reset = true}")
        lua.execute('CherrysLoginxml_Settings = {debug = true}')
        lua.execute('LogNextChar.AfterSavedVariables()')
        self.assertIsNone(lua.eval("CherrysLoginxml_Settings.debug"))

    def test_nothing_changed_keeps_the_saved_copy(self):
        lua = self.helper("")
        lua.execute('CherrysLoginxml_Settings = {debug = true}')
        lua.execute('LogNextChar.AfterSavedVariables()')
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.debug"))


class FirstCharacterTest(unittest.TestCase):
    def arrive(self, first=True, before=""):
        lua = login_screen()
        lua.execute(f"login.config.character_login_first = {str(first).lower()}; login.config.character_sort = true")
        lua.execute(before)
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        for _ in range(8):
            lua.execute("login.charselect.onUpdate({}, 0.25)")
        return lua

    def test_logs_in_the_first_one_shown(self):
        self.assertEqual(lua_list(self.arrive().eval("entered")), [2])  # Bb is the highest level

    def test_only_once_per_account_login(self):
        lua = self.arrive()
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        for _ in range(8):
            lua.execute("login.charselect.onUpdate({}, 0.25)")
        self.assertEqual(lua_list(lua.eval("entered")), [2])

    def test_stays_put_when_off(self):
        self.assertEqual(lua_list(self.arrive(first=False).eval("entered")), [])

    def test_ctrl_stops_it(self):
        lua = self.arrive(before="login.config.character_nologin_ctrl = true; function IsCtrlKeyDown() return true end")
        self.assertEqual(lua_list(lua.eval("entered")), [])

    def test_skips_a_character_being_deleted(self):
        self.assertEqual(lua_list(self.arrive(before="chars[2][8] = 3600").eval("entered")), [3])

    def test_waits_for_a_queued_switch(self):
        lua = login_screen()
        lua.execute("login.config.character_login_first = true")
        lua.execute('LOGCHAR_FLAG = 1; LOGCHAR_MODE = "next"')
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        lua.execute("login.charselect.UPDATE_SELECTED_CHARACTER(1)")
        for _ in range(24):
            lua.execute("login.charselect.onUpdate({}, 0.25)")
        self.assertEqual(lua_list(lua.eval("entered")), [2])



class SingleCharacterTest(unittest.TestCase):
    """Log in if only one character: once per login from the account or server screen, not once per game start."""

    def arrive(self, lua):
        lua.execute("login.charselect.UPDATE_CHARACTER_SELECT_LIST()")
        tick(lua, 2)

    def screen(self, on=True):
        lua = login_screen()
        lua.execute("chars = {chars[1]}; login.config.character_login_first = false")
        lua.execute(f"login.config.character_login_single = {str(on).lower()}")
        return lua

    def test_logs_in_the_only_character(self):
        lua = self.screen()
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [1])

    def test_stays_put_when_off(self):
        lua = self.screen(on=False)
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [])

    def test_not_again_on_the_same_login(self):
        # back from the game, or a new list after a rename: stay on the character screen
        lua = self.screen()
        self.arrive(lua)
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [1])

    def test_again_after_the_server_screen(self):
        # the first try stopped (e.g. the character needed a new name), then another server or account
        lua = self.screen()
        self.arrive(lua)
        lua.execute("login.GOTO('server')")
        lua.execute("login.GOTO('charselect')")
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [1, 1])

    def test_again_after_a_launcher_login(self):
        lua = self.screen()
        self.arrive(lua)
        lua.execute("login.GOTO('account', nil, true)")  # what SET_LOGIN_SCREEN('login') does
        lua.execute("login.GOTO('charselect')")
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [1, 1])

    def test_turning_it_on_takes_effect_on_the_next_list(self):
        lua = self.screen(on=False)
        self.arrive(lua)
        lua.execute("login.GOTO('server')")
        lua.execute("login.settings.set('character_login_single', true)")
        lua.execute("login.GOTO('charselect')")
        self.arrive(lua)
        self.assertEqual(lua_list(lua.eval("entered")), [1])


class SavedFileTest(unittest.TestCase):
    SAVE = "Other_DB = {secret = 1}\\nCherrysLoginxml_Settings = {character_sort = true}"

    def screen(self, path='"Docs/SaveVariables.lua"', file=None, before=""):
        lua = login_screen()
        lua.execute(before)
        lua.execute(f"login.config = {{character_sort = false}}; login.loadFile = function() return {path} end")
        has_file = str(file is not None).lower()
        lua.execute(f"""
          function loadfile(path)
            if path == "Docs/SaveVariables.lua" and {has_file} then
              return loadstring("{file or ''}")
            end
            return nil, "cannot open " .. tostring(path)
          end
        """)
        lua.execute("login.settings.load()")
        return lua

    def test_first_login_screen_reads_the_saved_file(self):
        lua = self.screen(file=self.SAVE)
        self.assertTrue(lua.eval("login.config.character_sort"))
        self.assertTrue(lua.eval("CherrysLoginxml_Settings.character_sort"))
        self.assertEqual(lua.eval("login.settings.source"), "saved settings")
        self.assertTrue(lua.eval("login.settings.hasSetup"))

    def test_other_saved_variables_stay_out_of_the_game(self):
        lua = self.screen(file=self.SAVE)
        self.assertIsNone(lua.eval("Other_DB"))

    def test_settings_already_in_memory_win_over_the_file(self):
        lua = self.screen(file=self.SAVE, before="CherrysLoginxml_Settings = {character_sort = false}")
        self.assertFalse(lua.eval("login.config.character_sort"))

    def test_without_the_setup(self):
        lua = self.screen(path="nil")
        self.assertFalse(lua.eval("login.settings.hasSetup"))
        self.assertFalse(lua.eval("login.config.character_sort"))
        self.assertEqual(lua.eval("login.settings.source"), "config.lua")

    def test_setup_done_but_nothing_saved_yet(self):
        lua = self.screen()
        self.assertTrue(lua.eval("login.settings.hasSetup"))
        self.assertEqual(lua.eval("login.settings.source"), "config.lua")

    def test_a_broken_save_file_is_ignored(self):
        lua = self.screen(file="error('broken')")
        self.assertEqual(lua.eval("login.settings.source"), "config.lua")

    def test_hint_says_what_to_do(self):
        lua = self.screen(path="nil")
        lua.execute("LoginServerFrame_options_hint = {SetText = function(self, text) self.text = text end}")
        lua.execute("login.settings.onLoad({SetHeight = function() end})")
        self.assertIn("Install login screen.bat", lua.eval("LoginServerFrame_options_hint.text"))


class LoginScreenNoticeTest(unittest.TestCase):
    def helper(self, before):
        lua = LuaRuntime()
        lua.execute("""
          said = {}
          DEFAULT_CHAT_FRAME = {AddMessage = function(self, text) said[#said + 1] = text end}
          LogNextChar = {version = "9.9"}
        """)
        lua.execute(before)
        run_file(lua, "AddOns/LogNextChar/LoginScreen.lua")
        lua.execute('LogNextChar.AfterSavedVariables()')
        return lua

    def said(self, lua):
        return [lua.eval(f"said[{i + 1}]") for i in range(lua.eval("#said"))]

    def test_quiet_with_the_matching_login_screen(self):
        self.assertEqual(self.said(self.helper('login = {version = "9.9"}')), [])

    def test_the_login_screen_and_the_addon_ship_the_same_version(self):
        with open(os.path.join(ROOT, "AddOns/LogNextChar/LogNextChar.lua"), encoding="utf-8") as source:
            version = re.search(r'me\.version = "([^"]+)"', source.read()).group(1)
        with open(os.path.join(ROOT, "loginxml/frames/login.lua"), encoding="utf-8") as source:
            self.assertIn(f'version = "{version}"', source.read())

    def test_says_how_to_install_a_missing_login_screen(self):
        lines = self.said(self.helper("login = nil"))
        self.assertEqual(len(lines), 1)
        self.assertIn("Install login screen.bat", lines[0])

    def test_says_when_the_login_screen_is_another_version(self):
        lines = self.said(self.helper('login = {version = "0.1"}'))
        self.assertIn("0.1", lines[0])
        self.assertIn("Install login screen.bat", lines[0])

    def test_says_it_once_a_session(self):
        lua = self.helper("login = nil")
        lua.execute('LogNextChar.AfterSavedVariables()')
        self.assertEqual(len(self.said(lua)), 1)

    def test_turned_off_in_the_hub_it_stays_quiet(self):
        lua = self.helper("login = nil; CherrysKit = {IsEnabled = function(folder) asked = folder; return false end}")
        self.assertEqual(self.said(lua), [])
        self.assertEqual(lua.eval("asked"), "LogNextChar")


if __name__ == "__main__":
    unittest.main()
