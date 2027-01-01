"""Characters in a server transfer: left out while they wait for it, and never there twice once they have moved.

Runs the helper's own functions in PowerShell on made-up save files; nothing outside a temporary folder is written.
"""
import unittest

import test_globalbank_helper_updates as updates

MORE = r'''
$transfersFile = Join-Path $data 'Transfers.json'
$script:Marks = @{ away = @{}; moved = @{}; late = @{} }; $script:Gone = @{}; $script:WrittenMarks = $null
$script:GBLive = $true; $script:StartedAt = Get-Date
# Local times, as the file's own; what Chrome and the game write down are seconds since 1970
function At([string]$time) { return ([DateTimeOffset]([DateTime]::ParseExact($time, 'yyyy-MM-dd HH:mm', [Globalization.CultureInfo]::InvariantCulture))).ToUnixTimeSeconds() }
function Snap([string]$name, [string]$server, [string]$gold, [string]$rest = '') { return 'GB1~' + $name + '~Mage~90~' + $gold + '~60~100~1~`S~' + $server + $rest }
function Save([string]$name, [string]$server, [string]$gold, [string]$time, [string]$rest = '', [string[]]$more = @()) {
    Put $name (@('GlobalBank_Char = "' + (Snap $name $server $gold $rest) + '"') + $more) $time
}
# What the extension sends, as its local host writes it down: each transfer as a table
function Chrome($transfers, [string]$id = '') {
    $list = @(foreach ($t in $transfers) {
        $all = @{ name = ''; from = ''; to = ''; state = 'planned'; at = 0; due = 0; back = 0; ended = 0; done = 0; renamed = ''; not = @() }
        foreach ($key in $t.Keys) { $all[$key] = $t[$key] }
        $all })
    if (-not $id) { $id = 'aaaaaaaa' }
    Save-GBTransferList $transfersFile $id 'x' $list
}
function Later([string]$who, [int]$seconds) { $file = Get-Item (Join-Path $SaveFolder "$who/SaveVariables.lua"); $file.LastWriteTime = $file.LastWriteTime.AddSeconds($seconds) }
function Line([string]$kind) { return [string](Read-GBDatabaseHead $out)[$kind] }
function Everyone { return (@((Read-GBDatabaseEntries $out).Keys | Sort-Object) -join ', ') }
function OnPage { return (@(Page | ForEach-Object { "$($_.name) ($($_.server))" } | Sort-Object) -join ', ') }
function Tell([string]$command) {
    $envelope = Invoke-GBCommandLine $command '' 'native'
    return ConvertTo-GBPlainText $envelope.records
}
'''


