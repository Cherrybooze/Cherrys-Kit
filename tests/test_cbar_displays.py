"""What Cherry's Bar's displays say, in the stand-in for the game (cbar_client): the character's figures as the game sends
them, mail, guild, fights, and what the options window and the menus change."""
import re
import unittest
import xml.etree.ElementTree as ET

from cbar_client import Bar
from rom_client import KIT, NS


class ExperienceTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar()
        self.bar.put("Exp", "top", "[XPS] [TPS]")

    def gained(self):
        self.bar.seconds(1)
        return self.bar.text("Exp")

    def test_what_a_quest_gives_counts(self):
        self.bar.g.GainXp(500, 20)
        self.assertEqual(self.gained(), "500 20")
        self.bar.g.GainXp(250)
        self.assertEqual(self.gained(), "750 20")

    def test_a_level_up_counts_to_the_last_point(self):
        # level 50 with 1,000 of 50,000 XP; a level gives TP, too
        self.bar.g.GainXp(49500)
        self.assertEqual(self.gained(), "49,500 6,000")
        self.bar.g.GainXp(100)
        self.assertEqual(self.gained(), "49,600 6,000")

    def test_a_quest_worth_several_levels_counts(self):
        self.bar.g.GainXp(200000)
        self.assertEqual(self.bar.eval("UnitLevel('player')"), (53, 45))
        self.assertEqual(self.gained(), "200,000 18,300")

    def test_a_class_swap_is_no_gain(self):
        self.bar.g.SwapClass()
        self.assertEqual(self.gained(), "0 0")
        self.bar.g.GainXp(700)
        self.assertEqual(self.gained(), "700 0")
        self.bar.g.SwapClass()
        self.assertEqual(self.gained(), "700 0")

    def test_what_goes_down_is_no_gain_and_takes_none_away(self):
        self.bar.g.GainXp(500, 90)
        self.assertEqual(self.gained(), "500 90")
        self.bar.g.SpendTp(200)
        self.bar.g.GainXp(-100)
        self.assertEqual(self.gained(), "500 90")
        self.bar.g.GainXp(30, 10)
        self.assertEqual(self.gained(), "530 100")

    def test_what_comes_in_parts_never_counts_too_much(self):
        self.bar.run("slow = true")
        self.bar.g.SwapClass()  # to 300 of 45,000 XP, then back to 1,000 of 50,000
        self.bar.g.SwapClass()
        self.assertEqual(self.gained(), "0 0")
        self.bar.g.GainXp(49000)  # the level's XP bar comes before the level: what was missing to it is not seen
        self.assertEqual(self.gained(), "0 6,000")
        self.bar.g.GainXp(700)
        self.assertEqual(self.gained(), "700 6,000")

    def test_reload_ui_keeps_it_and_another_character_starts_at_0(self):
        self.bar.g.GainXp(500)
        self.assertEqual(self.gained(), "500 0")
        self.bar.reload()
        self.assertEqual(self.gained(), "500 0")
        self.bar.switch("Berry")  # has more XP
        self.assertEqual(self.gained(), "0 0")
        self.bar.g.GainXp(40)
        self.assertEqual(self.gained(), "40 0")

    def test_the_rate_counts_from_when_the_figures_started(self):
        bar = self.bar
        bar.put("Exp", "top", "[XPH]")
        bar.seconds(7200, 1)
        bar.switch("Berry")
        bar.seconds(1800, 1)
        bar.g.GainXp(5000)
        bar.seconds(1)
        self.assertAlmostEqual(int(bar.text("Exp").replace(",", "")), 10000, delta=20)


class GoldTest(unittest.TestCase):
    def test_another_characters_gold_is_neither_earned_nor_spent(self):
        bar = Bar()
        bar.put("Money", "top", "[GAINED] [SPENT]")
        bar.g.SetGold(1234567 + 300)
        bar.seconds(1)
        bar.g.SetGold(1234567 + 200)
        bar.seconds(1)
        self.assertEqual(bar.text("Money"), "300 100")
        bar.switch("Berry")
        self.assertEqual(bar.text("Money"), "0 0")
        bar.g.SetGold(800)
        bar.seconds(1)
        self.assertEqual(bar.text("Money"), "100 0")
        bar.switch("Cherry")
        self.assertEqual(bar.text("Money"), "0 0")

    def test_reset_starts_over_with_what_is_there_now(self):
        bar = Bar()
        bar.put("Money", "top", "[GAINED]")
        bar.g.SetGold(1234867)
        bar.g.GainXp(500)
        bar.seconds(1)
        bar.click(bar.frame("Money"), "RBUTTON")
        bar.pick("Reset session figures")
        self.assertEqual(bar.text("Money"), "0")
        bar.g.SetGold(1234877)
        bar.put("Exp", "top", "[XPS]")
        bar.seconds(1)
        self.assertEqual((bar.text("Money"), bar.text("Exp")), ("10", "0"))


