"""The way from the login screen into the game (Interface/loginxml) on the stand-in in login_ui.py, whose server side
answers as the client's own code does (Interface/Login, NetCli_Login_Child.cpp): joining a server, or being refused
without a word, the second password, the picture with letters, a new name after a transfer, and the lists."""
import unittest

from login_ui import LoginUI

ACCOUNTS = """
CLIENT.files['interface/loginxml/accounts.lua'] = function()
  return {accounts = {ann = 'secret'}, %s}
end
"""


def screen(before=""):
    """A login screen with its server list open, no server picked"""
    ui = LoginUI(before="CLIENT.server = '' CLIENT.realmRecord = false " + before)
    ui.event("SET_LOGIN_SCREEN", "login")
    ui.run("CLIENT.list()")
    return ui


def at_characters(before=""):
    """... with Gaia's character list open"""
    ui = screen(before)
    pick(ui, "Gaia")
    ui.run("CLIENT.arrive()")
    ui.asked()
    return ui


def pick(ui, name):
    ui.run(f"login.server.selected = '{name}'")
    ui.click("LoginServerFrame_enter")


def type_in(ui, text, box=1, enter=False):
    ui.run(f"LoginDialog_edit{box}:SetText('{text}')")
    if enter:
        ui.press(f"LoginDialog_edit{box}", "OnEnterPressed")


class Case(unittest.TestCase):
    def setUp(self):
        self.made = []

    def tearDown(self):
        for ui in self.made:
            self.assertEqual(ui.errors() + ui.caught(), [])
            self.assertEqual(ui.unknown(), {})
            self.assertEqual(set(ui.missing()) - {"Slider.GetStepRange"}, set())

    def screen(self, before=""):
        self.made.append(screen(before))
        return self.made[-1]

    def at_characters(self, before=""):
        self.made.append(at_characters(before))
        return self.made[-1]

    def shows(self, ui, name):
        self.assertTrue(ui.visible(ui.g(name)), name)


