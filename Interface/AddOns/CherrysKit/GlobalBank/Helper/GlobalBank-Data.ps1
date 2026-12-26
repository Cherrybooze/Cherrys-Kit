# Global Bank data (Cherry's Kit): reads the helper's database and answers questions about it.
# GlobalBank-Update.ps1 (the helper window) uses it for its commands. A tool of your own, such as an
# out-of-game window, can dot-source this file too, or simply read GlobalBank.json, which the helper
# rewrites in Interface\GlobalBankHelper after every change.
# Copyright (C) Cherry. GPL v2 (see LICENSE.txt in Cherry's Kit).
#
# A character is an object with Name, Class, Level, Gold, BagSlots, BankSlots, BankSeen, Saved,
# Note, Items (filled bag + bank slots), Bag and Bank. Bag and Bank hold items with Slot, Count, Id, Name,
# Icon and Where ("bag" or "bank").

# With thousands of items for each character, a [pscustomobject] for each would need sixteen times the memory of these.
class GBItem {
    [int64]$Slot; [int64]$Count; [string]$Id; [string]$Name; [string]$Icon
    [string]$Where   # bag or bank
    [bool]$Bound
    [GBGear]$Gear
    $Stats
}
class GBGear { [int64]$Dura; [int64]$MaxDura; [int64]$Plus; [int64]$Tier; [int64]$FreeSlots; $Stats; $Runes; [string]$Color }

$script:latin1 = [System.Text.Encoding]::GetEncoding(28591)
$script:utf8Strict = New-Object System.Text.UTF8Encoding($false, $true)
$script:entryPattern = [regex]'^  \{ saved = "([^"]*)", s = "(GB1~[^"]*)" \},\s*$'
$script:notesLinePattern = [regex]'^  notes = "([^"]*)",\s*$'
$script:controlLetters = [regex]'[\x00-\x1f]'
# What JSON doesn't take as it is: control characters, " and \
$script:jsonSpecial = [char[]]@(@(0..31) + 34 + 92 | ForEach-Object { [char]$_ })
$script:invariant = [System.Globalization.CultureInfo]::InvariantCulture

# Puts a finished file in another's place: whoever reads it (the game, the page) finds the old one or the new one, never none.
# Move-Item -Force deletes the old one first, so it's only for what the swap can't do, such as a read-only file.
function Move-GBFile([string]$from, [string]$to) {
    if ([System.IO.File]::Exists($to)) { try { [System.IO.File]::Replace($from, $to, [NullString]::Value); return } catch { } }
    Move-Item -LiteralPath $from -Destination $to -Force -ErrorAction Stop
}

# The save files are read byte for byte (Latin-1). Names the game wrote as UTF-8 are decoded here.
function ConvertTo-GBText([string]$raw) {
    if (-not $raw) { return "" }
    try { return $script:utf8Strict.GetString($script:latin1.GetBytes($raw)) } catch { return $raw }
}

# The same for a whole list of records: read once, whole. The separators are plain letters, so what's valid as a whole is
# valid in each part. Where a letter was cut in half (Global Bank before 1.6.16), only the part between two separators
# that has it stays as it was.
function ConvertTo-GBRecordText([string]$raw, [string]$separators) {
    try { return $script:utf8Strict.GetString($script:latin1.GetBytes($raw)) } catch { }
    return [regex]::Replace($raw, "[^$separators]+", { param($m) ConvertTo-GBText $m.Value })
}

function ConvertTo-GBNumber([string]$text) {
    $n = [int64]0
    if ([int64]::TryParse($text, [ref]$n)) { return $n }
    return [int64]0
}

function Format-GBGold($amount) {
    return ([int64]$amount).ToString("N0", $script:invariant)
}

# The fields of a snapshot's first record: GB1, name, class, level, gold, bagSlots, bankSlots, bankSeen, time.
function Get-GBHeader([string]$snapshot) {
    $end = $snapshot.IndexOf([char]'`')
    if ($end -ge 0) { $snapshot = $snapshot.Substring(0, $end) }
    return ,$snapshot.Split([char]'~')
}

# What tells a character apart: the game has one save folder per name, and names repeat between servers.
function Get-GBKey([string]$snapshot) {
    $name = ConvertTo-GBText (Get-GBHeader $snapshot)[1]
    $start = $snapshot.IndexOf('`S~', [StringComparison]::Ordinal)
    if ($start -lt 0) { return $name }
    $server = $snapshot.Substring($start + 3)
    $end = $server.IndexOf([char]'`')
    if ($end -ge 0) { $server = $server.Substring(0, $end) }
    if ($server) { return "$name ($(ConvertTo-GBText $server))" }
    return $name
}

