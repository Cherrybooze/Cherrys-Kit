"""Files that others read meanwhile are swapped in whole: the macro library, the backups, the exclusions, an install's state."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import threading
import unittest

ROOT = pathlib.Path(__file__).parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'
SETUP = ROOT / 'Interface/AddOns/CherrysKit/Setup/Setup-CherrysKit.ps1'
SHELL = shutil.which('powershell') or shutil.which('pwsh')

# Each file goes back and forth between two contents. What both look like is kept aside in the first two rounds.
WRITER = r"""
param([string]$helper, [string]$setup, [string]$root)
$ErrorActionPreference = 'Stop'
. (Join-Path $helper 'GlobalBank-Bridge.ps1')
. (Join-Path $helper 'GlobalBank-Backups.ps1')
. (Join-Path $helper 'GlobalBank-Addons.ps1') -SetupScript $setup
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile((Join-Path $helper 'GlobalBank-Update.ps1'), [ref]$tokens, [ref]$errors)
Invoke-Expression $ast.Find({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Save-Exclusions' }, $true).Extent.Text
$read = Join-Path $root 'read'; $kept = Join-Path $root 'kept'
$excludedPath = Join-Path $read 'ExcludedCharacters.json'
$paths = @{ data = $read; kit = $read }
$texts = @(('a' * 60000), ('b' * 60000))
foreach ($i in 0, 1) { [IO.File]::WriteAllText((Join-Path $root "source$i"), $texts[$i]) }
$live = @{ live = (Join-Path $read 'Macro.bsd'); folder = (Join-Path $root 'copies'); before = 'Macro.bsd' }
foreach ($round in 0..(200)) {
    $i = $round % 2
    Write-MacroAtomic (Join-Path $read 'MacroLibrary.json') $texts[$i]
    Copy-BackupFile (Join-Path $root "source$i") (Join-Path $read 'newest')
    Write-BackupLive $live ([Text.Encoding]::ASCII.GetBytes($texts[$i])) (Join-Path $root 'before/one')
    Save-Exclusions @{ ("Ann$i" * 2000) = $true }
    Write-AddonsStatus $paths @{ state = 'running'; text = $texts[$i] }
    Write-AddonsMailbox $paths @('UMM', 'zMail')[$i]
    if ($round -lt 2) { foreach ($file in [IO.Directory]::GetFiles($read)) { [IO.File]::Copy($file, (Join-Path $kept "$([IO.Path]::GetFileName($file)).$i")) } }
}
"""


@unittest.skipUnless(SHELL, 'needs PowerShell')
@unittest.skipIf(os.name == 'nt', "a file that Python has open can't be swapped on Windows; the helper's own readers allow it")
class FileSwapTests(unittest.TestCase):
    def test_a_reader_never_finds_a_file_missing_or_half_written(self):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        read, kept = root / 'read', root / 'kept'
        read.mkdir()
        kept.mkdir()
        # The hub brings this one, and the helper only changes it. It is there before anyone reads.
        (read / 'Mailbox.txt').write_bytes(b'Mailbox = "auto"\r\n')
        script = root / 'writer.ps1'
        script.write_text(WRITER, encoding='utf-8-sig')
        names = ('MacroLibrary.json', 'newest', 'Macro.bsd', 'ExcludedCharacters.json', 'AddonsInstall.json', 'Mailbox.txt')
        seen, missing, looks, done = {name: set() for name in names}, [], [0], threading.Event()

        def look():
            there = set()
            while not done.is_set():
                for name in names:
                    try:
                        seen[name].add((read / name).read_bytes())
                        there.add(name)
                    except FileNotFoundError:
                        if name in there:
                            missing.append(name)
                looks[0] += 1

        reader = threading.Thread(target=look)
        reader.start()
        try:
            result = subprocess.run([SHELL, '-NoLogo', '-NoProfile', '-File', str(script), str(HELPER), str(SETUP), str(root)], capture_output=True, text=True, timeout=120)
        finally:
            done.set()
            reader.join()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreater(looks[0], 200)
        self.assertEqual(sorted(set(missing)), [])
        for name in names:
            whole = {(kept / f'{name}.{i}').read_bytes() for i in (0, 1)} | ({b'Mailbox = "auto"\r\n'} if name == 'Mailbox.txt' else set())
            self.assertLessEqual(len(whole), 3)
            self.assertFalse(seen[name] - whole, f'{name} was found half written')
        # Nothing of the swaps stays behind
        self.assertEqual(sorted(path.name for path in read.iterdir()), sorted(names))


if __name__ == '__main__':
    unittest.main()