class ServerListTest(Case):
    def test_the_picked_server_is_joined(self):
        ui = self.screen()
        self.shows(ui, "LoginServerFrame")
        pick(ui, "Aynara")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])
        self.assertEqual(ui.dialog(), ("WAITING_QUEUE", "Connecting"))
        ui.run("CLIENT.arrive()")
        self.shows(ui, "LoginCharSelectFrame")
        self.assertIsNone(ui.dialog())

    def test_the_server_it_is_at_goes_back_to_its_characters(self):
        # The client ignores the server it is at already, so the list used to stay as it was
        ui = self.at_characters()
        ui.press("LoginCharSelectFrame", "OnEscapePressed")
        self.shows(ui, "LoginServerFrame")
        pick(ui, "Gaia")
        self.shows(ui, "LoginCharSelectFrame")
        self.assertEqual(ui.asked(), [])

    def test_it_waits_for_the_characters_of_a_server_on_its_way(self):
        ui = self.at_characters()
        ui.press("LoginCharSelectFrame", "OnEscapePressed")
        pick(ui, "Aynara")
        ui.run("login.server.login()")
        self.shows(ui, "LoginServerFrame")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])

    def test_nothing_picked(self):
        ui = self.screen()
        ui.press("LoginServerFrame", "OnEnterPressed")
        self.assertEqual(ui.dialog(), ("OKAY", "Pick a server first."))
        self.assertEqual(ui.asked(), [])

    def test_a_server_that_is_not_in_the_list(self):
        # The client would take the name and then connect to nothing
        ui = self.screen()
        pick(ui, "Nowhere")
        self.assertEqual(ui.dialog(), ("OKAY", "The list has no server called Nowhere."))
        self.assertEqual(ui.asked(), [])

    def test_a_closed_server_is_joined_as_soon_as_it_opens(self):
        ui = self.screen("CLIENT.servers[2][6] = true")
        pick(ui, "Aynara")
        kind, text = ui.dialog()
        self.assertEqual(kind, "SERVER_CLOSED")
        self.assertTrue(text.startswith("Aynara is closed"), text)
        for _ in range(40):
            ui.update(1)
        self.assertEqual(ui.asked(), [("RefreshServerList",)] * 3, "a new list every 15 seconds")
        ui.run("CLIENT.list()")
        ui.update(1)
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED")
        self.assertEqual(ui.asked(), [], "the next one is due 45 seconds after the first")
        ui.run("CLIENT.servers[2][6] = false CLIENT.list()")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])
        self.assertEqual(ui.dialog()[0], "WAITING_QUEUE")
        ui.update(60)
        self.assertEqual(ui.asked(), [], "and then it stops asking")

    def test_a_list_without_an_answer_from_the_server(self):
        # Not in maintenance, only not there
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED")

    def test_a_closed_server_can_be_gone_from_the_list_for_a_while(self):
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        ui.run("aynara = table.remove(CLIENT.servers, 2) CLIENT.list()")
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED")
        ui.run("aynara.closed = false table.insert(CLIENT.servers, aynara) CLIENT.list()")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])

    def test_a_server_the_client_joined_by_itself_ends_the_wait(self):
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        ui.run("CLIENT.server, CLIENT.servers[2].closed = 'Aynara', false CLIENT.list()")
        self.assertIsNone(ui.dialog())
        self.assertEqual(ui.asked(), [])

    def test_cancel_ends_the_wait(self):
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        ui.click("LoginDialog_cancel")
        ui.run("CLIENT.servers[2].closed = false CLIENT.list()")
        ui.update(20)
        ui.run("CLIENT.list()")
        self.assertIsNone(ui.dialog())
        self.assertEqual(ui.asked(), [])

    def test_another_message_ends_the_wait(self):
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        ui.event("OPEN_LOGIN_DIALOG", "OKAY", "Disconnected")
        ui.update(20)
        ui.run("CLIENT.servers[2].closed = false CLIENT.list()")
        self.assertEqual(ui.dialog(), ("OKAY", "Disconnected"))
        self.assertEqual(ui.asked(), [])

    def test_a_wait_without_any_list_ends(self):
        # The client doesn't say when it lost the login server
        ui = self.screen("CLIENT.servers[2].closed = true")
        pick(ui, "Aynara")
        ui.update(50)
        ui.run("CLIENT.list()")
        ui.update(50)
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED", "a list came in between")
        ui.update(11)
        kind, text = ui.dialog()
        self.assertEqual(kind, "OKAY")
        self.assertIn("connection is gone", text)
        ui.asked()
        ui.update(50)
        self.assertEqual(ui.asked(), [])

    def test_it_says_why_a_server_does_not_let_the_player_in(self):
        for before, kind in (("CLIENT.servers[2].limit = true", "SERVER_FULL"),
                             ("CLIENT.servers[2].young = true CLIENT.age = 12", "SERVER_ILLEGAL_AGE")):
            with self.subTest(kind):
                ui = self.screen(before)
                pick(ui, "Aynara")
                self.assertEqual(ui.dialog()[0], kind)
                self.assertEqual(ui.asked(), [])

    def test_the_age_flag_alone_keeps_nobody_out(self):
        # Without an age to go by, the client sets the flag and lets the player in
        ui = self.screen("CLIENT.servers[2].young = true CLIENT.servers[3].young = true CLIENT.servers[3].closed = true")
        pick(ui, "Aynara")
        self.assertEqual(ui.dialog()[0], "WAITING_QUEUE")
        pick(ui, "Kadmos")
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED")

    def test_closed_servers_are_grey_in_both_looks(self):
        for modern in ("true", "false"):
            with self.subTest(modern=modern):
                ui = self.screen("CherrysLoginxml_Settings = {modern_ui = %s} "
                                 "CLIENT.servers[2].closed = true CLIENT.servers[3][6] = true" % modern)
                colors = {}
                for row in range(1, 4):
                    cell = ui.state(ui.state(ui.g(f"LoginServerFrame_list_list_{row}_2")).parts.normalText)
                    colors[cell.text] = tuple(cell.color.values())
                self.assertEqual(colors["Aynara"], colors["Kadmos"])
                self.assertNotEqual(colors["Aynara"], colors["Gaia"])

    def test_a_list_keeps_the_picked_server(self):
        ui = self.screen()
        ui.run("login.server.selected = 'Kadmos'")
        ui.run("CLIENT.list()")
        self.assertEqual(ui.run("return login.server.selected"), "Kadmos")
        ui.run("table.remove(CLIENT.servers) CLIENT.list()")
        self.assertIsNone(ui.run("return login.server.selected"))

    def test_cancelling_the_queue_shows_record_server_as_it_is(self):
        # Cancel turns it off, or the client would join that server again right away
        ui = self.screen("CLIENT.realmRecord = true CLIENT.last = nil")
        box = ui.state(ui.g("LoginServerFrame_settings"))
        self.assertTrue(box.checked)
        pick(ui, "Aynara")
        ui.click("LoginDialog_cancel")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara"), ("CancelWaitingQueue",)])
        ui.run("CLIENT.server, CLIENT.listed = '', false")
        ui.event("SET_LOGIN_SCREEN", "login")
        ui.run("CLIENT.list()")
        self.assertFalse(ui.run("return GetSelectedRealmState()"))
        self.assertFalse(box.checked)


