"""Global Bank in the stand-in for the game (gbank_client): what is in a character's save file after each way out of a
session, what it reads and when, the mail it keeps, and its window."""
import unittest

from gbank_client import Bank, records

SOL = ("zBag/Libs/Sol/LibStub.lua", "zBag/Libs/Sol/Sol.lua")
MAIL_MOD = ("UltimateMailMod/Library/Colors.lua", "UltimateMailMod/Library/Tools.lua")


def tips(bank, name="Cherry"):
    return dict(record.split("~", 1) for record in (bank.kept("Tips", name) or "").split("`") if record)


class SaveFileTest(unittest.TestCase):
    """Every character's file says what it had when its session ended."""

    def whole(self, bank, name="Cherry", server="Aruna"):
        self.assertEqual(bank.saved(name, server).owned, bank.owned(name, server))

    def test_logout_and_reload_keep_everything_of_the_last_moment(self):
        bank = Bank()
        for leave in (bank.logout, bank.reload, lambda: bank.reload(typed=True)):
            with self.subTest(leave=leave):
                if bank.g.left:
                    bank.enter("Cherry")
                bank.seconds(20)
                bank.g.SetBag(7, bank.eval("{ item = 'ring', stats = { 1, 4 }, plus = 2 }"))
                bank.g.SetGold(bank.g.Me().gold + 5)
                if leave != bank.logout:
                    bank.seconds(20)  # the typed command tells nobody
                leave()
                self.whole(bank)
                self.assertEqual(tips(bank), bank.tips())

    def test_the_last_gold_is_there_when_the_server_ends_the_session(self):
        bank = Bank()
        bank.seconds(20)
        bank.g.Loot("ore", 8)
        bank.seconds(4)
        bank.g.SetGold(777)
        bank.kick()
        self.whole(bank)

    def test_gold_spent_during_the_countdown_of_a_logout(self):
        bank = Bank()
        bank.seconds(20)
        bank.g.Logout()
        bank.seconds(9.9)
        bank.g.SetGold(12)
        bank.seconds(0.2)
        self.assertTrue(bank.g.left)
        self.assertEqual(bank.saved().gold, 12)

    def test_characters_of_one_name_on_two_servers_keep_their_own(self):
        bank = Bank()
        for gold, server in enumerate(("Aruna", "Muinin", "Aruna", "Muinin", "Aruna"), 1):
            if bank.g.left:
                bank.enter("Cherry", server)
            bank.seconds(20)
            bank.g.SetGold(gold)
            bank.logout()
            self.whole(bank, server=server)
            self.assertEqual(tips(bank), bank.tips(server=server))
            if gold > 1:
                self.whole(bank, server="Muinin" if server == "Aruna" else "Aruna")
        self.assertEqual(bank.saved(server="Muinin").bag[1][:2], (3, "Blütenharz"))

    def test_a_character_without_a_file_starts_with_nothing_of_the_last_ones(self):
        bank = Bank()
        bank.run("PEOPLE['Cherry@Aruna'].mails = { { from = 'Ann', subject = 'Hi', gold = 9, days = 3 } }")
        bank.g.OpenMail()
        bank.seconds(20)
        bank.g.SendMail("Berry", "Letter", "")
        bank.seconds(8)
        bank.slash("probe")
        bank.run("GlobalBank.SetNote('Cherry', 'mine')")
        bank.logout()
        self.assertIn("N~Ann", bank.kept("Mail"))
        bank.enter("Berry")
        bank.g.SetGold(701)
        bank.kick()  # before anything of Berry was read
        self.assertEqual(bank.g.FILES["Berry"].strip(), "")
        bank.enter("Berry")
        bank.seconds(20)
        bank.logout()
        self.whole(bank, "Berry")
        self.assertIsNone(bank.kept("Mail", "Berry"))
        self.assertNotIn("Cherry", bank.g.FILES["Berry"])
        self.assertIn("O~", bank.kept("Mail"), "Cherry's file is as it was")

    def test_switched_off_it_saves_no_other_characters_data(self):
        bank = Bank()
        bank.seconds(20)
        bank.logout()
        bank.enter("Berry")
        bank.seconds(20)
        bank.logout()
        before = bank.g.FILES["Berry"]
        bank.g.switchedOff = True
        bank.enter("Cherry")
        bank.seconds(20)
        bank.logout()
        bank.enter("Berry")
        for command in ("", "refresh", "size reset"):
            bank.slash(command)
        bank.seconds(20)
        bank.logout()
        self.assertEqual(bank.g.FILES["Berry"], before)
        bank.enter("Käthe")
        bank.seconds(20)
        bank.logout()
        self.assertEqual(bank.g.FILES["Käthe"].strip(), "")

    def test_a_name_or_server_known_only_later(self):
        saves = {}
        for server in ("Muinin", "Aruna"):
            bank = Bank(server=server, saves=saves)
            bank.seconds(20)
            bank.logout()
            saves = {"Cherry": bank.g.FILES["Cherry"]}
        self.assertEqual(bank.saved(server="Aruna").gold, 1234567)
        for unknown in ("nameUnknown", "serverUnknown"):
            with self.subTest(unknown=unknown):
                bank = Bank(server="Muinin", saves=saves, start=False)
                bank.g[unknown] = True
                bank.g.SendEvent("VARIABLES_LOADED")
                bank.seconds(1)
                bank.g[unknown] = False
                bank.g.SendEvent("LOADING_END")
                bank.seconds(20)
                bank.g.SetGold(43)
                bank.logout()
                self.whole(bank, server="Muinin")
                self.assertEqual(bank.saved().gold, 1234567)

    def test_items_that_change_in_their_place_and_items_that_move(self):
        bank = Bank()
        for change in ("Me().bag[2].plus = 4", "Me().bag[2].stats = { 4 }", "Me().bag[1].count = 19", "Me().bag[2].bound = true",
                       "Me().bag[4], Me().bag[5] = Me().bag[5], nil", "Me().bag[1], Me().bag[2] = Me().bag[2], Me().bag[1]"):
            with self.subTest(change=change):
                bank.seconds(20)
                bank.run(change + " SetBag(60, nil)")
                bank.seconds(5)
                bank.kick()
                self.whole(bank)
                bank.enter("Cherry")

    def test_what_the_link_of_a_piece_of_gear_says(self):
        bank = Bank()
        bank.seconds(20)
        said = [bank.eval(f"GlobalBank.Parse(GlobalBank_Char).bag[2].gear.{key}") for key in ("plus", "tier", "freeSlots", "dura", "maxDura")]
        self.assertEqual(said, [3, 2, 1, 100, 100])

    def test_a_worn_item_that_wears_out(self):
        bank = Bank()
        bank.seconds(20)
        bank.run("Me().worn.MainHandSlot.dura = 40; SetBag(60, nil)")
        bank.seconds(5)
        bank.kick()
        self.assertIn("E~15~1~MainHand~Long Sword~interface/icons/sword.dds~40~100~2", bank.kept("Char"))
        self.assertEqual(tips(bank), bank.tips())

    def test_what_ran_out_in_the_closed_bank_is_gone_at_a_logout(self):
        bank = Bank()
        bank.seconds(20)
        bank.run("Me().bank[201] = nil")  # the game tells nobody
        bank.logout()
        self.assertNotIn(201, bank.saved().bank)
        self.whole(bank)

    def test_a_logout_right_after_the_login_has_every_tooltip(self):
        bank = Bank()
        for slot in range(10, 30):
            bank.g.SetBag(slot, bank.eval("{ item = 'ring', plus = %d }" % (slot % 24)))
        bank.seconds(0.2)
        bank.logout()
        self.assertEqual(tips(bank), bank.tips())

    def test_a_kick_right_after_the_login_leaves_no_tooltip_of_the_other_server(self):
        bank = Bank()
        bank.seconds(20)
        bank.logout()
        bank.enter("Cherry", "Muinin")
        bank.seconds(1)
        bank.kick()
        self.assertEqual(tips(bank), {})
        self.whole(bank)

    def test_a_file_with_another_characters_data_is_put_right(self):
        bank = Bank()
        bank.seconds(20)
        bank.logout()
        # as a version before 1.6.16 could leave it
        bank = Bank("Berry", saves={"Berry": bank.g.FILES["Cherry"]})
        bank.kick()
        self.assertNotIn("Cherry", bank.g.FILES["Berry"])


