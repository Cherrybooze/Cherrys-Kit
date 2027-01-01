"""Global Bank and server transfers in the stand-in for the game (gbank_client): who waits for one is left out of the
window, and a character that is new on a server is compared with those of other servers, to find out which of them it was.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from gbank_client import DATABASE, Bank, Snapshot
import test_globalbank_helper_updates as updates
import test_globalbank_moves as moves

# Characters the game would move: level 85 and up. Made up, like everything here.
PEOPLE = r'''
local function stacks(from, count)
  local bag = {}
  for i = 1, count do bag[i] = { item = i % 2 == 0 and "ore" or "herb", count = from + i } end
  return bag
end
local function rich(name, fields)
  fields.classes, fields.level = fields.classes or { { "Mage", "MAGE", 100 }, { "Priest", "AUGUR", 92 } }, 100
  Person(name, "Aruna", fields)
end
rich("Zuzu", { gold = 41237, bag = stacks(1, 20), bank = stacks(50, 10), worn = { HeadSlot = { item = "helmet", plus = 3 } } })
rich("Zaza", { gold = 77, bag = stacks(200, 20) })
-- Two that do the same every day
rich("Alta", { gold = 0, bag = stacks(1, 12) })
rich("Altb", { gold = 0, bag = stacks(1, 12) })
Enter(CHARACTER, SERVER)
'''
DUE = 1700000000 + 5000  # when the maintenance starts


def key(name, server="Aruna"):
    return f"{name} ({server})"


class ArrivalCase(unittest.TestCase):
    people = "Zuzu", "Zaza", "Alta", "Altb", "Cherry"

    def setUp(self):
        """Everyone was played once, and the last one is in the world."""
        self.bank = Bank(self.people[0], setup=PEOPLE)
        for name in self.people[1:]:
            self.play(name)

    def leave(self):
        self.bank.seconds(20)
        self.bank.logout()
        self.update()

    def update(self):
        self.bank.helper()

    def play(self, name, server="Aruna"):
        if not self.bank.g.left:
            self.leave()
        self.bank.enter(name, server)
        self.bank.seconds(20)

    def plan(self, *names, to="Muinin", due=DUE):
        """The extension saw that they are registered for a transfer, and the helper has it from there."""
        self.bank.waiting.update((key(name), (to, due)) for name in names)
        self.bank.helper()

    def move(self, name, new=None, to="Muinin", change="", when=DUE + 100):
        """The maintenance carries one over while nobody plays, and it logs in there. change: what it does before that
        login is noticed. Returns what its save file has of it then."""
        bank, new = self.bank, new or name
        if not bank.g.left:
            self.leave()
        bank.g.Transfer(name, "Aruna", to, new)
        bank.g.now = max(bank.g.now, when - 1700000000)
        bank.run(f"local me = PersonAt([[{new}]], '{to}'); {change}")
        self.play(new, to)
        return self.written

    def stranger(self, name, fields, server="Muinin"):
        """One that never was anybody else, and logs in for the first time: after the maintenance, when somebody waits for
        it. fields: Lua, with z for Zuzu of Aruna."""
        if not self.bank.g.left:
            self.leave()
        if self.bank.waiting:
            self.bank.g.now = max(self.bank.g.now, DUE + 100 - 1700000000)
        self.bank.run(f"local z = PersonAt('Zuzu', 'Aruna'); Person('{name}', '{server}', {{ classes = z.classes, level = 100, {fields} }})")
        self.play(name, server)
        return self.written

    def count_reads(self):
        """From here on g.read says how often the addon read the helper's database, or tried to."""
        self.bank.run("read = 0; local file = dofile; dofile = function(path) if string.find(path, 'Database') then read = read + 1 end return file(path) end")

    @property
    def written(self):
        return Snapshot(self.bank.g.GlobalBank_Char)

    def known(self, now, name, server="Aruna"):
        self.assertEqual(now.former, [(name, server, now.since[0])])
        self.assertEqual(now.since[1], "")

    def unknown(self, now, state=""):
        self.assertEqual((now.former, now.since[1]), ([], state))

    def names(self, server=None):
        """The characters in the window: of this server, or of the one named, '' for all of them."""
        bank = self.bank
        bank.slash()
        if server is not None:
            bank.run(f"GlobalBank.server = '{server}'; GlobalBank.Changed()")
        rows = bank.rows
        self.listed = bank.listed
        self.status = bank.text("GlobalBankFrameStatus")
        bank.slash()
        return sorted(row for row in rows if "No account" not in row)