class AccountServerTest(Case):
    """A login to an account's own server with "Record server" on, which makes the client join the last one by itself"""
    RECORD = ACCOUNTS + "CLIENT.realmRecord = true CLIENT.last = 'Gaia'"

    def log_in(self, entry, before=""):
        ui = LoginUI(before="CLIENT.server = '' " + self.RECORD % ("[1] = {%s}" % entry) + before)
        self.made.append(ui)
        ui.event("SET_LOGIN_SCREEN", "login")
        ui.click("LoginAccountFrame_1_list_1_1", double=True)
        self.assertEqual(ui.asked(), [("DefaultServerLogin", "ann", "secret")])
        return ui

    def record(self, ui):
        return ui.run("return GetSelectedRealmState()")

    def test_it_joins_the_accounts_server(self):
        ui = self.log_in("{acc = 'ann', srv = 'aynara'}")
        ui.run("CLIENT.list()")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])
        self.assertTrue(self.record(ui))

    def test_or_picks_it(self):
        ui = self.log_in("{acc = 'ann', srv_sel = 'Aynara'}")
        ui.run("CLIENT.list()")
        self.shows(ui, "LoginServerFrame")
        self.assertEqual(ui.asked(), [])
        self.assertEqual(ui.run("return login.server.selected"), "Aynara")
        self.assertTrue(self.record(ui))
        self.assertTrue(ui.state(ui.g("LoginServerFrame_settings")).checked)

    def test_an_account_without_one_goes_to_the_last(self):
        ui = self.log_in("{acc = 'ann'}")
        ui.run("CLIENT.list()")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Gaia")])

    def test_a_login_that_fails_leaves_the_setting_on(self):
        for end in ('ui.event("OPEN_LOGIN_DIALOG", "OKAY", "Wrong password")',
                    'ui.event("OPEN_LOGIN_DIALOG", "CANCEL", "Obtaining server list"); ui.click("LoginDialog_cancel")'):
            with self.subTest(end):
                ui = self.log_in("{acc = 'ann', srv = 'Aynara'}")
                self.assertFalse(self.record(ui))
                exec(end)
                self.assertTrue(self.record(ui))

    def test_off_stays_off(self):
        ui = self.log_in("{acc = 'ann', srv = 'Aynara'}", "CLIENT.realmRecord = false")
        ui.run("CLIENT.list()")
        self.assertFalse(self.record(ui))

    def test_waiting_for_a_closed_server_is_not_ended_by_the_last_one(self):
        ui = self.log_in("{acc = 'ann', srv = 'Aynara'}", "CLIENT.servers[2].closed = true")
        ui.run("CLIENT.list()")
        ui.run("CLIENT.list()")
        self.assertEqual(ui.dialog()[0], "SERVER_CLOSED")
        self.assertFalse(self.record(ui))
        ui.run("CLIENT.servers[2].closed = false CLIENT.list()")
        self.assertEqual(ui.asked(), [("ChangeServerList", "Aynara")])
        self.assertTrue(self.record(ui))

    def test_or_by_cancel(self):
        ui = self.log_in("{acc = 'ann', srv = 'Aynara'}", "CLIENT.servers[2].closed = true")
        ui.run("CLIENT.list()")
        ui.click("LoginDialog_cancel")
        self.assertTrue(self.record(ui))

    def test_the_box_can_be_cleared_afterwards(self):
        ui = self.log_in("{acc = 'ann', srv_sel = 'Aynara'}")
        ui.run("CLIENT.list()")
        ui.click("LoginServerFrame_settings")
        self.assertFalse(self.record(ui))
        ui.run("login.setLoginData() login.getAutoServer()")
        self.assertFalse(self.record(ui))

    def test_a_server_that_is_gone(self):
        ui = self.log_in("{acc = 'ann', srv = 'Nowhere'}")
        ui.run("CLIENT.list()")
        self.assertEqual(ui.dialog(), ("OKAY", "The list has no server called Nowhere."))