class LeavingTest(unittest.TestCase):
    """The functions that end a session are wrapped, by other addons too: each still does its work once."""

    WRAPPER = """
      calls = 0
      function WrapAgain() local last = Logout; Logout = function(...) calls = calls + 1; return last(...) end end
      WrapAgain()"""

    def leaves(self, bank):
        bank.run("SetGold(99)")
        bank.logout()
        self.assertEqual(bank.saved().gold, 99)

    def test_an_addon_that_wraps_logout_after_it(self):
        bank = Bank()
        for typed in (False, True, True):
            bank.run(self.WRAPPER)
            bank.seconds(20)
            bank.reload(typed)
        bank.seconds(20)
        self.leaves(bank)
        self.assertEqual(bank.g.calls, 3)

    def test_two_addons_that_wrap_again_and_again_come_to_an_end(self):
        bank = Bank()
        bank.run(self.WRAPPER)
        for i in range(60):
            bank.g.SetBag(9, bank.eval("{ item = 'ore', count = %d }" % (i + 1)))
            bank.seconds(4)
            bank.run("WrapAgain()")
        self.assertEqual(bank.eval("GlobalBank.hooked.Logout"), bank.eval("GlobalBank.HOOK_MAX"))
        self.leaves(bank)

    def test_a_logout_that_is_called_off_and_the_next_one(self):
        # Sol puts the game's own functions back at a logout, and its hooks once it is called off
        for before, after in (((), ()), (SOL, ()), ((), MAIL_MOD), (SOL, MAIL_MOD)):
            with self.subTest(before=before, after=after):
                bank = Bank(before=before, after=after,
                            setup="CherrysKit_Paths.UltimateMailMod = 'Interface/AddOns/CherrysKit/UltimateMailMod/'")
                for _ in range(2):
                    bank.seconds(20)
                    bank.g.Logout()
                    bank.seconds(3)
                    bank.g.CancelLogout()
                    bank.g.SetBag(8, bank.eval("{ item = 'potion', count = 4 }"))
                    bank.seconds(20)
                    bank.reload(typed=True)
                bank.seconds(20)
                bank.g.SetBag(8, bank.eval("{ item = 'potion', count = 5 }"))
                self.leaves(bank)
                self.assertEqual(bank.saved().owned, bank.owned())

    def test_a_reload_right_after_a_logout_that_was_called_off(self):
        bank = Bank(before=SOL)
        for count in range(1, 9):  # more often than it makes new wrappers
            bank.seconds(20)
            bank.g.Logout()
            bank.seconds(3)
            bank.g.CancelLogout()
            bank.g.SetBag(8, bank.eval("{ item = 'potion', count = %d }" % count))
        bank.g.ReloadUI()
        self.assertEqual(bank.saved().owned, bank.owned())

    def test_it_reads_once_for_one_logout_however_often_it_is_wrapped(self):
        bank = Bank()
        for _ in range(3):
            bank.run(self.WRAPPER)
            bank.g.Loot("ore", 1)
            bank.seconds(20)
        self.assertGreater(bank.eval("GlobalBank.hooked.Logout"), 2)
        bank.g.asked.bag = 0
        bank.g.Logout()
        self.assertEqual(bank.g.asked.bag, 180)
        # and again for the next one
        bank.seconds(5)
        bank.g.CancelLogout()
        bank.g.asked.bag = 0
        bank.g.Logout()
        self.assertEqual(bank.g.asked.bag, 180)

    def test_alone_it_wraps_each_function_once(self):
        bank = Bank()
        bank.run("first = { Logout, ReloadUI, SendMail, CloseMail, SetSendMailMoney }")
        for typed in (False, True):
            bank.g.Loot("ore", 1)
            bank.seconds(20)
            bank.reload(typed)
        self.assertTrue(bank.eval("Logout == first[1] and ReloadUI == first[2] and SendMail == first[3] and CloseMail == first[4] "
                                  "and SetSendMailMoney == first[5]"))


