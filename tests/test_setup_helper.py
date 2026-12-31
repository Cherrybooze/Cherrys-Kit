"""Checks for the guided setup: !setup_cherryskit.bat and Setup-CherrysKit.ps1.

The launcher ships at the ZIP root of the Full and Hub packages. Its script checks it sits in a
game's Interface\\AddOns, maps the folder, moves older copies into Interface\\offloaded_addons
(nothing is deleted), stops the Global Bank helper during updates and can hand off to the Chrome
extension steps. These checks run the real script headless (-NonInteractive) against throwaway
game trees, so no real install is touched.
"""
from pathlib import Path
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
import unittest.mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADDO = ROOT / 'Interface/AddOns'
LAUNCHER = ADDO / '!setup_cherryskit.bat'
STUB = ADDO / '!setup_cherryskit.ps1'
SCRIPT = ADDO / 'CherrysKit/Setup/Setup-CherrysKit.ps1'
KIT = ADDO / 'CherrysKit'
HELPER_CONTROL = KIT / 'GlobalBank/Helper/GlobalBank-Control.ps1'
HELPER_UPDATE = KIT / 'GlobalBank/Helper/GlobalBank-Update.ps1'
SHELL = shutil.which('powershell') or shutil.which('pwsh')
os.environ['CHERRYSKIT_FIND_INSTALLS'] = 'none'  # never the real game folders of the PC running these
os.environ['CHERRYSKIT_NO_ADMIN'] = '1'  # never a Windows permission prompt on the PC running these

spec = importlib.util.spec_from_file_location('build_release', ROOT / 'tools/build_release.py')
build_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_release)


def quote(path):
    return "'" + str(path).replace("'", "''") + "'"


def sha256_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_setup(landing):
    return subprocess.run(
        [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass',
         '-File', str(SCRIPT), '-Landing', str(landing), '-NonInteractive'],
        capture_output=True, text=True, errors='replace', timeout=300)