class SecondPasswordTest(Case):
    STORED = "CLIENT.files['interface/loginxml/password.lua'] = function() return {_default = 'stored'} end"

    def test_typed_in(self):
        ui = self.at_characters()
        ui.event("CONFIRM_PASSWORD")
        self.assertEqual(ui.dialog(), ("CONFIRM_PASSWORD", "Second password"))
        self.assertTrue(ui.state(ui.g("LoginDialog_edit1")).password)
        type_in(ui, "abc", enter=True)
        self.assertEqual(ui.asked(), [("ConfirmPassword", "abc")])
        self.assertIsNone(ui.dialog())
        self.assertEqual(ui.state(ui.g("LoginDialog_edit1")).text, "")

    def test_cancel_leaves_for_the_server_list_and_the_same_server_asks_again(self):
        # A server asks once for each login to it, and the client ignores the server it is at
        for event in ("CONFIRM_PASSWORD", "CONFIRM_PASSWORD2", "CONFIRM_CAPTCHA"):
            with self.subTest(event):
                ui = self.at_characters()
                ui.event(event)
                ui.click("LoginDialog_cancel")
                self.shows(ui, "LoginServerFrame")
                pick(ui, "Gaia")
                self.assertEqual(ui.asked(), [("ChangeServerList", ""), ("ChangeServerList", "Gaia")])
                ui.run("login.server.login()")
                self.shows(ui, "LoginServerFrame")
                ui.run("CLIENT.arrive()")
                ui.press("LoginCharSelectFrame", "OnEscapePressed")
                pick(ui, "Gaia")
                self.assertEqual(ui.asked(), [], "only the first time")

    def test_a_stored_one_goes_in_by_itself_once(self):
        for event, sent in (("CONFIRM_PASSWORD", "ConfirmPassword"), ("CONFIRM_PASSWORD2", "ConfirmPassword2")):
            with self.subTest(event):
                ui = self.at_characters(self.STORED)
                ui.event(event)
                self.assertIsNone(ui.dialog())
                self.assertEqual(ui.asked(), [(sent, "stored")])
                # Five wrong ones lock the characters for an hour
                ui.run("CLIENT.wrong = 2")
                ui.event("CONFIRM_PASSWORD_FAILED" + event[len("CONFIRM_PASSWORD"):])
                self.assertEqual(ui.dialog()[1], "Wrong password: 2 of 5")
                ui.click("LoginDialog_confirm")
                self.assertEqual(ui.dialog()[0], event)
                self.assertEqual(ui.asked(), [])
                type_in(ui, "right")
                ui.click("LoginDialog_confirm")
                self.assertEqual(ui.asked(), [(sent, "right")])
                ui.event(event)
                self.assertEqual(ui.dialog()[0], event)

    def test_a_new_one_that_is_refused_can_be_typed_again(self):
        ui = self.at_characters("CLIENT.answer.SetSecondPassword = -2")
        ui.event("PASSWORD_SHOW")
        type_in(ui, "abc")
        type_in(ui, "abc", box=2, enter=True)
        self.assertEqual(ui.asked(), [("SetSecondPassword", "abc", "abc")])
        self.assertEqual(ui.dialog(), ("OKAY", "PASSWORD_ERROR_SHORT"))
        ui.click("LoginDialog_cancel")
        self.assertEqual(ui.dialog()[0], "PASSWORD_SHOW")
        ui.event("PASSWORD_HIDE")
        self.assertIsNone(ui.dialog())

    def test_a_message_waits_until_the_question_is_answered(self):
        ui = self.at_characters()
        ui.event("CONFIRM_PASSWORD")
        ui.event("OPEN_LOGIN_DIALOG", "OKAY", "The server closes soon")
        ui.event("CLOSE_LOGIN_DIALOG")
        self.assertEqual(ui.dialog()[0], "CONFIRM_PASSWORD")
        type_in(ui, "abc", enter=True)
        self.assertEqual(ui.dialog(), ("OKAY", "The server closes soon"))
        ui.click("LoginDialog_cancel")
        self.assertIsNone(ui.dialog())

    def test_a_lost_connection_takes_the_question_along(self):
        ui = self.at_characters()
        ui.event("CONFIRM_PASSWORD")
        ui.event("SET_LOGIN_SCREEN", "charselect")
        self.assertEqual(ui.dialog()[0], "CONFIRM_PASSWORD")
        ui.event("OPEN_LOGIN_DIALOG", "OKAY", "Disconnected")
        ui.event("SET_LOGIN_SCREEN", "login")
        self.assertEqual(ui.dialog(), ("OKAY", "Disconnected"))
        ui.event("SET_LOGIN_SCREEN", "login")
        self.assertEqual(ui.dialog(), ("OKAY", "Disconnected"), "a message stays until it is read")