class WhenItReadsTest(unittest.TestCase):
    """Reading costs time and memory: it waits for a quiet moment, and only does what is needed."""

    def setUp(self):
        self.bank = Bank()
        self.bank.seconds(20)
        self.bank.g.asked.bag = self.bank.g.asked.bank = self.bank.g.asked.tip = 0

    def test_loot_is_read_once_things_are_quiet(self):
        bank = self.bank
        for _ in range(5):
            bank.g.Loot("ore", 1)
            bank.seconds(1)
        self.assertEqual(bank.g.asked.bag, 0)
        bank.seconds(4)
        self.assertEqual(bank.g.asked.bag, 180)
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).bag[2].name"), "Long Sword")
        # but it doesn't wait for ever
        for _ in range(40):
            bank.g.Loot("ore", 1)
            bank.seconds(1)
        self.assertIn(bank.g.asked.bag, (3 * 180, 4 * 180))

    def test_a_fight_is_waited_out_with_the_window_closed(self):
        bank = self.bank
        char = bank.g.GlobalBank_Char
        bank.g.fighting = True
        for _ in range(60):
            bank.g.Loot("ore", 1)
            bank.g.SetGold(bank.g.Me().gold + 3)
            bank.seconds(1)
        self.assertEqual((bank.g.asked.bag, bank.g.GlobalBank_Char), (0, char))
        bank.g.fighting = False
        bank.seconds(8)
        self.assertEqual(bank.g.asked.bag, 180)
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).money"), 1234567 + 180)

    def test_a_fight_without_end_is_not(self):
        bank = self.bank
        bank.g.fighting = True
        bank.g.Loot("ore", 1)
        bank.seconds(310, 0.1)
        self.assertEqual(bank.g.asked.bag, 180)

    def test_with_the_window_open_a_fight_changes_nothing(self):
        bank = self.bank
        bank.slash()
        bank.g.fighting = True
        bank.g.asked.bag = 0
        bank.g.Loot("ore", 1)
        bank.seconds(4)
        self.assertEqual(bank.g.asked.bag, 180)

    def test_gold_alone_reads_no_bag_and_is_written_once(self):
        bank = self.bank
        bank.run("writes = 0; local save = GlobalBank.Save; GlobalBank.Save = function() writes = writes + 1; save() end")
        for i in range(20):
            bank.g.SetGold(i)
            bank.seconds(0.1)
        self.assertEqual((bank.g.asked.bag, bank.g.writes), (0, 0))
        bank.seconds(5)
        self.assertEqual((bank.g.asked.bag, bank.g.writes), (0, 1))
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).money"), 19)

    def test_the_bank_is_read_when_it_can_have_changed(self):
        bank = self.bank
        bank.g.Loot("ore", 1)
        bank.seconds(5)
        self.assertEqual((bank.g.asked.bag, bank.g.asked.bank), (180, 0))
        bank.g.OpenBank()
        bank.seconds(2)
        self.assertEqual(bank.g.asked.bank, 300)
        # nothing tells of an item moved inside the bank
        bank.g.MoveInBank(1, 40)
        for close in ("BankFrame:Hide()", "away = true"):
            with self.subTest(close=close):
                bank.run(close)
                bank.seconds(3)
                self.assertFalse(bank.g.BankIsOpen())
                bank.g.away = False
                self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).bank[2].slot"), 40 if "Hide" in close else 41)
                bank.g.OpenBank()
                bank.seconds(2)
                bank.g.MoveInBank(40, 41)

    def test_a_bank_window_that_stays_open_when_the_player_walks_away(self):
        bank = self.bank
        bank.run("BankFrame:UnregisterEvent('BANK_CLOSE')")
        bank.g.OpenBank()
        bank.seconds(5)
        bank.g.MoveInBank(1, 40)
        bank.g.asked.bank = 0
        bank.g.asked.bag = 0
        bank.g.away = True  # the game says so five times a second
        bank.seconds(20)
        self.assertTrue(bank.g.BankIsOpen())
        self.assertEqual((bank.g.asked.bag, bank.g.asked.bank), (180, 300))
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).bank[2].slot"), 40)

    def test_a_rented_bank_page(self):
        bank = self.bank
        bank.g.RentBankPage()
        bank.seconds(5)
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).bankMax"), 80)

    def test_tooltips_come_a_few_at_a_time_and_only_new_ones(self):
        bank = self.bank
        for slot in range(10, 34):
            bank.g.SetBag(slot, bank.eval("{ item = 'ring', plus = %d }" % (slot % 24)))
        most, asked = 0, 0
        for _ in range(500):
            bank.pictures()
            most, asked = max(most, bank.g.asked.tip - asked), bank.g.asked.tip
        self.assertEqual(most, bank.eval("GlobalBank.TIPS_AT_ONCE"))
        self.assertEqual(asked, 24)
        bank.logout()
        self.assertEqual(tips(bank), bank.tips())
        self.assertEqual(bank.g.asked.tip, 24 + 2, "what is worn is read again at a logout")

    def test_tooltips_of_items_that_are_gone_are_forgotten(self):
        bank = self.bank
        count = "(function() local n = 0; for _ in pairs(GlobalBank.tipCache) do n = n + 1 end return n end)()"
        self.assertEqual(bank.eval(count), 3)
        for plus in range(1, 9):
            bank.g.SetBag(2, bank.eval("{ item = 'sword', plus = %d }" % plus))
            bank.seconds(5)
            self.assertEqual(bank.eval(count), 3)

    def test_reading_leaves_the_games_comparison_tooltips_alone(self):
        bank = self.bank
        # as when the mouse rests on a sword in the bag
        bank.run("GameTooltip:SetHyperLink(Link({ item = 'sword' }))")
        self.assertTrue(bank.shown("GameTooltip1"))
        bank.g.SetBag(20, bank.eval("{ item = 'ring', plus = 5 }"))
        bank.seconds(10)
        self.assertTrue(bank.shown("GameTooltip1"))
        self.assertIn("Long Sword + 12", bank.eval("TipText(GameTooltip1)"))
        bank.run("GameTooltip:Hide(); GameTooltip1:Hide()")
        bank.seconds(3)
        self.assertIn("B20~", bank.g.GlobalBank_Tips)
        self.assertFalse(bank.shown("GameTooltip1") or bank.shown("GameTooltip2"))

    def test_a_tooltip_goes_on_below_the_line_above_a_sets_pieces(self):
        text = dict(record.split("~", 1) for record in self.bank.g.GlobalBank_Tips.split("`"))
        self.assertIn("^808080=Iron Set (1/2)^808080=Iron Helmet^808080=Iron Boots", text["B5"])
        self.assertIn("^ffffff=Forged in Logar. Sharp.", text["B2"], "a line break in it is a space")