@unittest.skipUnless(SHELL, 'PowerShell required')
class GuidedSetupTests(unittest.TestCase):
    def make_game(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / 'Game'
        addons = game / 'Interface/AddOns'
        (addons / 'CherrysKit').mkdir(parents=True)
        shutil.copy2(KIT / 'KitOrigins.lua', addons / 'CherrysKit/KitOrigins.lua')
        (addons / 'CherrysKit/CherrysKit.toc').write_text('## Version: 9.9.9\n', encoding='utf-8')
        for name, marker in [('zBag', 'zBag.toc'), ('XBar', 'XBar.toc'), ('!CherrysLoadTimes', 'x.toc'),
                             ('CherrysKit 0.11.113', 'CherrysKit.toc'), ('KeepMe', 'KeepMe.toc')]:
            (addons / name).mkdir()
            (addons / name / marker).write_text('fixture\n', encoding='utf-8')
        (addons / 'notes.txt').write_text('left alone\n', encoding='utf-8')
        return game, addons

    def small_kit(self, *kit_files):
        """A game with the hub's real setup and addon map in place, and only the kit files named."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / 'Game'
        addons = game / 'Interface/AddOns'
        setup = addons / 'CherrysKit/Setup'
        setup.mkdir(parents=True)
        shutil.copy2(SCRIPT, setup / SCRIPT.name)
        shutil.copy2(LAUNCHER, addons / LAUNCHER.name)
        shutil.copy2(KIT / 'KitOrigins.lua', addons / 'CherrysKit/KitOrigins.lua')
        (addons / 'CherrysKit/CherrysKit.toc').write_text('## Version: 9.9.9\n', encoding='utf-8')
        for name in kit_files:
            path = addons / 'CherrysKit' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('-- fixture\n', encoding='utf-8')
        return game, addons

    def add_folders(self, addons, *names):
        for name in names:
            (addons / name).mkdir(parents=True)
            (addons / name / 'marker.toc').write_text('fixture\n', encoding='utf-8')

    def run_in_place(self, addons):
        return subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
             str(addons / 'CherrysKit/Setup' / SCRIPT.name), '-NonInteractive'],
            capture_output=True, text=True, errors='replace', timeout=300)

    def offloaded(self, game):
        folder = game / 'Interface/offloaded_addons'
        return {path.name for path in folder.iterdir()} if folder.is_dir() else set()

    def test_a_players_own_addon_stays_when_the_kits_copy_is_not_installed(self):
        # A hub-only install: moving these would leave the player with neither.
        game, addons = self.small_kit('KitLoad/start.lua')
        self.add_folders(addons, 'zBag', 'XBar', 'pbInfo', 'LogNextChar', 'CherrysLoginxml')
        result = self.run_in_place(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.offloaded(game), set())
        for name in ('zBag', 'XBar', 'pbInfo', 'LogNextChar', 'CherrysLoginxml'):
            self.assertTrue((addons / name / 'marker.toc').is_file(), name)
        self.assertIn("isn't installed", result.stdout)

    def test_an_original_moves_once_the_kits_copy_is_there(self):
        game, addons = self.small_kit('zBag/zBagKit.lua')
        self.add_folders(addons, 'zBag', 'XBar')
        result = self.run_in_place(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.offloaded(game), {'zBag'})
        self.assertTrue((addons / 'XBar/marker.toc').is_file())

    def test_every_addon_a_merged_addon_took_over_moves(self):
        game, addons = self.small_kit('CherrysInfo/pbInfoKit.lua', 'LogNextChar/LogNextChar.lua')
        old = ('pbInfo', 'PortraitHP', 'TooltipIds', 'ExtendedMacroIcons', 'CherrysQuests', 'CherrysLoginxml', 'LogNextChar')
        self.add_folders(addons, *old, 'KeepMe')
        result = self.run_in_place(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('built-in list', result.stdout)
        self.assertEqual(self.offloaded(game), set(old))
        self.assertTrue((addons / 'KeepMe/marker.toc').is_file())
        self.assertIn('moved 7', (game / 'Interface/CherrysKit-setup.log').read_text(encoding='utf-8'))
        # With one line in the log, the next run still shows that whole line.
        second = self.run_in_place(addons)
        self.assertRegex(second.stdout, r'Last setup: +\d{4}-\d\d-\d\d')

    def test_folders_the_manifest_no_longer_loads_move_out_of_the_kit(self):
        game, addons = self.small_kit('Live/a.lua', 'KitLoad/b.lua', 'Media/c.png', 'docs/d.md', 'pbInfo/old.lua', 'CherrysClockProbe/CherrysClockProbe.toc')
        (addons / 'CherrysKit/CherrysKit.toc').write_text(
            '## Version: 9.9.9\nKitLoad/b.lua\nLive/a.lua\nAlso/e.lua\nThird/f.lua\nCherrysKit.lua\n', encoding='utf-8')
        result = self.run_in_place(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.offloaded(game), {'pbInfo (from CherrysKit)', 'CherrysClockProbe (from CherrysKit)'})
        self.assertTrue((game / 'Interface/offloaded_addons/pbInfo (from CherrysKit)/old.lua').is_file())
        for name in ('Live/a.lua', 'KitLoad/b.lua', 'Media/c.png', 'docs/d.md', 'Setup/' + SCRIPT.name):
            self.assertTrue((addons / 'CherrysKit' / name).is_file(), name)

    def test_nothing_the_real_kit_ships_counts_as_no_longer_loaded(self):
        own = re.search(r"KitOwnFolders = @\(([^)]*)\)", SCRIPT.read_text(encoding='ascii')).group(1)
        own = set(re.findall(r"'([^']+)'", own))
        toc = (KIT / 'CherrysKit.toc').read_text(encoding='utf-8-sig')
        loaded = {line.replace('\\', '/').split('/')[0] for line in toc.splitlines() if '/' in line and not line.startswith('#')}
        for folder in KIT.iterdir():
            if folder.is_dir():
                self.assertTrue(folder.name in own or folder.name in loaded, folder.name)

    @unittest.skipUnless(os.name == 'nt', 'Windows only: this runs cmd.exe the way a double-click does')
    def test_a_double_click_works_in_a_folder_with_awkward_characters(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / "Runes of Magic (x86) O'Neil & Co 100%"
        addons = game / 'Interface/AddOns'
        (addons / 'CherrysKit/Setup').mkdir(parents=True)
        shutil.copy2(SCRIPT, addons / 'CherrysKit/Setup' / SCRIPT.name)
        shutil.copy2(LAUNCHER, addons / LAUNCHER.name)
        shutil.copy2(KIT / 'KitOrigins.lua', addons / 'CherrysKit/KitOrigins.lua')
        (addons / 'CherrysKit/CherrysKit.toc').write_text('## Version: 9.9.9\n', encoding='utf-8')
        (addons / 'CherrysKit/zBag').mkdir()
        (addons / 'CherrysKit/zBag/zBagKit.lua').write_text('-- fixture\n', encoding='utf-8')
        self.add_folders(addons, 'zBag')
        # What Explorer runs for a .bat; the answers go to its questions, then Press Enter.
        result = subprocess.run(f'cmd.exe /d /c ""{addons / LAUNCHER.name}" -NoUpdateCheck"', input='y\ny\n\n\n\n\n',
                                capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('Illegal characters', result.stdout + result.stderr)
        self.assertIn('Moved: zBag', result.stdout)
        self.assertIn('Done', result.stdout)
        self.assertEqual(self.offloaded(game), {'zBag'})

    @unittest.skipUnless(os.name == 'nt', 'Windows only: this runs cmd.exe the way a double-click does')
    def test_a_zip_extracted_into_a_folder_of_its_own_inside_addons(self):
        # Windows' Extract All offers such a folder, and the game loads every .toc under AddOns.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / 'Game'
        addons = game / 'Interface/AddOns'
        extra = addons / 'CherrysKit-Full-9.9.9'
        (extra / 'CherrysKit/Setup').mkdir(parents=True)
        shutil.copy2(SCRIPT, extra / 'CherrysKit/Setup' / SCRIPT.name)
        shutil.copy2(LAUNCHER, extra / LAUNCHER.name)
        shutil.copy2(KIT / 'KitOrigins.lua', extra / 'CherrysKit/KitOrigins.lua')
        (extra / 'CherrysKit/CherrysKit.toc').write_text('## Version: 9.9.9\n', encoding='utf-8')
        result = subprocess.run(f'cmd.exe /d /c ""{extra / LAUNCHER.name}" -NonInteractive"',
                                capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('batch file cannot be found', result.stdout + result.stderr)
        self.assertTrue((addons / 'CherrysKit/CherrysKit.toc').is_file())
        self.assertTrue((addons / LAUNCHER.name).is_file())
        self.assertFalse(extra.exists())
        self.assertEqual(self.offloaded(game), {extra.name})
        self.assertEqual([p.relative_to(addons).as_posix() for p in addons.rglob('*.toc')], ['CherrysKit/CherrysKit.toc'])

    @unittest.skipUnless(os.name == 'nt', 'Windows only: this starts a hidden process')
    def test_a_hidden_helper_stops_and_comes_back_hidden(self):
        # Elevated, the setup leaves the restart to the player, and this may be running elevated.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        script = Path(temp.name) / SCRIPT.name
        text = SCRIPT.read_text(encoding='ascii')
        self.assertEqual(text.count('$isAdmin = Test-Admin'), 1)
        script.write_text(text.replace('$isAdmin = Test-Admin', '$isAdmin = $false'), encoding='ascii')
        patched = unittest.mock.patch.dict(globals(), SCRIPT=script)
        patched.start()
        self.addCleanup(patched.stop)
        game, addons = self.old_game(('GlobalBank', '1.0'))
        helper = addons / 'CherrysKit/GlobalBank/Helper/GlobalBank-Update.ps1'
        helper.parent.mkdir(parents=True)
        flag = game / 'Interface/GlobalBankHelper/GlobalBankHelperAuto.stop'
        source = ('param([switch]$Watch, [switch]$Auto)\n'
                  f"$flag = '{str(flag).replace(chr(39), chr(39) * 2)}'\n"
                  'while ($true) { if (Test-Path -LiteralPath $flag) { Remove-Item -LiteralPath $flag; exit 0 }; Start-Sleep -Milliseconds 200 }\n')
        helper.write_text(source, encoding='utf-8')

        def helpers():
            needle = str(helper).replace("'", "''").replace('[', '`[').replace(']', '`]')
            body = ("Get-CimInstance Win32_Process -Filter \"Name = 'powershell.exe'\" | "
                    f"Where-Object {{ $_.ProcessId -ne $PID -and $_.CommandLine -like '*{needle}*' }} | "
                    "ForEach-Object { $_.ProcessId.ToString() + ' ' + (Get-Process -Id $_.ProcessId).MainWindowHandle }")
            out = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-Command', body], capture_output=True, text=True, timeout=60).stdout
            return [line.split() for line in out.splitlines() if line.strip()]

        def stop_all():
            for pid, _ in helpers():
                subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
        self.addCleanup(stop_all)
        # The way Chrome's side starts it: Hidden goes to Start-Process, not onto its command line.
        start = ("Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -ArgumentList "
                 f"'-NoLogo -NoProfile -ExecutionPolicy Bypass -File \"{helper}\" -Watch -Auto'")
        subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-Command', start], check=True, timeout=60)
        for _ in range(50):
            first = helpers()
            if first:
                break
            time.sleep(0.2)
        self.assertEqual(len(first), 1)
        # Only an update of its own files stops it.
        result = self.run_update(addons, self.fake_release(GlobalBank=('2.0', {
            'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **2.0** · x\n', 'CherrysKit/GlobalBank/Helper/GlobalBank-Update.ps1': source})))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('automatic (background)', result.stdout)
        self.assertIn('The helper stopped', result.stdout)
        self.assertIn('starting again', result.stdout)
        self.assertFalse(flag.exists())
        for _ in range(50):
            second = helpers()
            if second:
                break
            time.sleep(0.2)
        self.assertEqual(len(second), 1)
        self.assertNotEqual(second[0][0], first[0][0])
        self.assertEqual(second[0][1], '0', 'It came back with a window.')

    def test_launcher_and_script_are_ascii_and_in_place(self):
        self.assertTrue(LAUNCHER.is_file(), LAUNCHER)
        self.assertTrue(SCRIPT.is_file(), SCRIPT)
        for path, name in ((LAUNCHER, 'launcher'), (SCRIPT, 'script'), (STUB, 'stub')):
            data = path.read_bytes()
            self.assertTrue(all(byte < 128 for byte in data),
                            f'The {name} must stay plain ASCII for any console code page.')
        text = LAUNCHER.read_text(encoding='ascii')
        self.assertIn('powershell.exe', text)
        self.assertIn('Setup-CherrysKit.ps1', text)
        # A path ending in a backslash, then a quote, reads as an escaped quote: every double-click failed that way.
        self.assertNotIn('-Landing "%~dp0"', text)
        self.assertEqual(LAUNCHER.read_bytes().count(b'\n'), LAUNCHER.read_bytes().count(b'\r\n'), 'Windows batch files use CRLF.')

    def test_script_parses_in_powershell(self):
        body = ('$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('
                + quote(SCRIPT) + ', [ref]$null, [ref]$e); $e.Count')
        result = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-Command', body],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '0', result.stdout + result.stderr)

    def test_headless_run_moves_older_copies_and_keeps_everything_else(self):
        game, addons = self.make_game()
        result = run_setup(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('[move]', result.stdout)
        self.assertIn('offloaded_addons', result.stdout)

        offload = game / 'Interface/offloaded_addons'
        names = {path.name for path in offload.iterdir()}
        for expected in ('zBag', 'XBar', '!CherrysLoadTimes', 'CherrysKit 0.11.113'):
            self.assertIn(expected, names)
        self.assertTrue(any(name.startswith('CherrysKit (previous 9.9.9') for name in names),
                        'The older kit in the target folder must be kept as a copy.')

        # Moved folders keep their files; nothing else moves or disappears.
        self.assertTrue((offload / 'zBag/zBag.toc').is_file())
        self.assertTrue((offload / 'CherrysKit 0.11.113/CherrysKit.toc').is_file())
        self.assertTrue((addons / 'KeepMe/KeepMe.toc').is_file())
        self.assertFalse((offload / 'KeepMe').exists())
        self.assertTrue((addons / 'notes.txt').is_file())
        self.assertTrue((addons / 'CherrysKit/CherrysKit.toc').is_file())

        log = (game / 'Interface/CherrysKit-setup.log').read_text(encoding='utf-8')
        self.assertIn('moved 4', log)
        self.assertIn('kit ', log)

    def test_fallback_conflict_list_when_the_addon_map_is_missing(self):
        # A damaged install without KitOrigins.lua still recognises older copies, including the
        # five addons that now ship as Cherry's Info and Cherry's Loginxml inside LogNextChar.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / 'Game'
        addons = game / 'Interface/AddOns'
        setup = addons / 'CherrysKit/Setup'
        setup.mkdir(parents=True)
        shutil.copy2(SCRIPT, setup / SCRIPT.name)
        (addons / 'CherrysKit/CherrysKit.toc').write_text('## Version: 9.9.9\n', encoding='utf-8')
        for name in ('pbInfo', 'CherrysInfo', 'CherrysLoginxml', 'LogNextChar', 'KeepMe', 'zBag'):
            (addons / name).mkdir()
            (addons / name / 'marker.toc').write_text('fixture\n', encoding='utf-8')
        for name in ('CherrysInfo/pbInfoKit.lua', 'LogNextChar/LogNextChar.lua'):
            (addons / 'CherrysKit' / name).parent.mkdir(parents=True)
            (addons / 'CherrysKit' / name).write_text('-- fixture\n', encoding='utf-8')
        result = subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass',
             '-File', str(setup / SCRIPT.name), '-Landing', str(addons), '-NonInteractive'],
            capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('built-in list', result.stdout)
        moved = {path.name for path in (game / 'Interface/offloaded_addons').iterdir()}
        for expected in ('pbInfo', 'CherrysInfo', 'CherrysLoginxml', 'LogNextChar'):
            self.assertIn(expected, moved)
        self.assertTrue((addons / 'KeepMe/marker.toc').is_file())
        self.assertFalse((game / 'Interface/offloaded_addons/KeepMe').exists())
        # The kit's own zBag isn't here, so the player's stays
        self.assertTrue((addons / 'zBag/marker.toc').is_file())

    def test_headless_run_refuses_a_folder_that_is_not_the_game(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        elsewhere = Path(temp.name) / 'Elsewhere'
        elsewhere.mkdir()
        result = run_setup(elsewhere)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('does not sit in a game', result.stdout)
        self.assertIn('Interface\\AddOns', result.stdout)

    def test_the_source_repository_is_never_treated_as_a_game(self):
        result = run_setup(ADDO)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('source repository', result.stdout)

    def test_stop_flag_name_matches_the_helper_scripts(self):
        # The setup stops the helper through the same flag file the Chrome side writes.
        for path in (SCRIPT, HELPER_CONTROL, HELPER_UPDATE):
            self.assertIn('GlobalBankHelperAuto.stop', path.read_text(encoding='utf-8-sig'), str(path))

    def test_builder_puts_the_launcher_at_the_zip_root(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        output = Path(temp.name) / 'dist'
        with contextlib.redirect_stdout(io.StringIO()):
            build_release.build(output)
        version = json.loads((ROOT / 'release-packages.json').read_text(encoding='utf-8'))['kit_version']
        with zipfile.ZipFile(output / f'CherrysKit-Full-{version}.zip') as full, \
                zipfile.ZipFile(output / f'CherrysKit-Hub-{version}.zip') as hub:
            for archive in (full, hub):
                self.assertIn('!setup_cherryskit.bat', archive.namelist())
                self.assertIn('!setup_cherryskit.ps1', archive.namelist())
                self.assertIn('CherrysKit/Setup/Setup-CherrysKit.ps1', archive.namelist())
        zbag = next(path for path in output.iterdir() if path.name.startswith('CherrysKit-zBag-'))
        with zipfile.ZipFile(zbag) as addon:
            self.assertNotIn('!setup_cherryskit.bat', addon.namelist())
        # What the setup reads from a release: every package, without the long file lists.
        versions = json.loads((output / 'release-versions.json').read_text(encoding='utf-8'))
        self.assertEqual(versions['kit_version'], version)
        names = {package['package']: package for package in versions['packages']}
        self.assertIn('Hub', names)
        self.assertNotIn('files', names['Hub'])
        self.assertEqual(names['Hub']['sha256'], sha256_of(output / names['Hub']['filename']))
        self.assertIn('pbInfo', names['CherrysInfo']['replaces'])
        self.assertIn('KittyCombo', names['CherrysGrid']['works_with'])
        self.assertIn('release-versions.json', (output / 'SHA256SUMS.txt').read_text(encoding='ascii'))
        # Far smaller than the manifest, because it is read every time the setup opens.
        self.assertLess((output / 'release-versions.json').stat().st_size, 20000)

    def test_every_readme_states_the_version_the_setup_compares(self):
        data = json.loads((ROOT / 'release-packages.json').read_text(encoding='utf-8'))
        def stated(folder):
            match = re.search(r'(?m)^Version \*\*([^*]+)\*\*', (folder / 'README.md').read_text(encoding='utf-8'))
            self.assertIsNotNone(match, folder)
            lines = (folder / 'README.md').read_text(encoding='utf-8').splitlines()[:12]
            self.assertTrue(any(line.startswith('Version **') for line in lines), f'{folder}: the setup only reads the first 12 lines')
            return match.group(1)
        self.assertEqual(stated(KIT), data['hub_version'])
        for addon in data['addons']:
            self.assertEqual(stated(KIT / addon['folder']), addon['version'], addon['folder'])
        for package in data['standalone_packages']:
            self.assertEqual(stated(ADDO / package['folder']), package['version'], package['folder'])

    # ---- Updating from a release. A build folder stands in for GitHub.

    def fake_release(self, kit='9.9.10', hub='2.0', hub_files=None, **packages):
        """A build folder: name=(version, {path in zip: text}). The hub gets the real setup script, and hub_files."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        entries = []
        def add(package, version, files, filename=None, **extra):
            filename = filename or f'CherrysKit-{package}-{version}.zip'
            with zipfile.ZipFile(folder / filename, 'w') as archive:
                for path, text in files.items():
                    archive.writestr(path, text)
            entries.append({'package': package, 'title': extra.pop('title', package), 'version': version, 'filename': filename,
                            'bytes': (folder / filename).stat().st_size, 'sha256': sha256_of(folder / filename), **extra})
        add('Hub', kit, {
            'CherrysKit/CherrysKit.toc': f'## Version: {kit}\nKitLoad/start.lua\nzBag/zBagKit.lua\nGlobalBank/GlobalBank.lua\nCherrysInfo/pbInfoKit.lua\n'
                                         + ''.join(f'{name}/x.lua\n' for name in packages),
            'CherrysKit/README.md': f'# Cherry\'s Kit\n\nVersion **{hub}** · Kit release\n',
            'CherrysKit/Commands.lua': '-- the new default\n',
            'CherrysKit/KitLoad/start.lua': '-- new\n',
            'CherrysKit/Setup/Setup-CherrysKit.ps1': SCRIPT.read_text(encoding='ascii'),
            '!setup_cherryskit.bat': LAUNCHER.read_text(encoding='ascii'),
            '!setup_cherryskit.ps1': STUB.read_text(encoding='ascii'),
            **(hub_files or {}),
        })
        for name, (version, files, *extra) in packages.items():
            add(name, version, files, **(extra[0] if extra else {}))
        (folder / 'release-versions.json').write_text(json.dumps({'kit_version': kit, 'hub_version': hub, 'packages': entries}), encoding='utf-8')
        return folder

    def old_game(self, *addons, toc=None):
        game, kit_root = self.small_kit()
        kit = kit_root / 'CherrysKit'
        (kit / 'CherrysKit.toc').write_text(toc or '## Version: 9.9.9\nKitLoad/start.lua\nzBag/zBagKit.lua\nGlobalBank/GlobalBank.lua\nCherrysInfo/pbInfoKit.lua\n', encoding='utf-8')
        (kit / 'README.md').write_text("# Cherry's Kit\n\nVersion **1.0** · Kit release\n", encoding='utf-8')
        (kit / 'Commands.lua').write_text('-- my own commands\n', encoding='utf-8')
        (kit / 'KitLoad').mkdir()
        (kit / 'KitLoad/start.lua').write_text('-- old\n', encoding='utf-8')
        (kit / 'KitLoad/gone.lua').write_text('-- only the old version had this\n', encoding='utf-8')
        for name, version in addons:
            (kit / name).mkdir(parents=True, exist_ok=True)
            (kit / name / 'README.md').write_text(f'# {name}\n\nVersion **{version}** · Kit release\n', encoding='utf-8')
            (kit / name / 'old.lua').write_text('-- only the old version had this\n', encoding='utf-8')
        return game, kit_root

    def run_update(self, addons, release, *extra):
        return subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
             str(addons / 'CherrysKit/Setup' / SCRIPT.name), '-NonInteractive', '-ReleaseFolder', str(release), *extra],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace', timeout=300)

    def test_an_update_lists_what_is_out_of_date_and_installs_only_that(self):
        game, addons = self.old_game(('zBag', '1.0'), ('GlobalBank', '3.0'))
        release = self.fake_release(
            zBag=('2.0', {'CherrysKit/zBag/README.md': '# zBag\n\nVersion **2.0** · x\n', 'CherrysKit/zBag/zBagKit.lua': '-- new\n'}),
            GlobalBank=('3.0', {'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **3.0** · x\n', 'CherrysKit/GlobalBank/changed.lua': 'should not arrive\n'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Out of date here', result.stdout)
        self.assertRegex(result.stdout, r'zBag +1\.0 +-> 2\.0')
        self.assertNotRegex(result.stdout, r'GlobalBank +3\.0 +->')
        kit = addons / 'CherrysKit'
        self.assertTrue((kit / 'zBag/zBagKit.lua').is_file())
        self.assertFalse((kit / 'zBag/old.lua').exists(), 'A file only the old version had must not stay.')
        self.assertFalse((kit / 'GlobalBank/changed.lua').exists())
        self.assertTrue((kit / 'GlobalBank/old.lua').is_file())
        # The launchers arrive with the hub, and the new script takes over for the rest of the run.
        self.assertIn('Updated from 9.9.9', result.stdout)
        self.assertIn('## Version: 9.9.10', (kit / 'CherrysKit.toc').read_text(encoding='utf-8'))
        self.assertFalse((kit / 'KitLoad/gone.lua').exists())
        # Everything old is kept, and a player's own edits come along.
        previous = next(path for path in (game / 'Interface/offloaded_addons').iterdir() if path.name.startswith('CherrysKit 9.9.9'))
        self.assertTrue((previous / 'zBag/old.lua').is_file())
        self.assertTrue((previous / 'KitLoad/gone.lua').is_file())
        self.assertEqual((previous / 'Commands.lua').read_text(encoding='utf-8'), '-- my own commands\n')
        self.assertEqual((kit / 'Commands.lua').read_text(encoding='utf-8'), '-- my own commands\n')
        self.assertFalse(any(path.name.startswith('CherrysKit-update-') for path in Path(tempfile.gettempdir()).iterdir()
                             if path.stat().st_mtime > time.time() - 2 and path.is_dir() and any(path.glob('*9.9.10*'))))
        # Run again: nothing left to do.
        second = self.run_update(addons, release)
        self.assertIn('up to date', second.stdout)
        self.assertNotIn('Out of date here', second.stdout)

    def test_the_load_times_switch_survives_an_update(self):
        game, addons = self.old_game(('LoadTimes', '1.0'))
        (addons / 'CherrysKit/LoadTimes/Switch.txt').write_text('on\n', encoding='utf-8')
        release = self.fake_release(LoadTimes=('2.0', {'CherrysKit/LoadTimes/README.md': '# L\n\nVersion **2.0** · x\n', 'CherrysKit/LoadTimes/Switch.txt': 'off\n'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((addons / 'CherrysKit/LoadTimes/Switch.txt').read_text(encoding='utf-8'), 'on\n')

    def test_a_bad_checksum_changes_nothing(self):
        game, addons = self.old_game(('zBag', '1.0'))
        release = self.fake_release(zBag=('2.0', {'CherrysKit/zBag/README.md': '# z\n\nVersion **2.0** · x\n'}))
        versions = json.loads((release / 'release-versions.json').read_text(encoding='utf-8'))
        for package in versions['packages']:
            if package['package'] == 'zBag':
                package['sha256'] = '0' * 64
        (release / 'release-versions.json').write_text(json.dumps(versions), encoding='utf-8')
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('does not match the checksum', result.stdout)
        self.assertIn('Nothing was changed', result.stdout)
        self.assertTrue((addons / 'CherrysKit/zBag/old.lua').is_file())
        self.assertIn('## Version: 9.9.9', (addons / 'CherrysKit/CherrysKit.toc').read_text(encoding='utf-8'))

    def test_a_zip_reaching_outside_the_kit_changes_nothing(self):
        for bad in ('CherrysKit/../../evil.lua', 'evil.lua'):
            with self.subTest(path=bad):
                game, addons = self.old_game(('zBag', '1.0'))
                release = self.fake_release(zBag=('2.0', {'CherrysKit/zBag/README.md': 'x\n', bad: 'x\n'}))
                result = self.run_update(addons, release)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('holds files outside CherrysKit', result.stdout)
                self.assertTrue((addons / 'CherrysKit/zBag/old.lua').is_file())
                self.assertFalse((addons / 'evil.lua').exists())

    def test_a_merged_addon_comes_in_for_the_addons_it_replaced(self):
        game, addons = self.old_game(('pbInfo', '0.60'), ('zBag', '5.0'), ('GlobalBank', '1.0'))
        info = {'CherrysKit/CherrysInfo/README.md': '# I\n\nVersion **1.0** · x\n', 'CherrysKit/CherrysInfo/pbInfoKit.lua': '-- new\n'}
        release = self.fake_release(CherrysInfo=('1.0', info, {'replaces': ['pbInfo', 'PortraitHP']}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'CherrysInfo +was pbInfo +-> 1\.0')
        self.assertTrue((addons / 'CherrysKit/CherrysInfo/pbInfoKit.lua').is_file())
        # Its manifest no longer names pbInfo, so the old folder moves out in the same run.
        self.assertFalse((addons / 'CherrysKit/pbInfo').exists())
        self.assertTrue((game / 'Interface/offloaded_addons/pbInfo (from CherrysKit)/old.lua').is_file())

    def test_new_addons_only_reach_a_full_kit(self):
        toc = '## Version: 9.9.9\nKitLoad/start.lua\nzBag/zBagKit.lua\nGlobalBank/GlobalBank.lua\nCherrysChat/Chat.lua\n'
        new = ('1.0', {'CherrysKit/Brand/README.md': '# B\n\nVersion **1.0** · x\n'}, {'title': 'Brand new'})
        # Full: every addon its manifest names is here.
        game, addons = self.old_game(('zBag', '5.0'), ('GlobalBank', '1.0'), ('CherrysChat', '1.0'), toc=toc)
        result = self.run_update(addons, self.fake_release(Brand=new))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((addons / 'CherrysKit/Brand/README.md').is_file())
        # Chose some addons: it's named, not installed.
        game, addons = self.old_game(('zBag', '5.0'), toc=toc)
        result = self.run_update(addons, self.fake_release(Brand=new))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('not installed here: Brand new', result.stdout)
        self.assertFalse((addons / 'CherrysKit/Brand').exists())

    def test_a_newer_kit_is_left_alone(self):
        # Only with a build folder someone named does an older number install, because a developer asked for it.
        game, addons = self.old_game(('zBag', '1.0'))
        release = self.fake_release(kit='9.9.1', zBag=('0.5', {'CherrysKit/zBag/README.md': '# z\n\nVersion **0.5** · x\n'}))
        versions = release / 'release-versions.json'
        data = json.loads(versions.read_text(encoding='utf-8'))
        self.assertEqual(data['kit_version'], '9.9.1')
        body = ('function Get-LatestRelease { ' + f"return ([IO.File]::ReadAllText('{versions}') | ConvertFrom-Json)" + ' }')
        copy = addons / 'CherrysKit/Setup' / SCRIPT.name
        text = copy.read_text(encoding='ascii')
        marker = '$release = Get-LatestRelease\n'
        self.assertEqual(text.count(marker), 1)
        # As if GitHub answered: no -ReleaseFolder, so the normal rule applies.
        copy.write_text(text.replace(marker, body + '\n' + marker), encoding='ascii')
        result = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(copy), '-NonInteractive'],
                                capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('newer than the latest release', result.stdout)
        self.assertTrue((addons / 'CherrysKit/zBag/old.lua').is_file())

    def test_without_a_named_build_nobody_is_updated_unasked(self):
        # Headless runs don't contact GitHub at all.
        game, addons = self.old_game(('zBag', '1.0'))
        result = self.run_in_place(addons)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('Updates:', result.stdout)
        self.assertTrue((addons / 'CherrysKit/zBag/old.lua').is_file())

    # ---- Dependencies. winget only writes down what it was asked for, so no test installs anything.

    DEPS_TOC = ('## Version: 9.9.9\nKitLoad/start.lua\nzBag/x.lua\nGlobalBank/x.lua\nCherrysGrid/x.lua\n'
                'KittyCombo/x.lua\nAdvancedAuctionHouse/x.lua\n')

    def deps_game(self, python=False, chrome=False):
        game, addons = self.old_game(('zBag', '1.0'), ('GlobalBank', '1.0'), ('CherrysGrid', '1.0'), toc=self.DEPS_TOC)
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        copy = addons / 'CherrysKit/Setup' / SCRIPT.name
        text = copy.read_text(encoding='ascii')
        marker = '$setupFolder = $PSScriptRoot\n'
        self.assertEqual(text.count(marker), 1)
        asked = game / 'winget.txt'
        version = "'Python 3.0'" if python else "''"
        # The Chrome check only runs on Windows, and these tests also run on GitHub's Linux runner.
        stubs = ("$env:OS = 'Windows_NT'\n"
                 f"function Get-PythonInfo {{ return @{{ found = ${str(python).lower()}; command = ''; version = {version} }} }}\n"
                 f"function Get-ChromePath {{ return {'$PSCommandPath' if chrome else '$null'} }}\n"
                 f"function Install-Program([string]$title, [string]$id, [string]$link) {{ Add-Content -LiteralPath '{asked}' -Value $id }}\n")
        copy.write_text(text.replace(marker, stubs + marker), encoding='ascii')
        return game, addons, asked

    def deps_release(self):
        readme = lambda name, version: {f'CherrysKit/{name}/README.md': f'# {name}\n\nVersion **{version}** · x\n'}
        return self.fake_release(
            kit='9.9.9', hub='1.0',
            zBag=('1.0', readme('zBag', '1.0'), {'works_with': ['GlobalBank', 'AdvancedAuctionHouse']}),
            GlobalBank=('1.0', readme('GlobalBank', '1.0'), {'works_with': ['zBag']}),
            CherrysGrid=('1.0', readme('CherrysGrid', '1.0'), {'title': "Cherry's Grid", 'works_with': ['KittyCombo']}),
            KittyCombo=('2.0', readme('KittyCombo', '2.0'), {'title': "Cherry's KittyCombo", 'works_with': ['CherrysGrid']}),
            AdvancedAuctionHouse=('3.0', readme('AdvancedAuctionHouse', '3.0'), {'works_with': ['zBag']}))

    def run_answering(self, addons, release, answers, *extra):
        return subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(addons / 'CherrysKit/Setup' / SCRIPT.name),
             '-ReleaseFolder', str(release), *extra],
            input=answers, capture_output=True, text=True, errors='replace', timeout=300)

    def test_one_question_for_whats_missing_and_only_whats_picked_installs(self):
        game, addons, asked = self.deps_game()
        release = self.deps_release()
        result = self.run_answering(addons, release, '1 4\n\n\n\n\n\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"1  Google Chrome +Global Bank's Chrome extension")
        self.assertRegex(result.stdout, r"2  Python 3 +only Global Bank's Cascade game windows button needs it, nothing else does")
        self.assertRegex(result.stdout, r'3  AdvancedAuctionHouse +zBag can use it')
        self.assertRegex(result.stdout, r"4  Cherry's KittyCombo +Cherry's Grid can use it")
        self.assertEqual(asked.read_text(encoding='utf-8').split(), ['Google.Chrome'])
        kit = addons / 'CherrysKit'
        self.assertTrue((kit / 'KittyCombo/README.md').is_file())
        self.assertFalse((kit / 'AdvancedAuctionHouse').exists())
        self.assertIn("Installed Cherry's KittyCombo 2.0", result.stdout)
        # Nothing old to keep, so no empty folder of old versions.
        off = game / 'Interface/offloaded_addons'
        self.assertFalse(off.exists() and any(path.name.startswith('CherrysKit 9.9.9') for path in off.iterdir()))
        # What was turned down isn't asked about again, until someone wants that.
        again = self.run_answering(addons, release, '\n\n\n\n\n')
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertNotRegex(again.stdout, r'\d  (Python 3|AdvancedAuctionHouse)')
        # Chrome was only written down here, so it's still missing, and it was asked for: it gets asked about again.
        self.assertRegex(again.stdout, r'1  Google Chrome')
        self.assertRegex(again.stdout, r'as you chose before: Python 3, AdvancedAuctionHouse')
        third = self.run_answering(addons, release, 'y\n\n\n\n\n', '-AskAgain')
        self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
        self.assertIn('Missing:', third.stdout)
        self.assertEqual(asked.read_text(encoding='utf-8').split(), ['Google.Chrome', 'Google.Chrome', 'Python.Python.3.12'])
        self.assertTrue((kit / 'AdvancedAuctionHouse/README.md').is_file())

    def test_nothing_installs_when_nobody_can_answer(self):
        game, addons, asked = self.deps_game()
        result = self.run_update(addons, self.deps_release())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Missing:', result.stdout)
        self.assertFalse(asked.exists())
        self.assertFalse((addons / 'CherrysKit/KittyCombo').exists())
        self.assertNotIn('turned down', (game / 'Interface/CherrysKit-setup.log').read_text(encoding='utf-8'))

    def test_nothing_missing_asks_nothing(self):
        game, addons, asked = self.deps_game(python=True, chrome=True)
        for name, version in (('KittyCombo', '2.0'), ('AdvancedAuctionHouse', '3.0')):
            (addons / 'CherrysKit' / name).mkdir()
            (addons / 'CherrysKit' / name / 'README.md').write_text(f'# {name}\n\nVersion **{version}** · x\n', encoding='utf-8')
        result = self.run_update(addons, self.deps_release())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'Dependencies: PowerShell [^\n]*Python 3\.0[^\n]*Nothing is missing')
        self.assertNotIn('Missing:', result.stdout)

    def test_addons_wait_for_an_unfinished_update(self):
        game, addons, asked = self.deps_game(python=True, chrome=True)
        release = self.fake_release(
            zBag=('2.0', {'CherrysKit/zBag/README.md': '# z\n\nVersion **2.0** · x\n'}, {'works_with': ['KittyCombo']}),
            KittyCombo=('2.0', {'CherrysKit/KittyCombo/README.md': '# k\n\nVersion **2.0** · x\n'}))
        result = self.run_answering(addons, release, 'n\n\n\n\n\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Out of date here', result.stdout)
        self.assertNotIn('Missing:', result.stdout)

    def test_the_game_folder_needs_no_question_when_the_client_is_there(self):
        game, addons = self.small_kit()
        first = self.run_in_place(addons)
        self.assertIn('Use this as your game', first.stdout)
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        second = self.run_in_place(addons)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertNotIn('Use this as your game', second.stdout)

    @unittest.skipUnless(os.name == 'nt', 'Windows only: Run with PowerShell')
    def test_run_with_powershell_works_from_the_ps1_beside_the_launcher(self):
        game, addons = self.small_kit()
        shutil.copy2(STUB, addons / STUB.name)
        result = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(addons / STUB.name), '-NonInteractive'],
                                capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Done', result.stdout)

    # ---- From wherever the Full ZIP was extracted. CHERRYSKIT_FIND_INSTALLS stands in for the installs a PC has.

    def downloads_copy(self, inside=None):
        """The Full ZIP extracted away from the game's AddOns: in a Downloads folder, or somewhere inside the game."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        copy = (Path(inside) if inside else Path(temp.name) / 'Downloads') / 'CherrysKit-Full-9.9.9'
        kit = copy / 'CherrysKit'
        (kit / 'Setup').mkdir(parents=True)
        (kit / 'KitLoad').mkdir()
        shutil.copy2(SCRIPT, kit / 'Setup' / SCRIPT.name)
        shutil.copy2(LAUNCHER, copy / LAUNCHER.name)
        shutil.copy2(STUB, copy / STUB.name)
        shutil.copy2(KIT / 'KitOrigins.lua', kit / 'KitOrigins.lua')
        (kit / 'CherrysKit.toc').write_text('## Version: 9.9.9\nKitLoad/start.lua\n', encoding='utf-8')
        (kit / 'README.md').write_text("# Cherry's Kit\n\nVersion **1.0** · Kit release\n", encoding='utf-8')
        (kit / 'KitLoad/start.lua').write_text('-- kit\n', encoding='utf-8')
        (kit / 'Mailbox.txt').write_text('-- Which mailbox addon the kit uses\nMailbox = "auto"\n', encoding='utf-8')
        return copy

    def bare_game(self, name='Game'):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        game = Path(temp.name) / name
        (game / 'Interface').mkdir(parents=True)
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        return game

    def run_from(self, copy, answers, games=(), *extra):
        env = dict(os.environ, CHERRYSKIT_FIND_INSTALLS=';'.join(str(game) for game in games) or 'none')
        return subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(copy / 'CherrysKit/Setup' / SCRIPT.name),
             '-NoUpdateCheck', *extra],
            input=answers, capture_output=True, text=True, errors='replace', timeout=300, env=env)

    def test_from_anywhere_the_game_found_is_offered_and_set_up(self):
        game = self.bare_game()
        copy = self.downloads_copy()
        result = self.run_from(copy, '\n1\n' + '\n' * 8, [game])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("isn't in a game's Interface\\AddOns folder", result.stdout)
        self.assertIn('Runes of Magic on this PC', result.stdout)
        self.assertIn('no Cherry\'s Kit yet', result.stdout)
        addons = game / 'Interface/AddOns'
        self.assertTrue((addons / 'CherrysKit/CherrysKit.toc').is_file())
        self.assertTrue((addons / LAUNCHER.name).is_file())
        self.assertIn('Mailbox = "UMM"', (addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'))
        # Picking the game was the answer: no second question before copying, and the extracted copy stays.
        self.assertNotIn('(no questions', result.stdout)
        self.assertTrue((copy / 'CherrysKit/CherrysKit.toc').is_file())

    def test_none_of_them_then_a_typed_interface_folder(self):
        found, wanted = self.bare_game('Found'), self.bare_game('Wanted')
        copy = self.downloads_copy()
        result = self.run_from(copy, f'n\n1\n{wanted / "Interface"}\n1\nn\n' + '\n' * 8, [found])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((wanted / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
        self.assertFalse((found / 'Interface/AddOns').exists())

    def test_the_ways_by_hand_explain_and_change_nothing(self):
        copy = self.downloads_copy()
        (copy.parent / 'CherrysKit-Full-9.9.9.zip').write_bytes(b'PK\x05\x06' + b'\0' * 18)
        before = sorted(str(path) for path in copy.parent.rglob('*'))
        move = self.run_from(copy, '2\n\n')
        self.assertEqual(move.returncode, 0, move.stdout + move.stderr)
        self.assertIn('Move the extracted folders into the game yourself', move.stdout)
        self.assertIn('<your game folder>', move.stdout)
        extract = self.run_from(copy, '3\n\n')
        self.assertEqual(extract.returncode, 0, extract.stdout + extract.stderr)
        self.assertIn('Extract the ZIP again', extract.stdout)
        self.assertIn('CherrysKit-Full-9.9.9.zip', extract.stdout)
        self.assertEqual(sorted(str(path) for path in copy.parent.rglob('*')), before)

    def test_a_copy_extracted_inside_the_game_offers_that_game(self):
        game = self.bare_game()
        copy = self.downloads_copy(inside=game / 'Interface')
        result = self.run_from(copy, '\n1\n' + '\n' * 8)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('this copy is inside it', result.stdout)
        self.assertTrue((game / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())

    # ---- The mailbox addon: Ultimate Mail Mod with the kit, or zMail beside it in Interface\AddOns\zmail.

    def mailbox_game(self):
        game, addons = self.small_kit('KitLoad/start.lua')
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        return game, addons

    def run_mailbox(self, addons, *extra, answers=None):
        command = [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(addons / 'CherrysKit/Setup' / SCRIPT.name), *extra]
        return subprocess.run(command, input=answers, capture_output=True, text=True, errors='replace', timeout=300)

    def test_choosing_ultimate_mail_mod_moves_zmail_out_and_zmail_brings_it_back(self):
        game, addons = self.mailbox_game()
        (addons / 'zmail').mkdir()
        (addons / 'zmail/core.toc').write_text('## Title: zMail\n', encoding='utf-8')
        # Copies parked earlier: one Global Bank's page parked in January, and the old version an update kept.
        parked = game / 'Interface/offloaded_addons'
        for name, note in (('zmail (offloaded 2026-01-01 000000)', '{"from":"addons","folder":"zmail","title":"zMail","at":"2026-01-01T00:00:00Z"}'),
                           ('zmail (before update 2026-12-31 235959)', None)):
            (parked / name).mkdir(parents=True)
            (parked / name / 'core.toc').write_text(f'-- {name}\n', encoding='utf-8')
            if note:
                (parked / name / 'offloaded-by-global-bank.json').write_text(note, encoding='utf-8')
        first = self.run_mailbox(addons, '-NonInteractive', '-MailboxAddon', 'UMM')
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertFalse((addons / 'zmail').exists())
        self.assertTrue((parked / 'zmail/core.toc').is_file())
        # Noted the way Global Bank's Addons page notes what it parks, so the page can put it back.
        note = json.loads((parked / 'zmail/offloaded-by-global-bank.json').read_text(encoding='utf-8'))
        self.assertEqual((note['from'], note['folder']), ('addons', 'zmail'))
        self.assertIn('Mailbox = "UMM"', (addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'))
        second = self.run_mailbox(addons, '-NonInteractive', '-MailboxAddon', 'zMail')
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        # The one parked last comes back, without its note; the January copy and the old version stay where they are.
        self.assertEqual((addons / 'zmail/core.toc').read_text(encoding='utf-8'), '## Title: zMail\n')
        self.assertFalse((addons / 'zmail/offloaded-by-global-bank.json').exists())
        self.assertTrue((parked / 'zmail (offloaded 2026-01-01 000000)/core.toc').is_file())
        self.assertTrue((parked / 'zmail (before update 2026-12-31 235959)/core.toc').is_file())
        self.assertIn('Mailbox = "zMail"', (addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'))

    def test_the_mailbox_question_comes_once(self):
        game, addons = self.mailbox_game()
        (addons / 'CherrysKit/Mailbox.txt').write_text('-- kept\nMailbox = "auto"\n', encoding='utf-8')
        first = self.run_mailbox(addons, '-NoUpdateCheck', answers='1\n' + '\n' * 8)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertIn('Mailbox addon', first.stdout)
        self.assertIn('Global Bank page', first.stdout)
        self.assertIn("pyrr's own mailbox addon", first.stdout)
        self.assertEqual((addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'), '-- kept\nMailbox = "UMM"\n')
        second = self.run_mailbox(addons, '-NoUpdateCheck', answers='\n' * 8)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertNotIn('Mailbox addon', second.stdout)
        # -AskAgain asks again.
        again = self.run_mailbox(addons, '-NoUpdateCheck', '-AskAgain', answers='1\n' + '\n' * 8)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn("pyrr's own mailbox addon", again.stdout)
        # A kit without the file has a hub that doesn't read it: nothing to ask, and no file made.
        (addons / 'CherrysKit/Mailbox.txt').unlink()
        older = self.run_mailbox(addons, '-NoUpdateCheck', answers='\n' * 8)
        self.assertEqual(older.returncode, 0, older.stdout + older.stderr)
        self.assertNotIn('Mailbox addon', older.stdout)
        self.assertFalse((addons / 'CherrysKit/Mailbox.txt').exists())

    # As tools/build_release.py lists an addon kept beside the kit.
    ZMAIL = {'archive_root': 'zmail/', 'install_folder': 'zmail', 'external': True, 'requires_hub': False,
             'alternative_to': 'UltimateMailMod', 'title': 'zMail'}

    def test_zmail_comes_from_the_release_when_chosen(self):
        game, addons = self.old_game()
        # install_folder alone says where it goes.
        entry = {key: value for key, value in self.ZMAIL.items() if key != 'archive_root'}
        release = self.fake_release(kit='9.9.9', hub='1.0', zMail=('1.4-ck1', {
            'zmail/core.toc': '## Title: zMail\n', 'zmail/CherrysKit-version.txt': '1.4-ck1\n'}, entry))
        result = self.run_update(addons, release, '-MailboxAddon', 'zMail')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Installed zMail 1.4-ck1', result.stdout)
        self.assertEqual((addons / 'zmail/CherrysKit-version.txt').read_text(encoding='utf-8'), '1.4-ck1\n')
        self.assertIn('Mailbox = "zMail"', (addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'))

    def test_an_addon_beside_the_kit_updates_in_its_own_folder(self):
        game, addons = self.old_game()
        (addons / 'zmail').mkdir()
        (addons / 'zmail/core.toc').write_text('-- old\n', encoding='utf-8')
        (addons / 'zmail/CherrysKit-version.txt').write_text("1.3-ck1\nzMail is pyrr's project.\n", encoding='utf-8')
        release = self.fake_release(kit='9.9.9', hub='1.0', zMail=('1.4-ck1', {
            'zmail/core.toc': '-- new\n', 'zmail/CherrysKit-version.txt': "1.4-ck1\nzMail is pyrr's project.\n"}, self.ZMAIL))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'zMail +1\.3-ck1 +-> 1\.4-ck1')
        self.assertEqual((addons / 'zmail/core.toc').read_text(encoding='utf-8'), '-- new\n')
        kept = [path for path in (game / 'Interface/offloaded_addons').iterdir() if path.name.startswith('zmail (before update')]
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0] / 'core.toc').read_text(encoding='utf-8'), '-- old\n')
        self.assertFalse(any(path.name.startswith('CherrysKit 9.9.9') for path in (game / 'Interface/offloaded_addons').iterdir()))
        # A copy the kit didn't put there, from CurseForge say, has no version file and stays as it is.
        game, addons = self.old_game()
        (addons / 'zmail').mkdir()
        (addons / 'zmail/core.toc').write_text('-- theirs\n', encoding='utf-8')
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('zMail', result.stdout.split('Update')[0])
        self.assertEqual((addons / 'zmail/core.toc').read_text(encoding='utf-8'), '-- theirs\n')

    def test_a_zip_for_an_addon_beside_the_kit_stays_in_its_folder(self):
        game, addons = self.old_game()
        (addons / 'zmail').mkdir()
        (addons / 'zmail/CherrysKit-version.txt').write_text('1.3-ck1\n', encoding='utf-8')
        release = self.fake_release(kit='9.9.9', hub='1.0', zMail=('1.4-ck1', {
            'zmail/core.toc': '-- new\n', 'CherrysKit/zBag/evil.lua': '-- no\n'}, self.ZMAIL))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('holds files outside its own folder', result.stdout)
        self.assertFalse((addons / 'CherrysKit/zBag/evil.lua').exists())
        self.assertEqual((addons / 'zmail/CherrysKit-version.txt').read_text(encoding='utf-8'), '1.3-ck1\n')


    # ---- Always the release's newest versions: Global Bank's Chrome extension by its own version, nothing newer
    # swapped for something older, and a fresh install brought up to the release at once.

    def extension_game(self, globalbank='1.0', extension='1.3.8'):
        game, addons = self.old_game(('GlobalBank', globalbank))
        chrome = addons / 'CherrysKit/GlobalBank/Helper/ChromeExtension'
        chrome.mkdir(parents=True)
        (chrome / 'manifest.json').write_text(json.dumps({'name': 'Global Bank for RoM', 'version': extension}), encoding='utf-8')
        (chrome / 'old-only.js').write_text('// only the old extension had this\n', encoding='utf-8')
        return game, addons

    @staticmethod
    def extension_files(version, extra=None):
        files = {'CherrysKit/GlobalBank/Helper/ChromeExtension/manifest.json': json.dumps({'name': 'Global Bank for RoM', 'version': version}),
                 'CherrysKit/GlobalBank/Helper/Install Chrome extension.bat': '@echo off\n'}
        files.update(extra or {})
        return files

    def manifest_version(self, addons):
        return json.loads((addons / 'CherrysKit/GlobalBank/Helper/ChromeExtension/manifest.json').read_text(encoding='utf-8'))['version']

    def test_the_extension_catches_up_when_global_banks_number_did_not_change(self):
        game, addons = self.extension_game()
        release = self.fake_release(kit='9.9.9', hub='1.0',
            GlobalBank=('1.0', {'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **1.0** · x\n'}),
            GlobalBankDailyRewards=('1.3.9', self.extension_files('1.3.9'), {'title': 'Global Bank for RoM'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"Global Bank's Chrome extension +1\.3\.8 +-> 1\.3\.9")
        self.assertIn("Updated Global Bank's Chrome extension to 1.3.9.", result.stdout)
        self.assertEqual(self.manifest_version(addons), '1.3.9')
        # Laid over Global Bank: the rest of it stays, and a copy of it as it was goes aside.
        self.assertTrue((addons / 'CherrysKit/GlobalBank/old.lua').is_file())
        previous = next(path for path in (game / 'Interface/offloaded_addons').iterdir() if path.name.startswith('CherrysKit 9.9.9'))
        self.assertEqual(json.loads((previous / 'GlobalBank/Helper/ChromeExtension/manifest.json').read_text(encoding='utf-8'))['version'], '1.3.8')
        # Up to date afterwards.
        again = self.run_update(addons, release)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn('Updates:     up to date', again.stdout)

    def test_global_bank_and_its_extension_update_together(self):
        game, addons = self.extension_game()
        release = self.fake_release(kit='9.9.9', hub='1.0',
            GlobalBank=('2.0', dict(self.extension_files('1.3.9'), **{'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **2.0** · x\n'})),
            GlobalBankDailyRewards=('1.3.9', self.extension_files('1.3.9'), {'title': 'Global Bank for RoM'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'GlobalBank +1\.0 +-> 2\.0')
        self.assertRegex(result.stdout, r"Global Bank's Chrome extension +1\.3\.8 +-> 1\.3\.9")
        self.assertEqual(self.manifest_version(addons), '1.3.9')
        self.assertFalse((addons / 'CherrysKit/GlobalBank/old.lua').exists())
        # The old Global Bank, its extension included, moved aside as it was.
        previous = next(path for path in (game / 'Interface/offloaded_addons').iterdir() if path.name.startswith('CherrysKit 9.9.9'))
        self.assertTrue((previous / 'GlobalBank/Helper/ChromeExtension/old-only.js').is_file())

    def test_the_extension_package_stays_inside_global_bank(self):
        game, addons = self.extension_game()
        release = self.fake_release(kit='9.9.9', hub='1.0',
            GlobalBank=('1.0', {'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **1.0** · x\n'}),
            GlobalBankDailyRewards=('1.3.9', self.extension_files('1.3.9', {'CherrysKit/zBag/evil.lua': '-- no\n'}), {'title': 'Global Bank for RoM'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('holds files outside GlobalBank', result.stdout)
        self.assertEqual(self.manifest_version(addons), '1.3.8')
        self.assertFalse((addons / 'CherrysKit/zBag/evil.lua').exists())

    def test_a_newer_addon_here_is_not_swapped_for_an_older_release(self):
        game, addons = self.old_game(('zBag', '5.07-ck21'), ('GlobalBank', '1.0'))
        release = self.fake_release(kit='9.9.9', hub='1.0',
            zBag=('5.07-ck20', {'CherrysKit/zBag/README.md': '# zBag\n\nVersion **5.07-ck20** · x\n'}),
            GlobalBank=('1.1', {'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **1.1** · x\n'}))
        result = self.run_update(addons, release)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Newer here than that release, so they stay: zBag 5.07-ck21.', result.stdout)
        self.assertIn('Version **5.07-ck21**', (addons / 'CherrysKit/zBag/README.md').read_text(encoding='utf-8'))
        self.assertIn('Version **1.1**', (addons / 'CherrysKit/GlobalBank/README.md').read_text(encoding='utf-8'))

    def test_a_fresh_install_from_an_older_zip_takes_the_release_without_asking(self):
        game = self.bare_game()
        copy = self.downloads_copy()
        release = self.fake_release(kit='9.9.10', hub='2.0')
        env = dict(os.environ, CHERRYSKIT_FIND_INSTALLS=str(game))
        result = subprocess.run(
            [SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(copy / 'CherrysKit/Setup' / SCRIPT.name),
             '-ReleaseFolder', str(release)],
            input='\n1\n' + '\n' * 10, capture_output=True, text=True, errors='replace', timeout=300, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('The release has newer versions than this ZIP, so they come in now', result.stdout)
        self.assertNotIn('Update these now', result.stdout)
        kit = game / 'Interface/AddOns/CherrysKit'
        self.assertIn('Version **2.0**', (kit / 'README.md').read_text(encoding='utf-8'))
        self.assertIn('## Version: 9.9.10', (kit / 'CherrysKit.toc').read_text(encoding='utf-8'))

    def test_without_the_release_it_says_the_versions_may_be_old(self):
        game, addons = self.old_game()
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty, True)
        result = self.run_update(addons, empty)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('could not check GitHub', result.stdout)
        self.assertIn('may not be the newest', result.stdout)

    # ---- An update that stops part way. A stand-in takes the place of what only happens on a player's PC.

    MARKER = '$setupFolder = $PSScriptRoot\n'

    def patch(self, script, stubs):
        """Puts these functions after the setup's own, so they're the ones it calls."""
        text = script.read_text(encoding='ascii')
        self.assertEqual(text.count(self.MARKER), 1)
        script.write_text(text.replace(self.MARKER, stubs + self.MARKER), encoding='ascii')

    @staticmethod
    def tree(folder):  # every file and what it holds, and every folder
        return {path.relative_to(folder).as_posix(): path.read_bytes() if path.is_file() else None for path in folder.rglob('*')}

    BRAND = ('1.0', {'CherrysKit/Brand/README.md': '# B\n\nVersion **1.0** · x\n'}, {'title': 'Brand new'})

    def stopping_game(self):
        """A full kit with one of everything an update handles: the hub, addons, one beside the kit, a new one."""
        toc = '## Version: 9.9.9\nKitLoad/start.lua\nzBag/zBagKit.lua\nGlobalBank/GlobalBank.lua\nCherrysChat/Chat.lua\n'
        game, addons = self.old_game(('zBag', '1.0'), ('GlobalBank', '1.0'), ('CherrysChat', '1.0'), toc=toc)
        chrome = addons / 'CherrysKit/GlobalBank/Helper/ChromeExtension'
        chrome.mkdir(parents=True)
        (chrome / 'manifest.json').write_text(json.dumps({'version': '1.3.8'}), encoding='utf-8')
        (addons / 'zmail').mkdir()
        (addons / 'zmail/core.toc').write_text('-- old\n', encoding='utf-8')
        (addons / 'zmail/CherrysKit-version.txt').write_text('1.3-ck1\n', encoding='utf-8')
        return game, addons

    def stopping_release(self, whole):
        """whole: False when the last ZIP can't be unpacked, which only shows once the others are in place."""
        extension = self.extension_files('1.3.9', None if whole else {
            'CherrysKit/GlobalBank/Helper/both': 'a file\n', 'CherrysKit/GlobalBank/Helper/both/inside.lua': 'and a folder\n'})
        return self.fake_release(
            hub_files={'CherrysKit/Later/pictures/one.tga': 'a folder that this setup has not heard of\n'},
            zBag=('2.0', {'CherrysKit/zBag/README.md': '# z\n\nVersion **2.0** · x\n', 'CherrysKit/zBag/zBagKit.lua': '-- new\n'}),
            zMail=('1.4-ck1', {'zmail/core.toc': '-- new\n', 'zmail/CherrysKit-version.txt': '1.4-ck1\n'}, self.ZMAIL),
            Brand=self.BRAND, CherrysChat=('1.0', {'CherrysKit/CherrysChat/README.md': 'x\n'}),
            GlobalBank=('1.0', {'CherrysKit/GlobalBank/README.md': '# GB\n\nVersion **1.0** · x\n'}),
            GlobalBankDailyRewards=('1.3.9', extension, {'title': 'Global Bank for RoM'}))

    def test_an_update_that_stops_part_way_puts_everything_back(self):
        for moves in (True, False):
            with self.subTest(moves=moves):
                game, addons = self.stopping_game()
                if not moves:
                    # A program holds the folders open, so they're copied instead of moved. And one file is in use, but no
                    # update touched that one, so nothing has to go over it.
                    self.patch(addons / 'CherrysKit/Setup' / SCRIPT.name,
                               "function Move-Item { throw 'It is being used by another process.' }\n"
                               "function Copy-Item { param($LiteralPath, $Destination, [switch]$Recurse, [switch]$Force, $ErrorAction)\n"
                               "  if (-not $LiteralPath) { $input | Microsoft.PowerShell.Management\\Copy-Item -Destination $Destination -Force; return }\n"
                               "  if ($Destination -like '*AddOns?CherrysKit?GlobalBank?old.lua') { throw 'It is being used by another process.' }\n"
                               "  Microsoft.PowerShell.Management\\Copy-Item @PSBoundParameters }\n")
                before = self.tree(addons)
                result = self.run_update(addons, self.stopping_release(whole=False))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('Updated zBag to 2.0', result.stdout)
                self.assertIn('The update stopped', result.stdout)
                self.assertIn('Everything is back the way it was', result.stdout)
                self.assertEqual(self.tree(addons), before)
                self.assertFalse((addons / 'CherrysKit/Brand').exists())
                self.assertEqual({name for name in self.offloaded(game) if 'before update' in name}, set())
                self.assertNotIn('updated 9.9.9', (game / 'Interface/CherrysKit-setup.log').read_text(encoding='utf-8'))
                # So the next run finds the same things to update, and does.
                if moves:
                    again = self.run_update(addons, self.stopping_release(whole=True))
                    self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
                    self.assertRegex(again.stdout, r'zBag +1\.0 +-> 2\.0')
                    self.assertIn('Updated from 9.9.9', again.stdout)
                    self.assertEqual((addons / 'zmail/core.toc').read_text(encoding='utf-8'), '-- new\n')
                    self.assertEqual(self.manifest_version(addons), '1.3.9')
                    self.assertTrue((addons / 'CherrysKit/Brand/README.md').is_file())

    def test_a_disk_that_fills_up_while_an_old_version_is_copied_changes_nothing(self):
        game, addons = self.stopping_game()
        self.patch(addons / 'CherrysKit/Setup' / SCRIPT.name,
                   "function Move-Item { throw 'It is being used by another process.' }\n"
                   "function Copy-Item { param($LiteralPath, $Destination, [switch]$Recurse, [switch]$Force, $ErrorAction)\n"
                   "  if (-not $LiteralPath) { $input | Microsoft.PowerShell.Management\\Copy-Item -Destination $Destination -Force; return }\n"
                   "  Microsoft.PowerShell.Management\\Copy-Item @PSBoundParameters\n"
                   "  if ($LiteralPath -like '*zmail') { throw 'There is not enough space on the disk.' } }\n")
        before = self.tree(addons)
        result = self.run_update(addons, self.stopping_release(whole=True))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'not enough space on the disk[\s\S]*Everything is back the way it was')
        self.assertEqual(self.tree(addons), before)
        # Half a copy isn't an old version to go back to.
        self.assertEqual({name for name in self.offloaded(game) if 'before update' in name}, set())

    def test_an_old_version_that_cannot_go_back_is_named_with_its_place(self):
        game, addons = self.stopping_game()
        # Aside works; by the time it goes back, another program keeps a file of its own in zBag's new folder.
        self.patch(addons / 'CherrysKit/Setup' / SCRIPT.name,
                   "function Write-Good([string]$text) { Write-Host $text\n"
                   "  if ($text -like '*Updated zBag*') { [IO.File]::WriteAllText((Join-Path $addons 'CherrysKit/zBag/held'), 'x') } }\n"
                   "function Remove-Item { param([string]$LiteralPath, [switch]$Recurse, [switch]$Force, $ErrorAction)\n"
                   "  if (-not $LiteralPath) { $input | Microsoft.PowerShell.Management\\Remove-Item -Force; return }\n"
                   "  if ($LiteralPath -like '*CherrysKit?zBag') { throw 'It is being used by another process.' }\n"
                   "  Microsoft.PowerShell.Management\\Remove-Item @PSBoundParameters }\n")
        result = self.run_update(addons, self.stopping_release(whole=False))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('zBag could not go back', result.stdout)
        kept = next(path for path in (game / 'Interface/offloaded_addons').iterdir() if path.name.startswith('CherrysKit 9.9.9'))
        self.assertIn(str(kept / 'zBag'), result.stdout.replace('\n', ''))
        self.assertTrue((kept / 'zBag/old.lua').is_file())
        self.assertNotIn('Everything is back', result.stdout)
        # Everything else did.
        self.assertTrue((addons / 'CherrysKit/KitLoad/gone.lua').is_file())
        self.assertEqual((addons / 'zmail/core.toc').read_text(encoding='utf-8'), '-- old\n')

    def run_script(self, script, *arguments, answers='', **env):
        return subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), *map(str, arguments)],
                              input=answers, capture_output=True, text=True, errors='replace', timeout=300, env={**os.environ, **env})

    def ask_setup(self, body, **env):
        """Runs this with the setup's functions there, as Global Bank's Addons page loads them, and gives its lines."""
        result = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', f'. {quote(SCRIPT)} -LoadOnly\n{body}'],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace', timeout=120, env={**os.environ, **env})
        self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout + result.stderr)
        return result.stdout.splitlines()

    # ---- Answers, folders and drives that aren't what the setup hoped for.

    def test_a_number_too_long_to_be_one_is_asked_again(self):
        game, addons, asked = self.deps_game()
        result = self.run_answering(addons, self.deps_release(), '99999999999\n4\n' + '\n' * 6)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Please answer y, n, or numbers from 1 to 4', result.stdout)
        self.assertTrue((addons / 'CherrysKit/KittyCombo/README.md').is_file())
        one, two = self.bare_game('One'), self.bare_game('Two')
        # No to the other one, at the end.
        result = self.run_from(self.downloads_copy(), '99999999999\n2\n1\nn\n' + '\n' * 8, [one, two])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Please type a number from 1 to 2', result.stdout)
        self.assertTrue((two / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
        self.assertFalse((one / 'Interface/AddOns').exists())

    def test_an_install_on_a_drive_that_is_not_there_now_is_left_out(self):
        # A drive nobody has, whichever PC this runs on: Join-Path stops with an error for one.
        gone = 'Q:\\Games\\Runes of Magic'
        if Path('Q:\\').exists():
            self.skipTest('This PC has a drive Q')
        game = self.bare_game()
        result = self.run_from(self.downloads_copy(), '1\n1\n' + '\n' * 8, [gone, game])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(gone, result.stdout)
        addons = game / 'Interface/AddOns'
        self.assertTrue((addons / 'CherrysKit/CherrysKit.toc').is_file())
        # One an earlier run wrote down.
        log = game / 'Interface/CherrysKit-setup.log'
        log.write_text(f'2026-01-01 12:00  other install  {gone}\n', encoding='utf-8')
        again = self.run_script(addons / 'CherrysKit/Setup' / SCRIPT.name, '-NoUpdateCheck', answers='\n' * 8, CHERRYSKIT_FIND_INSTALLS='ask')
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn('Done', again.stdout)
        self.assertEqual(self.ask_setup(f"'<' + (Get-GameFolder {quote(gone)}) + '>'; '<' + (Get-GameFolder {quote(chr(34) + str(game) + chr(34))}) + '>'"),
                         ['<>', f'<{game.resolve()}>'])

    def test_extracted_straight_onto_a_drive_the_extract_help_still_shows(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        (Path(temp.name) / 'CherrysKit-Full-9.9.9.zip').write_bytes(b'')
        lines = self.ask_setup(f"[void](New-PSDrive -Name Q -PSProvider FileSystem -Root {quote(temp.name)})\nShow-ExtractHelp 'Q:\\' @()")
        self.assertIn('Extract the ZIP again, straight into the game:', lines)
        self.assertIn('CherrysKit-Full-9.9.9.zip and choose Extract All', ' '.join(lines))

    def test_a_second_install_can_be_named_by_its_interface_folder(self):
        for inside in ('Interface', 'Interface/AddOns'):
            with self.subTest(inside=inside):
                game, second = self.bare_game('Game'), self.bare_game('Second')
                (second / 'Interface/AddOns').mkdir()
                self.run_from(self.downloads_copy(), '1\n1\n' + '\n' * 8, [game])
                script = game / 'Interface/AddOns/CherrysKit/Setup' / SCRIPT.name
                result = self.run_script(script, '-NoUpdateCheck', '-AskAgain', answers=f'1\n{second / inside}\ny\n' + '\n' * 6, CHERRYSKIT_FIND_INSTALLS='ask')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue((second / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
        game, addons = self.mailbox_game()
        same = self.run_script(addons / 'CherrysKit/Setup' / SCRIPT.name, '-NoUpdateCheck', answers=f'{game / "Interface"}\n' + '\n' * 6, CHERRYSKIT_FIND_INSTALLS='ask')
        self.assertIn('That is the install this setup is working on', same.stdout)

    def test_two_games_picked_at_the_start_are_both_set_up_without_asking_again(self):
        one, two = self.bare_game('One'), self.bare_game('Two')
        result = self.run_from(self.downloads_copy(), '1 2\n1\n' + '\n' * 8, [one, two])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for game in (one, two):
            self.assertTrue((game / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
        self.assertNotIn('there too?', result.stdout)
        self.assertNotIn('Copy Cherry', result.stdout.split('Your Gameforge install')[0])

    def test_a_zip_in_a_folder_of_its_own_inside_addons_needs_one_yes(self):
        game = self.bare_game()
        copy = self.downloads_copy(inside=game / 'Interface/AddOns')
        result = self.run_from(copy, 'y\n1\n' + '\n' * 8)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Install Cherry\'s Kit into that AddOns folder', result.stdout)
        self.assertNotIn('Copy Cherry', result.stdout)
        self.assertTrue((game / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
        self.assertEqual(self.offloaded(game), {copy.name})

    def test_both_login_screens_come_from_this_players_own_saves(self):
        one, two = self.bare_game('One'), self.bare_game('Two')
        copy = self.downloads_copy()
        installer = copy / 'CherrysKit/LogNextChar/setup/Install.ps1'
        installer.parent.mkdir(parents=True)
        installer.write_text("param([string]$Documents)\n[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'told.txt'), $Documents)\n", encoding='ascii')
        player = Path(tempfile.gettempdir()) / 'Documents of the player'
        result = self.run_from(copy, '1 2\n1\ny\n' + '\n' * 8, [one, two], '-UserDocuments', str(player))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for game in (one, two):
            self.assertEqual((game / 'Interface/AddOns/CherrysKit/LogNextChar/setup/told.txt').read_text(encoding='utf-8'), str(player))

    def test_what_a_player_changed_survives_a_copy_that_stops(self):
        game, addons = self.old_game()
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        copy = self.downloads_copy()
        (copy / 'CherrysKit/Commands.lua').write_text('-- the default\n', encoding='utf-8')
        self.patch(copy / 'CherrysKit/Setup' / SCRIPT.name,
                   "function Copy-Item { param($LiteralPath, $Destination, [switch]$Recurse, [switch]$Force)\n"
                   "  if ($LiteralPath) { Microsoft.PowerShell.Management\\Copy-Item @PSBoundParameters; return }\n"
                   "  $input | Microsoft.PowerShell.Management\\Copy-Item -Destination $Destination -Recurse -Force; throw 'The disk is full.' }\n")
        result = self.run_from(copy, '1\n1\n' + '\n' * 8, [game])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Not everything could be copied', result.stdout)
        self.assertEqual((addons / 'CherrysKit/Commands.lua').read_text(encoding='utf-8'), '-- my own commands\n')

    def test_zmail_that_cannot_move_out_leaves_the_mailbox_as_it_was(self):
        game, addons = self.mailbox_game()
        (addons / 'zmail').mkdir()
        (addons / 'zmail/core.toc').write_text('## Title: zMail\n', encoding='utf-8')
        (addons / 'CherrysKit/Mailbox.txt').write_text('Mailbox = "zMail"\n', encoding='utf-8')
        self.patch(addons / 'CherrysKit/Setup' / SCRIPT.name, "function Move-Item { throw 'It is being used by another process.' }\n")
        result = self.run_mailbox(addons, '-NonInteractive', '-MailboxAddon', 'UMM')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('the mailbox addon stays as it was', result.stdout)
        self.assertNotIn('The kit uses Ultimate Mail Mod', result.stdout)
        # Both would run otherwise: the game loads every addon in the folder.
        self.assertEqual((addons / 'CherrysKit/Mailbox.txt').read_text(encoding='utf-8'), 'Mailbox = "zMail"\n')

    # ---- The administrator window: a new process, which only knows what its command line says.

    @staticmethod
    def windows_arguments(line):
        """The arguments a Windows program reads from its command line. Backslashes only matter right before a quote."""
        words, word, quoted, i = [], None, False, 0
        while i < len(line):
            slashes = len(line) - i - len(line[i:].lstrip('\\'))
            i += slashes
            char = line[i] if i < len(line) else ''
            if slashes:
                word = (word or '') + '\\' * (slashes // 2 if char == '"' else slashes)
                if char == '"' and slashes % 2:
                    word, i = word + '"', i + 1
                continue
            if char == '"':
                word, quoted = word or '', not quoted
            elif char in ' \t' and not quoted:
                if word is not None:
                    words.append(word)
                word = None
            else:
                word = (word or '') + char
            i += 1
        return words + ([word] if word is not None else [])

    def on_windows(self, script, started, admin='[bool]$Elevated'):
        """As on a player's PC, with a stand-in that writes down what would be started."""
        text = script.read_text(encoding='ascii')
        line = "$onWindows = $PSVersionTable.PSEdition -eq 'Desktop' -or $IsWindows\n"
        self.assertEqual(text.count(line), 1)
        script.write_text(text.replace(line, '$onWindows = $true\n'), encoding='ascii')
        self.patch(script, f"function Test-Admin {{ return {admin} }}\n"
                           "function Start-Process { param($FilePath, $Verb, $WindowStyle, $ArgumentList, $ErrorAction)\n"
                           f"  [IO.File]::AppendAllText({quote(started)}, \"$FilePath|$Verb|$WindowStyle|$ArgumentList`n\") }}\n")

    def test_the_administrator_window_carries_on_where_this_one_stopped(self):
        one, two = self.bare_game('Game of mine'), self.bare_game('Second one')
        copy = self.downloads_copy()
        script, started = copy / 'CherrysKit/Setup' / SCRIPT.name, copy.parent / 'started.txt'
        self.on_windows(script, started)
        result = self.run_script(script, '-NoUpdateCheck', '-AskAgain', answers='1 2\n1\ny\n',
                                 CHERRYSKIT_FIND_INSTALLS=f'{one};{two}', CHERRYSKIT_NO_ADMIN='')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((one / 'Interface/AddOns/CherrysKit').exists())
        program, verb, _, line = started.read_text(encoding='utf-8').rstrip('\n').split('|', 3)
        self.assertEqual((program, verb), ('powershell.exe', 'RunAs'))
        arguments = self.windows_arguments(line)
        after = lambda name: arguments[arguments.index(name) + 1]
        addons = one.resolve() / 'Interface/AddOns'
        self.assertEqual((Path(after('-Target')), after('-MailboxAddon')), (addons, 'UMM'))
        self.assertEqual(Path(after('-AlsoInstall')).resolve(), two.resolve())
        self.assertEqual({'-Elevated', '-NoUpdateCheck', '-AskAgain'} - set(arguments), set())
        # The administrator can be another Windows user, whose Documents aren't the player's.
        self.assertEqual([after('-UserDocuments')] if '-UserDocuments' in arguments else [''], self.ask_setup("[Environment]::GetFolderPath('MyDocuments')"))
        # There, nothing already answered is asked again.
        window = subprocess.run([SHELL, *arguments], input='\n' * 12, capture_output=True, text=True, errors='replace', timeout=300,
                                env={**os.environ, 'CHERRYSKIT_NO_ADMIN': ''})
        self.assertEqual(window.returncode, 0, window.stdout + window.stderr)
        for question in ('Copy Cherry', 'there too?', 'Which mailbox addon', 'administrator rights now'):
            self.assertNotIn(question, window.stdout)
        for game in (one, two):
            self.assertTrue((game / 'Interface/AddOns/CherrysKit/CherrysKit.toc').is_file())
            self.assertIn('Mailbox = "UMM"', (game / 'Interface/AddOns/CherrysKit/Mailbox.txt').read_text(encoding='utf-8'))

    def test_the_administrator_window_updates_from_the_same_build(self):
        game, addons = self.old_game(('zBag', '1.0'))
        (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
        script, started = addons / 'CherrysKit/Setup' / SCRIPT.name, game / 'started.txt'
        self.on_windows(script, started)
        release = self.fake_release(kit='9.9.9', hub='1.0', zBag=('1.0', {'CherrysKit/zBag/README.md': '# z\n\nVersion **1.0** · x\n'}))
        result = self.run_script(script, '-ReleaseFolder', release, '-ReinstallAll', answers='y\n', CHERRYSKIT_NO_ADMIN='')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        arguments = self.windows_arguments(started.read_text(encoding='utf-8').rstrip('\n').split('|', 3)[3])
        self.assertEqual(arguments[arguments.index('-ReleaseFolder') + 1], str(release))
        self.assertIn('-ReinstallAll', arguments)
        # Told nothing, that window isn't told anything either.
        started.unlink()
        self.run_script(script, answers='y\n', CHERRYSKIT_NO_ADMIN='')
        arguments = self.windows_arguments(started.read_text(encoding='utf-8').rstrip('\n').split('|', 3)[3])
        self.assertEqual({'-ReleaseFolder', '-ReinstallAll', '-NoUpdateCheck', '-AskAgain', '-AlsoInstall', '-MailboxAddon'} & set(arguments), set())

    def test_every_path_survives_a_command_line(self):
        paths = ['E:\\', 'D:\\My games\\', "C:\\Runes of Magic (x86) O'Neil & Co 100%", 'C:\\Games', '']
        lines = self.ask_setup('\n'.join(f'Format-Argument {quote(path)}' for path in paths))
        self.assertEqual(self.windows_arguments(' '.join(lines)), paths)
        self.assertEqual(self.ask_setup("Get-PlainPath ' \"D:\\My games\\\" '; Get-PlainPath 'E:\\'; Get-PlainPath 'E:'"), ['D:\\My games', 'E:\\', 'E:\\'])

    # ---- Global Bank's helper. A stand-in for a running one: a file that goes once the setup's stop flag is there.

    @contextlib.contextmanager
    def with_helper(self, mode, admin='$false'):
        """Every copy of the setup made in here meets this helper, also the one an update brings and starts."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        script, running, started = (Path(temp.name) / name for name in (SCRIPT.name, 'running', 'started.txt'))
        shutil.copy2(SCRIPT, script)
        running.write_text('')
        self.on_windows(script, started, admin)
        self.patch(script, "function Get-HelperProcesses([string]$folder) {\n"
                           f"  if ([IO.File]::Exists($helperFlag)) {{ [IO.File]::Delete({quote(running)}) }}\n"
                           f"  if (-not [IO.File]::Exists({quote(running)})) {{ return @() }}\n"
                           "  return @([pscustomobject]@{ ProcessId = 4242; CommandLine = ''; CreationDate = (Get-Date) }) }\n"
                           f"function Get-HelperMode($process) {{ return '{mode}' }}\n"
                           "function Start-Sleep { }\n")
        with unittest.mock.patch.dict(globals(), SCRIPT=script):
            yield running, started

    def helper_game(self):
        game, addons = self.extension_game()
        helper = addons / 'CherrysKit/GlobalBank/Helper'
        for name in ('GlobalBank-Update.ps1', 'Start Global Bank helper.bat'):
            (helper / name).write_text('stand-in\n', encoding='utf-8')
        return game, addons

    def bank_release(self, version='2.0'):
        files = {f'CherrysKit/GlobalBank/{name}': 'new\n' for name in ('Helper/GlobalBank-Update.ps1', 'Helper/Start Global Bank helper.bat')}
        return self.fake_release(GlobalBank=(version, {**files, 'CherrysKit/GlobalBank/README.md': f'# GB\n\nVersion **{version}** · x\n'}))

    def test_the_helper_only_stops_while_its_own_files_change(self):
        with self.with_helper('automatic (background)') as (running, started):
            game, addons = self.helper_game()
            untouched = [self.fake_release(kit='9.9.9', hub='1.0'), self.fake_release(zBag=('2.0', {'CherrysKit/zBag/README.md': '# z\n\nVersion **2.0** · x\n'}))]
            for release in untouched:
                result = self.run_update(addons, release)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn('Global Bank helper', result.stdout)
                self.assertTrue(running.exists())
            result = self.run_update(addons, self.fake_release(kit='9.9.10', GlobalBankDailyRewards=('1.3.9', self.extension_files('1.3.9'))))
            self.assertIn('The helper stopped', result.stdout)
            self.assertFalse(running.exists())
        self.assertFalse((game / 'Interface/GlobalBankHelper/GlobalBankHelperAuto.stop').exists())
        self.assertIn('helper untouched', (game / 'Interface/CherrysKit-setup.log').read_text(encoding='utf-8'))

    def test_the_helper_also_stops_when_a_zip_is_copied_over_its_files(self):
        for has_bank in (True, False):
            with self.subTest(has_bank=has_bank), self.with_helper('manual window') as (running, started):
                game, addons = self.helper_game()
                (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
                copy = self.downloads_copy()
                if has_bank:
                    helper = copy / 'CherrysKit/GlobalBank/Helper'
                    helper.mkdir(parents=True)
                    (helper / 'GlobalBank-Update.ps1').write_text('new\n', encoding='utf-8')
                result = self.run_from(copy, '1\n1\n' + '\n' * 10, [game])
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual('The helper stopped' in result.stdout, has_bank)
                self.assertEqual(running.exists(), not has_bank)
                self.assertEqual(started.exists(), has_bank)

    def test_a_helper_of_another_install_is_left_alone(self):
        ours = str(Path(tempfile.gettempdir()) / 'Gry `[1] $x' / 'Interface/AddOns')
        script = os.sep.join(('', 'CherrysKit', 'GlobalBank', 'Helper', 'GlobalBank-Update.ps1" -Watch'))
        # The separator between AddOns and the rest is Windows' own.
        lines = ['powershell.exe -File "' + folder + '\\' + script[1:] for folder in (ours, ours.upper(), ours + '2', ours.replace('`', ''))]
        lines.append('powershell.exe -File "' + ours + '\\CherrysKit\\Setup\\Setup-CherrysKit.ps1"')
        stand_ins = ', '.join('[pscustomobject]@{ ProcessId = %d; CommandLine = %s }' % (number, quote(line)) for number, line in enumerate(lines, 1))
        self.assertEqual(self.ask_setup('function Get-Process { return @([pscustomobject]@{ Id = -1 }) }\n'
                                        f'function Get-CimInstance {{ return @({stand_ins}) }}\n'
                                        f'Get-HelperProcesses {quote(ours)} | ForEach-Object {{ $_.ProcessId }}'), ['1', '2'])

    def test_the_helper_comes_back_the_way_it_ran(self):
        ran = {'automatic (background)': r'powershell\.exe\|\|Hidden\|.*GlobalBank-Update\.ps1" -Watch -Auto$',
               'automatic (terminal window)': r'powershell\.exe\|\|\|.*GlobalBank-Update\.ps1" -Watch -Auto$',
               'manual window': r'.*Start Global Bank helper\.bat\|\|\|$'}
        for mode, how in ran.items():
            with self.subTest(mode=mode), self.with_helper(mode) as (running, started):
                game, addons = self.helper_game()
                result = self.run_update(addons, self.bank_release())
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(mode, result.stdout)
                self.assertRegex(result.stdout, r'The helper stopped[\s\S]*Updated GlobalBank to 2\.0[\s\S]*starting again')
                self.assertRegex(started.read_text(encoding='utf-8').rstrip('\n'), f'^{how}')

    def test_an_administrator_window_never_starts_the_helper_as_administrator(self):
        elsewhere = Path(tempfile.gettempdir()) / 'Documents of the player'
        for mode, extra, how, says in (
                ('manual window', (), r'^explorer\.exe\|\|\|".*Start Global Bank helper\.bat"\n$', 'starting again'),
                ('automatic (background)', (), '^$', 'Chrome starts it again when you reload the extension'),
                ('manual window', ('-UserDocuments', str(elsewhere)), '^$', 'To start it again, double-click:')):
            with self.subTest(mode=mode, extra=extra), self.with_helper(mode, admin='$true') as (running, started):
                game, addons = self.helper_game()
                result = self.run_update(addons, self.bank_release(), *extra)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(says, result.stdout)
                self.assertRegex(started.read_text(encoding='utf-8') if started.exists() else '', how)

    def test_a_helper_that_goes_on_is_not_said_to_have_stopped(self):
        with self.with_helper('manual window') as (running, started):
            script = globals()['SCRIPT']
            self.patch(script, script.read_text(encoding='ascii').split('function Get-HelperProcesses')[-1].split('function Get-HelperMode')[0]
                       .replace('([string]$folder) {', 'function Get-HelperProcesses([string]$folder) {', 1)
                       .replace('[IO.File]::Delete(', '[void]('))
            game, addons = self.helper_game()
            result = self.run_update(addons, self.bank_release())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('The helper goes on running, with its old files', result.stdout)
        self.assertNotIn('The helper stopped', result.stdout)
        self.assertNotIn('starting again', result.stdout)
        self.assertTrue(running.exists())
        # The flag would end the next one at once.
        self.assertFalse((game / 'Interface/GlobalBankHelper/GlobalBankHelperAuto.stop').exists())

    # ---- Chrome's extension.

    def chrome_run(self, registered, extension, *extra, admin='$false'):
        with self.with_helper('manual window', admin) as (running, started):
            running.unlink()
            script = globals()['SCRIPT']
            self.patch(script, f"function Get-ChromePath {{ return $PSCommandPath }}\nfunction Test-ExtensionRegistered {{ return {registered} }}\n")
            game, addons = self.helper_game()
            (game / 'Client.exe').write_text('stand-in\n', encoding='utf-8')
            (addons / 'CherrysKit/GlobalBank/Helper/Install Chrome extension.bat').write_text('stand-in\n', encoding='utf-8')
            release = self.fake_release(kit='9.9.9', hub='1.0', GlobalBankDailyRewards=(extension, self.extension_files(extension)))
            result = self.run_answering(addons, release, '\n' * 10, *extra)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout, started.read_text(encoding='utf-8') if started.exists() else ''

    def test_the_extension_needs_a_refresh_only_when_its_files_changed(self):
        same, _ = self.chrome_run('$true', '1.3.8')
        self.assertIn('Already set up for this folder.', same)
        self.assertNotIn('Its new files are in place', same)
        newer, _ = self.chrome_run('$true', '1.3.9')
        self.assertIn('Its new files are in place, so it only needs a refresh', newer)

    def test_chromes_installer_is_left_to_the_player_when_another_user_runs_this(self):
        mine, started = self.chrome_run('$false', '1.3.8', admin='$true')
        self.assertIn('Run the Chrome extension installer now?', mine)
        self.assertRegex(started, r'explorer\.exe\|\|\|".*Install Chrome extension\.bat"')
        theirs, started = self.chrome_run('$false', '1.3.8', '-UserDocuments', str(Path(tempfile.gettempdir()) / 'Documents of the player'), admin='$true')
        self.assertNotIn('Run the Chrome extension installer now?', theirs)
        self.assertIn('This window runs as another Windows user', theirs)
        self.assertEqual(started, '')

    # ---- What the setup finds on a PC.

    def test_the_game_counts_as_running_also_when_it_hides_where_it_is(self):
        game = str(Path(tempfile.gettempdir()) / 'Game')
        clients = [(1, game, ''), (2, str(Path(tempfile.gettempdir()) / 'Other'), 'Runes of Magic'), (3, None, 'Runes of Magic 7.4'), (4, None, 'Some other client')]
        stand_ins = ', '.join('[pscustomobject]@{ Id = %d; Path = %s; MainWindowTitle = %s }' % (
            number, quote(Path(folder) / 'Client.exe') if folder else '$null', quote(title)) for number, folder, title in clients)
        # One started as administrator doesn't tell a normal window its path.
        lines = self.ask_setup(f'function Get-Process {{ return @({stand_ins}) }}\nGet-GameProcesses {quote(game)} | ForEach-Object {{ $_.Id }}')
        self.assertEqual(lines, ['1', '3'])

    def test_python_behind_the_stores_stand_in_is_found(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folders = []
        for name, windows, other in (('store', 'exit /b 9009', 'exit 1'), ('real', 'echo Python 3.12.7', 'echo Python 3.12.7')):
            folder = Path(temp.name) / name
            folder.mkdir()
            file = folder / ('python.cmd' if os.name == 'nt' else 'python')
            file.write_text(f'@{windows}\r\n' if os.name == 'nt' else f'#!/bin/sh\n{other}\n', encoding='ascii')
            file.chmod(0o755)
            folders.append(str(folder))
        env = {'PATH': os.pathsep.join([*folders, os.environ['PATH']])}
        lines = self.ask_setup('$python = Get-PythonInfo; $python.version; $python.command', **env)
        self.assertEqual(lines[0], 'Python 3.12.7')
        self.assertEqual(Path(lines[1]).parent.name, 'real')

    def test_another_install_is_only_up_to_date_with_the_same_extension(self):
        _, here = self.extension_game()
        _, there = self.extension_game()
        same = f'Test-SameKit {quote(here / "CherrysKit")} {quote(there / "CherrysKit")}'
        self.assertEqual(self.ask_setup(same), ['True'])
        manifest = there / 'CherrysKit/GlobalBank/Helper/ChromeExtension/manifest.json'
        manifest.write_text(json.dumps({'version': '1.3.7'}), encoding='utf-8')
        self.assertEqual(self.ask_setup(same), ['False'])
        # Without the extension here, there's nothing to bring over.
        shutil.rmtree(here / 'CherrysKit/GlobalBank/Helper')
        self.assertEqual(self.ask_setup(same), ['True'])

    def test_the_log_keeps_every_letter_a_folder_can_have(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        interface = Path(temp.name)
        log = interface / 'CherrysKit-setup.log'
        # Written by an older setup, in Windows' own code page.
        old = '2026-01-01 12:00  other install  D:\\Größe\r\n'.encode('cp1252')
        log.write_bytes(old)
        folder = 'D:\\Gry ł ş 魔法'
        lines = self.ask_setup(f"Add-SetupLog {quote(interface)} ('x  other install  D:\\Gry ' + [char]0x142 + ' ' + [char]0x15f + ' ' + [char]0x9b54 + [char]0x6cd5)\n"
                               f"$lines = @(Read-SetupLog {quote(interface)}); $lines.Count; [int]$lines[1].EndsWith('Gry ' + [char]0x142 + ' ' + [char]0x15f + ' ' + [char]0x9b54 + [char]0x6cd5)")
        self.assertEqual(lines, ['2', '1'])
        self.assertTrue(log.read_bytes().startswith(old))
        self.assertIn(folder, log.read_bytes()[len(old):].decode('utf-8'))


if __name__ == '__main__':
    unittest.main()