class PictureTest(Case):
    """Letters in a picture, which some servers ask for after the second password"""

    def test_the_letters_are_sent(self):
        ui = self.at_characters()
        ui.event("CONFIRM_CAPTCHA")
        kind, text = ui.dialog()
        picture = ui.state(ui.g("LoginDialog_picture"))
        self.assertEqual((kind, text), ("CONFIRM_CAPTCHA", "Type the letters in the picture."))
        self.assertTrue(picture.shown)
        self.assertEqual(picture.file, "Interface\\Login\\Captcha\\Captcha.bmp")
        self.assertFalse(ui.state(ui.g("LoginDialog_edit1")).password)
        type_in(ui, "XKCD", enter=True)
        self.assertEqual(ui.asked(), [("ConfirmCaptcha", "XKCD")])
        ui.event("CONFIRM_CAPTCHA")
        ui.event("CONFIRM_CAPTCHA_OK")
        self.assertIsNone(ui.dialog())

    def test_a_wrong_answer_brings_the_next_picture(self):
        ui = self.at_characters("CLIENT.wrong = 3")
        for event, note in (("CONFIRM_CAPTCHA_FAILED", "Wrong password: 3 of 5"),
                            ("CONFIRM_CAPTCHA_TIME_EXPIRED", "Too late")):
            with self.subTest(event):
                ui.event("CONFIRM_CAPTCHA")
                before = ui.state(ui.g("LoginDialog_picture")).reloads
                ui.event(event)
                ui.event("CONFIRM_CAPTCHA")
                self.assertEqual(ui.dialog(), ("CONFIRM_CAPTCHA", note + "\nType the letters in the picture."))
                self.assertEqual(ui.state(ui.g("LoginDialog_picture")).reloads, before + 1,
                                 "the file keeps its name, so the client would show the old one")
        ui.event("CONFIRM_CAPTCHA")
        self.assertEqual(ui.dialog()[1], "Type the letters in the picture.")

    def test_it_has_room_and_is_gone_from_the_next_dialog(self):
        ui = self.at_characters()
        ui.event("CONFIRM_CAPTCHA")
        _, top, _, bottom = ui.rect(ui.g("LoginDialog"))
        _, _, _, text_end = ui.rect(ui.g("LoginDialog_text"))
        _, start, _, end = ui.rect(ui.g("LoginDialog_picture"))
        _, box, _, _ = ui.rect(ui.g("LoginDialog_edit1"))
        self.assertTrue(top < text_end < start < end < box < bottom, (top, text_end, start, end, box, bottom))
        ui.click("LoginDialog_cancel")
        ui.event("CONFIRM_PASSWORD")
        self.assertFalse(ui.state(ui.g("LoginDialog_picture")).shown)