# One snapshot string (GB1~name~class~level~gold~bagSlots~bankSlots~bankSeen~time, then
# B/K~slot~count~id~name~icon records, all joined by backticks) into a character object.
function ConvertFrom-GBSnapshot([string]$snapshot, [string]$saved) {
    if (-not $snapshot -or -not $snapshot.StartsWith("GB1~", [StringComparison]::Ordinal)) { return $null }
    $records = (ConvertTo-GBRecordText $snapshot '~`;').Split([char]'`')
    # name, class, level, gold, bagSlots, bankSlots, bankSeen, time; an old one may end earlier
    $h = $records[0].Split([char]'~') + @('', '', '', '', '', '', '')
    if (-not $h[1]) { return $null }
    $classes = New-Object 'System.Collections.Generic.List[object]'
    $currencies = New-Object 'System.Collections.Generic.List[object]'
    $server = ""
    $classToken = ""
    $roster = @()
    $steam = $false
    $bag = New-Object 'System.Collections.Generic.List[object]'
    $bank = New-Object 'System.Collections.Generic.List[object]'
    # What's worn, once a version that reads it has saved: W~count, then E~slot~count~slotName~name~icon~dura~maxDura~quality
    $equip = $null
    $number = [int64]0
    for ($i = 1; $i -lt $records.Count; $i++) {
        $f = $records[$i].Split([char]'~')
        $tag = $f[0]
        if ($tag -eq "B" -or $tag -eq "K") {
            # No function calls in here: one costs more than all the rest of an item
            if ($f.Count -lt 4) { continue }
            $item = [GBItem]::new()
            [void][int64]::TryParse($f[1], [ref]$number); $item.Slot = $number
            [void][int64]::TryParse($f[2], [ref]$number); $item.Count = $(if ($number -lt 1) { 1 } else { $number })
            $item.Id = $f[3]
            if ($f.Count -gt 4) { $item.Name = $f[4] } else { $item.Name = "" }
            if ($f.Count -gt 5) { $item.Icon = $f[5] } else { $item.Icon = "" }
            $item.Bound = $f.Count -gt 6 -and $f[6] -eq "1"
            if ($f.Count -ge 9 -and $f[7] -ceq 'ST') { $item.Stats = @(if ($f[8]) { $f[8].Split([char]';') }) }
            if ($f.Count -ge 15) {
                $gear = [GBGear]::new()
                [void][int64]::TryParse($f[7], [ref]$number); $gear.Dura = $number
                [void][int64]::TryParse($f[8], [ref]$number); $gear.MaxDura = $number
                [void][int64]::TryParse($f[9], [ref]$number); $gear.Plus = $number
                [void][int64]::TryParse($f[10], [ref]$number); $gear.Tier = $number
                [void][int64]::TryParse($f[11], [ref]$number); $gear.FreeSlots = $number
                $gear.Stats = @(if ($f[12]) { $f[12].Split([char]';') })
                $gear.Runes = @(if ($f[13]) { $f[13].Split([char]';') })
                $gear.Color = $f[14]
                $item.Gear = $gear
            }
            if ($tag -eq "B") { $item.Where = "bag"; $bag.Add($item) } else { $item.Where = "bank"; $bank.Add($item) }
            continue
        }
        if ($tag -ceq 'W') { if ($null -eq $equip) { $equip = New-Object 'System.Collections.Generic.List[object]' }; continue }
        if ($tag -ceq 'E') {
            if ($null -ne $equip -and $f.Count -ge 9) {
                $equip.Add([pscustomobject]@{ Slot = ConvertTo-GBNumber $f[1]; Count = [Math]::Max([int64]1, (ConvertTo-GBNumber $f[2])); Where = $f[3]
                    Name = $f[4]; Icon = $f[5]; Dura = ConvertTo-GBNumber $f[6]; MaxDura = ConvertTo-GBNumber $f[7]; Quality = ConvertTo-GBNumber $f[8] })
            }
            continue
        }
        if ($f.Count -ge 3 -and $tag -eq 'C' -and $f[1] -and (ConvertTo-GBNumber $f[2]) -gt 0) {
            $classes.Add([pscustomobject]@{ Name = $f[1]; Level = ConvertTo-GBNumber $f[2] })
            continue
        }
        if ($f.Count -ge 2 -and $tag -eq 'S' -and $f[1]) { $server = $f[1]; continue }
        if ($f.Count -ge 2 -and $tag -ceq 'T' -and $f[1]) { $classToken = $f[1]; continue }
        if ($f.Count -ge 2 -and $tag -ceq 'R' -and $f[1]) { $roster = $f[1].Split([char]';'); continue }
        if ($f.Count -ge 2 -and $tag -ceq 'L' -and $f[1] -ceq 'steam') { $steam = $true; continue }
        if ($f.Count -ge 3 -and $tag -eq 'M' -and $f[1] -and (ConvertTo-GBNumber $f[2]) -gt 0) {
            $currencies.Add([pscustomobject]@{ Key = $f[1]; Amount = ConvertTo-GBNumber $f[2]; Name = $(if ($f.Count -gt 3) { $f[3] } else { "" }) })
        }
    }
    return [pscustomobject]@{
        Name      = $h[1]
        Key       = Get-GBKey $snapshot
        Label     = $h[1]
        Class     = $h[2]
        Classes   = @($classes.ToArray())
        Currencies = @($currencies.ToArray())
        Server    = $server
        ClassToken = $classToken
        Roster    = $roster
        Steam     = $steam
        Level     = ConvertTo-GBNumber $h[3]
        Gold      = ConvertTo-GBNumber $h[4]
        BagSlots  = ConvertTo-GBNumber $h[5]
        BankSlots = ConvertTo-GBNumber $h[6]
        BankSeen  = ($h[7] -eq "1")
        Saved     = $saved
        Note      = ""
        Items     = $bag.Count + $bank.Count
        Bag       = $bag
        Bank      = $bank
        Equip     = $(if ($null -ne $equip) { ,@($equip.ToArray()) } else { $null })
    }
}