class WaitingTest(ArrivalCase):
    def test_who_waits_is_not_in_the_window(self):
        bank = self.bank
        self.assertEqual(self.names(), ["Alta", "Altb", "Cherry", "Zaza", "Zuzu"])
        self.assertNotIn("transfer", self.status)
        self.plan("Zuzu", "Zaza")
        self.assertEqual(self.names(), ["Alta", "Altb", "Cherry"])
        self.assertEqual(self.status, "Aruna: 3 characters, 1,234,567 gold   (all servers: 3 characters, 1,234,567 gold)   2 in transfer left out")
        bank.slash("refresh")
        self.assertIn("Global Bank: 2 other characters read, 2 in transfer left out (updated ", bank.said[-1])
        # nor is what they carry
        bank.slash()
        bank.run("GlobalBankFrameSearch:SetText('helmet')")
        bank.seconds(1)
        self.assertEqual([row for row in bank.rows if "No account" not in row], ["Cherry"])
        bank.slash("probe")
        self.assertIn("2 in transfer", " ".join(bank.said))

    def test_it_is_back_as_soon_as_its_transfer_is_off(self):
        self.plan("Zuzu")
        self.assertNotIn("Zuzu", self.names())
        self.bank.waiting.clear()
        self.bank.helper()
        self.assertIn("Zuzu", self.names())
        self.assertNotIn("transfer", self.status)

    def test_the_one_you_play_shows_its_own_things(self):
        self.plan("Zuzu", "Zaza")
        self.play("Zuzu")
        self.assertEqual(self.names(), ["Alta", "Altb", "Cherry", "Zuzu"])
        self.assertIn("1 in transfer left out", self.status)

    def test_one_of_two_with_the_same_name(self):
        self.play("Cherry", "Muinin")
        self.play("Cherry")
        self.names("")
        self.assertIn("Cherry (Muinin)", self.listed)
        self.bank.waiting[key("Cherry", "Muinin")] = "Siochain", DUE
        self.bank.helper()
        self.names("")
        self.assertEqual([name for name in self.listed if "Cherry" in name], ["Cherry (Aruna)"])
        self.assertEqual(self.bank.saved(server="Muinin").gold, 42, "its snapshot stays in the save file")
        # and for one that has another name
        self.play("Zaza")
        self.names("")
        self.assertEqual([name for name in self.listed if "Cherry" in name], ["Cherry (Aruna)"])
        self.assertIn("Cherry", self.names("Aruna"))

    def test_one_that_was_removed_is_not_counted(self):
        self.names()
        self.bank.slash()
        self.bank.run("GlobalBank.Remove('Zuzu')")
        self.bank.slash()
        self.bank.waiting[key("Zuzu")] = "Muinin", DUE
        # the helper hasn't read this character's save file since
        self.bank.disk.update({path: text.replace("  notes", '  away = "Zuzu (Aruna)~Muinin~5",\n  notes') for path, text in self.bank.disk.items()})
        self.assertNotIn("Zuzu", self.names())
        self.assertNotIn("transfer", self.status)