@unittest.skipUnless(updates.SHELL, 'PowerShell required')
class HelperMoveTests(updates.HelperUpdateTests):
    def run_ps(self, body):
        return super().run_ps(MORE + body)

    # The other file's own tests run there
    for name in [name for name in dir(updates.HelperUpdateTests) if name.startswith('test_')]:
        locals()[name] = None
    del name

    def test_one_that_waits_is_left_out_of_the_lists_until_its_transfer_is_off(self):
        self.run_ps(r'''
Save 'Zuzu' 'Gaia' 700 '2026-12-28 10:00' '`B~1~5~abc~Herb~icons/herb'
Save 'Ann' 'Gaia' 50 '2026-12-28 10:00' '`B~1~2~abc~Herb~icons/herb'
[void](Turn)
Same (Line 'away') '' 'nothing planned'
$later = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + 86400
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; at = (At '2026-12-29 10:00'); due = $later; back = $later + 10800 })
Same (Turn) '* In transfer to Kadmos, so left out of the lists until the first login there: Zuzu (Gaia).' 'said'
Same (Line 'away') "Zuzu (Gaia)~Kadmos~$later" 'for the game'
Same (Everyone) 'Ann (Gaia), Zuzu (Gaia)' 'it stays in the database: its window shows it on that character, and it may come back'
Same (OnPage) 'Ann (Gaia), Zuzu (Gaia)' 'the page has its own plates'
Same (Turn) '' 'said once'
$list = Tell 'list'
if ($list -notmatch 'Ann' -or $list -match '(?m)^\s*Zuzu' -or $list -notmatch '1 character\b.*50 gold') { throw "The list: $list" }
if ($list -notmatch 'Left out: 1 character in a server transfer, until it has logged in there\. Zuzu \(Gaia\) to Kadmos\.') { throw "The list's note: $list" }
Same ((Tell 'goldtotal') -split "`n")[0].Trim() '50 gold on 1 character.' 'gold'
$search = Tell 'search herb'
if ($search -notmatch 'Herb: 2 on 1 character' -or $search -match 'Herb: 7' -or $search -notmatch 'Left out: 1 character') { throw "The search: $search" }
$show = Tell 'show Zuzu'
if ($show -notmatch 'Transfer\s+To Kadmos, in the next maintenance: left out of the lists' -or $show -notmatch 'Herb') { throw "Its own page: $show" }
$class = Tell 'search mage >= 90'
if ($class -notmatch 'Ann' -or $class -match '(?m)^\s*Zuzu' -or $class -notmatch 'Left out: 1 character') { throw "By class: $class" }
$status = Tell 'status'
if ($status -notmatch 'Characters\s+2, 1 in transfer left out' -or $status -notmatch 'Saved gold\s+50\b') { throw "The status: $status" }
# It logs in on its old server in the meantime
Save 'Zuzu' 'Gaia' 900 '2026-12-30 10:00' '`B~1~5~abc~Herb~icons/herb'
Same (Turn 'Zuzu') '* Updated Zuzu: gold 700 -> 900 (+200)' 'still followed'
Same (Line 'away') "Zuzu (Gaia)~Kadmos~$later" 'and still left out'
# Cancelled
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; state = 'cancelled'; at = (At '2026-12-29 10:00'); due = $later; back = $later + 10800 })
Same (Turn) '* No longer in transfer, so back in the lists: Zuzu (Gaia).' 'back'
Same (Line 'away') '' 'and for the game'
Same ((Tell 'goldtotal') -split "`n")[0].Trim() '950 gold on 2 characters.' 'all of them'
if ((Tell 'list') -match 'Left out') { throw 'Nobody is left out now' }
''')

    def test_one_that_did_not_move_comes_back_with_its_first_login_after_the_maintenance(self):
        self.run_ps(r'''
$due = At '2026-12-24 09:00'
$plan = @{ name = 'zuzu'; from = 'gaia (PvE)'; to = 'Kadmos (PvE)'; at = (At '2026-12-22 10:00'); due = $due; back = $due + 10800 }
Save 'Zuzu' 'Gaia' 700 '2026-12-24 11:59'
Put 'Olda' @('GlobalBank_Char = "GB1~Olda~Mage~90~5~60~100~1~"') '2026-11-01 10:00'
Chrome @($plan, @{ name = 'Olda'; from = 'Gaia'; to = 'Kadmos'; due = $due; back = $due + 10800 })
[void](Turn)
Same (Line 'away') "Olda~Kadmos~$due``Zuzu (Gaia)~Kadmos (PvE)~$due" 'its maintenance has passed, and it was last saved too soon after to say; one saved before servers were written down goes by its name'
if ((Tell 'show Zuzu') -notmatch 'Transfer\s+To Kadmos \(PvE\), and not logged in since: left out of the lists') { throw (Tell 'show Zuzu') }
Chrome @($plan)
Save 'Zuzu' 'Gaia' 700 '2026-12-24 12:01'
[void](Turn 'Zuzu')
Same (Line 'away') '' 'it still logs in there'
# One the site or a login screen says has gone, saved before that
$plan.state = 'moved'; $plan.ended = At '2026-12-24 13:00'
Chrome @($plan)
[void](Turn)
Same (Line 'away') 'Zuzu (Gaia)~Kadmos (PvE)~0' 'gone from there'
Save 'Zuzu' 'Gaia' 700 '2026-12-24 13:01'
[void](Turn 'Zuzu')
Same (Line 'away') '' 'it was there after all'
''')

    def test_the_daily_list_keeps_those_that_can_still_collect(self):
        self.run_ps(r'''
$later = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + 86400; $before = $later - 4 * 86400
foreach ($name in 'Soon', 'Late', 'Ann') { Put $name @('GlobalBank_Char = "GB1~' + $name + '~Mage~100~5~60~100~1~`S~Gaia"') '2026-11-01 10:00' }
Chrome @(@{ name = 'Soon'; from = 'Gaia'; to = 'Kadmos'; due = $later; back = $later + 10800 }, @{ name = 'Late'; from = 'Gaia'; to = 'Kadmos'; due = $before; back = $before + 10800 })
[void](Turn)
$daily = Tell 'daily'
if ($daily -notmatch 'Ann' -or $daily -notmatch 'Soon' -or $daily -match 'Late') { throw $daily }
''')

    def test_one_the_game_knew_again_is_there_once_and_stays_so(self):
        self.run_ps(r'''
Save 'Zuzu' 'Gaia' 700 '2026-12-31 08:30' '`B~1~5~abc~Herb~icons/herb' @('GlobalBank_Tips = "B1~ffffffff=A green herb"', 'GlobalBank_Notes = "Zuzu (Gaia)~3~herbs"')
Save 'Ann' 'Gaia' 50 '2026-12-28 10:00'
$plan = @{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; at = (At '2026-12-29 10:00'); due = (At '2026-12-31 09:00'); back = (At '2026-12-31 12:00') }
Chrome @($plan)
[void](Turn)
Same (Line 'away') "Zuzu (Gaia)~Kadmos~$($plan.due)" 'waiting'
# Its first login there, under another name
$came = At '2026-12-31 18:05'
Save 'Zizi' 'Kadmos' 700 '2026-12-31 18:20' "``A~$came~``F~Zuzu~Gaia~$came``B~1~5~abc~Herb~icons/herb"
Same (Turn 'Zizi') '* Added Zizi (level 90 Mage): 700 gold, 1 item | * Zuzu (Gaia) is Zizi (Kadmos) now, so its old copy is out of Global Bank. | * Note for Zizi (Kadmos): herbs' 'said'
Same (Everyone) 'Ann (Gaia), Zizi (Kadmos)' 'the database'
Same (Line 'away') '' 'nobody waits'
Same (Line 'moved') 'Zuzu (Gaia)~Zizi (Kadmos)~2026-12-31 18:05' 'written down'
Same (OnPage) 'Ann (Gaia), Zizi (Kadmos)' 'the page'
$zizi = @(Page | Where-Object { $_.name -eq 'Zizi' })[0]
Same $zizi.note 'herbs' 'its note came along'
Same "$($zizi.former[0].name) $($zizi.former[0].server) $($zizi.former[0].at) $($zizi.since) $($zizi.before)" "Zuzu Gaia $came $came False" 'who it was'
if ([IO.File]::ReadAllText($tipsFile) -match 'Zuzu') { throw 'The old copy still takes room among the tooltips' }
# The time it came is no news, who it was is
Save 'Zoe' 'Kadmos' 5 '2026-12-31 18:30' "``A~$came~n"
[void](Turn 'Zoe')
Save 'Zoe' 'Kadmos' 5 '2026-12-31 18:40' "``A~$came~"
Same (Turn 'Zoe') '* Zoe saved; nothing changed.' 'compared, and nobody'
Save 'Zoe' 'Kadmos' 5 '2026-12-31 18:50' "``A~$came~``F~Zou~Gaia~$came"
Same (Turn 'Zoe') '* Updated Zoe: moved here from another server' 'found later'
Remove-Item (Join-Path $SaveFolder 'Zoe') -Recurse
# Its old save file is still there at every update, and Chrome's record of it says so too
$plan.state = 'done'; $plan.renamed = 'Zizi'; $plan.done = At '2026-12-31 18:20'
Chrome @($plan)
[void](Turn)
Same (Turn) '' 'nothing new'
Same ((Line 'moved').Split('`')[-1]) 'Zuzu (Gaia)~Zizi (Kadmos)~2026-12-31 18:05' 'the first word on it stands'
# A note you cleared doesn't come back
Save 'Ann' 'Gaia' 50 '2026-12-31 19:00' '' @('GlobalBank_Notes = "Zizi (Kadmos)~2~"')
Same (Turn 'Ann') '* Ann saved; nothing changed. | * Note for Zizi (Kadmos) cleared' 'cleared'
Same (Turn) '' 'and stays so'
# Neither removing the new one in game nor forgetting the transfer brings the old copy back
Remove-Item $transfersFile
Save 'Ann' 'Gaia' 50 '2026-12-31 19:10' '' @('GlobalBank_Removed = "Zizi~2026-12-31 18:20"')
Same (Turn 'Ann') '* Ann saved; nothing changed. | * Removed Zizi (removed in game)' 'removed'
Same (Everyone) 'Ann (Gaia)' 'neither of them'
$script:Excluded = @{ Zizi = $true }
[void](Turn)
Same (Everyone) 'Ann (Gaia)' 'nor stopping to track it'
$script:Excluded = @{}
# A character that logs in under the old name after that is one of its own
Save 'Zuzu' 'Gaia' 3 '2027-01-02 10:00'
[void](Turn 'Zuzu')
Same (Everyone) 'Ann (Gaia), Zuzu (Gaia)' 'a new Zuzu'
''')

    def test_its_note_is_handed_on_only_where_there_is_none(self):
        self.run_ps(r'''
Save 'Zuzu' 'Gaia' 700 '2026-12-31 08:30' '' @('GlobalBank_Notes = "Zuzu~3~herbs"')
Save 'Mia' 'Gaia' 7 '2026-12-31 08:30' '' @('GlobalBank_Notes = "Mia (Gaia)~3~stones"')
[void](Turn)
$came = At '2026-12-31 18:05'
# Notes of older versions go by the name alone
Save 'Zizi' 'Kadmos' 700 '2026-12-31 18:20' "``F~Zuzu~Gaia~$came"
Save 'Mimi' 'Kadmos' 7 '2026-12-31 18:20' "``F~Mia~Gaia~$came" @('GlobalBank_Notes = "Mimi~1~alchemy"')
[void](Turn 'Zizi', 'Mimi')
Same ((Page | ForEach-Object { "$($_.name) $($_.note)" } | Sort-Object) -join ', ') 'Mimi alchemy, Zizi herbs' 'its own note stays'
''')

    def test_the_same_name_on_its_new_server(self):
        self.run_ps(r'''
Save 'Zuzu' 'Gaia' 700 '2026-12-31 08:30' '`B~1~5~abc~Herb~icons/herb'
[void](Turn)
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; at = (At '2026-12-29 10:00'); due = (At '2026-12-31 09:00'); back = (At '2026-12-31 12:00') })
[void](Turn)
# Global Bank 1.6.15 or older on it: nobody says who it was, and the old copy is in the same save file
Save 'Zuzu' 'Kadmos' 700 '2026-12-31 18:20' '`B~1~5~abc~Herb~icons/herb' @('GlobalBank_Others = "' + (Snap 'Zuzu' 'Gaia' 700 '`B~1~5~abc~Herb~icons/herb') + '"')
[void](Turn 'Zuzu')
Same (Everyone) 'Zuzu (Gaia), Zuzu (Kadmos)' 'both, until the page has looked'
Same (Line 'away') "Zuzu (Gaia)~Kadmos~$(At '2026-12-31 09:00')" 'but the old one is in no list'
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; state = 'done'; at = (At '2026-12-29 10:00'); due = (At '2026-12-31 09:00'); done = (At '2026-12-31 18:20') })
Same (Turn) '* Zuzu (Gaia) is Zuzu (Kadmos) now, so its old copy is out of Global Bank.' 'said'
Same (Everyone) 'Zuzu (Kadmos)' 'once'
Save 'Zuzu' 'Kadmos' 710 '2027-01-01 10:00' '`B~1~5~abc~Herb~icons/herb' @('GlobalBank_Others = "' + (Snap 'Zuzu' 'Gaia' 700 '`B~1~5~abc~Herb~icons/herb') + '"')
Same (Turn 'Zuzu') '* Updated Zuzu: gold 700 -> 710 (+10)' 'and its next login'
Same (Everyone) 'Zuzu (Kadmos)' 'still once'
''')

    def test_a_wrong_match_is_put_right(self):
        self.run_ps(r'''
$came = At '2026-12-31 18:05'
Save 'Zuzu' 'Gaia' 700 '2026-12-31 08:30'
Save 'Zaza' 'Gaia' 700 '2026-12-31 08:31'
Save 'Zizi' 'Kadmos' 700 '2026-12-31 18:20' "``F~Zuzu~Gaia~$came"
[void](Turn)
Same (Everyone) 'Zaza (Gaia), Zizi (Kadmos)' 'as the game took it'
# You said on the page that it isn't, and who it is
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; state = 'moved'; ended = (At '2026-12-31 13:00'); not = @('zizi') },
    @{ name = 'Zaza'; from = 'Gaia'; to = 'Kadmos'; state = 'done'; renamed = 'Zizi'; done = (At '2026-12-31 18:20') })
[void](Turn)
Same (Everyone) 'Zizi (Kadmos), Zuzu (Gaia)' 'as you said'
Same (Line 'moved') 'Zaza (Gaia)~Zizi (Kadmos)~2026-12-31 18:20' 'and only that'
Same (Line 'away') 'Zuzu (Gaia)~Kadmos~0' 'the other one has yet to log in'
# The game's own word counts more than what the page had found
Save 'Zaza' 'Gaia' 700 '2026-12-31 08:31'
Save 'Zora' 'Kadmos' 700 '2026-12-31 18:30' "``F~Zaza~Gaia~$(At '2026-12-31 18:25')"
[void](Turn 'Zora')
Same (Line 'moved') 'Zaza (Gaia)~Zora (Kadmos)~2026-12-31 18:25' 'who it says'
# Without that word, one that logs in on its old server again is its own
Remove-Item $transfersFile
Save 'Zuzu' 'Gaia' 701 '2026-12-31 18:06'
[void](Turn 'Zuzu')
Same (Everyone) 'Zizi (Kadmos), Zora (Kadmos), Zuzu (Gaia)' 'it was never gone'
''')

    def test_moves_one_after_another_and_two_that_say_the_same(self):
        self.run_ps(r'''
$first = At '2026-11-05 18:00'; $second = At '2026-12-31 18:00'
Save 'One' 'Gaia' 1 '2026-11-05 08:00'
Save 'Two' 'Kadmos' 2 '2026-12-31 08:00' "``F~One~Gaia~$first"
Save 'Three' 'Kerub' 3 '2026-12-31 19:00' "``F~Two~Kadmos~$second"
[void](Turn)
Same (Everyone) 'Three (Kerub)' 'only the last one'
Same (Line 'moved') 'One (Gaia)~Two (Kadmos)~2026-11-05 18:00`Two (Kadmos)~Three (Kerub)~2026-12-31 18:00' 'both steps'
# Two logged in at the same moment and took the same old copy for theirs: the first one keeps it
Save 'Late' 'Kerub' 9 '2026-12-31 19:00' "``F~Pip~Gaia~$($second + 60)"
Save 'Pip' 'Gaia' 9 '2026-12-31 08:00'
Save 'Soon' 'Kerub' 9 '2026-12-31 19:00' "``F~Pip~Gaia~$second"
[void](Turn)
if ((Line 'moved') -notmatch 'Pip \(Gaia\)~Soon \(Kerub\)') { throw (Line 'moved') }
# There and back again: its own old copy isn't its ghost
$third = At '2027-02-04 18:00'
Save 'One' 'Gaia' 4 '2027-02-04 19:00' "``F~Three~Kerub~$third``F~One~Gaia~$first"
[void](Turn 'One')
if ((Everyone) -notmatch 'One \(Gaia\)' -or (Everyone) -match 'Three') { throw (Everyone) }
if ((Line 'moved') -match 'One \(Gaia\)~One') { throw "Nobody is its own old self: $(Line 'moved')" }
# One that says when counts before one that can't
Save 'Pia' 'Gaia' 9 '2026-12-31 08:00'
Save 'Nix' 'Kerub' 9 '2026-12-31 19:00' '`F~Pia~Gaia~0'
Save 'Zoe' 'Kerub' 9 '2026-12-31 19:00' "``F~Pia~Gaia~$second"
[void](Turn)
if ((Line 'moved') -notmatch 'Pia \(Gaia\)~Zoe \(Kerub\)') { throw (Line 'moved') }
# A game that didn't know the time: the old copy goes as long as it is the older one of the two
Save 'Nemo' 'Gaia' 5 '2026-12-31 18:00'
Save 'Nobody' 'Kadmos' 5 '2026-12-31 18:00' '`F~Nemo~Gaia~0'
[void](Turn)
if ((Everyone) -match 'Nemo') { throw (Everyone) }
Save 'Nemo' 'Gaia' 6 '2026-12-31 18:01'
[void](Turn 'Nemo')
if ((Everyone) -notmatch 'Nemo') { throw (Everyone) }
''')

    def test_a_name_has_one_save_file_for_all_servers(self):
        self.run_ps(r'''
function Other([string]$server, [string]$gold, [string]$rest = '') { return 'GlobalBank_Others = "' + (Snap 'Ann' $server $gold $rest) + '"' }
function Undated { return (@(Page | Where-Object { $_.undated } | ForEach-Object { "$($_.name) ($($_.server))" }) -join ', ') }
$due = At '2026-12-24 09:00'
Save 'Ann' 'Gaia' 50 '2026-12-22 10:00'
Chrome @(@{ name = 'Ann'; from = 'Gaia'; to = 'Kadmos'; at = (At '2026-12-22 11:00'); due = $due; back = $due + 10800 })
[void](Turn)
Same "$(Line 'late')|$(Undated)" '|' 'its own time'
# Her namesake on another server logs in after the maintenance. What the file has of her old server is from before: the
# helper has seen that, and knows when it was
Save 'Ann' 'Kerub' 9 '2026-12-25 09:00' '' (Other 'Gaia' 50)
[void](Turn 'Ann')
Same "$(Line 'late')|$(Undated)|$(@(Page | Where-Object { $_.server -eq 'Gaia' })[0].saved)" '||2026-12-22 10:00' 'seen before'
# Or it hasn't, and who knows when that was: no login there
Save 'Ann' 'Kerub' 9 '2026-12-25 10:00' '' (Other 'Gaia' 51)
[void](Turn 'Ann')
Same "$(Line 'late')|$(Undated)" 'Ann (Gaia)|Ann (Gaia)' 'only the latest it can be'
Same (Line 'away') "Ann (Gaia)~Kadmos~$due" 'it still waits for its login on Kadmos'
# She logs in there herself with the same things, in the same minute
Save 'Ann' 'Gaia' 51 '2026-12-25 10:00' '' (Other 'Kerub' 9)
Later 'Ann' 40
[void](Turn 'Ann')
Same "$(Line 'late')|$(Undated)|$(Line 'away')" '||' 'there after all'
Save 'Ann' 'Kerub' 9 '2026-12-25 10:30' '' (Other 'Gaia' 52)
[void](Turn 'Ann')
Same "$(Line 'late')|$(Undated)" 'Ann (Gaia)|Ann (Gaia)' 'again only the latest it can be'
# The helper starts anew
$script:Marks = @{ away = @{}; moved = @{}; late = @{} }
Load-Model
[void](Write-Json)
Same "$(Undated)|$(Line 'late')" 'Ann (Gaia)|Ann (Gaia)' 'kept'
# Its first login there, under another name: the old copy goes, whatever time the file has
$came = At '2026-12-24 20:00'
Save 'Anna' 'Kadmos' 50 '2026-12-24 20:30' "``A~$came~``F~Ann~Gaia~$came"
[void](Turn 'Anna')
Same "$(Everyone)|$(Line 'late')" 'Ann (Kerub), Anna (Kadmos)|' 'gone'
Save 'Ann' 'Kerub' 10 '2026-12-28 10:00' '' (Other 'Gaia' 52)
[void](Turn 'Ann')
Same (Everyone) 'Ann (Kerub), Anna (Kadmos)' 'and stays so'
# A new character took the name on the old server since, and the one on Kerub logs in once more
$made = At '2027-01-02 09:00'
Save 'Ann' 'Kerub' 10 '2027-01-03 10:00' '' (Other 'Gaia' 1 "``A~$made~")
[void](Turn 'Ann')
Same (Everyone) 'Ann (Gaia), Ann (Kerub), Anna (Kadmos)' 'somebody new'
# One that was there before Global Bank wrote that down is the old one
Save 'Ann' 'Kerub' 10 '2027-01-04 10:00' '' (Other 'Gaia' 50 "``A~$made~o")
[void](Turn 'Ann')
Same (Everyone) 'Ann (Kerub), Anna (Kadmos)' 'the ghost'
# Somebody new under the name of one that is still on its way: nobody waits under that name
Chrome @(@{ name = 'Bea'; from = 'Gaia'; to = 'Kadmos'; at = (At '2026-12-22 11:00'); due = $due; back = $due + 10800 })
Put 'Bea' @(('GlobalBank_Char = "' + (Snap 'Bea' 'Kerub' 1) + '"'), ('GlobalBank_Others = "' + (Snap 'Bea' 'Gaia' 1) + '"')) '2027-01-03 10:00'
[void](Turn 'Bea')
Same "$(Line 'late')|$(Line 'away')" "Bea (Gaia)|Bea (Gaia)~Kadmos~$due" 'who knows when that was'
Put 'Bea' @(('GlobalBank_Char = "' + (Snap 'Bea' 'Kerub' 1) + '"'), ('GlobalBank_Others = "' + (Snap 'Bea' 'Gaia' 2 "``A~$made~") + '"')) '2027-01-03 11:00'
[void](Turn 'Bea')
Same "$(Line 'late')|$(Line 'away')" 'Bea (Gaia)|' 'first seen there after the maintenance'
''')

    def test_what_it_had_sent_can_still_wait_in_a_mailbox(self):
        self.run_ps(r'''
$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); $old = $now - 31 * 86400; $new = $now - 86400
$mail = 'GlobalBank_Mail = "I~' + $new + '`N~Ann~Hi~1~0~0~0~60~u`O~' + $old + '~Ann~old~10~0~0~~1~`O~0~Ann~when~20~0~0~~2~`O~' + $new + '~Ann~gold~5000~0~0~~3~"'
Put 'Zuzu' @(('GlobalBank_Char = "' + (Snap 'Zuzu' 'Gaia' 700) + '"'), $mail) '2026-12-31 08:30'
Put 'Mute' @(('GlobalBank_Char = "' + (Snap 'Mute' 'Gaia' 1) + '"'), $mail.Replace("O~$new", "O~$old")) '2026-12-31 08:30'
[void](Turn)
if ([IO.File]::ReadAllText($json) -match '"gone"') { throw 'Nobody has gone' }
Save 'Zizi' 'Kadmos' 700 '2026-12-31 18:20' "``F~Zuzu~Gaia~$(At '2026-12-31 18:05')"
Save 'Mimi' 'Kadmos' 1 '2026-12-31 18:20' "``F~Mute~Gaia~$(At '2026-12-31 18:05')"
[void](Turn)
$gone = @((ConvertFrom-GBJson ([IO.File]::ReadAllText($json))).gone)
Same $gone.Count 1 'only who sent something lately'
Same "$($gone[0].name) $($gone[0].server) $(@($gone[0].mail.sent).Count) $($gone[0].mail.sent[0].subject) $($gone[0].mail.sent[0].gold)" 'Zuzu Gaia 1 gold 5000' 'its mail'
if ($null -ne $gone[0].mail.inbox) { throw 'What was in its own mailbox stayed behind' }
# The helper starts anew, and writes the page's file without an update
$script:Gone = @{}; $script:Marks = @{ away = @{}; moved = @{}; late = @{} }
Load-Model
[void](Write-Json)
Same (ConvertFrom-GBJson ([IO.File]::ReadAllText($json))).gone[0].name 'Zuzu' 'after a restart'
Same $script:Marks.moved['Zuzu (Gaia)'].to 'Zizi (Kadmos)' 'and who moved'
# Somebody has its old name now: that mail is listed with this one, and not twice
Put 'Zuzu' @(('GlobalBank_Char = "' + (Snap 'Zuzu' 'Gaia' 700) + '"'), $mail) '2027-01-02 08:30'
[void](Turn 'Zuzu')
if ([IO.File]::ReadAllText($json) -match '"gone"') { throw 'Listed twice' }
''')

    def test_two_chromes_have_a_list_each(self):
        self.run_ps(r'''
$later = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + 86400
Save 'Zuzu' 'Gaia' 700 '2026-12-28 10:00'
Save 'Ann' 'Gaia' 50 '2026-12-28 10:00'
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; at = 5; due = $later; back = $later + 10800 }) 'aaaaaaaa'
Chrome @(@{ name = 'Ann'; from = 'Gaia'; to = 'Kerub'; at = 7; due = $later; back = $later + 10800 }, @{ name = 'Old'; from = 'Gaia'; to = 'Kerub'; at = 1; state = 'done'; done = 2 }) 'bbbbbbbb'
[void](Turn)
Same (Line 'away') "Ann (Gaia)~Kerub~$later``Zuzu (Gaia)~Kadmos~$later" 'both'
Same ((Read-GBTransfers $transfersFile | ForEach-Object { $_.name }) -join ' ') 'Ann Zuzu Old' 'the newest first, whoever saw it'
# Both know of one, and not the same: the one that saw it last counts
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Siochain'; at = 3; due = $later; back = $later + 10800 }) 'cccccccc'
[void](Turn)
Same (Line 'away') "Ann (Gaia)~Kerub~$later``Zuzu (Gaia)~Kadmos~$later" 'the newest'
Chrome @() 'cccccccc'
# One of them changes: the other's stays, the same to the letter
$lines = [IO.File]::ReadAllLines($transfersFile)
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; state = 'cancelled'; at = 5 }) 'aaaaaaaa'
[void](Turn)
Same (Line 'away') "Ann (Gaia)~Kerub~$later" 'the other one still waits'
Same ([IO.File]::ReadAllLines($transfersFile)[2]) $lines[1].TrimEnd(',') 'untouched'
Chrome @() 'bbbbbbbb'
[void](Turn)
Same (Line 'away') '' 'nobody'
Same @([IO.File]::ReadAllLines($transfersFile)).Count 3 'an empty list goes'
Chrome @() 'aaaaaaaa'
$none = Read-GBTransfers $transfersFile
Same $none.Count 0 'none left'
# Eight at the most: those that no longer write go first
foreach ($n in 1..9) { Chrome @(@{ name = "N$n"; from = 'Gaia'; to = 'Kerub'; at = $n }) "list000$n" }
Same ((Read-GBTransfers $transfersFile | ForEach-Object { $_.name }) -join ' ') 'N9 N8 N7 N6 N5 N4 N3 N2' 'the last eight'
''')

    def test_only_a_transfer_list_is_written(self):
        self.run_ps(r'''
$good = @{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; state = 'planned'; at = 5; due = 6; back = 7; ended = 0; done = 0; renamed = ''; not = @() }
function Refused($transfers, [string]$list = 'aaaaaaaa', [string]$stamp = 'x', [string]$what) {
    try { Save-GBTransferList $transfersFile $list $stamp $transfers } catch { if ([IO.File]::Exists($transfersFile)) { throw "written: $what" }; return }
    throw "taken: $what"
}
Refused @($good) '../other' 'x' 'another name for the list'
Refused @($good) 'aaaaaaaa' 'x","y' 'another stamp'
Refused (@($good) * 2001) 'aaaaaaaa' 'x' 'too many'
foreach ($change in @{ name = '' }, @{ name = 5 }, @{ from = $null }, @{ to = 'x' * 61 }, @{ state = 'gone' }, @{ at = 'soon' }, @{ renamed = 'x' * 61 }, @{ not = @('') }, @{ not = @('x') * 21 }) {
    $bad = $good.Clone(); foreach ($key in $change.Keys) { $bad[$key] = $change[$key] }
    Refused @($good, $bad) 'aaaaaaaa' 'x' ($change | Out-String)
}
$odd = $good.Clone(); $odd.name = 'Zu"zu\'; $odd.renamed = 'Łuk'; $odd.not = @('one', 'Zwei')
Save-GBTransferList $transfersFile 'aaaaaaaa' '1a-2b-3c' @($good, $odd)
$read = Read-GBTransfers $transfersFile
Same "$($read.Count) $($read[1].name) $($read[1].renamed) $($read[1].not -join '+') $($read[0].not.Count) $($read[0].back)" '2 Zu"zu\ Łuk one+Zwei 0 7' 'as it was sent'
''')

    def test_a_file_that_cannot_be_read_changes_nothing(self):
        self.run_ps(r'''
Save 'Zuzu' 'Gaia' 700 '2026-12-28 10:00'
Save 'Łukasz' 'Gaia' 7 '2026-12-28 10:00'
$later = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + 86400
Chrome @(@{ name = 'Zuzu'; from = 'Gaia'; to = 'Kadmos'; due = $later; back = $later + 10800 }, @{ name = 'Łukasz'; from = 'Gaia'; to = 'Kadmos'; due = $later; back = $later + 10800 },
    @{ name = 'Nobody'; from = 'Gaia'; to = 'Kadmos'; due = $later; back = $later + 10800 })
Same (Turn) ('* Added Łukasz (level 90 Mage): 7 gold, 0 items | * Added Zuzu (level 90 Mage): 700 gold, 0 items | * In transfer to Kadmos, so left out of the lists until the first login there: Łukasz (Gaia), Zuzu (Gaia).') 'letters of any language'
$was = Line 'away'
foreach ($text in '{"schemaVersion":1,"lists":[', '{"schemaVersion":2,"lists":[]}', '{}', '') {
    [IO.File]::WriteAllText($transfersFile, $text)
    Same (Turn) '' "after <$text>"
    Same (Line 'away') $was "after <$text>"
}
''')


@unittest.skipUnless(updates.SHELL, 'PowerShell required')
class LongListTests(updates.HelperUpdateTests):
    for name in [name for name in dir(updates.HelperUpdateTests) if name.startswith('test_')]:
        locals()[name] = None
    del name

    def test_names_are_told_up_to_six(self):
        self.run_ps(MORE + r'''
Same (Get-GBNameList @('b', 'a')) 'a, b' 'two'
Same (Get-GBNameList @(1..6 | ForEach-Object { "n$_" })) 'n1, n2, n3, n4, n5, n6' 'six'
Same (Get-GBNameList @(1..7 | ForEach-Object { "n$_" })) 'n1, n2, n3, n4, n5 and 2 more' 'seven'
''')


if __name__ == '__main__':
    unittest.main()
