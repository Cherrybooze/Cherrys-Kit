"""The kit's copy of zMail pays no C.O.D. mail without asking, and sends no gold left over from a mail that failed."""
import unittest

from zmail_client import ZMail

MAILS = """inbox = { { from = "Seller", cod = 900000, item = { 210001, 1 } }, { from = "Alt", money = 100 },
  { from = "Seller", cod = 800000, item = { 210002, 1 } } }"""
ROW = "ZMailFrameBodyInboxMails"
TAKE = "ZMailFrameBodyInboxToolsMassTakeButtonTake"
COMPOSER = "ZMailFrameBodySendComposer"
MASS = "ZMailFrameBodyMassSendItems"


class CashOnDelivery(unittest.TestCase):
    def mailbox(self, auto_pay=None, most=None, mails=MAILS):
        mail = ZMail(mails)
        if auto_pay is not None:
            mail.run(f"zmail.inbox.settings.enableTakeCOD({'true' if auto_pay else 'false'})")
        if most is not None:
            mail.run(f"zmail.inbox.settings.autoTakeCODMax({most})")
        return mail

    def test_a_right_click_pays_nothing_and_says_why(self):
        mail = self.mailbox()
        mail.press(ROW + "1", "RBUTTON")
        self.assertEqual(mail.paid, [])
        self.assertEqual(mail.g.gold, 5000000)
        self.assertIn("You must pay the amount", list(mail.g.warned.values())[-1])
        self.assertEqual(mail.eval("zmail.inbox.GetSelectedCount()"), 0)
        mail.press(ROW + "2", "RBUTTON")  # gold is still taken
        self.assertEqual(mail.g.gold, 5000100)

    def test_a_right_drag_pays_only_with_alt(self):
        mail = self.mailbox()
        mail.press(ROW + "1", "RBUTTON", to=ROW + "3")
        self.assertEqual(mail.paid, [0])
        self.assertEqual(mail.g.gold, 5000100)
        mail = self.mailbox()
        mail.g.alt = True
        mail.press(ROW + "1", "RBUTTON", to=ROW + "3")
        self.assertEqual(sorted(mail.paid), [0, 800000, 900000])

    def test_take_after_a_drag_pays_only_what_was_picked_on_purpose(self):
        mail = self.mailbox()
        mail.press(ROW + "1", to=ROW + "3")
        mail.click(TAKE)
        mail.server()
        self.assertEqual(mail.paid, [0])
        mail = self.mailbox()
        mail.g.ctrl = True
        mail.press(ROW + "3")
        mail.g.ctrl = False
        mail.click(TAKE)
        mail.server()
        self.assertEqual(mail.paid, [800000])

    def test_auto_pay_takes_mails_up_to_its_maximum(self):
        for press in ({}, {"to": ROW + "3"}):
            mail = self.mailbox(auto_pay=True, most=800000)
            mail.press(ROW + ("1" if press else "3"), "RBUTTON", **press)
            self.assertEqual([price for price in mail.paid if price], [800000], press)
        mail.press(ROW + "1", "RBUTTON")
        self.assertEqual([price for price in mail.paid if price], [800000])
        mail = self.mailbox(auto_pay=False, most=900000)  # the maximum counts only while it is on
        mail.press(ROW + "1", "RBUTTON")
        self.assertEqual(mail.paid, [])

    def test_a_refused_mail_is_red_while_dragging(self):
        mail = self.mailbox()
        mail.run("""colours = {}
          for i = 1, 3 do local row = _G["ZMailFrameBodyInboxMails" .. i]
            rawset(row, "SetBackdropTileColor", function(_, r, g, b) colours[i] = g end) end""")
        mail.g.MouseTo(*mail.g.Middle(mail.g[ROW + "1"]))
        mail.g.MouseDown("RBUTTON")
        mail.g.MouseTo(*mail.g.Middle(mail.g[ROW + "3"]))
        self.assertEqual([mail.g.colours[i] for i in (1, 2, 3)], [0.4, 0.5, 0.4])

    def test_the_opened_mail_still_pays_once_accepted(self):
        mail = self.mailbox()
        mail.press(ROW + "1")
        mail.run('zmail.inbox.DetailAttachmentOnClick(ZMailFrameBodyInboxViewerFooterAttachment)')
        mail.server()
        self.assertEqual(mail.paid, [])
        mail.run('ZMailFrameBodyInboxViewerFooterAcceptCODCheck:SetChecked(true) '
                 'zmail.inbox.DetailAttachmentOnClick(ZMailFrameBodyInboxViewerFooterAttachment)')
        mail.server()
        self.assertEqual(mail.paid, [900000])


class LeftOverGold(unittest.TestCase):
    BAGS = "bag[1] = { 210001, 1 } bag[2] = { 210002, 1 }"

    def failed_gold(self, **how):
        """1,000,000 gold to a name that isn't there, then the mailbox is closed and opened again."""
        mail = ZMail(self.BAGS, **how)
        mail.run(f"zmail.SelectTab(2) {COMPOSER}HeaderRecipient:SetText('Typo') {COMPOSER}HeaderSubject:SetText('Rent') "
                 f"{COMPOSER}FooterMoney:SetText('1000000') zmail.send.check() zmail.send.send()")
        mail.server()
        self.assertEqual(mail.g.amount, 1000000)
        self.assertEqual(mail.mails, [])
        mail.run("ZMailFrame:Hide()")
        mail.pictures(2)
        mail.run("OpenMail()")
        mail.pictures(3)
        return mail

    def mass_send(self, mail, to, *items):
        """items: (slot, price)"""
        mail.run(f"SendEvent('BAG_ITEM_UPDATE') zmail.SelectTab(3) zmail.massSendItems.reset() {MASS}TopRecipient:SetText('{to}')")
        for slot, price in items:
            mail.run(f"zmail.massSendItems.bag.select({60 + slot}, true, false, true, true)")
            if price:
                mail.run(f"zmail.massSendItems.cod.assign({60 + slot}, {price})")
        mail.run("zmail.massSendItems.send()")
        mail.server()

    def test_a_mass_send_leaves_the_gold_of_a_failed_mail_behind(self):
        mail = self.failed_gold()
        self.mass_send(mail, "Bank", (1, 0), (2, 0))
        self.assertEqual(sorted(mail.mails), [("Bank", 0, 0, 210001), ("Bank", 0, 0, 210002)])
        self.assertEqual(mail.g.gold, 5000000)

    def test_a_price_goes_only_with_its_own_item(self):
        mail = ZMail(self.BAGS)
        self.mass_send(mail, "Typo", (1, 777))
        self.assertEqual((mail.g.amount, mail.mails), (777, []))
        self.mass_send(mail, "Bank", (2, 0))
        self.assertEqual(mail.mails, [("Bank", 0, 0, 210002)])
        self.mass_send(mail, "Bank", (1, 777))
        self.assertEqual(mail.mails[1:], [("Bank", 0, 777, 210001)])

    def test_auto_send_leaves_it_behind_too(self):
        # its rules run as soon as the mailbox opens
        rules = "return { { name = 'Ores', recipients = { 'Bank' }, items = { 210001 } } }"
        mail = self.failed_gold(files={"autosend.lua": "return {}"})
        mail.files["autosend.lua"] = rules
        mail.run("zmail.autosend.loadFiles() zmail.autosend.start()")
        mail.server()
        self.assertEqual(mail.mails, [("Bank", 0, 0, 210001)])
        self.assertEqual(mail.g.gold, 5000000)


if __name__ == "__main__":
    unittest.main()
