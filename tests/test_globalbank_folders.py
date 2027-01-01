"""The Bank page without the helper (folders.js) shows what the helper would: both read the same made-up save files."""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time
import unittest

from test_globalbank_helper_updates import HELPER, PRELUDE, SHELL

EXTENSION = HELPER.with_name('ChromeExtension')
NODE = shutil.which('node')

# One line of a save file
def line(name, value):
    return f'{name} = "{value}"\n'


HEAD = 'GB1~{name}~{more}'
SWORD = '~1~211000~Schwert der Kälte~weapon/wp_blade~1~90~100~3~2~1~Genius I;Mönch V~Rune II~a864a8'

# folder: (when it was saved, what its file holds)
SAVES = {
    # A bit of everything, with names beyond English, one of them cut in half
    'Jöhn': ('2026-12-01 10:00', 'x = 1\n' + line(
        'GlobalBank_Char', 'GB1~Jöhn~Mage~100~123456789~120~200~1~2026-12-01 10:00`S~Aynara`T~MAGE`R~Jöhn;Zoë;Bob`L~steam`C~Mage~100`C~Priest~20`C~None~0'
        '`M~12~345~Honor`M~gone~0~x`M~account~9'
        '`B~1' + SWORD + '`B~2~20~200001~Pötion~interface/icons/potion`B~3~0~200002~Stone~icon~~ST~Monk V;Dark I~3185d 1`B~4~1~200003~Empty~icon~~ST~~x`B~5~1`B~bad'
        '`K~45~7~200004~Ha\udcc3lf~icon~1`K~46~1~200005'
        '`W~2`E~1~1~Helm~Hütchen~icon/hat~50~100~4`E~17~250~Ammo~Arrows~icon/arrow~0~0~1`E~18~0~Wings~Flügel~icon/wings~1~1~1`E~3~1~short`Z~odd')
        + line('GlobalBank_Tips', 'B1~a864a8=Schwert der Kälte^ffffff=Left=c0c0c0=Right`K45~ffffff=Half`E1~33ff33=Hütchen`E17~`~nothing`B9~ffffff=not there')
        + line('GlobalBank_Mail', 'I~1764579000`N~Zoë~Grüße~5000~0~0~2~4319~u`N~Auktion~Sold~12~3~0~0~43200~~x`N~Bob~Back~0~0~7~1~60~ur'
               '`O~1764578000~Bob~Erz~100~0~0~200001x3`O~1764578100~Zoë~Für dich~0~0~99~~1~a:b;c:d`O~short')
        + line('GlobalBank_Notes', 'Jöhn~2~first`Zoë (Aynara)~3~mine`Bob~x~no version`Shared (Kadmos)~1~`Shared~5~plain')
        + line('GlobalBank_Removed', 'Gone~2026-12-02 00:00`Weg (Aynara)~2026-12-02 00:00`Größe (Aynara)~2026-12-02 00:00`Finn~2026-12-02 08.12`Back~2026-12-02 00:00')),
    # Same version of a note, saved later: this one's text counts
    'Zoë': ('2026-12-03 10:00', line('GlobalBank_Char', 'GB1~Zoë~Priest~50~5~60~0~0~2026-12-03 10:00`S~Aynara`W~0') + line('GlobalBank_Notes', 'Jöhn~2~größer`Zoë (Aynara)~1~older') + line('GlobalBank_Mail', 'O~5~Jöhn~Alt~1~0~0~')),
    # Removed in game, by name, by name and server, and with the way a Finnish Windows wrote the time
    'Gone': ('2026-12-01 10:00', line('GlobalBank_Char', 'GB1~Gone~Mage~1~0~0~0~0~2026-12-01 10:00')),
    'Weg': ('2026-12-01 10:00', line('GlobalBank_Char', 'GB1~Weg~Mage~1~0~0~0~0~2026-12-01 10:00`S~Aynara')),
    'Ralf': ('2026-12-01 10:00', line('GlobalBank_Char', 'GB1~Ralf~Mage~1~0~0~0~0~2026-12-01 10:00`S~Aynara')),
    'Größe': ('2026-12-01 10:00', line('GlobalBank_Char', 'GB1~Größe~Mage~1~0~0~0~0~2026-12-01 10:00`S~Aynara')),
    'Finn': ('2026-12-02 08:12', line('GlobalBank_Char', 'GB1~Finn~Mage~1~0~0~0~0~2026-12-02 08:12')),
    # Removed, and played again since
    'Back': ('2026-12-02 00:01', line('GlobalBank_Char', 'GB1~Back~Mage~1~77~0~0~0~2026-12-02 00:01')),
    # One folder for the same name on several servers: a copy with its own time, two without a real one, and removed ones
    'Shared': ('2026-12-05 10:00', line('GlobalBank_Char', 'GB1~Shared~Mage~90~111~0~0~0~2026-12-05 10:00`S~Aynara')
               + line('GlobalBank_Others', 'GB1~Shared~Mage~1~222~0~0~0~2026-11-05 10:00`S~Kadmos`B~1~1~5~Item~i`GB1~Shared~Mage~1~333~0~0~0`S~Tuath`GB1~Shared~Mage~1~334~0~0~0~t`S~Nyx`GB1~Shared~Mage~1~444~0~0~0~2026-11-05 10:00`S~Ionsai`GB1~Shared~Mage~1~555~0~0~0~2026-11-01 10:00`S~Aynara')
               + line('GlobalBank_Removed', 'Shared (Tuath)~2026-11-20 10:00`Shared (Nyx)~2026-11-20 10:00`Shared (Ionsai)~2026-11-20 10:00`Ralf~2026-12-01 10:00')),
    # Moved twice by a server transfer, known again each time; its name's copy on another server has no time of its own.
    # Somebody logged in under its old name there since, so that one and its note stay
    'Movya': ('2026-12-08 10:00', line('GlobalBank_Char', 'GB1~Movya~Mage~90~66~0~0~0~`S~Kadmos`A~1764579000~`F~Mövy~Aynara~1764578000`F~Movi~Tuath~1764500000`F~Short~Tuath')
              + line('GlobalBank_Others', 'GB1~Movya~Mage~90~67~0~0~0~`S~Nyx`A~1764400000~o')),
    'Mövy': ('2026-12-01 10:00', line('GlobalBank_Char', 'GB1~Mövy~Mage~90~68~0~0~0~`S~Aynara`A~1764000000~o') + line('GlobalBank_Notes', 'Mövy (Aynara)~2~stays')),
    # Another character's data that rode along: Bob's own file counts, although it's older, and there the newest of two copies
    'Rider': ('2026-12-06 10:00', line('GlobalBank_Char', 'GB1~Bob~Mage~1~999~0~0~0~2026-12-06 10:00`S~Aynara') + line('GlobalBank_Others', 'GB1~Lost~Mage~1~1~0~0~0~2026-12-06 09:00`S~Aynara')),
    'Bob': ('2026-12-04 10:00', line('GlobalBank_Char', 'GB1~Bob~Mage~1~42~0~0~0~2026-12-04 10:00`S~Aynara')),
    'Zulu': ('2026-12-07 10:00', line('GlobalBank_Others', 'GB1~Lost~Mage~1~2~0~0~0~2026-12-07 09:00`S~Aynara')),
    # Not tracked, whatever the capitals; and one whose folder is another character's
    'hidden': ('2026-12-03 10:00', line('GlobalBank_Char', 'GB1~Hidden~Mage~1~0~0~0~0~2026-12-03 10:00') + line('GlobalBank_Notes', 'Bob~9~from a hidden one')),
    'Cover': ('2026-12-03 10:00', line('GlobalBank_Char', 'GB1~HIDDEN~Mage~1~0~0~0~0~2026-12-03 10:00`S~Kadmos')),
    # Nothing of Global Bank, nothing at all, and an old short one
    'Empty': ('2026-12-03 10:00', 'nothing = 1\n'),
    'Odd': ('2026-12-03 10:00', line('GlobalBank_Char', 'GB1~') + line('GlobalBank_Notes', '')),
    'Old': ('2026-12-03 10:00', line('GlobalBank_Char', 'GB1~Old~Mage~1~5')),
}