class NewNameTest(Case):
    """A character whose name somebody on its new server has already"""

    def ask(self, name="Cherry", before=""):
        ui = self.at_characters(before)
        ui.event("LOGINRENAME_SHOW")
        self.assertEqual(ui.dialog(), ("LOGINRENAME_SHOW", "Choose a new name"))
        type_in(ui, name, enter=True)
        return ui

    def test_it_waits_for_the_server(self):
        ui = self.ask()
        self.assertEqual(ui.asked(), [("SetCharacterName", "Cherry")])
        self.assertEqual(ui.dialog()[0], "LOGINRENAME_SHOW")
        self.assertEqual(ui.state(ui.g("LoginDialog_edit1")).text, "Cherry")
        ui.click("LoginDialog_confirm")
        ui.press("LoginDialog_edit1", "OnEnterPressed")
        self.assertEqual(ui.asked(), [], "once is enough")
        ui.event("LOGINRENAME_SUCCESS")
        self.assertIsNone(ui.dialog())
        # The next character can be named again
        ui.event("LOGINRENAME_SHOW")
        type_in(ui, "Berry")
        ui.click("LoginDialog_confirm")
        self.assertEqual(ui.asked(), [("SetCharacterName", "Berry")])

    def test_a_taken_name_says_so_and_asks_again(self):
        ui = self.ask()
        ui.event("LOGINRENAME_FAILED")
        ui.event("OPEN_LOGIN_DIALOG", "OKAY", "That name is taken")
        self.assertEqual(ui.dialog(), ("OKAY", "That name is taken"))
        ui.click("LoginDialog_cancel")
        self.assertEqual(ui.dialog()[0], "LOGINRENAME_SHOW")
        self.assertEqual(ui.state(ui.g("LoginDialog_edit1")).text, "Cherry")
        type_in(ui, "Berry", enter=True)
        self.assertEqual(ui.asked(), [("SetCharacterName", "Cherry"), ("SetCharacterName", "Berry")])
        # A message later on is only a message
        ui.event("LOGINRENAME_SUCCESS")
        ui.event("OPEN_LOGIN_DIALOG", "OKAY", "The server closes soon")
        ui.click("LoginDialog_cancel")
        self.assertIsNone(ui.dialog())

    def test_another_dialog_after_a_taken_name(self):
        ui = self.ask()
        ui.event("LOGINRENAME_FAILED")
        ui.event("OPEN_LOGIN_DIALOG", "WAITING_QUEUE", "Connecting")
        self.assertEqual(ui.dialog(), ("WAITING_QUEUE", "Connecting"))

    def test_no_name_and_names_the_client_refuses(self):
        for name, answer, text in (("", 0, "CHARACTER_CREATE_NAME_ERR"), ("Cherry", -11, "CHARACTER_RENAME_ERROR"),
                                   ("Cherry", -10, "CHARACTER_NOT_EXIST")):
            with self.subTest(text):
                ui = self.ask(name, f"CLIENT.answer.SetCharacterName = {answer}")
                self.assertEqual(ui.dialog(), ("OKAY", text))
                ui.click("LoginDialog_cancel")
                self.assertEqual(ui.dialog()[0], "LOGINRENAME_SHOW")
                self.assertEqual(ui.state(ui.g("LoginDialog_edit1")).text, name)

    def test_cancel_leaves_the_name_for_later(self):
        ui = self.at_characters()
        ui.event("LOGINRENAME_SHOW")
        ui.click("LoginDialog_cancel")
        self.assertIsNone(ui.dialog())
        self.shows(ui, "LoginCharSelectFrame")


class EnterTest(Case):
    def test_a_zone_that_is_not_there(self):
        ui = self.at_characters()
        ui.run("login.charselect.channel = 2")
        ui.event("OPEN_LOGIN_DIALOG", "SELECT_CHARACTER_ZONENOTEXIST")
        ui.click("LoginDialog_confirm")
        self.assertEqual(list(ui.g("CLIENT").entered.values()), [2])
        self.assertEqual(ui.asked(), [])
        ui.event("OPEN_LOGIN_DIALOG", "SELECT_CHARACTER_ZONENOTEXIST")
        ui.click("LoginDialog_cancel")
        self.assertEqual(ui.asked(), [("CancelEnterWorld",)], "or the next one would go to the first zone too")
        self.assertEqual(len(ui.g("CLIENT").entered), 1)

    def test_the_question_before_the_world(self):
        ui = self.at_characters()
        ui.event("OPEN_LOGIN_DIALOG", "CONFIRM_ENTER_WORLD", "Be nice")
        self.assertEqual(ui.dialog(), ("CONFIRM_ENTER_WORLD", "Be nice"))
        ui.click("LoginDialog_confirm")
        self.assertEqual(list(ui.g("CLIENT").entered.values()), [1])

    def test_dialogs_by_the_clients_own_names(self):
        ui = self.screen()
        for event in ("LOGIN_PASSWORD_FAILED", "LINK_ACTIVATE_WEB"):
            ui.event(event)
            self.assertEqual(ui.dialog()[0], event)
            ui.run("login.dialog.hide(nil, true)")
        ui.event("OPEN_LOGIN_DIALOG", "SOMETHING_NEW", "Text of a newer client")
        self.assertEqual(ui.dialog()[1], "Text of a newer client")
        ui.click("LoginDialog_cancel")
        self.assertIsNone(ui.dialog())
        ui.event("OPEN_LOGIN_DIALOG", "SOMETHING_NEW")
        self.assertIsNone(ui.dialog(), "a box without text or buttons could not be closed")

    def test_fewer_channels_than_the_setting(self):
        ui = self.at_characters("CLIENT.zones = {{'Gaia 1', 1}, {'Gaia 2', 1}}")
        ui.run("login.charselect.channel = 4")
        ui.event("UPDATE_CHARACTER_PARALLEZONE")
        self.assertEqual(ui.run("local _, _, picked = login.charselect.channelsCallback() return picked"), 2)