class ArrivalTest(ArrivalCase):
    def test_under_another_name(self):
        bank = self.bank
        self.plan("Zuzu", "Zaza")
        now = self.move("Zuzu", "Zizi")
        self.known(now, "Zuzu")
        self.assertEqual(now.server, "Muinin")
        self.assertTrue(DUE < now.since[0] < DUE + 200, now.since)
        self.assertEqual([line for line in bank.said if "server transfer" in line],
                         ["Global Bank: this is Zuzu from Aruna, moved here by a server transfer, so its old copy is out of the lists. "
                          "Should that be wrong, its next login on Aruna brings it back."])
        # at once, and after the helper has read its save file
        self.assertEqual(self.names(""), ["Alta", "Altb", "Cherry", "Zizi"])
        self.assertIn("1 in transfer left out", self.status)
        del bank.waiting[key("Zuzu")]
        self.play("Cherry")
        self.assertEqual(self.names(""), ["Alta", "Altb", "Cherry", "Zizi"])
        self.assertIn("1 in transfer left out", self.status)
        # it stays known, and nobody looks for it again
        bank.run("looks = 0; local look = GlobalBank.Recognise; GlobalBank.Recognise = function(c) looks = looks + 1; look(c) end")
        self.play("Zizi", "Muinin")
        self.known(self.written, "Zuzu")
        self.assertEqual(bank.g.looks or 0, 0)

    def test_with_its_name(self):
        bank = self.bank
        self.plan("Zuzu")
        bank.g.PersonAt("Zuzu", "Aruna").mails = bank.eval("{ { from = 'Ann', subject = 'Hi', gold = 5, days = 20 } }")
        self.play("Zuzu")
        bank.g.OpenMail()
        bank.seconds(5)
        now = self.move("Zuzu")
        self.known(now, "Zuzu")
        self.assertIsNone(bank.g.GlobalBank_Others, "its old copy was in the same save file")
        self.assertIsNone(bank.g.GlobalBank_MailOthers)
        self.assertEqual(self.names(""), ["Alta", "Altb", "Cherry", "Zaza", "Zuzu"])

    def test_nobody_saw_that_it_was_registered(self):
        self.known(self.move("Zuzu", "Zizi"), "Zuzu")

    def test_nobody_saw_it_and_it_is_not_quite_the_same(self):
        for change in ("me.gold = 41238",                                                    # its gold
                       "for i = 1, 5 do me.bag[i].count = me.bag[i].count + 40 end",         # five stacks of some forty things
                       "me.classes[2][3] = 91"):                                             # a class went down a level
            with self.subTest(change=change):
                self.setUp()
                self.unknown(self.move("Zuzu", "Zizi", change=change))
                self.assertIn("Zuzu", self.names(""))
        # a stack or two are
        self.setUp()
        self.known(self.move("Zuzu", "Zizi", change="me.bag[1], me.bag[2] = nil, { item = 'potion' }"), "Zuzu")

    def test_nobody_saw_it_and_its_gold_says_little(self):
        # Two that come straight out of the same boost package have all of it alike, and can be on two servers
        for gold in 0, 813, 41235, 41299:
            with self.subTest(gold=gold):
                self.setUp()
                self.bank.g.PersonAt("Zuzu", "Aruna").gold = gold
                self.play("Zuzu")
                self.unknown(self.move("Zuzu", "Zizi"))
                self.assertIn("Zuzu", self.names(""))
        self.setUp()
        self.bank.g.PersonAt("Zuzu", "Aruna").gold = 0
        self.play("Zuzu")
        self.plan("Zuzu")
        self.known(self.move("Zuzu", "Zizi"), "Zuzu")  # one that is registered is known without

    def test_one_that_waits_may_have_changed_more(self):
        change = "me.gold = 5; for i = 1, 8 do me.bag[i].count = me.bag[i].count + 40 end; me.level = 101; me.classes[1][3] = 101"
        self.plan("Zuzu", "Zaza", "Alta", "Altb")
        self.known(self.move("Zuzu", "Zizi", change=change), "Zuzu")

    def test_one_that_waits_and_is_another(self):
        self.plan("Zuzu", "Zaza")
        self.unknown(self.move("Alta", "Zizi"))  # nobody saw Alta registered, and Altb carries the same
        self.assertEqual([name for name in self.names("") if name in ("Zuzu", "Zaza", "Alta", "Altb")], ["Alta", "Altb"])

    def test_two_that_carry_the_same(self):
        self.plan("Alta", "Altb")
        self.unknown(self.move("Alta", "Zizi"))
        self.setUp()
        self.plan("Alta", "Altb")
        self.known(self.move("Alta"), "Alta")  # by its name
        # one of them stays where it is
        self.setUp()
        self.plan("Alta")
        self.known(self.move("Alta", "Zizi"), "Alta")

    def test_the_same_name_says_little_when_all_else_differs(self):
        self.plan("Zuzu", "Zaza")
        now = self.move("Zaza", "Zuzu")  # what was Zaza has the name that Zuzu had on the old server
        self.known(now, "Zaza")

    def test_only_who_can_have_moved_by_now(self):
        self.plan("Zuzu", due=DUE + 7 * 86400)
        self.unknown(self.move("Zuzu", "Zizi"))  # another one's maintenance
        self.setUp()
        self.plan("Zuzu", to="Siochain")
        self.unknown(self.move("Zuzu", "Zizi"))
        self.setUp()
        self.plan("Zuzu", due=0)  # gone from its old server for certain
        self.known(self.move("Zuzu", "Zizi"), "Zuzu")

    def test_servers_are_the_same_however_they_are_written(self):
        self.plan("Zuzu", to="muinin (PvE)")
        self.known(self.move("Zuzu", "Zizi", change="me.gold = 5"), "Zuzu")

    def test_below_level_85_nobody_moves(self):
        self.bank.run("for _, name in ipairs({ 'Zuzu', 'Zaza' }) do PersonAt(name, 'Aruna').classes = { { 'Mage', 'MAGE', 84 } } end; PersonAt('Zaza', 'Aruna').gold = 41778")
        self.play("Zuzu")
        self.play("Zaza")
        self.plan("Zuzu")
        self.count_reads()
        self.unknown(self.move("Zuzu", "Zizi"))
        self.assertEqual(self.bank.g.read, 0, "nothing to look for")
        # one that is above it now, and an old copy that was not
        self.unknown(self.move("Zaza", "Zoe", change="me.classes[1][3] = 90"))
        self.assertEqual(self.bank.g.read, 1)

    def test_a_bank_that_nobody_saw_on_its_old_server(self):
        self.bank.g.FILES["Zuzu"] = self.bank.g.FILES["Zuzu"].replace("~60~40~1~", "~60~40~0~").split("`K~")[0] + '"\n'
        self.bank.helper()
        self.known(self.move("Zuzu", "Zizi"), "Zuzu")

    def test_one_that_moves_again_and_again(self):
        now = self.move("Zuzu", "Zizi")
        self.leave()
        self.bank.g.Transfer("Zizi", "Muinin", "Siochain", "Zozo")
        self.play("Zozo", "Siochain")
        self.assertEqual([was[:2] for was in self.written.former], [("Zizi", "Muinin"), ("Zuzu", "Aruna")])
        self.assertEqual(self.written.former[1], now.former[0], "with the time of that move")
        for i in range(6):
            self.leave()
            self.bank.g.Transfer(*(("Zozo", "Siochain") if i == 0 else (f"Zo{i - 1}", f"Server{i - 1}")), f"Server{i}", f"Zo{i}")
            self.play(f"Zo{i}", f"Server{i}")
        self.assertEqual([was[0] for was in self.written.former], ["Zo4", "Zo3", "Zo2", "Zo1", "Zo0"], "five at the most")

    def test_without_the_helper_it_is_looked_at_next_time(self):
        bank = self.bank
        self.leave()
        bank.disk.clear()
        bank.g.Transfer("Zuzu", "Aruna", "Muinin", "Zizi")
        self.count_reads()
        bank.enter("Zizi", "Muinin")
        bank.seconds(20)
        self.unknown(self.written, "n")
        for _ in range(3):
            bank.g.Loot("ore", 5)
            bank.seconds(20)
        self.assertEqual(bank.g.read, 1, "once in a session, and not with everything it picks up")
        came = self.written.since[0]
        bank.logout()
        bank.helper()
        bank.enter("Zizi", "Muinin")
        bank.seconds(20)
        now = self.written
        self.assertEqual([was[:2] for was in now.former], [("Zuzu", "Aruna")])
        self.assertEqual(now.since, (came, ""), "it is still there since then")
        self.assertGreater(now.former[0][2], came)

    def test_one_whose_save_file_was_lost_was_there_before(self):
        bank = self.bank
        self.play("Zaza", "Aruna")
        self.leave()
        # Zaza's twin on another server: it must not be taken for it
        bank.run("local zaza = PersonAt('Zaza', 'Aruna'); Person('Zoe', 'Muinin', { gold = zaza.gold, bag = zaza.bag, classes = zaza.classes, level = 100 })")
        bank.g.FILES["Zaza"] = None
        bank.enter("Zaza")
        bank.seconds(20)
        self.unknown(self.written, "o")

    def test_who_was_there_before_this_version(self):
        bank = self.bank
        self.leave()
        bank.g.FILES["Zuzu"] = bank.g.FILES["Zuzu"].split("`A~")[0] + bank.g.FILES["Zuzu"][bank.g.FILES["Zuzu"].index("`T~"):]
        bank.helper()
        self.count_reads()
        bank.g.clockUnknown = True
        bank.enter("Zuzu")
        bank.seconds(20)
        self.assertIsNone(self.written.since, "since when isn't known yet")
        bank.g.clockUnknown = False
        bank.g.Loot("potion", 1)
        bank.seconds(20)
        self.assertEqual(bank.g.read, 0, "it isn't new here")
        self.assertEqual(self.written.since[1], "o")
        self.assertGreater(self.written.since[0], 1700000000)
        since = self.written.since
        self.leave()
        self.play("Zuzu")
        self.assertEqual(self.written.since, since)

    def test_while_the_time_is_unknown(self):
        bank = self.bank
        self.plan("Zuzu")
        self.leave()
        bank.g.Transfer("Zuzu", "Aruna", "Muinin", "Zizi")
        bank.g.clockUnknown = True
        self.play("Zizi", "Muinin")
        self.assertEqual((self.written.former, self.written.since), ([("Zuzu", "Aruna", 0)], (0, "")))
        # known a little later
        bank.g.clockUnknown = False
        bank.g.Loot("potion", 1)
        bank.seconds(20)
        self.assertGreater(self.written.since[0], 1700000000)

    def test_it_looks_at_the_others_once(self):
        bank = self.bank
        self.count_reads()
        self.play("Alta")
        self.assertEqual(bank.g.read, 0, "never for one that was looked at already")
        self.move("Zaza", "Zoe", change="me.gold = 1")
        self.assertEqual(bank.g.read, 1)
        for _ in range(3):
            bank.g.Loot("ore", 5)
            bank.seconds(20)
        bank.reload()
        bank.seconds(20)
        self.assertEqual(bank.g.read, 1)


