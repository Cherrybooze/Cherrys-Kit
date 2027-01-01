"""Global Bank's macro and settings backups: the macro file layout, the day-old rotation, restoring, and refusing bad input."""
import importlib.util
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from node_script import to_the_end

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'
SCRIPT = HELPER / 'GlobalBank-Backups.ps1'
POWERSHELL = shutil.which('powershell') or shutil.which('pwsh')
ENTRY = 1288
COUNT = 56
SHARED = (b'CherrysGrid_DB = {\r\n\t["scale"] = 1,\r\n}\r\n'
          b'KittyCombo_Setting = {\r\n\t["note"] = "looks = like\\na variable",\r\n}\r\n'
          b'RWA_DB = {\r\n\t["auras"] = {\r\n\t\t["My aura"] = {\r\n\t\t\t["id"] = 1,\r\n\t\t},\r\n\t},\r\n}\r\n')


def macro_file(macros=None):
    data = bytearray(struct.pack('<II', ENTRY, COUNT))
    for slot in range(COUNT):
        entry = bytearray(ENTRY)
        entry[:8] = struct.pack('<Ii', slot, -1)
        if macros and slot in macros:
            icon, name, text = macros[slot]
            entry[4:8] = struct.pack('<i', icon)
            raw = name.encode('utf-8')
            entry[8:8 + len(raw)] = raw
            raw = text.encode('utf-8')
            entry[264:264 + len(raw)] = raw
        data += entry
    return bytes(data)


class SaveFolderCase(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.saves = self.tmp / 'Runes of Magic'
        self.data = self.tmp / 'game' / 'interface' / 'GlobalBankHelper'
        self.data.mkdir(parents=True)
        (self.saves / 'Alice').mkdir(parents=True)
        (self.saves / 'Bob').mkdir()
        (self.saves / 'SaveVariables.lua').write_bytes(SHARED)
        (self.saves / 'Alice/Macro.bsd').write_bytes(macro_file({0: (1, '', '/run one()'), 15: (22, 'Häus', '/run two("ä")')}))
        (self.saves / 'Alice/SaveVariables.lua').write_bytes(b'zBag_LOCAL = {\r\n}\r\n')
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file())
        (self.saves / 'Bob/SaveVariables.lua').write_bytes(b'zBag_LOCAL = {\r\n}\r\n')

    def run_ps(self, body, expect_error=False):
        script = (f". '{HELPER / 'GlobalBank-Bridge.ps1'}'\n. '{SCRIPT}'\n$save='{self.saves}'\n$data='{self.data}'\n"
                  "function Test-GameRunning($d) { return [bool]$env:GB_TEST_GAME }\n" + body)
        path = self.tmp / 'run.ps1'
        path.write_text(script, encoding='utf-8-sig')
        result = subprocess.run([POWERSHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(path)],
                                capture_output=True, text=True, encoding='utf-8', errors='replace', env=self.env())
        if expect_error:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def env(self):
        return dict(os.environ, GB_TEST_GAME=getattr(self, 'game', ''))

    def ps_json(self, expression):
        return json.loads(self.run_ps('[Console]::OutputEncoding=[Text.Encoding]::UTF8\n'
                                      f'ConvertTo-Json -InputObject ({expression}) -Depth 8 -Compress'))

    def age(self, path, hours):
        os.utime(path, (os.path.getmtime(path) - hours * 3600,) * 2)

    def backups(self):
        return self.data / 'Backups'