class PointsTest(unittest.TestCase):
    """The game has one event for honor and for every currency that is kept as points."""

    def test_the_wallet_follows_them(self):
        bar = Bar()
        bar.put("Wallet", "top", "[PS] [EJ]")
        before = bar.text("Wallet")
        bar.g.SetPoint(1, 1, 250)
        bar.g.SetPoint(1, 2, 90)
        bar.seconds(1)
        self.assertEqual((before, bar.text("Wallet")), ("0 0", "250 90"))

    def test_the_class_display_follows_honor_and_reputation(self):
        bar = Bar()
        bar.put("Class", "top", "[HONOR] [GOOD]")
        bar.g.SetPoint(3, 1, 1200)
        bar.seconds(1)
        self.assertEqual(bar.text("Class"), "1,200 1.50")
        bar.g.SetGood(3.25)
        bar.seconds(1)
        self.assertEqual(bar.text("Class"), "1,200 3.25")

    def test_the_class_display_follows_a_level_and_a_class_swap(self):
        bar = Bar(setup="CHARACTERS.Cherry.classes[2][2] = 51")
        bar.put("Class", "top", "[MCLASS] [MLVL]")
        bar.g.GainXp(49000)
        bar.seconds(1)
        self.assertEqual(bar.text("Class"), "Warrior 51")
        bar.g.SwapClass()  # to a class of the same level
        bar.seconds(1)
        self.assertEqual(bar.text("Class"), "Mage 51")


class MailTest(unittest.TestCase):
    def test_unread_mail_shows_from_the_login_on(self):
        self.assertEqual(Bar(unread=(3, 1)).text("Mail"), "3")
        self.assertEqual(Bar(unread=(0, 0)).text("Mail"), "0")

    def test_new_mail_and_gifts_add_to_it_until_the_mailbox_opens(self):
        bar = Bar(unread=(3, 1))
        bar.g.Mail()
        bar.g.SystemMessage("SYS_GOT_GIFT")
        bar.seconds(1)
        self.assertEqual(bar.text("Mail"), "5")
        bar.click(bar.frame("Mail"))
        bar.seconds(1)
        self.assertEqual(bar.text("Mail"), "0")

    def test_the_sold_list_ends_with_the_mailbox_too(self):
        bar = Bar()
        bar.g.Mail("SYS_AC_SELL_SUCCESS", "Copper Ore")
        bar.click(bar.frame("Mail"))
        bar.away()
        bar.to(bar.frame("Mail"))
        self.assertNotIn("Sold", bar.tooltip)

    def test_a_mail_of_the_auction_house_counts_once(self):
        bar = Bar()
        bar.g.Mail("SYS_AC_SELL_SUCCESS", "Copper Ore (x10)")
        bar.g.Mail("SYS_AC_BUYOUT_SUCCESS", "Copper Ore")
        bar.seconds(1)
        self.assertEqual(bar.text("Mail"), "2")
        bar.to(bar.frame("Mail"))
        self.assertIn("New mail 2\nSold in the auction house:\nCopper Ore (x10)\n", bar.tooltip)

    def test_reload_ui_keeps_the_count_and_what_was_sold(self):
        bar = Bar(unread=(3, 1))
        bar.g.Mail("SYS_AC_SELL_SUCCESS", "Copper Ore")
        bar.reload()
        self.assertEqual(bar.text("Mail"), "4")
        bar.to(bar.frame("Mail"))
        self.assertIn("Copper Ore", bar.tooltip)

    def test_another_character_has_its_own(self):
        bar = Bar(unread=(3, 1))
        bar.g.Mail("SYS_AC_SELL_SUCCESS", "Copper Ore")
        bar.switch("Berry", unread=(1, 0))
        self.assertEqual(bar.text("Mail"), "1")
        bar.to(bar.frame("Mail"))
        self.assertNotIn("Copper Ore", bar.tooltip)

    def test_a_message_that_comes_after_the_start_counts_too(self):
        bar = Bar(unread=None)
        bar.g.SystemMessage("SYS_UNREAD_MAIL", 6, 0)
        bar.seconds(1)
        self.assertEqual(bar.text("Mail"), "6")

    def test_system_messages_are_not_read_without_the_display(self):
        bar = Bar(saved={"settingsVersion": 2, "displays": {"Mail": {"bar": "off"}}})
        bar.run("read = 0; local get = CherrysBar.OnEvent "
                "function CherrysBar.OnEvent(event, ...) if event == 'CHAT_MSG_SYSTEM' then read = read + 1 end get(event, ...) end")
        bar.g.Mail()
        self.assertEqual(bar.eval("read"), 0)