class HowMuchIsEnoughTest(ArrivalCase):
    """Nobody is taken for somebody else, and the one it is isn't missed for small things."""

    def test_a_stranger_with_some_of_the_same_things(self):
        self.plan("Zuzu")
        self.unknown(self.stranger("Neu", "gold = 5, bag = { z.bag[1], z.bag[2], z.bag[3], z.bag[4], z.bag[5], z.bag[6], z.bag[7], z.bag[8] }, bank = z.bank"))
        # a stack that one of them has forty times, and the other once
        many = "(function() local bag = {}; for i = 1, 40 do bag[i] = { item = 'ore', count = 7 } end; return bag end)()"
        for old, new in (many, "{ { item = 'ore', count = 7 } }"), ("{ { item = 'ore', count = 7 } }", many):
            self.setUp()
            self.leave()
            self.bank.run(f"local z = PersonAt('Zuzu', 'Aruna'); z.gold, z.bank, z.worn, z.bag = 0, {{}}, {{}}, {old}")
            self.play("Zuzu")
            self.plan("Zuzu")
            self.unknown(self.stranger("Neu", f"gold = 0, bag = {new}"))

    def test_one_with_next_to_nothing(self):
        empty = "gold = 0, classes = { { 'Mage', 'MAGE', 100 } }"
        for name, known in ("Neu", False), ("Leer", True):
            with self.subTest(name=name):
                self.setUp()
                self.stranger("Leer", empty, "Aruna")
                self.plan("Leer")
                now = self.stranger(name, empty)
                self.known(now, "Leer") if known else self.unknown(now)  # its name is all there is to go by

    def test_its_name_counts_when_it_changed_a_lot(self):
        change = "me.gold = 5; for i = 1, 15 do me.bag[i].count = me.bag[i].count + 40 end"
        self.plan("Zuzu")
        self.known(self.move("Zuzu", change=change), "Zuzu")
        self.setUp()
        self.plan("Zuzu")
        self.unknown(self.move("Zuzu", "Zizi", change=change))

    def test_its_gold_alone_is_not_enough_when_nobody_saw_it(self):
        self.leave()
        self.bank.run("for slot = 4, 20 do PersonAt('Zuzu', 'Aruna').bag[slot] = nil end; PersonAt('Zuzu', 'Aruna').bank = {}")
        self.play("Zuzu")
        self.unknown(self.move("Zuzu", "Zizi"))

    def test_two_old_copies_of_it(self):
        # It moved twice, the first time before this version. Which of the two is the latest nobody can tell here.
        self.stranger("Zoe", "gold = 3", "Siochain")
        self.bank.run("local z, zoe = PersonAt('Zuzu', 'Aruna'), PersonAt('Zoe', 'Siochain'); zoe.gold, zoe.bag, zoe.bank, zoe.worn = z.gold, z.bag, z.bank, z.worn")
        self.play("Zoe", "Siochain")
        self.unknown(self.move("Zuzu", "Zizi"))

    def test_rubies_and_diamonds_say_nothing(self):
        # rubies stay behind, and the whole account has the same diamonds
        self.leave()
        self.bank.run("local z = PersonAt('Zuzu', 'Aruna'); z.bonus, z.account, z.bank, z.worn = 7, 12, {}, {}; for slot = 1, 20 do z.bag[slot] = slot <= 10 and { item = 'ore', count = 300 + slot } or nil end")
        self.play("Zuzu")
        self.known(self.move("Zuzu", "Zizi", change="me.account = 3; me.bag[1] = nil"), "Zuzu")

    def test_gear_is_told_apart_by_what_was_made_of_it(self):
        def swords(first):
            return "gold = 0, bag = { %s }" % ", ".join(f"{{ item = 'sword', plus = {first + i}, stats = {{ {i % 4 + 1} }} }}" for i in range(8))
        self.stranger("Ora", swords(1), "Aruna")
        self.stranger("Orb", swords(11), "Aruna")
        self.plan("Ora", "Orb")
        self.known(self.move("Orb", "Zizi"), "Orb")

    def test_its_bank_comes_a_little_later(self):
        bank = self.bank
        self.leave()
        bank.g.Transfer("Zuzu", "Aruna", "Muinin", "Zizi")
        bank.run("local me = PersonAt('Zizi', 'Muinin'); coming, size = me.bank, me.bankSize; me.bank, me.bankSize = {}, 0")
        self.play("Zizi", "Muinin")
        self.unknown(self.written, "n")  # only all of it is compared
        bank.slash()
        bank.run("GlobalBank.server = ''; GlobalBank.Changed()")
        self.assertIn("Zuzu", bank.rows)
        bank.run("Me().bank, Me().bankSize = coming, size")
        bank.g.Loot("potion", 1)
        bank.seconds(20)
        self.assertEqual([was[:2] for was in self.written.former], [("Zuzu", "Aruna")])
        # and the window that is open shows it
        self.assertEqual(sorted(row for row in bank.rows if "No account" not in row), ["Alta", "Altb", "Cherry", "Zaza", "Zizi"])