@unittest.skipUnless(SHELL and NODE, 'needs PowerShell and node')
class FolderModeTests(unittest.TestCase):
    def test_it_shows_what_the_helper_would(self):
        root = pathlib.Path(tempfile.mkdtemp(prefix='gb-folders-'))
        self.addCleanup(shutil.rmtree, root)
        for folder, (when, text) in SAVES.items():
            (root / 'saves' / folder).mkdir(parents=True)
            file = root / 'saves' / folder / 'SaveVariables.lua'
            file.write_bytes(text.replace('\n', '\r\n').encode('utf-8', 'surrogateescape'))
            at = time.mktime(time.strptime(when, '%Y-%m-%d %H:%M'))
            os.utime(file, (at, at))
        script = root / 'check.ps1'
        script.write_text(PRELUDE.replace('FIXTURE', str(root).replace("'", "''")).replace('SOURCE', str(HELPER).replace("'", "''")) + "\n$script:Excluded = @{ Hidden = $true }\n[void](Turn @())\n", encoding='utf-8-sig')
        done = subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertFalse((root / 'data/GlobalBankHelper-errors.log').exists())
        helper = json.loads((root / 'data/GlobalBank.json').read_text(encoding='utf-8'))['characters']
        page = r"""
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const context = vm.createContext({TextDecoder, Uint8Array, DataView, console});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + ';this.GBFolders = GBFolders;', context);
const saves = process.argv[2];
const files = fs.readdirSync(saves).sort().map(folder => {
  const file = path.join(saves, folder, 'SaveVariables.lua');
  return {folder, text: context.GBFolders.bytesToRaw(new Uint8Array(fs.readFileSync(file))), time: fs.statSync(file).mtimeMs};
});
process.stdout.write(JSON.stringify(context.GBFolders.charactersFrom(files, new Set(['Hidden']))));
"""
        done = subprocess.run([NODE, '-e', page, str(EXTENSION / 'folders.js'), str(root / 'saves')], capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        folders = json.loads(done.stdout)
        order = lambda character: (character['name'], character['server'])
        self.assertEqual([order(c) for c in sorted(folders, key=order)], [order(c) for c in sorted(helper, key=order)])
        self.maxDiff = None
        for ours, theirs in zip(sorted(folders, key=order), sorted(helper, key=order)):
            with self.subTest(order(ours)):
                self.assertEqual(ours, theirs)
        # And that is the right answer, too
        self.assertEqual({order(c): (c['gold'], c['note']) for c in folders}, {
            ('Back', ''): (77, ''), ('Bob', 'Aynara'): (42, ''), ('Jöhn', 'Aynara'): (123456789, 'größer'), ('Lost', 'Aynara'): (2, ''), ('Old', ''): (5, ''),
            ('Movya', 'Kadmos'): (66, ''), ('Movya', 'Nyx'): (67, ''), ('Mövy', 'Aynara'): (68, 'stays'),
            ('Shared', 'Aynara'): (111, 'plain'), ('Shared', 'Kadmos'): (222, ''), ('Zoë', 'Aynara'): (5, 'mine')})
        movya = {c['server']: c for c in folders if c['name'] == 'Movya'}
        self.assertEqual([(was['name'], was['server'], was['at']) for was in movya['Kadmos']['former']], [('Mövy', 'Aynara', 1764578000), ('Movi', 'Tuath', 1764500000)])
        self.assertEqual([(movya[server].get('undated'), movya[server]['since'], movya[server]['before']) for server in ('Kadmos', 'Nyx')], [(None, 1764579000, False), (True, 1764400000, True)])
        john = next(c for c in folders if c['name'] == 'Jöhn')
        self.assertEqual((len(john['bag']), len(john['bank']), len(john['equip']), len(john['mail']['inbox']), len(john['mail']['sent']), john['steam']), (4, 2, 3, 3, 2, True))
        self.assertEqual(john['equip'][0]['tip'], [['33ff33', 'Hütchen']])


if __name__ == '__main__':
    unittest.main()