@unittest.skipUnless(POWERSHELL, 'needs PowerShell')
class BackupTests(SaveFolderCase):
    def test_macro_file_reads_slots_names_and_text(self):
        macros = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Alice' / 'Macro.bsd'}')")
        self.assertEqual([macro['slot'] for macro in macros], [0, 15])
        self.assertEqual(macros[1], {'slot': 15, 'icon': 22, 'name': 'Häus', 'text': '/run two("ä")'})

    def test_overview_lists_macros_and_keeps_no_copy_of_an_empty_file(self):
        overview = self.ps_json('Get-BackupOverview $save $data')
        self.assertEqual([character['name'] for character in overview['characters']], ['Alice'])
        self.assertEqual(overview['noMacros'], ['Bob'])
        self.assertTrue((self.backups() / 'Characters/Alice/newest/Macro.bsd').exists())
        self.assertFalse((self.backups() / 'Characters/Bob/newest/Macro.bsd').exists())
        self.assertTrue((self.backups() / 'Characters/Bob/newest/SaveVariables.lua').exists())
        self.assertEqual((self.backups() / 'Shared/newest/SaveVariables.lua').read_bytes(), SHARED)

    def test_rotation_keeps_a_copy_about_a_day_old(self):
        shared = self.saves / 'SaveVariables.lua'
        folder = self.backups() / 'Shared'
        update = 'Update-Backups $save $data | Out-Null'
        self.run_ps(update)
        for version in (b'-- second\r\n', b'-- third\r\n'):
            shared.write_bytes(SHARED + version)
            self.age(shared, -0.01)
            self.run_ps(update)
        self.assertEqual((folder / 'newest/SaveVariables.lua').read_bytes(), SHARED + b'-- third\r\n')
        self.assertEqual((folder / 'held/SaveVariables.lua').read_bytes(), SHARED, 'the first copy waits')
        self.assertFalse((folder / 'earlier').exists())
        self.age(folder / 'held/SaveVariables.lua', 25)
        shared.write_bytes(SHARED + b'-- fourth\r\n')
        self.age(shared, -0.02)
        self.run_ps(update)
        self.assertEqual((folder / 'earlier/SaveVariables.lua').read_bytes(), SHARED)
        self.assertEqual((folder / 'held/SaveVariables.lua').read_bytes(), SHARED + b'-- third\r\n')
        self.assertEqual((folder / 'newest/SaveVariables.lua').read_bytes(), SHARED + b'-- fourth\r\n')
        # Nothing saved since: the same file costs nothing
        self.assertEqual(self.run_ps('Update-Backups $save $data'), '0')

    def test_a_copy_carries_the_saves_own_time_whatever_the_swap_does(self):
        # Otherwise each round would take every save for a new one and push the older copies out
        swap = 'function Move-GBFile($from, $to) { [IO.File]::Copy($from, $to, $true); [IO.File]::Delete($from); [IO.File]::SetLastWriteTimeUtc($to, [DateTime]::UtcNow) }\n'
        self.age(self.saves / 'SaveVariables.lua', 1)
        out = self.run_ps(swap + 'Update-Backups $save $data; Update-Backups $save $data')
        self.assertEqual(out.split(), ['5', '0'])
        self.assertEqual((self.backups() / 'Shared/newest/SaveVariables.lua').stat().st_mtime, (self.saves / 'SaveVariables.lua').stat().st_mtime)

    def test_a_damaged_looking_save_does_not_replace_the_earlier_copy_for_a_week(self):
        folder = self.backups() / 'Shared'
        for name in ('earlier', 'held', 'newest'):
            (folder / name).mkdir(parents=True)
        (folder / 'earlier/SaveVariables.lua').write_bytes(SHARED)
        (folder / 'held/SaveVariables.lua').write_bytes(b'x')
        (folder / 'newest/SaveVariables.lua').write_bytes(b'y')
        self.age(folder / 'earlier/SaveVariables.lua', 30)
        self.age(folder / 'held/SaveVariables.lua', 25)
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.assertEqual((folder / 'earlier/SaveVariables.lua').read_bytes(), SHARED)

    def test_settings_compare_and_one_variable_goes_back_with_the_others_untouched(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        changed = SHARED.replace(b'["scale"] = 1', b'["scale"] = 2').replace(b'["id"] = 1', b'["id"] = 9')
        (self.saves / 'SaveVariables.lua').write_bytes(changed)
        rows = {row['name']: row for row in self.ps_json('Get-BackupSettings $save $data ""')['rows']}
        self.assertEqual(set(rows), {'CherrysGrid_DB', 'KittyCombo_Setting', 'RWA_DB'}, 'a line inside a string is not a variable')
        self.assertEqual(rows['RWA_DB']['newest'], 'changed')
        self.assertEqual(rows['KittyCombo_Setting']['newest'], 'same')
        self.run_ps('Restore-BackupSettings $save $data "" "RWA_DB" "newest"')
        restored = (self.saves / 'SaveVariables.lua').read_bytes()
        self.assertIn(b'["id"] = 1', restored)
        self.assertIn(b'["scale"] = 2', restored, 'other addons keep their current settings')
        # Undo finds the file it replaced
        self.run_ps('Restore-BackupSettings $save $data "" "" "before"')
        self.assertEqual((self.saves / 'SaveVariables.lua').read_bytes(), changed)

    def test_a_restored_save_file_keeps_the_time_its_character_logged_out(self):
        # By that time Global Bank tells whether a character has logged in since its server transfer
        live = self.saves / 'Alice/SaveVariables.lua'

        def logged_out(text, days):
            live.write_bytes(text)
            at = int(os.path.getmtime(live)) - days * 86400
            os.utime(live, (at, at))
            return at
        then = logged_out(SHARED, 9)
        self.run_ps('Update-Backups $save $data | Out-Null')
        last = logged_out(SHARED.replace(b'["scale"] = 1', b'["scale"] = 2'), 2)
        self.run_ps('Restore-BackupSettings $save $data "Alice" "CherrysGrid_DB" "newest"')
        self.assertEqual((live.read_bytes(), int(os.path.getmtime(live))), (SHARED, last), 'one of its settings')
        # A whole file is that day's, with everything Global Bank knew then
        logged_out(SHARED.replace(b'["scale"] = 1', b'["scale"] = 2'), 2)
        self.run_ps('Restore-BackupSettings $save $data "Alice" "" "newest"')
        self.assertEqual((live.read_bytes(), int(os.path.getmtime(live))), (SHARED, then), 'all of them')

    def test_bytes_that_are_not_utf8_survive_a_restore(self):
        text = SHARED + b'Other = {\r\n\t["x"] = "\xe4\xff",\r\n}\r\n'
        (self.saves / 'SaveVariables.lua').write_bytes(text)
        self.run_ps('Update-Backups $save $data | Out-Null')
        (self.saves / 'SaveVariables.lua').write_bytes(text.replace(b'"note"', b'"nope"'))
        self.run_ps('Restore-BackupSettings $save $data "" "KittyCombo_Setting" "newest"')
        self.assertEqual((self.saves / 'SaveVariables.lua').read_bytes(), text)

    def test_macros_restore_whole_and_one_slot(self):
        original = (self.saves / 'Alice/Macro.bsd').read_bytes()
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.run_ps('Set-BackupMacro $save $data @("Alice") 0 $false 5 "New" "/run new()" | Out-Null')
        self.run_ps('Set-BackupMacro $save $data @("Alice") 15 $false -1 "" "" | Out-Null')
        macros = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Alice' / 'Macro.bsd'}')")
        self.assertEqual([(m['slot'], m['icon'], m['name'], m['text']) for m in macros], [(0, 5, 'New', '/run new()')])
        self.run_ps('Restore-BackupMacros $save $data "Alice" 15 "newest"')
        macros = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Alice' / 'Macro.bsd'}')")
        self.assertEqual([m['slot'] for m in macros], [0, 15])
        self.assertEqual(macros[0]['text'], '/run new()', 'the other slot stays')
        self.run_ps('Restore-BackupMacros $save $data "Alice" -1 "newest"')
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), original)

    def test_a_change_from_the_page_stays_out_of_the_backups_until_the_game_saves(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        kept = self.backups() / 'Characters/Alice/newest/Macro.bsd'
        original = kept.read_bytes()
        self.run_ps('Set-BackupMacro $save $data @("Alice") 0 $false 5 "New" "/run new()" | Out-Null')
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.assertEqual(kept.read_bytes(), original)
        saved = macro_file({3: (1, '', '/run game()')})
        (self.saves / 'Alice/Macro.bsd').write_bytes(saved)
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.assertEqual(kept.read_bytes(), saved)
        self.assertEqual((self.backups() / 'Characters/Alice/held/Macro.bsd').read_bytes(), original)

    def test_copy_takes_the_first_free_slot_and_says_who_has_no_room(self):
        full = {slot: (1, '', 'x') for slot in range(COUNT)}
        (self.saves / 'Alice/Macro.bsd').write_bytes(macro_file(full))
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file({0: (1, '', 'keep')}))
        answer = self.ps_json('Set-BackupMacro $save $data @("Alice","Bob") 0 $true 3 "Copy" "/run c()"')
        self.assertEqual(answer, ['Alice'])
        macros = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Bob' / 'Macro.bsd'}')")
        self.assertEqual([(m['slot'], m['text']) for m in macros], [(0, 'keep'), (1, '/run c()')])

    def test_a_copied_macro_only_goes_where_it_is_missing(self):
        # A long list goes in parts, so after a failure half-way the same button is pressed again
        message = self.tmp / 'message.json'
        message.write_text(json.dumps({'type': 'backup-macro-set', 'characters': ['Alice', 'Bob'], 'slot': 0, 'firstFree': True, 'icon': 9, 'name': '', 'text': '/run one()'}), encoding='utf-8')
        call = f"Invoke-BackupMessage ([IO.File]::ReadAllText('{message}', [Text.Encoding]::UTF8) | ConvertFrom-Json) $data $save"
        alice = (self.saves / 'Alice/Macro.bsd').read_bytes()
        self.assertEqual(self.ps_json(call), {'full': [], 'had': ['Alice']})
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), alice)
        bob = (self.saves / 'Bob/Macro.bsd').read_bytes()
        self.assertEqual(bob, macro_file({0: (9, '', '/run one()')}))
        self.assertEqual(self.ps_json(call), {'full': [], 'had': ['Alice', 'Bob']})
        self.assertEqual((self.saves / 'Bob/Macro.bsd').read_bytes(), bob)

    def test_one_that_cannot_take_a_macro_stops_none_of_the_others(self):
        for name in ('Cara', 'Dora'):
            (self.saves / name).mkdir()
            (self.saves / name / 'SaveVariables.lua').write_bytes(b'zBag_LOCAL = {\r\n}\r\n')
        (self.saves / 'Dora/Macro.bsd').write_bytes(macro_file())
        out = self.run_ps(r"""
$held = New-Object IO.FileStream("$save/Dora/Macro.bsd", [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try { (Set-BackupMacro $save $data @('Nobody', 'Cara', 'Dora', '..', 'Alice', 'Bob') 0 $true 3 'Copy' '/run c()') -join ',' } finally { $held.Dispose() }
""")
        self.assertEqual(out, 'Nobody,Cara,Dora,..')
        for name, slot in (('Alice', 1), ('Bob', 0)):
            macros = self.ps_json(f"@(Read-MacroFile '{self.saves / name / 'Macro.bsd'}')")
            self.assertIn((slot, 'Copy'), [(m['slot'], m['name']) for m in macros])
        self.assertFalse((self.saves / 'Cara/Macro.bsd').exists())
        self.assertEqual(sorted(self.ps_json('Get-BackupOverview $save $data')['noMacros']), ['Cara', 'Dora'])
        # For one of them it's an error, so nobody hears that it was saved
        self.assertIn('Cara has no macro file yet', self.run_ps("Set-BackupMacro $save $data @('Cara') 3 $false 3 'Copy' '/run c()'", expect_error=True))
        self.assertIn('does not exist', self.run_ps("Set-BackupMacro $save $data @('Bob') 56 $false 3 'Copy' '/run c()'", expect_error=True))
        self.assertIn('does not exist', self.run_ps("Set-BackupMacro $save $data @('Bob') -1 $false 3 'Copy' '/run c()'", expect_error=True))
        self.assertIn('too long', self.run_ps("Set-BackupMacro $save $data @('Alice', 'Bob') 0 $true 3 ('n' * 256) ''", expect_error=True))

    def test_macros_go_back_to_a_character_whose_file_is_gone(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        original = (self.saves / 'Alice/Macro.bsd').read_bytes()
        (self.saves / 'Alice/Macro.bsd').unlink()
        self.assertIn('Alice has no macro file to put that into', self.run_ps('Restore-BackupMacros $save $data "Alice" 0 "newest"', expect_error=True))
        self.run_ps('Restore-BackupMacros $save $data "Alice" -1 "newest"')
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), original)

    def test_the_same_change_twice_can_still_be_undone(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        original = (self.saves / 'Alice/Macro.bsd').read_bytes()
        change = 'Set-BackupMacro $save $data @("Alice") 0 $false 5 "New" "/run new()" | Out-Null'
        self.run_ps(change + '\nStart-Sleep -Milliseconds 5\n' + change)
        self.assertEqual(len(list((self.backups() / 'Before restore').iterdir())), 1)
        self.run_ps('Restore-BackupMacros $save $data "Alice" -1 "before"')
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), original)

    def test_nothing_is_written_while_the_game_runs(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        before = (self.saves / 'SaveVariables.lua').read_bytes()
        (self.saves / 'SaveVariables.lua').write_bytes(before + b'-- live\r\n')
        macros = (self.saves / 'Alice/Macro.bsd').read_bytes()
        self.game = '1'
        for call in ('Restore-BackupSettings $save $data "" "" "newest"',
                     'Restore-BackupMacros $save $data "Alice" -1 "newest"',
                     'Set-BackupMacro $save $data @("Alice") 0 $false 1 "" "x"'):
            self.assertIn('Close Runes of Magic', self.run_ps(call, expect_error=True))
        self.assertEqual((self.saves / 'SaveVariables.lua').read_bytes(), before + b'-- live\r\n')
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), macros)

    def test_a_character_name_cannot_reach_outside_the_save_folder(self):
        for name in ('..', '..\\..\\x', 'a/b', 'C:\\Windows', 'Nobody'):
            self.assertRegex(self.run_ps(f"Resolve-BackupCharacter $save '{name}'", expect_error=True), 'not valid|no save folder')
        self.assertIn('not valid', self.run_ps('Restore-BackupSettings $save $data "" "x;y" "newest"', expect_error=True))
        self.assertIn('Choose a backup', self.run_ps('Restore-BackupSettings $save $data "" "RWA_DB" "..\\x"', expect_error=True))

    def test_long_macro_text_is_refused_before_anything_is_written(self):
        original = (self.saves / 'Alice/Macro.bsd').read_bytes()
        self.assertIn('too long', self.run_ps('Set-BackupMacro $save $data @("Alice") 0 $false 1 "" ("x" * 1024)', expect_error=True))
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), original)


    def test_one_macro_file_that_cannot_be_read_does_not_stop_the_others(self):
        good = (self.saves / 'Alice/Macro.bsd').read_bytes()
        self.run_ps('Update-Backups $save $data | Out-Null')
        for name in ('Cara', 'Dora', 'Zed'):
            (self.saves / name).mkdir()
            (self.saves / name / 'SaveVariables.lua').write_bytes(b'zBag_LOCAL = {\r\n}\r\n')
        (self.saves / 'Alice/Macro.bsd').write_bytes(b'')
        (self.saves / 'Cara/Macro.bsd').write_bytes(good[:5000])
        (self.saves / 'Dora/Macro.bsd').write_bytes(macro_file({1: (3, 'Dora', '/run dora()')}))
        (self.saves / 'Zed/Macro.bsd').write_bytes(macro_file({2: (4, 'Zed', '/run zed()')}))
        for name in ('Alice', 'Cara'):
            self.age(self.saves / name / 'Macro.bsd', 1)
        out = self.run_ps(r"""
$held = New-Object IO.FileStream("$save/Dora/Macro.bsd", [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try {
    [void](Update-Backups $save $data)
    "$(($script:BackupDamaged | Sort-Object) -join ',')|$([bool]$script:BackupError)"
    (Get-BackupOverview $save $data).characters | ForEach-Object { "$($_.name) $($_.problem) $($_.macros.Count) $([bool]$_.newest)" }
} finally { $held.Dispose() }
[void](Update-Backups $save $data)
"$(($script:BackupDamaged | Sort-Object) -join ',')|$([bool]$script:BackupError)"
""").splitlines()
        self.assertEqual(out[0], 'Alice,Cara|True')
        self.assertEqual(sorted(out[1:-1]), ['Alice damaged 0 True', 'Cara damaged 0 False', 'Dora busy 0 False', 'Zed  1 True'])
        self.assertEqual(out[-1], 'Alice,Cara|False', 'the one that was in use is done now')
        characters = self.backups() / 'Characters'
        self.assertEqual((characters / 'Alice/newest/Macro.bsd').read_bytes(), good, 'the good copy stays')
        self.assertFalse((characters / 'Cara/newest/Macro.bsd').exists())
        self.assertTrue((characters / 'Cara/newest/SaveVariables.lua').exists())
        self.assertTrue((characters / 'Dora/newest/Macro.bsd').exists())
        self.assertIn('/run zed()', (self.data / 'MacroLibrary.json').read_text(encoding='utf-8'))
        # And the good copy goes back over the damaged file, which is kept too
        self.run_ps("Restore-BackupMacros $save $data 'Alice' -1 'newest'")
        self.assertEqual((self.saves / 'Alice/Macro.bsd').read_bytes(), good)
        self.assertEqual([f.read_bytes() for f in (self.backups() / 'Before restore').glob('*/Characters/Alice/Macro.bsd')], [b''])

    def test_a_macro_file_the_game_is_writing_right_now_is_not_damaged(self):
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file()[:9000])
        look = r"""
$bob = (Get-BackupOverview $save $data).characters | Where-Object { $_.name -eq 'Bob' }
"$($bob.problem) $($script:BackupDamaged.Count) $($script:BackupError.Exception.Message)"
"""
        self.assertRegex(self.run_ps(look), r'^busy 0 .*Bob.Macro\.bsd is still being written\.$')
        self.age(self.saves / 'Bob/Macro.bsd', 0.01)
        self.assertEqual(self.run_ps(look), 'damaged 1')

    def test_names_and_texts_come_out_as_the_game_wrote_them(self):
        def entry(slot, icon, name, text):
            raw = bytearray(ENTRY)
            raw[:8] = struct.pack('<Ii', slot, icon)
            raw[8:8 + len(name)] = name
            raw[264:264 + len(text)] = text
            return raw
        entries = [entry(0, 3, b'plain', b'/cast Fire\n/wait 1'), entry(1, 200, 'Größe łódź 日本 😀'.encode('utf-8'), 'ä'.encode('utf-8')),
                   entry(2, 5, 'Größe'.encode('latin-1'), 'plain'.encode('ascii')), entry(3, -1, b'', b'no icon'), entry(4, 0, b'', b''),
                   entry(5, 6, b'n' * 256, b't' * 1024), entry(6, 7, b'short\0left over from before', b'text\0and more'), entry(7, -1, b'\0hidden', b'\0hidden'),
                   entry(8, 9, 'plain'.encode('ascii'), 'ü'.encode('latin-1') + b'x'), entry(9, 1, b'ab', b'c'), entry(10, 1, b'a', b'bc'), entry(11, 1, b'A', b'bc'), entry(12, 1, b'x', 'ö'.encode('utf-8')), entry(13, 1, 'ö'.encode('utf-8'), b'x')]
        entries += [entry(slot, -1, b'', b'') for slot in range(14, COUNT)]
        (self.saves / 'Alice/Macro.bsd').write_bytes(struct.pack('<II', ENTRY, COUNT) + b''.join(entries))
        expected = [(0, 3, 'plain', '/cast Fire\n/wait 1'), (1, 200, 'Größe łódź 日本 😀', 'ä'), (2, 5, 'Größe', 'plain'), (3, -1, '', 'no icon'), (4, 0, '', ''),
                    (5, 6, 'n' * 256, 't' * 1024), (6, 7, 'short', 'text'), (8, 9, 'plain', 'üx'), (9, 1, 'ab', 'c'), (10, 1, 'a', 'bc'), (11, 1, 'A', 'bc'), (12, 1, 'x', 'ö'), (13, 1, 'ö', 'x')]
        path = self.saves / 'Alice/Macro.bsd'
        read, state = self.ps_json(f"@(@{{list=@(Read-MacroFile '{path}')}}, @{{list=@((Get-MacroFileState '{path}').macros)}})")
        for macros in (read['list'], state['list']):
            self.assertEqual([(m['slot'], m['icon'], m['name'], m['text']) for m in macros], expected)
        self.assertNotIn('hash', read['list'][0], 'only the library needs it')
        # Every one is known by the same hash as when its name and text are typed on the page
        hashes = self.run_ps(f"(Get-MacroFileState '{path}').macros | ForEach-Object {{ \"$($_.hash) $((Get-MacroHash $_.name $_.text) -ceq $_.hash)\" }}").splitlines()
        self.assertEqual(len(set(hashes)), len(expected))
        self.assertTrue(all(line.endswith(' True') for line in hashes), hashes)

    def test_the_page_s_list_needs_one_look_at_each_file(self):
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file({4: (2, 'Häus', '/run two("ä")')}))
        out = self.run_ps(r"""
$realState = ${function:Get-MacroFileState}; $realLibrary = ${function:Read-MacroLibrary}
$script:read = @()
function Get-MacroFileState([string]$path) { $script:read += Split-Path -Leaf (Split-Path -Parent $path); return & $realState $path }
function Read-MacroLibrary([string]$dataDirectory) { $script:read += 'the library'; return & $realLibrary $dataDirectory }
foreach ($round in 1..2) {
    $script:read = @()
    $list = Get-BackupOverview $save $data
    "$(($script:read | Sort-Object) -join ',') | $(($list.characters | Sort-Object { $_.name } | ForEach-Object { "$($_.name) $(@($_.macros | Where-Object { $_.library -and $_.latest }).Count)" }) -join ', ') | $($list.library.macros.Count) | $($list.characters[0].macros[0].ContainsKey('hash'))"
}
""")
        self.assertEqual(out.splitlines(), ['Alice,Bob,the library | Alice 2, Bob 1 | 2 | False'] * 2)

    def test_a_locked_settings_file_waits_and_the_rest_goes_on(self):
        out = self.run_ps(r"""
$held = New-Object IO.FileStream("$save/Alice/SaveVariables.lua", [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try { [void](Update-Backups $save $data) } finally { $held.Dispose() }
"$([bool]$script:BackupError) $([IO.File]::Exists("$data/Backups/Characters/Bob/newest/SaveVariables.lua")) $([IO.File]::Exists("$data/Backups/Characters/Alice/newest/Macro.bsd"))"
[void](Update-Backups $save $data)
"$([bool]$script:BackupError) $([IO.File]::Exists("$data/Backups/Characters/Alice/newest/SaveVariables.lua"))"
""")
        self.assertEqual(out.splitlines(), ['True True True', 'False True'])

    def test_macro_files_are_only_read_when_something_is_new(self):
        out = self.run_ps(r"""
$real = ${function:Get-MacroFileState}
$script:read = @()
function Get-MacroFileState([string]$path) { $script:read += Split-Path -Leaf (Split-Path -Parent $path); return & $real $path }
# By name: a folder lists what it has in the file system's own order, which is by name on Windows only
function Look([string]$what) { $script:read = @(); $n = Update-Backups $save $data; "${what}: $(($script:read | Sort-Object) -join ',') $n" }
Look 'first'
Look 'nothing new'
[IO.File]::SetLastWriteTimeUtc("$save/Bob/Macro.bsd", [DateTime]::UtcNow.AddMinutes(-1))
Look 'Bob saved'
[void](Edit-MacroGroupList $data 'add' 'Mine' '')
Look 'the library was changed'
Look 'and is as it was'
[IO.Directory]::Delete("$data/Backups/Characters", $true)
Look 'the backups were deleted'
[IO.File]::WriteAllText("$data/MacroLibrary.json", 'broken')
Look 'a library that cannot be read'
Look 'still broken'
""")
        self.assertEqual(out.splitlines(), [
            'first: Alice,Bob 5', 'nothing new:  0', 'Bob saved: Bob 0', 'the library was changed: Alice,Bob 1', 'and is as it was:  0',
            'the backups were deleted:  3', 'a library that cannot be read: Alice,Bob 0', 'still broken: Alice,Bob 0'])

    def test_a_change_that_was_none_costs_no_kept_copy(self):
        before = self.backups() / 'Before restore'
        for day in range(1, 31):
            (before / f'202611{day:02}-100000-000/Shared').mkdir(parents=True)
            (before / f'202611{day:02}-100000-000/Shared/SaveVariables.lua').write_bytes(b'%d' % day)
        (self.saves / 'Alice/Macro.bsd').write_bytes(macro_file({i: (1, f'n{i}', 'x') for i in range(COUNT)}))
        self.assertEqual(self.run_ps("Set-BackupMacro $save $data @('Alice') 0 $true 5 'New' '/run new()'"), 'Alice')
        self.assertEqual(len(list(before.iterdir())), 30)
        self.assertTrue((before / '20261101-100000-000').exists(), 'nothing was written, so none of them goes')
        self.assertEqual(self.run_ps("Set-BackupMacro $save $data @('Alice', 'Bob') 0 $true 5 'New' '/run new()'"), 'Alice')
        kept = sorted(folder.name for folder in before.iterdir())
        self.assertEqual(len(kept), 30)
        self.assertEqual(kept[0], '20261102-100000-000')
        self.assertTrue((before / kept[-1] / 'Characters/Bob/Macro.bsd').exists())

    def test_names_that_differ_only_in_capitals_are_two_variables(self):
        (self.saves / 'SaveVariables.lua').write_bytes(b'MyAddon = 1\r\nmyaddon = 2\r\n')
        self.run_ps('Update-Backups $save $data | Out-Null')
        (self.saves / 'SaveVariables.lua').write_bytes(b'MyAddon = 1\r\nmyaddon = 3\r\n')
        rows = {row['name']: row['newest'] for row in self.ps_json("Get-BackupSettings $save $data ''")['rows']}
        self.assertEqual(rows, {'MyAddon': 'same', 'myaddon': 'changed'})
        self.run_ps("Restore-BackupSettings $save $data '' 'myaddon' 'newest'")
        self.assertEqual((self.saves / 'SaveVariables.lua').read_bytes(), b'MyAddon = 1\r\nmyaddon = 2\r\n')


