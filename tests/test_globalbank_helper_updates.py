"""The helper works only on what changed: what a logout says, what goes into GlobalBank.json, who stays removed.

Runs the helper's own functions in PowerShell on made-up save files; nothing outside a temporary folder is written.
"""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper/GlobalBank-Update.ps1'
SHELL = shutil.which('powershell') or shutil.which('pwsh')

PRELUDE = r'''
$ErrorActionPreference = 'Stop'
$fixture = 'FIXTURE'; $source = 'SOURCE'
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($source, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw ($errors | Out-String) }
foreach ($node in $ast.FindAll({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] }, $false)) { Invoke-Expression $node.Extent.Text }
foreach ($line in [IO.File]::ReadAllLines($source)) { if ($line -match '^\$\w*[pP]attern = \[regex\]') { Invoke-Expression $line } }
$folder = Split-Path -Parent $source
foreach ($name in 'GlobalBank-Data.ps1', 'AAH-Cache.ps1', 'GlobalBank-Bridge.ps1', 'GlobalBank-Commands.ps1', 'GlobalBank-Console.ps1') { . (Join-Path $folder $name) }
$SaveFolder = Join-Path $fixture 'saves'; $data = Join-Path $fixture 'data'
foreach ($dir in $SaveFolder, $data) { [void][IO.Directory]::CreateDirectory($dir) }
$out = Join-Path $data 'GlobalBankDatabase.lua'; $json = Join-Path $data 'GlobalBank.json'
$tipsFile = Join-Path $data 'GlobalBankTips.txt'; $mailFile = Join-Path $data 'GlobalBankMail.txt'
$log = Join-Path $data 'GlobalBankHelper.log'; $errorLog = Join-Path $data 'GlobalBankHelper-errors.log'; $beat = Join-Path $data 'GlobalBankHelperBeat.lua'
$script:GBSaveShare = [IO.FileShare]'ReadWrite, Delete'
$script:Excluded = @{}; $script:Entries = @{}; $script:ByKey = @{}; $script:Notes = @{}; $script:Chars = @()
$script:BusySaves = @{}; $script:SaveStamps = @{}; $script:JsonKept = @{}; $script:JsonDue = $false
$script:said = New-Object 'System.Collections.Generic.List[string]'
function Send-GBEvent([string]$kind, [string]$text, [string]$tone, [string]$character, [bool]$dataChanged) { $script:said.Add($(if ($dataChanged) { '* ' } else { '' }) + $text) }
function Say-Tracking { }
function Update-GBFeedModel { }
$real = @{ import = ${function:Import-CharacterAAH} }
function Import-CharacterAAH([string]$file, [string]$text) { $script:said.Add("auctions $(if ($file) { Split-Path -Leaf (Split-Path -Parent $file) } else { 'only looked at' })") }
$script:GBSkipCacheImport = $true
# A save file as the game leaves it (UTF-8), last written at that time
function Put([string]$who, [string[]]$lines, [string]$time) {
    $dir = Join-Path $SaveFolder $who
    [void][IO.Directory]::CreateDirectory($dir)
    $file = Join-Path $dir 'SaveVariables.lua'
    [IO.File]::WriteAllText($file, ($lines -join "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
    [IO.File]::SetLastWriteTime($file, [DateTime]::ParseExact($time, 'yyyy-MM-dd HH:mm', [Globalization.CultureInfo]::InvariantCulture))
}
# One update after these characters logged out; what it said, in one line
function Turn([string[]]$who) {
    $script:said.Clear()
    $loggedOut = @{}; foreach ($name in $who) { if ($name) { $loggedOut[$name] = $true } }
    if (-not (Invoke-Update $loggedOut $false)) { throw 'The update failed' }
    return $script:said -join ' | '
}
function Page { return (ConvertFrom-GBJson ([IO.File]::ReadAllText($json))).characters }
function Same($got, $wanted, [string]$what) { if ([string]$got -cne [string]$wanted) { throw "${what}: got <$got>, wanted <$wanted>" } }
'''