# The raw entries of GlobalBankDatabase.lua: a hashtable of character key -> @{ name; folder; saved; s }.
function Read-GBDatabaseEntries([string]$path) {
    $entries = @{}
    if (-not (Test-Path -LiteralPath $path)) { return $entries }
    foreach ($line in [System.IO.File]::ReadAllLines($path, $script:latin1)) {
        $m = $script:entryPattern.Match($line)
        if (-not $m.Success) { continue }
        $s = $m.Groups[2].Value
        $key = Get-GBKey $s
        $saved = ConvertTo-GBStamp $m.Groups[1].Value
        $entries[$key] = @{ name = $key; folder = ConvertTo-GBText (Get-GBHeader $s)[1]; saved = $saved; s = $s }
    }
    return $entries
}

# When a save was made, as the database, the game and the page read it: "2026-11-04 08:12". Without a fixed culture
# a Finnish Windows writes 08.12, and a Thai one another year.
function Get-GBStamp([DateTime]$when) {
    return $when.ToString('yyyy-MM-dd HH:mm', $script:invariant)
}

# The same for a stamp written before that: 08.12 becomes 08:12, and anything else stays as it is.
function ConvertTo-GBStamp([string]$text) {
    return ($text -replace '^(\d{4}-\d\d-\d\d \d\d)\.(\d\d)$', '$1:$2')
}

# Notes records ("name~version~text" joined by backticks, as in GlobalBank_Notes) into a hashtable
# name -> @{ v = version; t = raw text }. Names starting with * are settings (the window size).
function ConvertFrom-GBNotes([string]$text) {
    $notes = @{}
    if (-not $text) { return $notes }
    foreach ($rec in $text.Split([char]'`')) {
        $f = $rec.Split([char]'~')
        $v = [int64]0
        if ($f.Count -lt 2 -or -not $f[0] -or -not [int64]::TryParse($f[1], [ref]$v)) { continue }
        $notes[$f[0]] = @{ v = $v; t = $(if ($f.Count -gt 2) { $f[2] } else { "" }) }
    }
    return $notes
}

function ConvertTo-GBNotesLine($notes) {
    $recs = @($notes.Keys | Sort-Object | ForEach-Object { "$_~$($notes[$_].v)~$($notes[$_].t)" })
    return $recs -join '`'
}