@unittest.skipUnless(POWERSHELL, 'needs PowerShell')
class LibraryTests(SaveFolderCase):
    """The macro library, on the same small save folder."""
    def library(self):
        return json.loads((self.data / 'MacroLibrary.json').read_text(encoding='utf-8'))

    def entry(self, name):
        return next(macro for macro in self.library()['macros'] if macro['name'] == name)

    def message(self, **fields):
        path = self.tmp / 'message.json'
        path.write_text(json.dumps(fields), encoding='utf-8')
        return self.ps_json(f"Invoke-MacroMessage ([IO.File]::ReadAllText('{path}', [Text.Encoding]::UTF8) | ConvertFrom-Json) $data $save")

    def test_every_character_s_macros_reach_the_library_once(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file({4: (2, 'Häus', '/run two("ä")'), 5: (9, '', '/run bob()')}))
        self.run_ps('Update-Backups $save $data | Out-Null')
        library = self.library()
        self.assertEqual(library['schemaVersion'], 1)
        self.assertEqual(library['groups'][:5], ['Favourites', 'Tank', 'DPS', 'Heal', 'Event'])
        self.assertIn('Warden', library['groups'])
        self.assertEqual(sorted(macro['text'] for macro in library['macros']), ['/run bob()', '/run one()', '/run two("ä")'],
                         'the same macro on two characters is one macro')
        self.assertTrue((self.data / 'GlobalBankMacros.lua').exists())
        self.assertTrue((self.backups() / 'Library/newest/MacroLibrary.json').exists())

    def test_groups_stay_when_the_macro_is_edited_and_its_old_copies_still_count(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = self.entry('Häus')
        answer = self.message(type='macro-groups', id=entry['id'], groups=['DPS', 'My own'])
        self.assertEqual(answer['entry']['groups'], ['DPS', 'My own'])
        self.assertIn('My own', self.library()['groups'], 'a new group joins the list')
        self.message(type='macro-save', id=entry['id'], name='House', icon=7, text='/run new()')
        saved = self.entry('House')
        self.assertEqual(saved['groups'], ['DPS', 'My own'], 'no groups sent means the groups stay')
        self.assertEqual(saved['id'], entry['id'])
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.assertEqual(len(self.library()['macros']), 2, "Alice's old copy doesn't come back as another macro")
        overview = self.ps_json('Get-BackupOverview $save $data')
        macro = next(m for m in overview['characters'][0]['macros'] if m['slot'] == 15)
        self.assertEqual(macro['library'], entry['id'])
        self.assertFalse(macro['latest'], 'it has an older copy')

    def test_editing_on_the_page_can_change_every_character_that_has_it(self):
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file({7: (1, '', '/run one()')}))
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = next(macro for macro in self.library()['macros'] if macro['text'] == '/run one()')
        answer = self.message(type='macro-save', id=entry['id'], name='One', icon=4, text='/run uno()', apply=True)
        self.assertEqual(answer['changedCharacters'], 2)
        bob = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Bob' / 'Macro.bsd'}')")
        self.assertEqual([(m['slot'], m['name'], m['icon'], m['text']) for m in bob], [(7, 'One', 4, '/run uno()')], 'in the slot it was in')
        alice = self.ps_json(f"@(Read-MacroFile '{self.saves / 'Alice' / 'Macro.bsd'}')")
        self.assertEqual([(m['slot'], m['name'], m['text']) for m in alice], [(0, 'One', '/run uno()'), (15, 'Häus', '/run two("ä")')], 'and only that one')
        self.assertEqual(self.ps_json("(Get-BackupBefore $data (Get-BackupTarget $save $data 'Bob' 'Macro.bsd')).Exists"), True)

    def test_a_damaged_macro_file_is_named_and_left_alone(self):
        (self.saves / 'Bob/Macro.bsd').write_bytes(macro_file({7: (1, '', '/run one()')}))
        (self.saves / 'Cara').mkdir()
        (self.saves / 'Cara/Macro.bsd').write_bytes(b'\x08\x05\x00\x00')
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = next(macro for macro in self.library()['macros'] if macro['text'] == '/run one()')
        answer = self.message(type='macro-save', id=entry['id'], name='One', icon=4, text='/run uno()', apply=True)
        self.assertEqual((answer['changedCharacters'], answer['unreadable']), (2, ['Cara']))
        self.assertEqual(self.entry('One')['text'], '/run uno()')
        self.assertEqual(self.run_ps("Set-BackupMacro $save $data @('Alice', 'Cara') 0 $true 5 'New' '/run new()'"), 'Cara')
        self.assertIn('Cara has a layout', self.run_ps("Set-BackupMacro $save $data @('Cara') 0 $false 5 'New' '/run new()'", expect_error=True))
        self.assertEqual((self.saves / 'Cara/Macro.bsd').read_bytes(), b'\x08\x05\x00\x00')

    def test_a_file_that_cannot_be_written_does_not_end_a_change_on_every_character(self):
        for name in ('Aaron', 'Bob', 'Zed'):
            (self.saves / name).mkdir(exist_ok=True)
            (self.saves / name / 'Macro.bsd').write_bytes(macro_file({7: (1, '', '/run one()')}))
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = next(macro for macro in self.library()['macros'] if macro['text'] == '/run one()')
        path = self.tmp / 'message.json'
        path.write_text(json.dumps({'type': 'macro-save', 'id': entry['id'], 'name': 'One', 'icon': 4, 'text': '/run uno()', 'apply': True}), encoding='utf-8')
        answer = json.loads(self.run_ps(r"""
$real = ${function:Write-BackupLive}
function Write-BackupLive($target, [byte[]]$bytes, [string]$beforeFolder) { if ($target.live -like '*Bob*') { throw 'in use' }; & $real $target $bytes $beforeFolder }
""" + f"ConvertTo-Json -Depth 6 -Compress (Invoke-MacroMessage ([IO.File]::ReadAllText('{path}') | ConvertFrom-Json) $data $save)"))
        self.assertEqual((answer['changedCharacters'], answer['unreadable']), (3, ['Bob']))
        self.assertEqual(self.entry('One')['text'], '/run uno()')
        for name, text in (('Aaron', '/run uno()'), ('Bob', '/run one()'), ('Zed', '/run uno()')):
            self.assertEqual([m['text'] for m in self.ps_json(f"@(Read-MacroFile '{self.saves / name / 'Macro.bsd'}')")], [text])

    def test_changing_characters_waits_for_the_game_but_the_library_does_not(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = self.entry('Häus')
        self.game = '1'
        self.assertEqual(self.message(type='macro-save', id=entry['id'], name='Häus', icon=7, text='/run still()')['entry']['text'], '/run still()')
        path = self.tmp / 'message.json'
        path.write_text(json.dumps({'type': 'macro-save', 'id': entry['id'], 'name': 'X', 'icon': 7, 'text': '/x', 'apply': True}), encoding='utf-8')
        message = f"Invoke-MacroMessage ([IO.File]::ReadAllText('{path}', [Text.Encoding]::UTF8) | ConvertFrom-Json) $data $save"
        self.assertIn('Close Runes of Magic', self.run_ps(message, expect_error=True))
        self.assertEqual(self.entry('Häus')['text'], '/run still()', 'refused whole')

    def test_a_new_macro_from_the_page_goes_to_the_game_file(self):
        answer = self.message(type='macro-save', name='Written here', icon=2, text='/run page()', groups=['Event'])
        self.assertEqual(answer['entry']['groups'], ['Event'])
        self.assertIn(b'Written here', (self.data / 'GlobalBankMacros.lua').read_bytes())
        self.assertIn(b'/run page()', (self.data / 'GlobalBankMacros.lua').read_bytes())

    def test_a_deleted_macro_does_not_come_back_until_asked(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = self.entry('Häus')
        self.message(type='macro-delete', id=entry['id'], deleted=True)
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.assertTrue(self.entry('Häus')['deleted'], "it's still on a character, and stays deleted")
        self.assertNotIn('two'.encode(), (self.data / 'GlobalBankMacros.lua').read_bytes())
        self.message(type='macro-delete', id=entry['id'], deleted=False)
        self.assertFalse(self.entry('Häus')['deleted'])
        self.assertIn('two'.encode(), (self.data / 'GlobalBankMacros.lua').read_bytes())

    def test_group_list_changes_reach_the_macros(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        entry = self.entry('Häus')
        self.message(type='macro-groups', id=entry['id'], groups=['DPS', 'Tank'])
        answer = self.message(type='macro-group-list', action='rename', group='DPS', to='Damage')
        self.assertIn('Damage', answer['groups'])
        self.assertNotIn('DPS', answer['groups'])
        self.assertEqual(self.entry('Häus')['groups'], ['Damage', 'Tank'])
        self.message(type='macro-group-list', action='remove', group='Tank')
        self.assertEqual(self.entry('Häus')['groups'], ['Damage'])
        self.assertEqual(self.entry('Häus')['text'], '/run two("ä")', 'the macro stays')
        before = self.library()['groups']
        self.message(type='macro-group-list', action='later', group=before[0])
        self.assertEqual(self.library()['groups'][1], before[0])
        self.message(type='macro-group-list', action='add', group='Raid night')
        self.assertIn('Raid night', self.library()['groups'])

    def test_a_group_renamed_to_its_own_name_stays(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        self.message(type='macro-group-list', action='rename', group='Tank', to='Tank')
        self.assertIn('Tank', self.library()['groups'])

    def test_bad_input_is_refused(self):
        def refused(**fields):
            path = self.tmp / 'message.json'
            path.write_text(json.dumps(fields), encoding='utf-8')
            return self.run_ps(f"Invoke-MacroMessage ([IO.File]::ReadAllText('{path}', [Text.Encoding]::UTF8) | ConvertFrom-Json) $data $save", expect_error=True)
        self.assertIn('too long', refused(type='macro-save', name='', icon=1, text='x' * 1024))
        self.assertIn('name or some text', refused(type='macro-save', name=' ', icon=1, text=' '))
        self.assertIn('no longer in the library', refused(type='macro-groups', id='nope', groups=[]))
        self.assertIn('1 to 40', refused(type='macro-save', name='x', icon=1, text='y', groups=['z' * 41]))
        self.assertIn('Unknown', refused(type='macro-group-list', action='explode', group='x'))
        self.assertIn('Unknown icon category', refused(type='macro-icon-list', code='..\\..'))

    def test_a_broken_library_never_stops_the_backups(self):
        (self.data / 'MacroLibrary.json').write_text('{ this is not json', encoding='utf-8')
        overview = self.ps_json('Get-BackupOverview $save $data')
        self.assertEqual(overview['characters'][0]['name'], 'Alice')
        self.assertTrue(overview['libraryError'])
        self.assertTrue((self.backups() / 'Shared/newest/SaveVariables.lua').exists())
        self.assertEqual((self.data / 'MacroLibrary.json').read_text(encoding='utf-8'), '{ this is not json', 'left for you to look at')
        self.assertIn('delete', overview['libraryError'], 'there is no copy of it yet')
        # A character's own macro is still changed, and says nothing about the library
        path = self.tmp / 'message.json'
        path.write_text(json.dumps({'type': 'backup-macro-set', 'characters': ['Alice'], 'slot': 0, 'icon': 9, 'name': 'New', 'text': '/run new()', 'follow': True}), encoding='utf-8')
        self.assertEqual(self.ps_json(f"Invoke-BackupMessage ([IO.File]::ReadAllText('{path}') | ConvertFrom-Json) $data $save"), {'full': [], 'had': []})
        self.assertEqual(self.ps_json(f"@(Read-MacroFile '{self.saves / 'Alice' / 'Macro.bsd'}')")[0]['name'], 'New')

    def test_a_damaged_library_keeps_its_last_good_copy_and_says_where_it_is(self):
        self.run_ps('Update-Backups $save $data | Out-Null')
        library, copy = self.data / 'MacroLibrary.json', self.backups() / 'Library/newest/MacroLibrary.json'
        good = library.read_bytes()
        self.assertEqual(copy.read_bytes(), good)
        # Cut short, only zeros as after a power cut, empty, or bytes that are no text
        for damaged in (good[:200], b'\0' * len(good), b'', b'\xff\xfe\xff', b'[]'):
            library.write_bytes(damaged)
            error = self.ps_json('Get-BackupOverview $save $data')['libraryError']
            self.assertIn('is damaged', error, damaged[:20])
            self.assertIn(str(library), error)
            self.assertIn(os.path.join('Library', 'newest', 'MacroLibrary.json'), error.replace('\\', os.sep))
            self.assertEqual(copy.read_bytes(), good, damaged[:20])
        # As it's told: the copy over the damaged file. An editor may have put its mark in front.
        library.write_bytes(b'\xef\xbb\xbf' + good)
        overview = self.ps_json('Get-BackupOverview $save $data')
        self.assertIsNone(overview['libraryError'])
        self.assertEqual(len(overview['library']['macros']), 2)
        # One that's only in use isn't called damaged, and neither is one a newer version wrote
        error = self.run_ps(r"""
$held = New-Object IO.FileStream("$data/MacroLibrary.json", [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try { (Get-BackupOverview $save $data).libraryError } finally { $held.Dispose() }
""")
        self.assertTrue(error)
        self.assertNotIn('damaged', error)
        library.write_bytes(good.replace(b'"schemaVersion":1', b'"schemaVersion":2'))
        self.assertIn('format this version does not know', self.ps_json('Get-BackupOverview $save $data')['libraryError'])

    def fdb(self, names):
        folder = self.tmp / 'game/fdb'
        folder.mkdir(parents=True, exist_ok=True)
        table, records, at = b'', b'', 8 + 16 * len(names)
        for name in names:
            raw = name.encode('ascii') + b'\0'
            record = struct.pack('<IIIIIQI', 32 + len(raw), 2, 3, 0, 0, 0, len(raw)) + raw
            table += struct.pack('<IQI', 2, 0, at + len(records))
            records += record
        (folder / 'interface.fdb').write_bytes(b'\x01BDF' + struct.pack('<I', len(names)) + table + records)

    def test_the_game_s_own_icons_are_numbered_as_the_client_numbers_them(self):
        self.fdb(['interface\\icons\\skill_thi1-1.dds', 'interface\\icons\\skill_war1-10.dds', 'interface\\icons\\skill_war1-2.dds', 'interface\\icons\\skill_war2-1.dds',
                  'interface\\icons\\skill_run1-1.dds', 'Interface\\Icons\\SKILL_KNI3-4.dds', 'interface\\icons\\skill_war100-1.dds', 'interface\\icons\\skill_war01-1.dds',
                  'interface\\icons\\elf_skill\\skill_dru1-1.dds', 'interface\\icons\\skill_psi1-1.dds', 'interface\\icons\\skill_aug1-1.tga'])
        answer = self.message(type='macro-icons')
        self.assertEqual(answer['stock'], ['interface\\icons\\skill_war1-2', 'interface\\icons\\skill_war1-10', 'interface\\icons\\skill_war2-1', 'interface\\icons\\skill_run1-1',
                                           'interface\\icons\\skill_kni3-4', 'interface\\icons\\skill_thi1-1'])
        self.assertTrue((self.data / 'MacroStockIcons.json').exists(), 'kept, so the page opens quickly')
        self.assertEqual(self.message(type='macro-icons')['stock'], answer['stock'])
        self.fdb(['interface\\icons\\skill_mag1-1.dds'])
        self.assertEqual(self.message(type='macro-icons')['stock'], ['interface\\icons\\skill_mag1-1'], 'a patch changes the list')

    def test_the_first_of_the_game_s_icons_is_number_0(self):
        entry = self.message(type='macro-save', name='First', icon=0, text='/cast X')['entry']
        self.assertEqual(entry['icon'], 0)
        self.assertIn('n = "First", i = 0,', (self.data / 'GlobalBankMacros.lua').read_text(encoding='utf-8'))
        path = self.tmp / 'message.json'
        path.write_text(json.dumps({'type': 'macro-save', 'name': 'None', 'icon': -1, 'text': '/cast X'}), encoding='utf-8')
        self.assertIn('Choose an icon', self.run_ps(f"Invoke-MacroMessage ([IO.File]::ReadAllText('{path}', [Text.Encoding]::UTF8) | ConvertFrom-Json) $data $save", expect_error=True))

    def test_extra_icon_lists_and_no_game_folder(self):
        answer = self.message(type='macro-icons')
        self.assertEqual(answer['stock'], [])
        self.assertGreater(len(answer['categories']), 50)
        self.assertEqual(answer['categories'][0]['code'], '10000')
        paths = self.message(type='macro-icon-list', code='10000')['paths']
        self.assertGreater(len(paths), 50)
        self.assertTrue(paths[0].startswith('icons/'))

    def test_the_once_a_minute_look_only_works_when_the_game_saved(self):
        self.assertEqual(self.run_ps('Update-BackupsIfSaved $save $data; Test-Path (Join-Path $data "Backups\\Shared\\newest\\SaveVariables.lua")'), 'True')
        stamp = (self.data / 'MacroLibrary.json')
        self.run_ps('Update-BackupsIfSaved $save $data')
        (self.saves / 'SaveVariables.lua').write_bytes(SHARED + b'-- saved\r\n')
        self.run_ps('Update-BackupsIfSaved $save $data')
        self.assertEqual((self.backups() / 'Shared/newest/SaveVariables.lua').read_bytes(), SHARED + b'-- saved\r\n')


class PrivateDataTests(unittest.TestCase):
    def builder(self):
        spec = importlib.util.spec_from_file_location('build_release_for_test', ROOT / 'tools/build_release.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        self.addCleanup(sys.modules.pop, spec.name, None)
        spec.loader.exec_module(module)
        return module

    def test_a_player_s_macros_can_never_be_packaged(self):
        builder = self.builder()
        for name in ('Macro.bsd', 'CherrysKit/GlobalBank/Macro.bsd', 'Alice/ACTION.BSD', 'ChatFrame.bsd', 'MacroLibrary.json', 'GlobalBank/Helper/MacroLibrary.json',
                     'GlobalBankMacros.lua', 'CherrysInfo/GlobalBankMacros.lua', 'GlobalBank/Backups/Characters/Alice/newest/SaveVariables.lua',
                     'Backups/Library/newest/MacroLibrary.json', 'Backups/Overview.json', 'GlobalBankHelper/Overview.json'):
            self.assertTrue(builder.is_private_release_path(pathlib.PurePosixPath(name)), name)

    def test_the_code_that_handles_them_still_ships(self):
        builder = self.builder()
        for path in sorted(HELPER.rglob('*')) + sorted((ROOT / 'Interface/AddOns/CherrysKit/CherrysInfo').glob('ExtendedMacroIcons.*')):
            if path.is_file():
                self.assertFalse(builder.is_private_release_path(path.relative_to(ROOT / 'Interface/AddOns/CherrysKit')), path.name)

    def test_nothing_in_the_source_tree_is_a_player_s_save(self):
        builder = self.builder()
        tracked = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
        for name in tracked.stdout.splitlines():
            path = pathlib.PurePosixPath(name)
            self.assertNotEqual(path.suffix.casefold(), '.bsd', name)
            if name.startswith('Interface/AddOns/CherrysKit/'):
                self.assertFalse(builder.is_private_release_path(path.relative_to('Interface/AddOns/CherrysKit')), name)

    def test_git_ignores_them(self):
        ignored = subprocess.run(['git', 'check-ignore', '--no-index', 'Macro.bsd', 'x/Action.bsd', 'MacroLibrary.json', 'x/GlobalBankMacros.lua', 'Backups/Shared/newest/x.lua'],
                                 cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(len(ignored.stdout.splitlines()), 5, ignored.stdout)


class PageTests(unittest.TestCase):
    def test_bridge_routes_only_the_named_requests_from_the_page(self):
        background = (HELPER / 'ChromeExtension/background.js').read_text(encoding='utf-8-sig')
        self.assertIn("if (control && BACKUP_REQUESTS.has(message?.type))", background)
        for name in ('overview', 'macros', 'settings', 'value', 'restore-settings', 'restore-macros', 'macro-set'):
            self.assertIn(f"'backup-{name}'", background)
            self.assertIn(f"'backup-{name}'", SCRIPT.read_text(encoding='utf-8'))

    def test_page_loads_the_script_before_the_page_script_and_has_every_id_it_asks_for(self):
        import re
        page = (HELPER / 'ChromeExtension/control.html').read_text(encoding='utf-8')
        self.assertLess(page.index('src="backups.js"'), page.index('src="control.js"'))
        script = (HELPER / 'ChromeExtension/backups.js').read_text(encoding='utf-8')
        ids = set(re.findall(r"byId\('([a-z-]+)'\)", script)) | set(re.findall(r"say\('([a-z-]+)'", script)) | set(re.findall(r"complain\('([a-z-]+)'", script))
        ids |= {'settings-whole-' + name for name in ('newest', 'earlier', 'before')}
        ids.discard('settings-whole-')
        for name in ids:
            self.assertIn(f'id="{name}"', page, name)

    def test_aura_names_come_from_the_auras_table_only(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('needs node')
        code = (f"const fs=require('fs'),vm=require('vm');const c={{document:{{}}}};vm.createContext(c);"
                f"vm.runInContext(fs.readFileSync({json.dumps(str(HELPER / 'ChromeExtension/backups.js'))},'utf8')+';this.G=GBBackups',c);"
                "const t='RWA_DB = {\\r\\n\\t[\"order\"] = {\\r\\n\\t\\t[\"Nope\"] = {\\r\\n\\t\\t},\\r\\n\\t},\\r\\n\\t[\"auras\"] = {\\r\\n\\t\\t[\"My cast\"] = {\\r\\n\\t\\t\\t[\"x\"] = 1,\\r\\n\\t\\t},\\r\\n\\t\\t[\"In combat\"] = {\\r\\n\\t\\t},\\r\\n\\t},\\r\\n\\t[\"later\"] = {\\r\\n\\t\\t[\"Nor\"] = {\\r\\n\\t\\t},\\r\\n\\t},\\r\\n}\\r\\n';"
                "console.log(JSON.stringify(c.G.auraNames(t)))")
        out = subprocess.run([node, '-e', code], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), ['My cast', 'In combat'])

    # Just enough of a page for the Macros tab: elements by id, and the pictures as GBIcons would put them in
    PAGE = r"""
const assert = require('node:assert/strict'), fs = require('fs'), vm = require('vm');
const ids = {}, images = [], sent = [];
function node(tag) {
  const listeners = {};
  const made = {tag, className: '', textContent: '', title: '', type: '', value: '', hidden: false, checked: false, dataset: {}, children: [], parent: null,
    append(...items) { for (const item of items) { this.children.push(item); item.parent = this; } },
    replaceChildren(...items) { this.children = []; this.append(...items); },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    async fire(type, event = {}) { for (const fn of listeners[type] || []) fn({preventDefault() {}, ...event}); await settle(); },
    get childElementCount() { return this.children.length; },
    get options() { return this.children; },
    get selectedIndex() { return this.children.findIndex(child => child.value === this.value); },
    set selectedIndex(index) { this.value = this.children[index].value; },
    get nextElementSibling() { return this.parent.children[this.parent.children.indexOf(this) + 1]; },
    showModal() { this.open = true; }, close() { this.open = false; }};
  if (tag === 'img') images.push(made);
  return made;
}
const settle = async () => { for (let i = 0; i < 20; i++) await null; };
const byId = id => (ids[id] ||= node('div'));
const document = {createElement: node, getElementById: byId, querySelectorAll: () => images.filter(image => image.dataset.icon)};
const GBIcons = {load: async (names, send, show) => names.forEach(name => show(name, 'picture of ' + name))};
const context = vm.createContext({console, document, GBIcons, TextEncoder, Date, window: {confirm: () => true}});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + ';this.GBBackups = GBBackups;', context);
const STOCK = Array.from({length: 100}, (_, i) => `interface\\\\icons\\\\skill_war1-${i + 1}`);
const macros = [0, 1, 99, 100, 100002, -1].map((icon, slot) => ({slot, icon, name: 'M' + slot, text: '/x', library: null}));
const overview = {characters: [{name: 'Alice', macros}], noMacros: [], library: {groups: [], macros: []}};
const answers = {
  'backup-overview': () => ({json: JSON.stringify(overview), total: JSON.stringify(overview).length}),
  'macro-icons': () => ({categories: [{code: '10000', name: 'Extra'}], stock: STOCK}),
  'macro-icon-list': () => ({paths: ['icons/one', 'icons/two', 'icons/three']}),
  'macro-save': message => ({entry: {id: 'x', name: message.name, icon: message.icon, text: message.text, groups: []}}),
};
const send = async message => { sent.push(message); return (answers[message.type] || (() => ({})))(message); };
const page = context.GBBackups.create(send, {selectedNames: () => [], shows: () => true});
// What a square with an icon shows: its picture, or the number while it has none
const shown = square => square.children[0].hidden ? square.children[1].textContent : square.children[0].src;
const slotButton = index => byId('macro-slots').children[index];
const choices = () => byId('macro-icon-grid').children;
const war = n => `picture of interface/icons/skill_war1-${n}`;
"""

    def run_page(self, body):
        node = shutil.which('node')
        if not node:
            self.skipTest('needs node')
        code = self.PAGE + '(async () => {\n' + body + '\n})().catch(error => { console.error(error); process.exit(1); });'
        done = subprocess.run([node, '-e', to_the_end(code), str(HELPER / 'ChromeExtension/backups.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_macros_show_the_picture_the_game_shows(self):
        # The game's icons are numbered from 0 (CMacroFrame::GetMacroIcon), Cherry's Info's lists from 1
        self.run_page("""
  await page.showMacros(); await settle();
  assert.deepEqual([0, 1, 2, 3, 4, 5].map(index => shown(slotButton(index).children[0])),
    [war(1), war(2), war(100), '100', 'picture of Interface/icons/two', '']);
  assert.equal(slotButton(0).children[0].title, 'Icon 0');
  assert.equal(slotButton(5).children[0].title, '');
""")

    def test_the_icon_picker_counts_like_the_game(self):
        self.run_page("""
  await page.showMacros(); await settle();
  // A new macro
  slotButton(9).onclick(); await byId('macro-slot-edit').fire('click');
  assert.equal(shown(byId('macro-edit-icon').children[0]), war(2));
  // One with the first icon opens on it, and the last one on its own page
  slotButton(0).ondblclick(); await settle();
  assert.equal(shown(byId('macro-edit-icon').children[0]), war(1));
  await byId('macro-edit-icon').fire('click');
  assert.equal(byId('macro-icon-page').textContent, 'Page 1 of 3');
  assert.deepEqual([choices().length, choices()[0].title, choices()[0].className], [45, `${STOCK[0]} (icon 0)`, 'macro-icon-choice selected']);
  assert.equal(shown(choices()[0].children[0]), war(1));
  slotButton(2).ondblclick(); await settle(); await byId('macro-edit-icon').fire('click');
  assert.deepEqual([byId('macro-icon-page').textContent, choices().length, choices()[9].className], ['Page 3 of 3', 10, 'macro-icon-choice selected']);
  // The first of a page, and one picked by its number
  await byId('macro-icon-prev').fire('click');
  assert.equal(choices()[0].title, `${STOCK[45]} (icon 45)`);
  byId('macro-icon-number').value = '0'; await byId('macro-icon-number').fire('change');
  await byId('macro-icon-ok').fire('click');
  assert.equal(shown(byId('macro-edit-icon').children[0]), war(1));
  // Nothing typed, a fraction and a negative number change nothing
  for (const typed of ['', '1.5', '-1']) {
    byId('macro-icon-number').value = typed; await byId('macro-icon-number').fire('change');
    await byId('macro-icon-ok').fire('click');
    assert.equal(shown(byId('macro-edit-icon').children[0]), war(1), typed);
  }
  await byId('macro-edit-form').fire('submit');
  assert.deepEqual(sent.filter(message => 'icon' in message).map(message => [message.type, message.icon]), [['backup-macro-set', 0], ['macro-save', 0]]);
""")

    def test_the_extra_icons_count_from_1(self):
        self.run_page("""
  await page.showMacros(); await settle();
  slotButton(4).ondblclick(); await settle(); await byId('macro-edit-icon').fire('click');
  assert.deepEqual([byId('macro-icon-category').value, byId('macro-icon-page').textContent], ['10000', 'Page 1 of 1']);
  assert.deepEqual(choices().map(choice => choice.title), ['Interface/icons/one (icon 100001)', 'Interface/icons/two (icon 100002)', 'Interface/icons/three (icon 100003)']);
  assert.equal(choices()[1].className, 'macro-icon-choice selected');
  // The next category after the last one is the game's own again
  await byId('macro-icon-right').fire('click');
  assert.equal(choices()[0].title, `${STOCK[0]} (icon 0)`);
""")


if __name__ == '__main__':
    unittest.main()