@unittest.skipUnless(SHELL, 'PowerShell required')
class HelperUpdateTests(unittest.TestCase):
    def run_ps(self, body):
        root = Path(tempfile.mkdtemp(prefix='gb-updates-'))
        self.addCleanup(shutil.rmtree, root)
        script = root / 'check.ps1'
        script.write_text(PRELUDE.replace('FIXTURE', str(root).replace("'", "''")).replace('SOURCE', str(HELPER).replace("'", "''")) + body, encoding='utf-8-sig')
        result = subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return root / 'data'

    def test_a_logout_says_what_changed(self):
        self.run_ps(r'''
$head = 'GB1~Aynara~Mage~80~5000~60~100~1~'
$rest = '`C~Mage~80`S~Aynara`P~2~500~1~10~TIME`M~relics~40~Relics`W~1`E~1~1~Head~Hat~icons/hat~90~100~3`B~1~5~abc~Herb~icons/herb`K~1~1~def~Ring~icons/ring'
function Out-Again([string]$rest, [string]$time) {
    Put 'Aynara' @('GlobalBank_Char = "' + $head + $time + $rest.Replace('TIME', $time) + '"') $time
    return Turn 'Aynara'
}
Same (Out-Again $rest '2026-12-01 10:00') '* Added Aynara (level 80 Mage): 5,000 gold, 2 items' 'first'
$before = [IO.File]::ReadAllText($json)
# Every snapshot has a new time, and so has the mailbox once it was open: that alone isn't a change
Same (Out-Again $rest '2026-12-01 10:30') '* Aynara saved; nothing changed.' 'only the times'
Same (Page).saved '2026-12-01 10:30' 'the page shows the new time'
Same (Out-Again $rest.Replace('Hat~icons/hat~90', 'Hat~icons/hat~80') '2026-12-01 10:31') '* Updated Aynara: equipment changed' 'equipment'
Same (Out-Again $rest.Replace('relics~40', 'relics~45') '2026-12-01 10:32') '* Updated Aynara: currencies changed, equipment changed' 'currencies, and the hat back'
Same (Out-Again $rest.Replace('relics~40', 'relics~45').Replace('Mage~80', 'Mage~81') '2026-12-01 10:33') '* Updated Aynara: classes changed' 'classes'
Same (Out-Again $rest.Replace('relics~40', 'relics~45').Replace('Mage~80', 'Mage~81').Replace('P~2', 'P~3') '2026-12-01 10:34') '* Updated Aynara: mailbox changed' 'mailbox'
Same (Out-Again $rest.Replace('B~1~', 'B~2~') '2026-12-01 10:35') '* Updated Aynara: classes changed, currencies changed, items moved or swapped, mailbox changed' 'several'
Same (Out-Again $rest.Replace('B~1~', 'B~2~').Replace('S~Aynara', 'S~Aynara`L~steam') '2026-12-01 10:36') '* Updated Aynara: details changed' 'anything else'
# Letters of another size, or ones a comparison by language leaves out, are a change too
Same (Out-Again $rest.Replace('B~1~', 'B~2~').Replace('S~Aynara', 'S~Aynara`L~steam').Replace('icons/herb', 'Icons/Herb') '2026-12-01 10:37') '* Updated Aynara: items moved or swapped' 'capitals'
Same (Page).bag[0].icon 'Icons/Herb' 'and on the page'
Same (Out-Again $rest.Replace('B~1~', 'B~2~').Replace('S~Aynara', 'S~Aynara`L~steam').Replace('icons/herb', 'Icons/Her' + [char]0xAD + 'b') '2026-12-01 10:38') '* Updated Aynara: items moved or swapped' 'a letter without width'
$head = 'GB1~Aynara~Mage~81~5100~60~100~1~'
Same (Out-Again $rest '2026-12-01 10:39') '* Updated Aynara: level 80 -> 81, gold 5,000 -> 5,100 (+100)' 'level and gold'
''')

    def test_the_same_name_on_two_servers_says_one_line(self):
        self.run_ps(r'''
$other = 'GlobalBank_Others = "GB1~Same~Mage~60~222~0~0~0~2026-01-01 10:00`S~Kadmos"'
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 10:00`S~Aynara"', $other) '2026-12-01 10:00'
[void](Turn 'Same')
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 11:00`S~Aynara"', $other) '2026-12-01 11:00'
Same (Turn 'Same') '* Same saved; nothing changed.' 'one line, not one for each server'
Same (((Page) | ForEach-Object { $_.server + ' ' + $_.saved }) -join ', ') 'Aynara 2026-12-01 11:00, Kadmos 2026-01-01 10:00' 'sorted by server after the name'
''')

    def test_the_page_gets_new_tooltips_and_mail_of_an_unchanged_snapshot(self):
        # A game that doesn't know the time yet saves the same snapshot again, with a tooltip more
        self.run_ps(r'''
$char = 'GlobalBank_Char = "GB1~Aynara~Mage~80~5000~60~100~1~`S~Aynara`B~1~5~abc~Herb~icons/herb"'
Put 'Aynara' @($char) '2026-12-01 10:00'
[void](Turn 'Aynara')
if ((Page).bag[0].tip -or (Page).mail) { throw 'Nothing was saved yet' }
Put 'Aynara' @($char, 'GlobalBank_Tips = "B1~ffffffff=A green herb"', 'GlobalBank_Mail = "I~1700000000`N~Ann~Hi~1~0~0~0~60~u"') '2026-12-01 10:00'
Same (Turn 'Aynara') 'Aynara saved; nothing changed.' 'said'
Same (Page).bag[0].tip[0][1] 'A green herb' 'tooltip'
Same (Page).mail.inbox[0].from 'Ann' 'mail'
Put 'Aynara' @($char, 'GlobalBank_Mail = "I~1700000500"') '2026-12-01 10:00'
[void](Turn 'Aynara')
if ((Page).bag[0].tip) { throw 'The tooltip is gone from the save file' }
Same (Page).mail.inbox.Count 0 'the emptied mailbox'
# Capitals only, and still no time in it
$char = $char.Replace('icons/herb', 'Icons/Herb')
Put 'Aynara' @($char) '2026-12-01 10:00'
Same (Turn 'Aynara') '* Updated Aynara: items moved or swapped' 'capitals'
Same (Page).bag[0].icon 'Icons/Herb' 'capitals on the page'
# The file's own time is all that says when it was saved
Put 'Aynara' @($char) '2026-12-01 10:05'
Same (Turn 'Aynara') '* Aynara saved; nothing changed.' 'only later'
Same (Page).saved '2026-12-01 10:05' 'later'
# Nothing new at all: the file isn't even written again
[IO.File]::SetLastWriteTimeUtc($json, [DateTime]::UtcNow.AddDays(-1)); $stamp = [IO.File]::GetLastWriteTimeUtc($json)
[void](Turn 'Aynara')
if ([IO.File]::GetLastWriteTimeUtc($json) -ne $stamp) { throw 'Written again without a change' }
''')

    def test_what_is_kept_gives_the_same_file_as_starting_over(self):
        self.run_ps(r'''
$random = New-Object Random 7
$names = 'Aynara', 'Łukasz', 'Şebnem', 'Zoé', 'Ann'
$state = @{}; foreach ($name in $names) { $state[$name] = @{ gold = 5; item = 'Herb'; tip = 'one'; mail = 'Hi'; note = ''; other = $false } }
foreach ($round in 1..25) {
    $minute = '2026-12-01 10:{0:00}' -f [Math]::Floor($round / 4)
    $who = $names[$random.Next($names.Count)]; $its = $state[$who]
    switch ($random.Next(7)) { 0 { $its.gold++ } 1 { $its.item = "Herb $round" } 2 { $its.tip = "tip ""$round" -replace '"', "'" } 3 { $its.mail = "Hi $round" } 4 { $its.note = "note $round" } 5 { $its.other = $who -ne 'Ann' -and -not $its.other } }
    foreach ($name in $(if ($round -eq 1) { $names } else { @($who) })) {
        $its = $state[$name]
        Put $name @(('GlobalBank_Char = "GB1~{0}~Mage~100~{1}~60~100~1~{2}`S~Aynara`B~1~5~abc~{3}~icons/herb"' -f $name, $its.gold, $minute, $its.item)
            $(if ($its.other) { 'GlobalBank_Others = "GB1~{0}~Mage~100~7~60~100~1~2026-01-01 10:00`S~Kadmos"' -f $name })
            ('GlobalBank_Tips = "B1~ffffffff={0}"' -f $its.tip), ('GlobalBank_Mail = "I~1700000000`N~Ann~{0}~1~0~0~0~60~u"' -f $its.mail)
            $(if ($its.note) { 'GlobalBank_Notes = "{0}~{1}~{2}"' -f $name, $round, $its.note })) $minute
    }
    if ($round -eq 12) {
        [IO.File]::WriteAllText((Join-Path $data 'DailyRewards.json'), '{"schemaVersion":1,"records":[{"name":"Zoé","server":"Aynara (PvE)","day":3,"collectedAt":"2026-12-01T10:00:00Z"}]}')
        [IO.File]::WriteAllText((Join-Path $data 'CharacterLinks.json'), '{"schemaVersion":1,"characters":[{"name":"Ann","accountId":"a1"}]}')
        $script:JsonDue = $true
    }
    [void](Turn $who)
    Export-GBJson $script:Chars (Join-Path $data 'fresh.json') 'x'
    $kept = [IO.File]::ReadAllText($json); $fresh = [IO.File]::ReadAllText((Join-Path $data 'fresh.json'))
    Same $kept.Substring($kept.IndexOf(',"characters"')) $fresh.Substring($fresh.IndexOf(',"characters"')) "round $round"
}
$page = Page
Same (@($page | Where-Object { $_.dailyLogin } | ForEach-Object { $_.name + $_.dailyLogin.day }) -join ',') $(if ($state['Zoé'].other) { 'Zoé3' } else { 'Zoé3' }) 'reward'
''')

    def test_removed_characters_stay_away(self):
        self.run_ps(r'''
$zoe = 'GlobalBank_Char = "GB1~Zoé~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara"'
Put 'Zoé' @($zoe) '2026-12-01 10:00'
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara"') '2026-12-01 10:00'
[void](Turn)
Same ((Page).name -join ',') 'Ann,Zoé' 'both'
# Remove entry, pressed on Ann: the name has a letter outside English
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~60~5~0~0~0~2026-12-01 11:00`S~Aynara"', 'GlobalBank_Removed = "Zoé~2026-12-01 10:00"') '2026-12-01 11:00'
Same (Turn 'Ann') '* Ann saved; nothing changed. | * Removed Zoé (removed in game)' 'gone'
Same (Turn 'Ann') 'Ann saved; nothing changed.' 'and stays away'
# ... until Zoé logs in again
Put 'Zoé' @('GlobalBank_Char = "GB1~Zoé~Mage~60~6~0~0~0~2026-12-01 12:00`S~Aynara"') '2026-12-01 12:00'
Same (Turn 'Zoé') '* Added Zoé (level 60 Mage): 6 gold, 0 items' 'back'
''')

    def test_a_removed_copy_without_a_date_does_not_come_back_by_itself(self):
        self.run_ps(r'''
# The snapshot of the other server is from before Global Bank wrote times into them
$other = 'GlobalBank_Others = "GB1~Same~Mage~60~222~0~0~0`S~Kadmos"'
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 10:00`S~Aynara"', $other) '2026-12-01 10:00'
[void](Turn 'Same')
Same (((Page).server) -join ',') 'Aynara,Kadmos' 'both'
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~60~5~0~0~0~2026-12-01 11:00`S~Aynara"', 'GlobalBank_Removed = "Same (Kadmos)~2026-12-01 10:00"') '2026-12-01 11:00'
[void](Turn 'Ann')
Same (((Page) | ForEach-Object { $_.name + ' ' + $_.server }) -join ',') 'Ann Aynara,Same Aynara' 'removed'
# The same file is written again and again, each time later
foreach ($hour in 12, 13) {
    Put 'Same' @(('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 {0}:00`S~Aynara"' -f $hour), $other) "2026-12-01 ${hour}:00"
    [void](Turn 'Same')
    Same (((Page) | ForEach-Object { $_.name + ' ' + $_.server }) -join ',') 'Ann Aynara,Same Aynara' "still removed at $hour"
}
# Played there again: it's back, and stays when the other server is next
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~333~0~0~0~2026-12-01 14:00`S~Kadmos"') '2026-12-01 14:00'
[void](Turn 'Same')
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 15:00`S~Aynara"', 'GlobalBank_Others = "GB1~Same~Mage~60~333~0~0~0~2026-12-01 14:00`S~Kadmos"') '2026-12-01 15:00'
[void](Turn 'Same')
Same (((Page) | ForEach-Object { $_.server + $_.gold }) -join ',') 'Aynara5,Aynara111,Kadmos333' 'back'
# The same, had the game not known the time: known in the database, so it isn't the one that was removed
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~444~0~0~0`S~Kadmos"') '2026-12-01 16:00'
[void](Turn 'Same')
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~60~111~0~0~0~2026-12-01 17:00`S~Aynara"', 'GlobalBank_Others = "GB1~Same~Mage~60~444~0~0~0~`S~Kadmos"') '2026-12-01 17:00'
[void](Turn 'Same')
Same (((Page) | ForEach-Object { $_.server + $_.gold }) -join ',') 'Aynara5,Aynara111,Kadmos444' 'still there'
''')

    def test_tooltips_survive_a_busy_save_whatever_the_name(self):
        self.run_ps(r'''
foreach ($name in 'Zoé', 'Łukasz') { Put $name @(('GlobalBank_Char = "GB1~{0}~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara`B~1~1~a~Herb~i"' -f $name), 'GlobalBank_Tips = "B1~ffffffff=A green herb"') '2026-12-01 10:00' }
[void](Turn)
Same (((Page) | ForEach-Object { $_.bag[0].tip[0][1] }) -join ',') 'A green herb,A green herb' 'both'
# Neither file can be read now; one with a letter Latin-1 has, written the way Global Bank before 1.6.16 did
$old = $script:latin1.GetString([IO.File]::ReadAllBytes($tipsFile)).Replace($script:latin1.GetString([Text.Encoding]::UTF8.GetBytes('Zoé')), 'Zo' + [char]0xE9)
[IO.File]::WriteAllBytes($tipsFile, $script:latin1.GetBytes($old))
foreach ($name in 'Zoé', 'Łukasz') { [IO.File]::Delete((Join-Path (Join-Path $SaveFolder $name) 'SaveVariables.lua')) }
$script:JsonKept.Clear(); $script:JsonDue = $true
[void](Turn)
Same (((Page) | ForEach-Object { $_.name + $_.bag[0].tip[0][1] }) -join ',') 'ŁukaszA green herb,ZoéA green herb' 'kept'
''')

    def test_excluded_characters_are_left_out_wherever_they_turn_up(self):
        self.run_ps(r'''
$script:Excluded = @{ 'Zoé' = $true }
Put 'Zoé' @('GlobalBank_Char = "GB1~Zoé~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara"') '2026-12-01 10:00'
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara"', 'GlobalBank_Others = "GB1~Zoé~Mage~60~7~0~0~0~2026-12-01 10:00`S~Kadmos"', 'GlobalBank_Notes = "Zoé~3~secret`Ann~1~mine"') '2026-12-01 10:00'
[void](Turn)
Same ((Page).name -join ',') 'Ann' 'page'
$text = [IO.File]::ReadAllText($out)
if ($text.Contains('Zoé') -or $text.Contains('secret') -or -not $text.Contains('mine')) { throw 'Excluded data in the database' }
# Excluded later: Load-Model leaves it out, too
$script:Excluded = @{}
[void](Turn)
if (-not [IO.File]::ReadAllText($out).Contains('Zoé')) { throw 'Allowed again' }
$script:Excluded = @{ 'ZOÉ' = $true }
Load-Model
Same (($script:Chars | ForEach-Object Key) -join ',') 'Ann (Aynara)' 'loaded'
''')

    def test_only_a_save_with_auctions_is_looked_through_for_them(self):
        self.run_ps(r'''
$script:GBSkipCacheImport = $false
$char = { param($name) "GlobalBank_Char = ""GB1~$name~Mage~60~5~0~0~0~2026-12-01 10:00``S~Aynara""" }
foreach ($name in 'Ann', 'Ben') { Put $name @(& $char $name) '2026-12-01 10:00' }
Same (Turn).Split('|')[0].Trim() 'auctions only looked at' 'none with auctions: ended ones still go'
Put 'Ben' @((& $char 'Ben'), 'AAH_BroadOutbox = "AAHB1:e30="') '2026-12-01 10:00'
Same ((Turn).Split('|')[0].Trim()) 'auctions Ben' 'one'
$Watch = $true
Put 'Ben' @(& $char 'Ben') '2026-12-01 10:00'
Same (Turn) '' 'the helper window has a worker for that'
$Watch = $false; $script:GBSkipCacheImport = $true
Same (Turn) '' 'a note or an erase leaves the auctions alone'
''')

    def test_a_page_file_that_cannot_be_written_is_tried_again(self):
        self.run_ps(r'''
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~60~5~0~0~0~2026-12-01 10:00`S~Aynara"') '2026-12-01 10:00'
[void][IO.Directory]::CreateDirectory("$json.tmp")
Same ((Turn 'Ann') -replace [regex]::Escape($json), 'IT') "Couldn't write IT; see GlobalBankHelper-errors.log. | * Added Ann (level 60 Mage): 5 gold, 0 items" 'said'
if (-not $script:JsonDue) { throw 'Not due' }
Same (Turn 'Ann') 'Ann saved; nothing changed.' 'said once'
[IO.Directory]::Delete("$json.tmp")
Same (Turn 'Ann') 'Ann saved; nothing changed.' 'written without a change'
Same (Page).gold 5 'there'
if ($script:JsonDue) { throw 'Still due' }
# The same when only the rewards are new
[void][IO.Directory]::CreateDirectory("$json.tmp")
if ((Write-Json) -or -not $script:JsonDue) { throw 'Forgotten' }
''')

    def test_the_logs_stay_small_and_readable(self):
        data = self.run_ps(r'''
$errorLog = Join-Path $data 'big.log'
[IO.File]::WriteAllText($errorLog, ("old line`r`n" * 120000) + "newest line`r`n")
try { throw 'something new' } catch { Write-HelperError $_ 'Test' }
$text = [IO.File]::ReadAllText($errorLog)
if ($text.Length -gt 700000 -or $text.Length -lt 500000) { throw "Not halved: $($text.Length)" }
if (-not $text.StartsWith('old line') -or -not $text.Contains('newest line') -or -not $text.Contains('something new')) { throw 'Wrong half' }
# The helper's log: 200 lines, in UTF-8, also when an older helper wrote it in the PC's code page
[IO.File]::WriteAllBytes($log, [byte[]](@(0x4d, 0xfc, 0x6c, 0x6c, 0x65, 0x72, 13, 10) * 198))
Add-LogLines @('Łukasz one', 'two')
Same ([IO.File]::ReadAllLines($log)).Count 200 'full'
Add-LogLines @('three')
Write-Log 'four'
Add-LogLines @()
$lines = [IO.File]::ReadAllLines($log)
Same $lines.Count 200 'still full'
Same (($lines | Select-Object -Last 4 | ForEach-Object { $_.Substring(21) }) -join ',') 'Łukasz one,two,three,four' 'newest last'
''')
        self.assertIn('Łukasz one', (data / 'GlobalBankHelper.log').read_text(encoding='utf-8'))

    def test_a_long_update_keeps_the_beat(self):
        self.run_ps(r'''
foreach ($n in 1..12) { Put "Char$n" @("GlobalBank_Char = ""GB1~Char$n~Mage~60~5~0~0~0~2026-12-01 10:00``S~Aynara""") '2026-12-01 10:00' }
$script:beats = 0
function Write-Beat { $script:beats++ }
[void](Turn)
Same $script:beats 0 'a one-off update has no beat'
$Watch = $true; $script:JsonDue = $true
[void](Turn)
Same $script:beats 1 'one for the whole short update'
[void](Turn)
Same $script:beats 1 'not again within ten seconds'
$script:NextWorkBeat = [DateTime]::UtcNow.AddSeconds(-1)
Load-Model
Same $script:beats 2 'loading counts as work'
''')

    def test_rewards_go_by_server_when_the_shop_knows_it(self):
        data = self.run_ps(r'''
$chars = foreach ($one in @(@('Same', 'Aynara', 100), @('Same', 'Kadmos', 100), @('Ann', 'Aynara', 100), @('Ben', '', 100), @('Low', 'Aynara', 60), @('Two', 'Aynara', 100), @('Off', 'Aynara', 100))) {
    ConvertFrom-GBSnapshot "GB1~$($one[0])~Mage~$($one[2])~5~0~0~0~x$(if ($one[1]) { '`S~' + $one[1] })" 'when'
}
$records = foreach ($one in @(@('Same', 'Kadmos (PvE)', 2), @('ann', 'aynara', 3), @('Ben', 'Laoch', 4), @('Low', 'Aynara', 5), @('Two', 'Aynara (PvE)', 6), @('Two', 'Aynara', 7), @('Off', 'Kadmos (PvE)', 8))) {
    @{ name = $one[0]; server = $one[1]; day = $one[2]; collectedAt = '2026-12-01T10:00:00Z' }
}
[IO.File]::WriteAllText((Join-Path $data 'DailyRewards.json'), (ConvertTo-Json @{ schemaVersion = 1; records = $records } -Depth 4))
Export-GBJson $chars $json 'now'
''')
        characters = json.loads((data / 'GlobalBank.json').read_text(encoding='utf-8'))['characters']
        days = [(c['name'], c['server'], (c['dailyLogin'] or {}).get('day')) for c in characters]
        self.assertEqual(days, [
            ('Same', 'Aynara', None),    # two of that name, and the reward is the other one's
            ('Same', 'Kadmos', 2),       # "Kadmos (PvE)" in the shop is the game's "Kadmos"
            ('Ann', 'Aynara', 3),
            ('Ben', '', 4),              # no server known here, and nobody else has the name
            ('Low', 'Aynara', None),     # no daily rewards below level 100
            ('Two', 'Aynara', None),     # two records for one character: neither is certain
            ('Off', 'Aynara', 8),        # moved to another server since; still the only one of that name
        ])

    def test_notes_and_the_daily_command_tell_two_with_one_name_apart(self):
        self.run_ps(r'''
$rewards = Join-Path $data 'DailyRewards.json'; $script:GBLive = $true; $script:StartedAt = Get-Date
function Get-LastDailyReset { return [DateTimeOffset]::Parse('2026-12-02T00:00:00+01:00') }
function Answer([string]$line) { return (ConvertTo-GBPlainText (Invoke-GBCommandLine $line).records) -replace '\s+', ' ' }
Put 'Same' @('GlobalBank_Char = "GB1~Same~Mage~100~111~0~0~0~2026-12-01 10:00`S~Aynara (PvE)"',
    'GlobalBank_Others = "GB1~Same~Mage~100~222~0~0~0~2026-01-01 10:00`S~Kadmos"') '2026-12-01 10:00'
Put 'Ann' @('GlobalBank_Char = "GB1~Ann~Mage~100~5~0~0~0~2026-12-01 10:00`S~Aynara (PvE)"') '2026-12-01 10:00'
[void](Turn 'Same', 'Ann')
# A server with brackets of its own is still the server, not the start of the note
Same (Answer 'note Same (Aynara (PvE)) bank (gold) twink') 'Note updated for Same (Aynara (PvE)).' 'the first'
Same (Answer 'note Same (Kadmos) old') 'Note updated for Same (Kadmos).' 'the second'
Same (Answer 'note Ann (Aynara (PvE)) (away)') 'Note updated for Ann.' 'one name only'
Same ((Page | ForEach-Object { "$($_.name) $($_.server)=$($_.note)" }) -join ', ') 'Ann Aynara (PvE)=(away), Same Aynara (PvE)=bank (gold) twink, Same Kadmos=old' 'each its own'
Same (Answer 'note Same (Aynara (PvE))') 'Note cleared for Same (Aynara (PvE)).' 'cleared'
# The page leaves out what kind of server it is
Same (Answer 'note Same (aynara) from the page') 'Note updated for Same (Aynara (PvE)).' 'the first, by the page''s name for it'
Same (Answer 'note Same (Kadmos (PvE)) old one') 'Note updated for Same (Kadmos).' 'the second, with more than it was saved with'
if ((Answer 'show Same (Aynara)') -notmatch '111') { throw 'show takes the page''s name for it too' }
# Brackets that hold no server start the note's text. With a server the character isn't on, it's a mistake
Same (Answer 'note Ann (mats) for sale') 'Note updated for Ann.' 'a note that starts with a bracket'
Same (Answer 'note Ann (Kadmos) moved') 'No character called Ann (Kadmos). Type list to see them all.' 'not on that server'
Same ((Page | ForEach-Object { "$($_.name) $($_.server)=$($_.note)" }) -join ', ') 'Ann Aynara (PvE)=(mats) for sale, Same Aynara (PvE)=from the page, Same Kadmos=old one' 'each its own again'
Same (Answer 'note Same (aynara)') 'Note cleared for Same (Aynara (PvE)).' 'cleared again'
if ((Answer 'note Same what') -notmatch '^Several characters are called Same') { throw 'Which one was not asked' }
if ((Answer 'daily') -notmatch 'Same \(Aynara \(PvE\)\) Unknown \(no unambiguous') { throw 'No reward file yet' }
$record = '{"name":"Same","server":"Aynara","day":4,"collectedAt":"2026-12-01T23:30:00Z"},{"name":"Same","server":"Kadmos (PvE)","day":4,"collectedAt":"2026-12-01T22:30:00Z"}'
[IO.File]::WriteAllText($rewards, '{"schemaVersion":1,"records":[' + $record + ']}')
$daily = Answer 'daily'
foreach ($wanted in 'Ann Unknown \(no unambiguous', 'Same \(Aynara \(PvE\)\) Collected \(', 'Same \(Kadmos\) None recorded since the reset \(last ') { if ($daily -notmatch $wanted) { throw "$wanted in $daily" } }
[IO.File]::WriteAllText($rewards, '{')
if ((Answer 'daily') -notmatch 'Ann Unknown \(couldn.t read') { throw 'A broken reward file is said' }
''')

    def test_a_letter_cut_in_half_spoils_only_its_own_part(self):
        data = self.run_ps(r'''
$latin = [Text.Encoding]::GetEncoding(28591)
function Raw([string]$text) { return $latin.GetString([Text.Encoding]::UTF8.GetBytes($text)) }
$cut = (Raw 'Größe').Substring(0, 5)
$snapshot = (Raw 'GB1~Zoé~Mage~80~5~60~100~1~x`S~Aynara`B~1~1~a~Schön~i/ü') + '`B~2~1~b~' + $cut + '~i' + (Raw '`B~3~1~c~Ring~i~0~90~100~12~9~2~Stärke 1;') + $cut + (Raw ';Zähigkeit 2~~ff00ff00')
$c = ConvertFrom-GBSnapshot $snapshot 'when'
$tips = @{}; $tips[$c.Key] = (Raw 'B1~ffffffff=Schön') + '^ffffffff=' + $cut + (Raw '`B3~ffffffff=Zähigkeit')
Write-GBTips $tips $tipsFile
$mails = @{}; $mails[$c.Key] = (Raw 'I~1700000000`N~Zoé~') + $cut + '~1~0~0~0~60~ur' + (Raw '`N~Bär~"x"\~2~0~0~0~70~`N~a~b~0~0~0~0~1~r`N~a~b~0~0~0~0~1~u') + (Raw '`O~1700000001~Zoé~Hallo~7~0~0~Schönes Ding')
Write-GBTips $mails $mailFile
Export-GBJson @($c) $json 'now'
''')
        c = json.loads((data / 'GlobalBank.json').read_text(encoding='utf-8'))['characters'][0]
        cut = 'Größe'.encode('utf-8').decode('latin-1')[:5]
        self.assertEqual(c['name'], 'Zoé')
        self.assertEqual([i['name'] for i in c['bag']], ['Schön', cut, 'Ring'])
        self.assertEqual(c['bag'][0]['icon'], 'i/ü')
        self.assertEqual(c['bag'][2]['gear'], dict(dura=90, maxDura=100, plus=12, tier=9, freeSlots=2, stats=['Stärke 1', cut, 'Zähigkeit 2'], runes=[], color='ff00ff00'))
        self.assertEqual(c['bag'][0]['tip'], [['ffffffff', 'Schön'], ['ffffffff', cut]])
        self.assertEqual(c['bag'][2]['tip'], [['ffffffff', 'Zähigkeit']])
        self.assertEqual([(m['from'], m['subject'], m['gold'], m['unread'], m['returned']) for m in c['mail']['inbox']],
                         [('Zoé', cut, 1, True, True), ('Bär', '"x"\\', 2, False, False), ('a', 'b', 0, False, True), ('a', 'b', 0, True, False)])
        self.assertEqual(c['mail']['sent'], [dict(at=1700000001, to='Zoé', subject='Hallo', gold=7, diamonds=0, cod=0, items='Schönes Ding')])


if __name__ == '__main__':
    unittest.main()