class MailTest(unittest.TestCase):
    """The mailbox as it last was, and the mail that went."""

    def setUp(self):
        self.bank = Bank()
        self.bank.run("""
          PEOPLE['Cherry@Aruna'].mails = {
            { from = 'Ann', subject = 'Gold', gold = 5000, days = 6 },
            { from = 'Shop', subject = 'Diamonds', account = 30, days = 5 },
            { from = 'Shop', subject = 'Rubies', bonus = 40, days = 4 },
            { from = 'Ben', subject = 'Pay me', cod = 900, items = 1, days = 2 },
            { from = 'Ann', subject = 'Letter', days = 1009 / 1440, read = true },
            { from = 'Ann', subject = 'Ore', items = 2, gold = 7, days = 3, returned = true } }""")
        self.bank.seconds(20)

    def box(self):
        return [r[1:] for r in records(self.bank.g.GlobalBank_Mail) if r[0] == "N"]

    def sent(self):
        return [r[2:] for r in records(self.bank.g.GlobalBank_Mail) if r[0] == "O"]

    def open(self):
        self.bank.g.OpenMail()
        self.bank.seconds(5)

    def test_the_whole_list_is_read_once_it_is_there(self):
        bank = self.bank
        bank.g.OpenMail()
        for _ in range(300):
            bank.pictures()
            self.assertIn(len(self.box()), (0, 6))
        bank.seconds(6)
        self.assertEqual(self.box(), [
            ["Ann", "Gold", "5000", "0", "0", "0", "8640", "u"], ["Shop", "Diamonds", "0", "30", "0", "0", "7200", "u"],
            ["Shop", "Rubies", "0", "0", "0", "0", "5760", "u"], ["Ben", "Pay me", "0", "0", "900", "1", "2880", "u"],
            ["Ann", "Letter", "0", "0", "0", "0", "1009", ""], ["Ann", "Ore", "7", "0", "0", "2", "4320", "ur"]])
        # mails, gold, mails with items, days until the first of them that holds something is gone
        self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).mail.gold"), 5007)
        self.assertEqual([bank.eval("GlobalBank.Parse(GlobalBank_Char).mail." + key) for key in ("mails", "items", "days")], [6, 2, 2])

    def test_what_changes_without_an_event_is_read_before_the_list_goes(self):
        self.open()
        self.bank.run("DeleteInboxItem(5); ReturnInboxItem(4); GetInboxText(1)")
        self.bank.run("MailFrame:Hide()")
        self.assertEqual([mail[1] for mail in self.box()], ["Gold", "Diamonds", "Rubies", "Ore"])
        self.assertEqual(self.box()[0][-2:], ["4319", ""], "opening it cut its time")
        self.bank.logout()
        self.assertEqual(self.bank.saved().mail[:3], ["4", "5007", "1"], "the closed mailbox has no list any more")

    def test_walking_away_and_a_list_that_never_came(self):
        bank = self.bank
        self.open()
        bank.run("DeleteInboxItem(5); away = true")
        bank.seconds(1)
        self.assertFalse(bank.g.MailboxIsOpen())
        self.assertEqual(len(self.box()), 5)
        bank.run("away = false; mailDelay = 9")
        bank.g.OpenMail()
        bank.seconds(1)
        bank.run("MailFrame:Hide()")
        bank.seconds(20)
        self.assertEqual(len(self.box()), 5)

    def test_an_empty_mailbox(self):
        self.bank.run("Me().mails = {}")
        self.open()
        self.bank.seconds(5)
        self.assertRegex(self.bank.g.GlobalBank_Mail, r"^I~\d+~0$")

    def test_emptying_many_mails_reads_and_writes_the_list_once(self):
        bank = self.bank
        bank.run("local mails = {}; for i = 1, 100 do mails[i] = { from = 'Ann', subject = 'n' .. i, gold = i, days = 3 } end Me().mails = mails "
                 "writes, reads = 0, 0 "
                 "local save, header = GlobalBank.SaveMail, GetInboxHeaderInfo "
                 "GlobalBank.SaveMail = function() writes = writes + 1; save() end "
                 "GetInboxHeaderInfo = function(i) reads = reads + 1; return header(i) end")
        self.open()
        bank.seconds(10)
        bank.run("writes, reads = 0, 0")
        for i in range(20):
            bank.g.TakeInboxItem(i + 1)
            bank.seconds(0.5)
        self.assertEqual((bank.g.writes, bank.g.reads), (0, 0))
        bank.seconds(10)
        self.assertEqual((bank.g.writes, bank.g.reads), (1, 100))
        self.assertEqual([mail[2] for mail in self.box()], ["0"] * 20 + [str(i) for i in range(21, 101)])
        # but it isn't put off for ever: the server can end the session at any time
        for i in range(80):
            bank.g.TakeInboxItem(i + 21)
            bank.seconds(0.5)
        self.assertIn(bank.g.reads, (3 * 100, 4 * 100))

    def test_what_went_is_kept_and_what_was_refused_is_not(self):
        bank = self.bank
        self.open()
        # the money that was set last counts, as in the game
        bank.run("SetSendMailCOD(300, 0); SetSendMailMoney(50, 0); SendMail(' Berry ', 'One', '')")
        bank.run("SendMail('Ann', 'Too soon', '')")
        bank.seconds(1)
        bank.run("SendMail('Cherry', 'To myself', ''); SendMail('Ann', 'At once', '')")
        bank.seconds(1)
        bank.run("SetSendMailMoney(60, 0); SetSendMailCOD(80, 0); cursor = 1; ClickSendMailItemButton(1) "
                 "cursor = 5; ClickSendMailItemButton(2); mailAnswer = 'refused'; SendMail('Ann', 'Two', '')")
        bank.seconds(1)
        bank.run("mailAnswer = 'ok'; SendMail('Ann', 'Two again', '')")
        bank.seconds(1)
        bank.run("SendMail('Ann', 'Three', '')")
        bank.seconds(8)
        self.assertEqual([m["subject"] for m in bank.g.delivered.values()], ["One", "At once", "Two again", "Three"])
        self.assertEqual([mail[:6] for mail in self.sent()], [
            ["Berry", "One", "50", "0", "0", ""], ["Ann", "At once", "0", "0", "0", ""], ["Ann", "Two again", "0", "0", "80", "Healing Potion x20"],
            ["Ann", "Three", "0", "0", "0", ""]])
        self.assertEqual({mail[6] for mail in self.sent()}, {"1"}, "one after another they are one send")

    def test_the_gold_of_a_failed_mail_is_there_for_the_next_characters_mail(self):
        bank = self.bank
        self.open()
        bank.run("SetSendMailMoney(70, 0); mailAnswer = 'refused'; SendMail('Ann', 'One', '')")
        bank.seconds(1)
        bank.logout()
        bank.enter("Berry")
        self.open()
        bank.run("mailAnswer = 'ok'; SendMail('Ann', 'Two', '')")
        bank.seconds(8)
        self.assertEqual([m["gold"] for m in bank.g.delivered.values()], [70])
        self.assertEqual([mail[1:3] for mail in self.sent()], [["Two", "70"]])

    def test_a_mail_without_an_answer_blocks_no_other(self):
        bank = self.bank
        self.open()
        bank.run("mailAnswer = 'closed'; SendMail('Ann', 'Lost', '')")
        bank.seconds(1)
        bank.run("mailAnswer = 'ok'")
        self.open()
        bank.run("SendMail('Ann', 'Next', '')")
        bank.seconds(8)
        self.assertEqual([mail[1] for mail in self.sent()], ["Next"])
        # should the game take the next one without a word about the last
        bank.run("mailAnswer = 'nothing'; SendMail('Ann', 'Lost too', ''); UnlockMail()")
        bank.seconds(16)
        bank.run("mailAnswer = 'ok'; SendMail('Ann', 'Last', '')")
        bank.seconds(8)
        self.assertEqual([mail[1] for mail in self.sent()], ["Next", "Last"])

    def test_the_mailbox_and_the_sends_go_on_after_a_reload(self):
        bank = self.bank
        self.open()
        for subject in ("One", "Two"):
            bank.run(f"SendMail('Ann', '{subject}', '')")
            bank.seconds(5)
            bank.run("MailFrame:Hide()")
            bank.reload(typed=subject == "One")
            bank.seconds(20)
            self.assertEqual(bank.saved().mail[:3], ["6", "5007", "2"])
            self.assertEqual(bank.eval("GlobalBank.Parse(GlobalBank_Char).mail.mails"), 6)
            self.open()
        self.assertEqual([(mail[1], mail[6]) for mail in self.sent()], [("One", "1"), ("Two", "2")])

    def test_a_mailbox_opened_right_after_the_login(self):
        bank = self.bank
        self.open()
        bank.logout()
        bank.enter("Cherry")
        for unknown in (False, True):
            with self.subTest(unknown=unknown):
                bank.seconds(20)
                bank.logout()
                bank.run("table.remove(PEOPLE['Cherry@Aruna'].mails)")
                bank.start = lambda: None
                bank.enter("Cherry")
                del bank.start
                bank.g.nameUnknown = unknown
                bank.g.SendEvent("VARIABLES_LOADED")
                bank.g.nameUnknown = False
                bank.g.SendEvent("LOADING_END")
                bank.g.OpenMail()
                bank.seconds(1.5)
                bank.run("MailFrame:Hide()")
                bank.seconds(20)
                self.assertEqual(len(self.box()), 4 if unknown else 5)

    def test_a_mail_sent_before_the_first_snapshot(self):
        bank = self.bank
        bank.logout()
        bank.start = lambda: None
        bank.enter("Cherry")
        bank.g.nameUnknown = True
        bank.g.SendEvent("VARIABLES_LOADED")
        bank.g.nameUnknown = False
        bank.g.SendEvent("LOADING_END")
        bank.g.OpenMail()
        bank.seconds(1)
        bank.run("SendMail('Ann', 'Quick', '')")
        bank.seconds(20)
        self.assertEqual([mail[1] for mail in self.sent()], ["Quick"])

    def test_a_group_mail_is_not_taken_for_the_mail_before_it(self):
        bank = self.bank
        self.open()
        bank.run("mailAnswer = 'refused'; SendMail('Ann', 'One', '')")
        bank.seconds(1)
        bank.run("mailAnswer = 'ok'; SendGroupMail()")
        bank.seconds(2)
        bank.run("SendMail('Ann', 'Refused here', '')")
        bank.seconds(12)
        self.assertEqual(bank.g.refusedHere, 1)
        self.assertEqual(self.sent(), [])
        bank.run("SendMail('Ann', 'Two', '')")
        bank.seconds(8)
        self.assertEqual([mail[1] for mail in self.sent()], ["Two"])

    def test_a_bound_item_that_a_slot_refuses_keeps_the_one_in_it(self):
        bank = self.bank
        self.open()
        bank.run("cursor = 2; ClickSendMailItemButton(1); cursor = 5; ClickSendMailItemButton(1); cursor = nil; SendMail('Ann', 'Sword', '')")
        bank.seconds(8)
        name, item, count, icon, plus, tier, stats, runes = self.sent()[0][7].split("*")
        self.assertEqual((name, item, plus, tier), ("Long Sword", "210001", "3", "2"))
        self.assertEqual((stats, runes), ("Stamina +10;Strength +12;Dexterity +7", "Fury I"))

    def test_an_item_put_on_a_mail_behind_its_back_keeps_its_own_stats(self):
        bank = self.bank
        self.open()
        # an addon that kept the game's own function from before
        bank.run("SetBag(6, { item = 'sword', plus = 9 }); cursor = 2; ClickSendMailItemButton(1); cursor = 1; RawClickSendMailItemButton(1) "
                 "cursor = nil; SendMail('Ann', 'Potion', '')")
        bank.seconds(1)
        bank.run("cursor = 2; ClickSendMailItemButton(1); MailFrame:Hide()")
        self.open()
        bank.run("cursor = 6; RawClickSendMailItemButton(1); SendMail('Ann', 'Sword', '')")
        bank.seconds(8)
        self.assertEqual([m["items"][1]["item"] for m in bank.g.delivered.values()], ["potion", "sword"])
        self.assertEqual([mail[7].split("*")[:2] + mail[7].split("*")[4:] for mail in self.sent()],
                         [["Healing Potion", "n:Healing Potion", "0", "0", "", ""], ["Long Sword", "n:Long Sword", "0", "0", "", ""]])

    def test_ten_full_items_are_never_cut_in_the_middle(self):
        bank = self.bank
        bank.run("STATS[1] = string.rep('ä', 30) for i = 1, 10 do Me().bag[40 + i] = { item = 'sword', plus = i, stats = { 1, 1, 1, 1, 1, 1 } } end")
        bank.run("ITEMS.sword.name = 'x' .. string.rep('ü', 11)")
        self.open()
        bank.run("for i = 1, 10 do cursor = 40 + i; ClickSendMailItemButton(i) end SendMail('Ann', 'Ten', '')")
        bank.seconds(8)
        mail = self.sent()[0]
        details = mail[7].split("^")
        self.assertEqual([item.split("*")[4] for item in details], [str(i) for i in range(1, 11)])
        self.assertEqual({len(item.split("*")) for item in details}, {8})
        self.assertEqual(len(mail[5].encode()), 159, "the last letter that fits, not half of the next")

    def test_the_last_moments_are_in_the_file(self):
        bank = self.bank
        self.open()
        bank.run("SetSendMailMoney(5, 0); SendMail('Ann', 'Last', '')")
        bank.seconds(0.5)
        bank.kick()
        kept = bank.kept("Mail")
        self.assertEqual([r[3] for r in records(kept) if r[0] == "O"], ["Last"])
        bank.enter("Cherry")
        self.open()
        bank.seconds(10)
        bank.run("DeleteInboxItem(5)")
        bank.logout()
        self.assertEqual(len([r for r in records(bank.kept("Mail")) if r[0] == "N"]), 5)
        self.assertEqual([r[3] for r in records(bank.kept("Mail")) if r[0] == "O"], ["Last"])