class FriendsTest(unittest.TestCase):
    def test_the_list_has_who_is_online(self):
        bar = Bar()
        bar.put("Friends", "top")
        self.assertEqual(bar.text("Friends"), "2/3")
        bar.click(bar.frame("Friends"))
        self.assertEqual(bar.rows, ["Ann", "Cid"])


class GuildTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar()
        self.bar.put("Guild", "top")

    def groups(self, *closed):
        self.bar.run("GUILD.shown = true; GUILD.closed = {%s}; SendEvent('UPDATE_GUILD_MEMBER')"
                     % ", ".join(f"{name} = true" for name in closed))
        self.bar.seconds(1)

    def test_group_rows_are_no_members(self):
        self.assertEqual(self.bar.text("Guild"), "3/4")
        self.groups()
        self.assertEqual(self.bar.text("Guild"), "3/4")
        self.bar.click(self.bar.frame("Guild"))
        self.assertEqual(self.bar.rows, ["Dee 50", "Fay 30", "Gus 20"])

    def test_a_closed_group_above_an_open_one_is_told_too(self):
        self.groups("Officers")
        self.assertEqual(self.bar.text("Guild"), "2/2+")

    def test_closed_groups_are_told(self):
        self.groups("Members")
        self.assertEqual(self.bar.text("Guild"), "1/2+")
        self.bar.click(self.bar.frame("Guild"))
        self.assertEqual(self.bar.rows, ["Dee 50", "Closed groups are not listed"])
        self.bar.to(self.bar.frame("Guild"))
        self.bar.away()
        self.bar.to(self.bar.frame("Guild"))
        self.assertIn("Members of groups that are closed in the guild window are missing.", self.bar.tooltip)


class BagTest(unittest.TestCase):
    def test_the_item_shops_bag_and_the_magic_box_follow_a_change(self):
        for token, slot, text in (("SUSED", 3, "1/50"), ("AUSED", 52, "1/5")):
            bar = Bar()
            bar.put("Bag", "top", f"[{token}]")
            bar.run(f"CHARACTERS.Cherry.goods[{slot}] = 4; BagChange(20)")
            bar.seconds(1)
            self.assertEqual(bar.text("Bag"), text)


class FightTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar()

    def test_only_an_enemys_death_is_a_kill(self):
        bar = self.bar
        bar.put("Dps", "top", "[KILLS]")
        for attack in (False, True):
            bar.run(f"TARGET = {{ name = 'Someone', hp = 50, attack = {str(attack).lower()} }}")
            bar.g.TargetHealth(20)
            bar.g.TargetHealth(0)
            bar.g.MyHealth(90)  # comes while the dead one is still the target
        bar.seconds(1)
        self.assertEqual(bar.text("Dps"), "1")

    def test_the_tooltip_has_only_what_is_counted(self):
        bar = self.bar
        bar.put("Dps", "top", "[DPS]")
        bar.g.Hit("Cherry", 500)
        bar.g.Heal("Cherry", 900)
        bar.seconds(0.3)
        bar.to(bar.frame("Dps"))
        self.assertIn("Damage per second 500\nLast hit 500\nOnly what this display's text shows is counted.", bar.tooltip)
        self.assertNotIn("Heal", bar.tooltip)
        self.assertNotIn("Kills", bar.tooltip)
        bar.put("Dps", "top", "[DPS] [HPS] [KILLS]")
        bar.away()
        bar.to(bar.frame("Dps"))
        for line in ("Last hit", "Healing per second", "Kills"):
            self.assertIn(line, bar.tooltip)
        self.assertNotIn("Only what", bar.tooltip)
        bar.put("Dps", "top", "DPS off, [KILLS]")  # the word alone asks for nothing
        bar.away()
        bar.to(bar.frame("Dps"))
        self.assertNotIn("Damage per second", bar.tooltip)