# The notes the helper last wrote into the database.
function Read-GBDatabaseNotes([string]$path) {
    if (Test-Path -LiteralPath $path) {
        foreach ($line in [System.IO.File]::ReadAllLines($path, $script:latin1)) {
            $m = $script:notesLinePattern.Match($line)
            if ($m.Success) { return ConvertFrom-GBNotes $m.Groups[1].Value }
        }
    }
    return @{}
}

# Puts each character's note (readable text) on its Note property.
function Set-GBNotes($chars, $notes) {
    $byName = @{}
    foreach ($key in $notes.Keys) { $byName[(ConvertTo-GBText $key)] = ConvertTo-GBText $notes[$key].t }
    foreach ($c in $chars) {
        $c.Note = if ($byName.ContainsKey($c.Key)) { $byName[$c.Key] } elseif ($byName.ContainsKey($c.Name)) { $byName[$c.Name] } else { "" }
    }
    # Only a name that repeats needs its server to be told apart
    $counts = @{}
    foreach ($c in $chars) { $counts[$c.Name] = 1 + [int]$counts[$c.Name] }
    foreach ($c in $chars) { $c.Label = if ($counts[$c.Name] -gt 1) { $c.Key } else { $c.Name } }
}

# Every character in the database, sorted by name, with notes.
function Read-GBDatabase([string]$path) {
    $chars = New-Object 'System.Collections.Generic.List[object]'
    $entries = Read-GBDatabaseEntries $path
    foreach ($key in $entries.Keys) {
        $c = ConvertFrom-GBSnapshot $entries[$key].s $entries[$key].saved
        if ($c) { $chars.Add($c) }
    }
    Set-GBNotes $chars (Read-GBDatabaseNotes $path)
    return ,@($chars | Sort-Object Name)
}

# Exact name (any case) first, otherwise every name that starts with the text.
function Find-GBCharacter($chars, [string]$name) {
    $exact = @($chars | Where-Object { $_.Key -ieq $name })
    if ($exact.Count) { return ,$exact }
    $exact = @($chars | Where-Object { $_.Name -ieq $name })
    if ($exact.Count) { return ,$exact }
    return ,@($chars | Where-Object { $_.Name.StartsWith($name, [System.StringComparison]::OrdinalIgnoreCase) })
}

function Get-GBGoldTotal($chars) {
    $total = [int64]0
    foreach ($c in $chars) { $total += $c.Gold }
    return $total
}

# Items whose name contains the text, each with its total and who holds it:
# @{ Id; Name; Total; Holders = @( @{ Name; Bag; Bank } ... sorted by most first ) }, sorted by name.
function Search-GBItems($chars, [string]$text) {
    $found = @{}
    foreach ($c in $chars) {
        foreach ($list in @($c.Bag, $c.Bank)) {
            foreach ($it in $list) {
                if ($it.Name.IndexOf($text, [System.StringComparison]::OrdinalIgnoreCase) -lt 0) { continue }
                $key = $it.Id
                if (-not $found.ContainsKey($key)) {
                    $found[$key] = @{ Id = $it.Id; Name = $it.Name; Total = [int64]0; Holders = @{} }
                }
                $item = $found[$key]
                $item.Total += $it.Count
                if (-not $item.Holders.ContainsKey($c.Key)) { $item.Holders[$c.Key] = @{ Name = $c.Label; Bag = [int64]0; Bank = [int64]0 } }
                if ($it.Where -eq "bag") { $item.Holders[$c.Key].Bag += $it.Count } else { $item.Holders[$c.Key].Bank += $it.Count }
            }
        }
    }
    $result = foreach ($item in $found.Values) {
        $holders = @($item.Holders.Values | Sort-Object @{ Expression = { $_.Bag + $_.Bank }; Descending = $true }, @{ Expression = { $_.Name } })
        [pscustomobject]@{ Id = $item.Id; Name = $item.Name; Total = $item.Total; Holders = $holders }
    }
    if (-not $result) { return ,@() }
    return ,@($result | Sort-Object Name)
}

# Same items added up within one list (bag or bank): @{ Name; Count } sorted by name.
function Group-GBItems($list) {
    $sum = @{}
    foreach ($it in $list) {
        if (-not $sum.ContainsKey($it.Id)) { $sum[$it.Id] = [pscustomobject]@{ Name = $it.Name; Count = [int64]0 } }
        $sum[$it.Id].Count += $it.Count
    }
    return ,@($sum.Values | Sort-Object Name)
}