@unittest.skipUnless(updates.SHELL, "PowerShell required")
class WithTheRealHelperTest(ArrivalCase):
    """What the game writes, read by the helper's own functions, and the other way round."""

    chrome = None  # what Chrome wrote down (PowerShell); None: the stand-in for the helper

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="gb-arrivals-"))
        self.addCleanup(shutil.rmtree, self.root)
        super().setUp()

    def update(self):
        """One update after a logout; its database is what the game reads next."""
        if self.chrome is None:
            return super().update()
        bank, files = self.bank, self.root / "files"
        files.mkdir(exist_ok=True)
        puts = []
        for name, text in bank.g.FILES.items():
            (files / name).write_text(text, encoding="utf-8")
            puts.append(f"PutFile '{name}' {1700000000 + int(bank.g.WRITTEN[name])}")
        script = self.root / "turn.ps1"
        script.write_text(updates.PRELUDE.replace("FIXTURE", str(self.root)).replace("SOURCE", str(updates.HELPER)) + moves.MORE + r"""
function PutFile([string]$who, [int64]$seconds) {
    $dir = Join-Path $SaveFolder $who
    [void][IO.Directory]::CreateDirectory($dir)
    $file = Join-Path $dir 'SaveVariables.lua'
    [IO.File]::Copy((Join-Path (Join-Path $fixture 'files') $who), $file, $true)
    [IO.File]::SetLastWriteTimeUtc($file, [DateTimeOffset]::FromUnixTimeSeconds($seconds).UtcDateTime)
}
""" + "\n".join(puts) + f"\nLoad-Model\nChrome {self.chrome}\n[void](Turn)\nWrite-Output \"said: $($script:said -join ' | ')\"\n", encoding="utf-8-sig")
        done = subprocess.run([updates.SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        bank.disk[DATABASE] = (self.root / "data" / "GlobalBankDatabase.lua").read_text(encoding="utf-8")
        self.said = done.stdout

    def test_from_the_mark_to_the_note_of_the_new_name(self):
        bank = self.bank
        bank.run("local other = PersonAt('K\\195\\164the', 'Aruna'); other.classes = { { 'Mage', 'MAGE', 90 } }; other.bag[2] = { item = 'sword', plus = 4, stats = { 1, 3 } }")
        self.play("Käthe")
        self.play("Cherry")
        self.names()
        bank.slash()
        bank.run("GlobalBank.SetNote('Zuzu', 'herbs')")
        bank.slash()
        self.chrome = "@()"
        self.leave()
        self.assertIn("Found 6 characters.", self.said)
        plan = ", ".join(f"@{{ name = '{name}'; from = '{server}'; to = 'muinin (PvE)'; at = 1700000001; due = {DUE}; back = {DUE + 10800} }}"
                         for name, server in (("Zuzu", "Aruna"), ("Käthe", "Aruna (PvE)")))
        self.chrome = f"@({plan})"
        self.update()
        self.assertIn("In transfer to muinin (PvE), so left out of the lists until the first login there: Käthe (Aruna), Zuzu (Aruna).", self.said)
        bank.enter("Cherry")
        bank.seconds(20)
        self.assertEqual(self.names(), ["Alta", "Altb", "Cherry", "Zaza"])
        self.assertIn("2 in transfer left out", self.status)
        # both log in on the new server before the helper has seen either of them
        now = self.move("Zuzu", "Zizi", change="me.gold = 41000")
        self.assertEqual(now.former, [("Zuzu", "Aruna", now.since[0])])
        bank.logout()
        bank.g.Transfer("Käthe", "Aruna", "Muinin", "Käthchen")
        bank.enter("Käthchen", "Muinin")
        bank.seconds(20)
        self.assertEqual([was[:2] for was in self.written.former], [("Käthe", "Aruna")])
        self.leave()
        for line in ("Zuzu (Aruna) is Zizi (Muinin) now", "Käthe (Aruna) is Käthchen (Muinin) now", "Note for Zizi (Muinin): herbs"):
            self.assertIn(line, self.said)
        bank.enter("Zaza")
        bank.seconds(20)
        self.assertEqual(self.names(""), ["Alta", "Altb", "Cherry", "Käthchen", "Zaza", "Zizi"])
        self.assertNotIn("transfer", self.status)
        self.assertEqual(bank.eval("GlobalBank.NoteRecord('Zizi (Muinin)').t"), "herbs")


if __name__ == "__main__":
    unittest.main()