class WindowTest(unittest.TestCase):
    def setUp(self):
        bank = self.bank = Bank()
        for name, server in (("Berry", "Aruna"), ("Cherry", "Muinin"), ("Käthe", "Aruna"), ("Cherry", "Aruna")):
            bank.seconds(20)
            bank.logout()
            bank.helper()
            bank.enter(name, server)
        bank.seconds(20)

    def open(self):
        self.bank.slash()
        self.assertTrue(self.bank.shown("GlobalBankFrame"))

    def test_it_is_drawn_once_when_it_opens(self):
        bank = self.bank
        bank.run("draws = 0; local draw = GlobalBank.Draw; GlobalBank.Draw = function() draws = draws + 1; draw() end")
        self.open()
        self.assertEqual(bank.g.draws, 1)
        self.assertEqual(bank.rows, ["[-] No account (3)", "Cherry", "Käthe", "Berry"])

    def test_the_others_take_no_memory_while_it_is_closed(self):
        bank = self.bank
        names = "(function() local n = 0; for _ in pairs(GlobalBank.chars) do n = n + 1 end return n end)()"
        self.open()
        self.assertEqual(bank.eval(names), 4)
        bank.click("GlobalBankRow4")
        self.assertEqual(bank.cells, {3: ("interface/icons/herb.dds", "7")})
        bank.slash()
        self.assertEqual(bank.eval(names), 1)
        self.assertIsNone(bank.eval("GlobalBank.opened"))
        self.assertIsNone(bank.eval("next(GlobalBank.cells)"))
        self.open()
        self.assertEqual(bank.cells, {3: ("interface/icons/herb.dds", "7")}, "the same one is chosen")

    def test_what_changes_while_it_is_open_is_drawn(self):
        bank = self.bank
        self.open()
        gold = [bank.text(f"GlobalBankRow{i}Gold") for i in range(2, 5)]
        self.assertEqual(gold, ["1,234,567", "5,000", "700"])
        bank.g.SetGold(9)
        self.assertEqual([bank.text(f"GlobalBankRow{i}Gold") for i in range(2, 5)], ["5,000", "700", "9"])
        before = bank.cells
        self.assertEqual([before[slot][1] for slot in (1, 2, 5)], ["20", "", ""], "one of something needs no number")
        bank.g.SetBag(4, bank.eval("{ item = 'herb', count = 8 }"))
        bank.seconds(4)
        self.assertEqual(bank.cells, {**before, 4: (r"interface\icons\herb.dds", "8")})
        # a character that the helper knows no more goes at the next refresh
        self.assertIn("Käthe", bank.rows)
        bank.g.FILES["Käthe"] = None
        bank.helper()
        bank.slash("refresh")
        self.assertEqual(bank.rows, ["[-] No account (2)", "Berry", "Cherry"])

    def test_a_search_finds_the_same_in_a_character_of_the_database(self):
        bank = self.bank
        bank.run("""
          for i, it in ipairs({ { item = 'stone' }, { item = 'stone', stats = { 2 } }, { item = 'elixir', count = 2 }, { item = 'rosin' }, { item = 'potion' } }) do
            Me().bag[20 + i], Me().bank[20 + i] = it, it
          end
          Me().bank[30] = { item = 'stone' }""")
        bank.logout()
        bank.run("whole, light = GlobalBank.Parse(GlobalBank_Char), GlobalBank.ParseLight(GlobalBank_Char)")
        for text in ("o", "e", "ston", "BLÜTE", "ä", "elixir (50%)", "(", "%", ".", "ü", "potion", "nothing", "#clean", "#dirty", "cherry"):
            with self.subTest(text=text):
                found = [bank.eval(f'GlobalBank.Matches({who}, "{text}")') for who in ("whole", "light")]
                self.assertEqual(found[0], found[1])
        self.assertEqual([bank.eval(f'GlobalBank.Matches(light, "{text}")') for text in ("ston", "#clean", "#dirty", "(")], [6, 3, 3, 2])
        self.assertEqual([bank.eval(f"GlobalBank.Count({who}, '{tab}')") for who in ("whole", "light") for tab in ("bag", "bank")], [8, 9] * 2)
        # a bank that was never seen isn't an empty one
        bank.run("text = 'GB1~Old~Mage~5~1~30~0~0~`B~1~1~200001~Potion~i'; whole, light = GlobalBank.Parse(text), GlobalBank.ParseLight(text)")
        self.assertEqual([bank.eval(f"GlobalBank.Count({who}, 'bank')") for who in ("whole", "light")], [None, None])

    def test_the_tooltip_follows_the_item_under_the_mouse(self):
        bank = self.bank
        bank.run("for i = 60, 180 do Me().bag[i] = { item = 'ore', count = i } end Me().bagSize = 180; SetBag(12, { item = 'herb', count = 2 })")
        self.open()
        bank.to("GlobalBankItem2")
        self.assertIn("Long Sword + 3", bank.tooltip)
        self.assertTrue(bank.shown("GameTooltip1"))
        bank.g.Roll(-1)
        self.assertEqual(bank.tooltip, "Moxa Leaf\nCount: 2\nBag slot 12")
        self.assertFalse(bank.shown("GameTooltip1"))
        bank.g.Roll(-1)
        self.assertEqual(bank.tooltip, "")
        bank.away()

    def test_a_search_does_not_jump_back_while_the_bag_changes(self):
        bank = self.bank
        bank.run("for i = 60, 180 do Me().bag[i] = { item = 'ore', count = i } end Me().bagSize = 180; SetBag(12, nil)")
        self.open()
        bank.run("GlobalBankFrameSearch:SetText('ore')")
        bank.seconds(1)
        self.assertEqual(bank.eval("GlobalBank.gridOffset"), 5)
        bank.to("GlobalBankItem2")
        bank.g.Roll(-1)
        bank.g.Roll(-1)
        self.assertEqual(bank.eval("GlobalBank.gridOffset"), 7)
        bank.g.Loot("ore", 1)
        bank.seconds(5)
        self.assertEqual(bank.eval("GlobalBank.gridOffset"), 7)

    def test_a_search_shows_the_tab_with_the_matches_and_leaves_the_choice(self):
        bank = self.bank
        self.open()
        tab = lambda: bank.eval("GlobalBank.tab")
        bank.run("GlobalBankFrameSearch:SetText('zinc')")
        bank.seconds(1)
        self.assertEqual(tab(), "bank")
        # the player looks into the bag: a change in it doesn't take it away again
        bank.click("GlobalBankFrameTabBag")
        bank.g.SetBag(30, bank.eval("{ item = 'herb' }"))
        bank.seconds(5)
        self.assertEqual(tab(), "bag")
        # a click on a character shows where it has them
        bank.run("GlobalBankFrameSearch:SetText('leaf')")
        bank.seconds(1)
        bank.click("GlobalBankFrameTabBank")
        self.assertEqual(bank.rows, ["No account (2)", "Cherry", "Berry"])
        bank.click("GlobalBankRow3")
        self.assertEqual(tab(), "bag", "Berry has them there")

    def test_dragging_the_corner_builds_the_list_no_more(self):
        bank = self.bank
        bank.run("Me().bagSize = 180")
        bank.g.Loot("ore", 1)
        self.open()
        self.assertFalse(bank.shown("GlobalBankItem100"))
        bank.run("builds = 0; local build = GlobalBank.BuildList; GlobalBank.BuildList = function() builds = builds + 1; return build() end")
        bank.to("GlobalBankFrameGrip")
        corner = bank.eval("{ GlobalBankFrame:GetPos() }")
        bank.g.MouseDown("LBUTTON")
        x, y = bank.g.GetCursorPos()
        for i in range(20):
            bank.g.MouseTo(x + 5 * i, y + 3 * i)
        self.assertEqual(list(bank.eval("{ GlobalBankFrame:GetPos() }").values()), list(corner.values()), "the other corner stays")
        self.assertTrue(bank.shown("GlobalBankItem100"), "there is room for two more rows")
        bank.run("GlobalBankFrame:Hide()")  # as Escape does, with the button still down
        self.assertIsNone(bank.g.GlobalBank.drag)
        bank.g.MouseUp("LBUTTON")
        self.assertEqual(bank.g.builds, 0)
        self.assertEqual((bank.g.GlobalBank.width, bank.g.GlobalBank.height), (900 + 95, 580 + 57))
        # and every character opens it at that size once the helper has seen it
        bank.logout()
        bank.helper()
        bank.enter("Berry")
        bank.slash()
        self.assertEqual((bank.g.GlobalBank.width, bank.g.GlobalBank.height), (900 + 95, 580 + 57))

    def test_the_corner_follows_the_mouse_at_every_interface_scale_and_stops(self):
        bank = self.bank
        for scale in (0.8, 1.25):
            with self.subTest(scale=scale):
                bank.g.uiScale = scale
                self.open()
                bank.slash("size reset")
                bank.to("GlobalBankFrameGrip")
                x, y = bank.g.GetCursorPos()
                bank.g.MouseDown("LBUTTON")
                bank.g.MouseTo(x + 100, y + 50)
                self.assertEqual((bank.g.GlobalBank.width, bank.g.GlobalBank.height), (900 + 100 / scale, int(580 + 50 / scale)))
                bank.g.MouseTo(10, 10)
                self.assertEqual((bank.g.GlobalBank.width, bank.g.GlobalBank.height), (790, 500))
                bank.g.MouseUp("LBUTTON")
                bank.slash()

    def characters(self, *snapshots):
        """More of them, each its server, name, level and gold, as the helper's file has them."""
        self.bank.slash()
        for server, name, level, gold in snapshots:
            self.bank.write(name, f'GlobalBank_Char = "GB1~{name}~Mage~{level}~{gold}~30~0~0~`S~{server}`B~1~1~200001~Potion~i"\n')
        self.bank.helper()
        self.open()

    def test_the_list_sorts_by_each_column_both_ways(self):
        bank = self.bank
        bank.g.LevelUp()
        self.open()
        bank.run("GlobalBank.SetNote('Berry', 'b'); GlobalBank.SetNote('Käthe', 'A')")
        bank.click("GlobalBankFrameGroup")
        self.assertEqual(bank.rows, ["Cherry", "Käthe", "Berry"], "the most gold first")
        for column, first, second in (("Gold", "BKC", "CKB"), ("Name", "BCK", "KCB"), ("Level", "CKB", "BKC"), ("Items", "CBK", "BKC"),
                                      ("Note", "KBC", "BKC")):  # one without a note comes last either way
            with self.subTest(column=column):
                for order in (first, second):
                    bank.click("GlobalBankFrameSort" + column)
                    self.assertEqual("".join(name[0] for name in bank.rows), order)

    def test_the_marks_in_the_list(self):
        bank = self.bank
        self.open()
        self.characters(("Aruna", "Old", 5, 0))
        self.assertEqual(bank.rows, ["[-] No account (4)", "Cherry", "Käthe", "Berry", "Old"])
        self.assertEqual([bank.text(f"GlobalBankRow{i}Items") for i in range(2, 6)], ["6", "1", "1", "1*"], "its bank was never seen")
        self.assertEqual([bank.shown(f"GlobalBankRow{i}Back") for i in range(1, 6)], [False, True, False, False, False])
        bank.click("GlobalBankRow5")
        self.assertEqual([bank.shown(f"GlobalBankRow{i}Back") for i in range(1, 6)], [False, False, False, False, True])
        self.assertEqual(bank.text("GlobalBankFrameTabBank"), "Bank (not seen)")
        # fewer than before: the rows below are empty
        bank.click("GlobalBankRow1")
        self.assertEqual(bank.rows, ["[+] No account (4)"])

    def test_characters_from_steam_are_one_account(self):
        bank = self.bank
        bank.logout()
        bank.g.steam = True
        for name in ("Berry", "Käthe"):
            bank.enter(name)
            bank.seconds(20)
            bank.logout()
        bank.g.steam = False
        bank.helper()
        bank.enter("Cherry")
        self.open()
        self.assertEqual(bank.rows, ["[-] Steam account (2)", "Käthe", "Berry", "[-] No account (1)", "Cherry"])

    def test_a_search_finds_names_and_notes_of_characters_too(self):
        bank = self.bank
        self.open()
        bank.run("GlobalBank.SetNote('Berry', 'Has the Runes')")
        for text, found in (("KÄTH", ["Käthe"]), ("  the runes ", ["Berry"]), ("BLÜTENHARZ", ["Käthe"]), ("nobody has this", [])):
            with self.subTest(text=text):
                bank.run(f"GlobalBankFrameSearch:SetText('{text}')")
                self.assertEqual([row for row in bank.rows if "account" not in row], found)

    def test_scrolling_stops_at_both_ends(self):
        bank = self.bank
        self.open()
        self.characters(*(("Aruna", f"Old{i:02}", 5, 100 - i) for i in range(40)))
        bank.run("draws = 0; local draw = GlobalBank.Draw; GlobalBank.Draw = function() draws = draws + 1; draw() end")
        self.assertTrue(bank.shown("GlobalBankFrameListScroll"))
        bank.to("GlobalBankRow3")
        bank.g.Roll(-1)
        self.assertEqual(bank.g.draws, 1)
        self.assertEqual(bank.rows[0], "Berry")
        for _ in range(30):
            bank.g.Roll(-1)
        self.assertEqual((len(bank.rows), bank.rows[-1]), (20, "Old39"))
        bank.g.Roll(1)
        self.assertEqual(bank.rows[-1], "Old36", "at once, not after the rolls that did nothing")
        for _ in range(30):
            bank.g.Roll(1)
        self.assertEqual(bank.rows[0], "[-] No account (43)")
        # a larger window shows more of them, and a smaller one fewer
        for height, rows in ((1100, 44), (500, 16), (580, 20)):
            bank.run(f"GlobalBank.ApplySize(900, {height})")
            self.assertEqual(len(bank.rows), rows)
        # the items, too; the other tab starts at its top
        bank.run("Me().bagSize, Me().bankSize = 180, 200; Me().bag[175] = { item = 'ore' } Me().bank[1] = { item = 'ring' }")
        bank.g.Loot("ore", 1)
        bank.seconds(5)
        bank.to("GlobalBankItem1")
        for _ in range(15):
            bank.g.Roll(-1)
        self.assertEqual(list(bank.cells), [85])  # slot 175, below 9 of the 18 rows
        bank.click("GlobalBankFrameTabBank")
        self.assertIn(1, bank.cells)

    def test_more_servers_than_there_is_room_for(self):
        bank = self.bank
        self.open()
        self.characters(*((f"Server number {i:02}", f"Old{i}", 5, 1) for i in range(14)))
        def tabs():
            return [bank.text(f"GlobalBankFrameServer{i}").split(" (")[0] for i in range(1, 11) if bank.shown(f"GlobalBankFrameServer{i}")]
        seen = tabs()
        self.assertEqual(seen[0], "All servers")
        while True:
            bank.click("GlobalBankFrameServerMore")
            if tabs()[0] == "All servers":
                break
            seen += tabs()
        self.assertEqual(seen, ["All servers", "Aruna", "Muinin"] + [f"Server number {i:02}" for i in range(14)])

    def test_a_note_is_written_with_the_mouse(self):
        bank = self.bank
        self.open()
        for text, button in (("Runes, all of them", "Add note"), ("Only stones", "Edit note"), ("", "Edit note")):
            with self.subTest(text=text):
                bank.click("GlobalBankRow3", "RBUTTON")
                self.assertEqual(bank.text("GlobalBankMenuNote"), button)
                bank.click("GlobalBankMenuNote")
                self.assertFalse(bank.shown("GlobalBankMenu"))
                self.assertEqual(bank.text("GlobalBankNoteEditTitle"), "Note for Käthe (empty clears it)")
                bank.run(f"GlobalBankNoteEditBox:SetText('{text}')")
                bank.click("GlobalBankNoteEditCancel")
                self.assertNotEqual(bank.text("GlobalBankRow3Note"), text or "x")
                bank.click("GlobalBankRow3", "RBUTTON")
                bank.click("GlobalBankMenuNote")
                bank.run(f"GlobalBankNoteEditBox:SetText('{text}')")
                bank.click("GlobalBankNoteEditSave")
                self.assertFalse(bank.shown("GlobalBankNoteEdit"))
                self.assertEqual(bank.text("GlobalBankRow3Note"), text)

    def test_the_menu_asks_again_each_time_and_keeps_the_name(self):
        bank = self.bank
        self.open()
        bank.click("GlobalBankRow3", "RBUTTON")
        bank.run("GlobalBankMenuName:SetText('typed over')")
        self.assertEqual(bank.text("GlobalBankMenuName"), "Käthe")
        bank.click("GlobalBankMenuCopy")
        self.assertEqual(bank.g.clipboard, "Käthe")
        bank.click("GlobalBankMenuRemove")
        self.assertEqual(bank.text("GlobalBankMenuRemove"), "Click again to remove Käthe")
        bank.click("GlobalBankRow4", "RBUTTON")  # someone else
        self.assertEqual((bank.text("GlobalBankMenuName"), bank.text("GlobalBankMenuRemove")), ("Berry", "Remove entry from Global Bank"))
        bank.click("GlobalBankMenuRemove")
        self.assertEqual(bank.rows, ["[-] No account (3)", "Cherry", "Käthe", "Berry"])

    def test_the_probe_gets_to_its_end_whatever_the_game_says(self):
        bank = self.bank
        for missing in ("", "GetPlayerMoney = nil", "UnitClass = function() end", "GetBankNumItems = nil; GetBagCount = nil"):
            with self.subTest(missing=missing):
                bank.run(missing)
                bank.slash("probe")
                self.assertRegex(bank.said[-1], "saved in your character's save file")
                self.assertEqual(bank.eval("#GlobalBank_Probe"), 14)

    def test_refresh_counts_the_others_only(self):
        self.bank.slash("refresh")
        self.assertRegex(self.bank.said[-1], r"^Global Bank: 3 other characters read \(updated ")

    def test_a_helper_that_was_closed_long_ago_is_not_called_running(self):
        bank = self.bank
        bank.logout()
        bank.helper()
        bank.enter("Berry")
        bank.slash("refresh")
        self.assertRegex(bank.said[-1], "^Global Bank: 3 other")
        bank.logout()
        bank.seconds(100, 0.1)
        for unknown in (False, True):
            with self.subTest(unknown=unknown):
                bank.g.clockUnknown = unknown
                bank.enter("Berry")
                bank.slash("refresh")
                if unknown:  # then only a beat that doesn't come tells
                    self.assertRegex(bank.said[-1], "^Global Bank: 3 other")
                    bank.seconds(80, 0.1)
                    bank.slash("refresh")
                self.assertIn("the helper isn't running", bank.said[-1])
                bank.logout()

    def test_switched_off_it_opens_from_nowhere(self):
        bank = self.bank
        bank.logout()
        bank.g.switchedOff = True
        bank.enter("Cherry")
        self.assertFalse(bank.shown("GlobalBankBagButton"))
        for open_it in (lambda: bank.slash(), lambda: bank.g.inKitWindow.open(), lambda: bank.g.GlobalBank.Toggle()):
            open_it()
            self.assertFalse(bank.shown("GlobalBankFrame"))
            self.assertIn("turned off in the Cherry's Kit window (/ck)", bank.said[-1])

    def test_a_removed_character_stays_away_until_it_plays_again(self):
        bank = self.bank
        def list_on_berry():
            bank.enter("Berry")
            bank.seconds(20)
            self.open()
            bank.run("GlobalBank.server = nil; GlobalBank.ToggleGroups(); GlobalBank.OnServerTab(1)")
            listed = sorted(bank.listed)
            bank.run("GlobalBank.ToggleGroups()")
            return listed
        bank.logout()
        bank.helper()
        self.assertEqual(list_on_berry(), ["Berry", "Cherry", "Cherry (Muinin)", "Käthe"])
        # the newer one of the two goes: the other one stays, whatever its age
        row = bank.rows.index("Cherry") + 1
        bank.click(f"GlobalBankRow{row}", "RBUTTON")
        bank.click("GlobalBankMenuRemove")
        self.assertIn("Cherry (Aruna)", bank.listed)
        bank.click("GlobalBankMenuRemove")
        self.assertNotIn("Cherry (Aruna)", bank.listed)
        bank.slash("refresh")  # the helper's file still has it
        self.assertNotIn("Cherry (Aruna)", bank.listed)
        self.assertIn("Cherry (Muinin)", bank.listed)
        bank.slash()
        bank.logout()
        bank.helper()
        self.assertEqual(list_on_berry(), ["Berry", "Cherry", "Käthe"], "the one that is left is alone with its name now")
        self.assertEqual(bank.eval("GlobalBank.chars.Cherry.server"), "Muinin")
        bank.slash()
        bank.logout()
        bank.enter("Cherry")
        bank.seconds(20)
        bank.logout()
        bank.helper()
        self.assertEqual(list_on_berry(), ["Berry", "Cherry", "Cherry (Muinin)", "Käthe"])

    def test_of_too_many_removals_the_oldest_go(self):
        bank = self.bank
        bank.logout()
        bank.helper()
        bank.g.FILES["Berry"] += 'GlobalBank_Removed = "%s"\n' % "`".join(f"{chr(97 + i % 26)}{i}~2020-01-{i // 24 + 1:02} {i % 24:02}:00:00" for i in range(300))
        bank.enter("Berry")
        self.open()
        bank.run("GlobalBank.Remove('Käthe')")
        kept = [record[0] for record in records(bank.g.GlobalBank_Removed)]
        self.assertEqual((len(kept), kept[0], "a0" in kept, "b1" in kept), (300, "Käthe", False, True))

    def test_a_note_is_never_cut_in_the_middle_of_a_letter(self):
        bank = self.bank
        self.open()
        bank.run("GlobalBank.SetNote('Berry', string.rep('x', 79) .. 'ä')")
        self.assertEqual(records(bank.g.GlobalBank_Notes), [["Berry", "1", "x" * 79]])
        bank.run("GlobalBank.SetNote('Berry', string.rep('x', 78) .. 'ä')")
        self.assertEqual(records(bank.g.GlobalBank_Notes), [["Berry", "2", "x" * 78 + "ä"]])

    def test_notes_and_removals_of_two_with_one_name(self):
        bank = self.bank
        self.open()
        bank.run("GlobalBank.OnServerTab(1)")  # all servers
        self.assertEqual(bank.rows[-2:], ["[-] No account - Muinin (1)", "Cherry"])
        bank.run("GlobalBank.SetNote('Cherry', 'here'); GlobalBank.SetNote('Cherry (Muinin)', 'there')")
        bank.slash()
        bank.logout()
        bank.helper()
        bank.enter("Cherry", "Muinin")
        bank.seconds(20)
        self.open()
        self.assertEqual([bank.eval(f"GlobalBank.Note('{key}')") for key in ("Cherry", "Cherry (Aruna)")], ["there", "here"])
        bank.run("GlobalBank.OnServerTab(1)")
        # the other one goes, and stays away until it plays again
        self.assertIn("Aruna", bank.g.GlobalBank_Others)
        bank.run("GlobalBank_Others = GlobalBank_Others .. '`' .. string.gsub(GlobalBank_Others, 'Aruna', 'Kadmos')")
        self.assertIn("Cherry (Aruna)", bank.listed)
        bank.run("GlobalBank.Remove('Cherry (Aruna)')")
        self.assertNotIn("Cherry (Aruna)", bank.listed)
        self.assertNotIn("Aruna", bank.g.GlobalBank_Others)
        self.assertIn("Kadmos", bank.g.GlobalBank_Others)
        bank.run("GlobalBank_Others = nil")
        bank.slash()
        bank.logout()
        bank.helper()
        bank.enter("Berry")
        bank.seconds(20)
        self.open()
        bank.run("GlobalBank.OnServerTab(1)")
        self.assertEqual(sorted(bank.rows), ["Berry", "Cherry", "Käthe", "[-] No account - Aruna (2)", "[-] No account - Muinin (1)"])
        bank.slash()
        bank.logout()
        bank.enter("Cherry")
        bank.seconds(20)
        bank.logout()
        bank.helper()
        bank.enter("Berry")
        self.open()
        bank.run("GlobalBank.OnServerTab(1)")
        self.assertEqual(len(bank.rows), 6)
        self.assertEqual([name for name in bank.listed if "Cherry" in name], ["Cherry (Aruna)", "Cherry (Muinin)"])


if __name__ == "__main__":
    unittest.main()