# Text as it stands inside a JSON string, without the quotes around it.
function ConvertTo-GBJsonText([string]$text) {
    if ($text.IndexOfAny($script:jsonSpecial) -lt 0) { return $text }
    $text = $text.Replace('\', '\\').Replace('"', '\"')
    if (-not $script:controlLetters.IsMatch($text)) { return $text }
    return $script:controlLetters.Replace($text, { param($m) '\u{0:x4}' -f [int][char]$m.Value })
}

function ConvertTo-GBJsonString([string]$text) { return '"' + (ConvertTo-GBJsonText $text) + '"' }

# Texts as a JSON list. Joined first and looked at once: hardly any of them has a letter JSON doesn't take.
function ConvertTo-GBJsonList($texts) {
    if (-not $texts.Count) { return '[]' }
    if (($texts -join '').IndexOfAny($script:jsonSpecial) -lt 0) { return '["' + ($texts -join '","') + '"]' }
    return '[' + (@(foreach ($text in $texts) { ConvertTo-GBJsonString $text }) -join ',') + ']'
}

# Everything as JSON (UTF-8), for tools outside the game:
# { "made": "...", "characters": [ { "name", "class", "level", "gold", "bagSlots", "bankSlots",
#   "bankSeen", "saved", "note", "bag": [ { "slot", "count", "id", "name", "icon" } ], "bank": [ ... ] } ] }
# Preserve ISO timestamps across PowerShell versions, including 7.5+.
function ConvertFrom-GBJson([string]$text) {
    if ((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')) { return $text | ConvertFrom-Json -DateKind String -ErrorAction Stop }
    return $text | ConvertFrom-Json -ErrorAction Stop
}

# The game's own tooltips, one line for each character: name (UTF-8), a tab, then its records as the addon saved them.
function Read-GBTips([string]$path) {
    $tips = @{}
    if (Test-Path -LiteralPath $path) {
        foreach ($line in [System.IO.File]::ReadAllLines($path, $script:latin1)) {
            $tab = $line.IndexOf([char]9)
            if ($tab -gt 0) { $tips[(ConvertTo-GBText $line.Substring(0, $tab))] = $line.Substring($tab + 1) }
        }
    }
    return $tips
}

function Write-GBTips($tips, [string]$path) {
    $tmp = "$path.tmp"
    $writer = New-Object System.IO.StreamWriter($tmp, $false, $script:latin1)
    try {
        foreach ($name in @($tips.Keys | Sort-Object)) {
            $writer.Write($script:latin1.GetString([Text.Encoding]::UTF8.GetBytes($name)))
            $writer.Write([char]9)
            $writer.WriteLine([string]$tips[$name])
        }
    } finally { $writer.Dispose() }
    Move-GBFile $tmp $path
}

# One character's records as slot -> a JSON list of [colour, text, colour, text] lines
function ConvertTo-GBTipTable([string]$records) {
    $table = @{}
    if (-not $records) { return $table }
    # Made JSON text once, whole: that doesn't touch the separators, which then become JSON's own
    foreach ($record in (ConvertTo-GBJsonText (ConvertTo-GBRecordText $records '~`^=')).Split([char]'`')) {
        $split = $record.IndexOf([char]'~')
        if ($split -lt 1) { continue }
        $table[$record.Substring(0, $split)] = '[["' + $record.Substring($split + 1).Replace('=', '","').Replace('^', '"],["') + '"]]'
    }
    return $table
}

# One character's GlobalBank_Mail as JSON: what its mailbox held when last open, and the mail it sent, oldest first.
# {"read": time or 0, "inbox": [{"from","subject","gold","diamonds","cod","items","minutes","unread","returned"}] or null,
#  "sent": [{"at","to","subject","gold","diamonds","cod","items", and from Global Bank 1.6.14 "send","details"}]}. Times are seconds since 1970; minutes are what the
# game said was left when the mailbox was read.
function ConvertTo-GBMailJson([string]$records) {
    if (-not $records) { return 'null' }
    $read = '0'
    $inbox = $null
    $sent = New-Object 'System.Collections.Generic.List[string]'
    $n = [int64]0
    foreach ($record in (ConvertTo-GBJsonText (ConvertTo-GBRecordText $records '~`')).Split([char]'`')) {
        $f = $record.Split([char]'~')
        $kind = $f[0]
        if ($kind -ceq 'I' -and $f.Count -ge 2) {
            $read = [string](ConvertTo-GBNumber $f[1])
            $inbox = New-Object 'System.Collections.Generic.List[string]'
            continue
        }
        if ($kind -ceq 'N' -and $f.Count -ge 9 -and $null -ne $inbox) { $numbers = 3, 4, 5, 6, 7 }
        elseif ($kind -ceq 'O' -and $f.Count -ge 10) { $numbers = 1, 4, 5, 6, 8 }
        elseif ($kind -ceq 'O' -and $f.Count -ge 8) { $numbers = 1, 4, 5, 6 }
        else { continue }
        foreach ($i in $numbers) { [void][int64]::TryParse($f[$i], [ref]$n); $f[$i] = [string]$n }
        if ($kind -ceq 'N') {
            $inbox.Add('{"from":"' + $f[1] + '","subject":"' + $f[2] + '","gold":' + $f[3] + ',"diamonds":' + $f[4] + ',"cod":' + $f[5] +
                ',"items":' + $f[6] + ',"minutes":' + $f[7] +
                ',"unread":' + $(if ($f[8] -clike 'u*') { 'true' } else { 'false' }) + ',"returned":' + $(if ($f[8] -clike '*r') { 'true' } else { 'false' }) + '}')
        } else {
            $sent.Add('{"at":' + $f[1] + ',"to":"' + $f[2] + '","subject":"' + $f[3] + '","gold":' + $f[4] + ',"diamonds":' + $f[5] + ',"cod":' + $f[6] +
                ',"items":"' + $f[7] + '"' + $(if ($f.Count -ge 10) { ',"send":' + $f[8] + ',"details":"' + $f[9] + '"' } else { '' }) + '}')
        }
    }
    $box = if ($null -ne $inbox) { '[' + ($inbox -join ',') + ']' } else { 'null' }
    return '{"read":' + $read + ',"inbox":' + $box + ',"sent":[' + ($sent -join ',') + ']}'
}

# "Aynara (PvE)", as the shop writes it, and "Aynara", as the game does, are the same server.
function Get-GBServerKey([string]$server) { return ($server -replace '\s*\(.*\)\s*$', '').Trim().ToLowerInvariant() }

# The daily rewards by name, and how many characters have each name, so nobody has to search every list for each character.
function New-GBRewardLookup($records, $chars) {
    $byName = @{}
    foreach ($record in $records) {
        $name = [string]$record.name
        if (-not $byName.ContainsKey($name)) { $byName[$name] = New-Object 'System.Collections.Generic.List[object]' }
        $byName[$name].Add($record)
    }
    $count = @{}
    foreach ($c in $chars) { $count[[string]$c.Name] = 1 + [int]$count[[string]$c.Name] }
    return @{ byName = $byName; count = $count }
}

# The one reward that is certainly this character's: from its server, or the only one for a name nobody else has.
function Find-GBReward($c, $lookup) {
    $records = $lookup.byName[[string]$c.Name]
    if (-not $records) { return $null }
    if ($c.Server) {
        $server = Get-GBServerKey $c.Server
        $own = @(foreach ($record in $records) { if ((Get-GBServerKey ([string]$record.server)) -ceq $server) { $record } })
        if ($own.Count -eq 1) { return $own[0] }
        if ($own.Count) { return $null }
    }
    if ($records.Count -eq 1 -and $lookup.count[[string]$c.Name] -eq 1) { return $records[0] }
    return $null
}

# The bag, the bank or what's worn, as JSON. $tag is the letter its tooltips are saved under.
function Add-GBItemsJson($sb, $list, $tipTable, [string]$tag) {
    $special = $script:jsonSpecial
    $worn = $tag -ceq 'E'
    $next = '{"slot":'
    foreach ($it in $list) {
        $name = [string]$it.Name
        if ($name.IndexOfAny($special) -ge 0) { $name = ConvertTo-GBJsonText $name }
        $icon = [string]$it.Icon
        if ($icon.IndexOfAny($special) -ge 0) { $icon = ConvertTo-GBJsonText $icon }
        $id = [string]$(if ($worn) { $it.Where } else { $it.Id })
        if ($id.IndexOfAny($special) -ge 0) { $id = ConvertTo-GBJsonText $id }
        [void]$sb.Append($next).Append($it.Slot)
        $next = ',{"slot":'
        if ($worn) { [void]$sb.Append(',"where":"').Append($id).Append('","count":').Append($it.Count) }
        else { [void]$sb.Append(',"count":').Append($it.Count).Append(',"id":"').Append($id).Append('"') }
        [void]$sb.Append(',"name":"').Append($name).Append('","icon":"').Append($icon).Append('"')
        if ($worn) { [void]$sb.Append(',"dura":').Append($it.Dura).Append(',"maxDura":').Append($it.MaxDura).Append(',"quality":').Append($it.Quality) }
        elseif ($it.Bound) { [void]$sb.Append(',"bound":true') }
        $tip = $tipTable[$tag + $it.Slot]
        if ($tip) { [void]$sb.Append(',"tip":').Append($tip) }
        if (-not $worn) {
            if ($null -ne $it.Stats) { [void]$sb.Append(',"stats":').Append((ConvertTo-GBJsonList $it.Stats)) }
            $gear = $it.Gear
            if ($gear) {
                [void]$sb.Append(',"gear":{"dura":').Append($gear.Dura).Append(',"maxDura":').Append($gear.MaxDura).Append(',"plus":').Append($gear.Plus)
                [void]$sb.Append(',"tier":').Append($gear.Tier).Append(',"freeSlots":').Append($gear.FreeSlots)
                [void]$sb.Append(',"stats":').Append((ConvertTo-GBJsonList $gear.Stats)).Append(',"runes":').Append((ConvertTo-GBJsonList $gear.Runes))
                [void]$sb.Append(',"color":').Append((ConvertTo-GBJsonString $gear.Color)).Append('}')
            }
        }
        [void]$sb.Append('}')
    }
}

# One character as JSON. $daily and $account are JSON already; $tips and $mail are its records as the addon saved them.
function ConvertTo-GBCharacterJson($c, [string]$daily, [string]$account, [string]$tips, [string]$mail) {
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('{"name":').Append((ConvertTo-GBJsonString $c.Name))
    [void]$sb.Append(',"class":').Append((ConvertTo-GBJsonString $c.Class)).Append(',"level":').Append($c.Level)
    [void]$sb.Append(',"classes":[').Append((@(foreach ($class in $c.Classes) { '{"name":' + (ConvertTo-GBJsonString $class.Name) + ',"level":' + $class.Level + '}' }) -join ','))
    [void]$sb.Append('],"server":').Append((ConvertTo-GBJsonString $c.Server))
    [void]$sb.Append(',"classToken":').Append((ConvertTo-GBJsonString $c.ClassToken))
    [void]$sb.Append(',"roster":').Append((ConvertTo-GBJsonList $c.Roster))
    if ($c.Steam) { [void]$sb.Append(',"steam":true') }
    [void]$sb.Append(',"currencies":[').Append((@(foreach ($money in $c.Currencies) {
        '{"key":' + (ConvertTo-GBJsonString $money.Key) + ',"amount":' + $money.Amount + ',"name":' + (ConvertTo-GBJsonString $money.Name) + '}' }) -join ','))
    [void]$sb.Append('],"gold":').Append($c.Gold)
    [void]$sb.Append(',"bagSlots":').Append($c.BagSlots).Append(',"bankSlots":').Append($c.BankSlots)
    [void]$sb.Append(',"bankSeen":').Append($(if ($c.BankSeen) { 'true' } else { 'false' }))
    [void]$sb.Append(',"saved":').Append((ConvertTo-GBJsonString $c.Saved))
    [void]$sb.Append(',"note":').Append((ConvertTo-GBJsonString $c.Note))
    [void]$sb.Append(',"dailyLogin":').Append($daily).Append(',"accountId":').Append($account)
    $tipTable = ConvertTo-GBTipTable $tips
    [void]$sb.Append(',"bag":[')
    Add-GBItemsJson $sb $c.Bag $tipTable 'B'
    [void]$sb.Append('],"bank":[')
    Add-GBItemsJson $sb $c.Bank $tipTable 'K'
    # What's worn: null until a version that reads it saves this character
    if ($null -eq $c.Equip) { [void]$sb.Append('],"equip":null') }
    else {
        [void]$sb.Append('],"equip":[')
        Add-GBItemsJson $sb $c.Equip $tipTable 'E'
        [void]$sb.Append(']')
    }
    [void]$sb.Append(',"mail":').Append((ConvertTo-GBMailJson $mail)).Append('}')
    return $sb.ToString()
}

# $kept, a table the helper window holds on to, has everyone's JSON from the last time, so only who changed is made again.
# Whoever changes a character's tooltips or mail takes it out of that table.
function Export-GBJson($chars, [string]$path, [string]$made, $kept = $null) {
    $folder = Split-Path -Parent $path
    $rewardsPath = Join-Path $folder 'DailyRewards.json'
    $rewards = @()
    if (Test-Path -LiteralPath $rewardsPath) {
        $rewardData = ConvertFrom-GBJson ([System.IO.File]::ReadAllText($rewardsPath, (New-Object System.Text.UTF8Encoding($false, $true))))
        if ($rewardData.schemaVersion -ne 1 -or $null -eq $rewardData.records) { throw 'Unsupported DailyRewards.json format' }
        $rewards = @($rewardData.records)
    }
    $linksPath = Join-Path $folder 'CharacterLinks.json'
    $links = @()
    if (Test-Path -LiteralPath $linksPath) {
        $linkData = [System.IO.File]::ReadAllText($linksPath, (New-Object System.Text.UTF8Encoding($false, $true))) | ConvertFrom-Json
        if ($linkData.schemaVersion -ne 1 -or $null -eq $linkData.characters) { throw 'Unsupported CharacterLinks.json format' }
        $links = @($linkData.characters)
    }
    $lookup = New-GBRewardLookup $rewards $chars
    $linksByName = @{}
    foreach ($link in $links) { $linksByName[[string]$link.name] = @($linksByName[[string]$link.name]) + @($link) }
    # Read once a character needs them; mail is kept the same way as the tooltips
    $tips = $null
    $mail = $null
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $seen = @{}
    $tmp = "$path.tmp"
    $stream = New-Object System.IO.FileStream($tmp, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
    $write = { param([string]$text) $bytes = $utf8.GetBytes($text); $stream.Write($bytes, 0, $bytes.Length) }
    try {
        & $write ('{"made":' + (ConvertTo-GBJsonString $made) + ',"characters":[')
        $between = "`r`n"
        foreach ($c in $chars) {
            $daily = 'null'
            if ($c.Level -ge 100 -or @(foreach ($class in $c.Classes) { if ($class.Level -ge 100) { 1 } }).Count) {
                $reward = Find-GBReward $c $lookup
                if ($reward) {
                    $daily = '{"collectedAt":' + (ConvertTo-GBJsonString $reward.collectedAt) + ',"server":' + (ConvertTo-GBJsonString $reward.server) + ',"day":' + [int]$reward.day + '}'
                }
            }
            $own = @($linksByName[[string]$c.Name] | Where-Object { $_ })
            $account = if ($own.Count -eq 1 -and $lookup.count[[string]$c.Name] -eq 1) { ConvertTo-GBJsonString $own[0].accountId } else { 'null' }
            $key = [string]$c.Key
            $seen[$key] = $true
            $last = if ($null -ne $kept) { $kept[$key] } else { $null }
            if ($last -and [object]::ReferenceEquals($last.character, $c) -and [string]::Equals($last.saved, [string]$c.Saved) -and
                [string]::Equals($last.note, [string]$c.Note) -and [string]::Equals($last.daily, $daily) -and [string]::Equals($last.account, $account)) {
                $bytes = $last.bytes
            } else {
                if ($null -eq $tips) {
                    $tips = Read-GBTips (Join-Path $folder 'GlobalBankTips.txt')
                    $mail = Read-GBTips (Join-Path $folder 'GlobalBankMail.txt')
                }
                if ($script:GBWorkPulse) { & $script:GBWorkPulse }
                $name = [string]$c.Name
                $bytes = $utf8.GetBytes((ConvertTo-GBCharacterJson $c $daily $account $(if ($tips.ContainsKey($key)) { $tips[$key] } else { $tips[$name] }) $(if ($mail.ContainsKey($key)) { $mail[$key] } else { $mail[$name] })))
                if ($null -ne $kept) { $kept[$key] = @{ character = $c; saved = [string]$c.Saved; note = [string]$c.Note; daily = $daily; account = $account; bytes = $bytes } }
            }
            & $write $between
            $between = ",`r`n"
            $stream.Write($bytes, 0, $bytes.Length)
        }
        & $write "`r`n]}`r`n"
    } finally { $stream.Dispose() }
    if ($null -ne $kept) { foreach ($key in @($kept.Keys)) { if (-not $seen.ContainsKey($key)) { $kept.Remove($key) } } }
    Move-GBFile $tmp $path
}