class CreateTest(Case):
    def test_gifts_for_a_new_character(self):
        ui = self.at_characters()
        ui.run("login.GOTO('charcreate') LoginCharCreateFrame_right_name:SetText('Cherry') login.charcreate.create()")
        self.assertEqual(ui.dialog()[0], "CREATE_CHARACTER")
        ui.event("CHARACTER_CREATE_SUCCESS", "You get |Hitem:31f59 0|h|cffffffff[Phirius Potion]|r|h|Hitem:2|h[Arrow]|h")
        self.shows(ui, "LoginCharSelectFrame")
        self.assertEqual(ui.dialog(), ("OKAY", "You get |cffffffff[Phirius Potion]|r[Arrow]"))

    def test_and_without(self):
        ui = self.at_characters()
        ui.run("login.GOTO('charcreate') LoginCharCreateFrame_right_name:SetText('Cherry') login.charcreate.create()")
        ui.event("CHARACTER_CREATE_SUCCESS")
        self.assertIsNone(ui.dialog())
        self.assertEqual(ui.asked(), [("CreateCharacter", "Cherry")])

    def test_random_names_keep_to_the_settings(self):
        ui = self.at_characters()
        for low, high, shortest, longest in ((6, 6, 6, 6), (12, 8, 8, 8), ("nil", "nil", 4, 16), (1, 99, 4, 16)):
            with self.subTest(low=low, high=high):
                ui.run(f"login.config.charname_min, login.config.charname_max = {low}, {high}")
                lengths = [len(ui.run("return login.charcreate.generateName()")) for _ in range(60)]
                self.assertGreaterEqual(min(lengths), shortest)
                self.assertLessEqual(max(lengths), longest)


class CharacterListTest(Case):
    ROW = "LoginCharSelectFrame_chars_list_1_%d"

    def texts(self, before):
        """The first row's three lines in the Modern and the Classic look"""
        for modern, column in (("true", 3), ("false", 2)):
            ui = self.at_characters("CherrysLoginxml_Settings = {modern_ui = %s} %s" % (modern, before))
            yield ui.state(ui.g(self.ROW % column)).text.split("\n")

    def test_letters_are_not_cut_in_half(self):
        # Each of these takes two bytes in Lua; half of one would not even come back as text here
        before = "CLIENT.characters = {{'%s', 0, 85, 'Champion', 0, '', '%s', nil, 0}}"
        for (shown, _, where), letters, more in zip(self.texts(before % ("\u00fc" * 24, "a" + "\u00e4" * 30)), (18, 21), (24, 21)):
            self.assertEqual(shown, "\u00fc" * letters + "...")
            self.assertIn("a" + "\u00e4" * (more - 1) + "...", where)
        for shown, _, _ in self.texts(before % ("\u00fc" * 20, "Zone")):
            self.assertEqual(shown, "\u00fc" * 20)

    def test_classic_has_room_for_the_longest_class_line(self):
        # "Champion 102/100 Warlock" is 140.2 wide in the game's own letters; wrapped, it would push out the zone
        for editing, column in (("false", 2), ("true", 3)):
            with self.subTest(editing=editing):
                ui = self.at_characters("CherrysLoginxml_Settings = {modern_ui = false, character_order_edit = %s}" % editing)
                left, _, right, _ = ui.rect(ui.state(ui.g(self.ROW % column)).parts.normalText)
                self.assertGreaterEqual(right - left, 142)

    def test_the_time_until_a_character_is_gone(self):
        before = "CLIENT.characters = {{'Ann', 0, 85, 'Champion', 0, '', 'Zone', 72 * 3600 + 61, 0}}"
        for lines in self.texts(before):
            self.assertIn("72:01:01", lines[2])

    def test_a_client_without_peak_levels(self):
        before = ("CLIENT.characters = {{'Ann', 0, 10, 'Champion', 0, '', 'Zone'}, {'Bea', 0, 85, 'Mage', 0, '', 'Zone'}} "
                  "CherrysLoginxml_Settings.character_sort = true")
        for lines in self.texts(before):
            self.assertEqual(lines[0], "Bea")

    def test_the_accounts_own_character_is_picked(self):
        name = "\u00c4rger"
        for entry, picked in ((name + "/farm", 3), ("bea (mail)", 2), ("Nobody", 1), ("", 1)):
            with self.subTest(entry):
                ui = self.screen("CLIENT.characters = {{'Ann', 0, 9, 'Mage', 0, '', 'Zone', nil, 0}, "
                                 "{'Bea', 0, 9, 'Mage', 0, '', 'Zone', nil, 0}, {'%s', 0, 9, 'Mage', 0, '', 'Zone', nil, 0}}"
                                 % name)
                ui.run("login.setLoginData(nil, nil, nil, {Gaia = {'%s'}})" % entry)
                pick(ui, "Gaia")
                ui.run("CLIENT.arrive()")
                self.assertEqual(ui.run("return login.charselect.selected"), picked)