class OptionsTest(unittest.TestCase):
    def setUp(self):
        self.bar = Bar()
        self.bar.command("/cbar")
        self.bar.run("CherrysBar.Options.ChipUp(CherrysBar.Displays.byKey.Bag.slot, 'LBUTTON')")

    def box(self):
        return self.bar.eval("CBar_OptionsFormat:GetText()")

    def test_a_text_not_yet_applied_stays_through_other_ticks(self):
        bar = self.bar
        bar.run("CBar_OptionsFormat:SetText('[FREE] free')")
        for name in ("CBar_OptionsIcon", "CBar_OptionsLabel", "CBar_OptionsColor", "CBar_OptRow1Plus"):
            bar.click(name)
            self.assertEqual(self.box(), "[FREE] free", name)
        bar.click("CBar_OptionsApply")
        self.assertEqual(bar.text("Bag"), "Bag 40 free")

    def test_it_is_dropped_for_another_display_the_default_and_a_reset(self):
        bar = self.bar
        chip = "CBar_Chip%d" % bar.eval("CherrysBar.Displays.byKey.Money.slot")
        back = "CBar_Chip%d" % bar.eval("CherrysBar.Displays.byKey.Bag.slot")
        bar.run("CBar_OptionsFormat:SetText('x')")
        bar.click(chip)
        self.assertEqual(self.box(), "[GOLD]")
        bar.click(back)
        self.assertEqual(self.box(), "[USED]/[TOTAL]")
        for name in ("CBar_OptionsFormatReset", "CBar_OptionsDefaults"):
            bar.run("CBar_OptionsFormat:SetText('x')")
            bar.click(name)
            self.assertEqual(self.box(), "[USED]/[TOTAL]", name)
        bar.run("CBar_OptionsFormat:SetText('x')")
        bar.command("/cbar reset")
        self.assertEqual(self.box(), "[USED]/[TOTAL]")
        bar.run("CBar_OptionsFormat:SetText('x')")
        bar.click("CBar_OptionsDone")
        bar.command("/cbar")
        self.assertEqual(self.box(), "[USED]/[TOTAL]")

    def test_a_new_text_size_shows_at_once(self):
        bar = self.bar
        for button, size in (("CBar_OptRow2Plus", 13), ("CBar_OptRow2Plus", 14), ("CBar_OptRow2Minus", 13), ("CBar_OptRow2Minus", 12)):
            bar.click(button)
            for key in ("Menu", "Exp", "Bag", "Money", "Mail", "Perf", "Clock"):
                self.assertEqual(bar.eval(f"{bar.frame(key)}Text.drawn"), size, key)

    def test_a_reset_keeps_time_played_and_kills(self):
        bar = self.bar
        bar.run("CherrysBar.S().playedMins = 77; CherrysBar.S().kills.Cherry = 3; CherrysBar.S().barHeight = 30")
        bar.command("/cbar reset")
        self.assertEqual(bar.eval("CherrysBar.S().barHeight"), 24)
        self.assertEqual(bar.eval("CherrysBar.S().playedMins"), 77)
        self.assertEqual(bar.eval("CherrysBar.S().kills.Cherry"), 3)


class PerfTest(unittest.TestCase):
    def test_it_measures_functions_that_xml_files_call_every_frame(self):
        """/cbar perf swaps functions by name: each one has to stand in an OnUpdate, which looks it up at every call."""
        called = set()
        for file in KIT.rglob("*.xml"):
            for element in ET.parse(file).iter(NS + "OnUpdate"):
                called.update(name.replace(":", ".") for name in re.findall(r"[A-Za-z_][\w.:]*", element.text or ""))
        elsewhere = {"Lootomatic.Func.OnUpdate"}  # an addon that isn't in the kit
        entries = set(Bar().eval("CherrysBar.Perf.ENTRIES").values())
        self.assertEqual(entries - called - elsewhere, set())


class ProbeTest(unittest.TestCase):
    def test_it_says_how_far_the_interface_is_lifted(self):
        bar = Bar()
        bar.command("/cbar both")
        bar.command("/cbar probe")
        self.assertTrue(any("interface height 876 of 900" in line for line in bar.chat), bar.chat)


if __name__ == "__main__":
    unittest.main()