class AccountListTest(Case):
    LISTS = ACCOUNTS % ", ".join("[%d] = {_title = 'List %d', {acc = 'ann'}}" % (i, i) for i in range(1, 24))

    def lines(self, ui):
        shown = []
        for i in range(1, 11):
            line = ui.state(ui.g(f"LoginTooltipTextLeft{i}"))
            if line.shown:
                shown.append(line.text)
        return shown

    def config(self, **values):
        code = "local config = CLIENT_LOADFILE('interface/loginxml/data/config.lua')() "
        code += " ".join(f"config.{key} = {value}" for key, value in values.items())
        return f"CLIENT.files['interface/loginxml/data/config.lua'] = function() {code} return config end "

    def test_columns_out_of_range(self):
        for columns, lists in ((9, 10), (0, 2), (-3, 2), (3, 6)):
            with self.subTest(columns=columns):
                ui = LoginUI(before=self.LISTS + self.config(account_columns=columns))
                self.made.append(ui)
                ui.event("SET_LOGIN_SCREEN", "login")
                shown = [i for i in range(1, 11) if ui.visible(ui.g(f"LoginAccountFrame_{i}"))]
                self.assertEqual(shown, list(range(1, lists + 1)))

    def test_a_pages_tooltip_names_all_its_lists_and_no_other(self):
        ui = LoginUI(before=self.LISTS)
        self.made.append(ui)
        ui.event("SET_LOGIN_SCREEN", "login")
        ui.press("LoginAccountFrame_pages_list_2_1", "OnEnter")
        self.assertEqual(self.lines(ui), ["Page: 2", "\n".join(f"List {i} ({i})" for i in range(11, 21))])
        ui.run("for i = 1, 10 do login.account.accountData[i]._title = nil end")
        ui.press("LoginAccountFrame_pages_list_1_1", "OnEnter")
        self.assertEqual(self.lines(ui), ["Page: 1"])

    def test_an_accounts_tooltip_has_room_for_all_its_characters(self):
        names = ", ".join(f"'Alt{i}'" for i in range(12))
        ui = LoginUI(before=ACCOUNTS % ("[1] = {{acc = 'ann', srv_sel = 'Gaia', chars = {Gaia = {%s}}}}" % names))
        self.made.append(ui)
        ui.event("SET_LOGIN_SCREEN", "login")
        ui.press("LoginAccountFrame_1_list_1_1", "OnEnter")
        self.assertEqual(self.lines(ui)[-1], "Gaia\n" + "\n".join(f"-> Alt{i}" for i in range(12)))


class DebugWindowTest(Case):
    def test_only_spaces_are_no_command(self):
        ui = self.screen()
        for text in ("   ", "login.nothing = 1", "s"):
            ui.run(f"LoginDebugFrame_cmd:SetText('{text}')")
            ui.press("LoginDebugFrame_cmd", "OnEnterPressed")
        self.assertEqual(ui.state(ui.g("LoginDebugFrame_cmd")).history, "login.nothing = 1\ns\n")


if __name__ == "__main__":
    unittest.main()
