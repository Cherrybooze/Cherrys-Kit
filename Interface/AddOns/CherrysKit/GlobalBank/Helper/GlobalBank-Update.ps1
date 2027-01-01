# Global Bank helper (Cherry's Kit). Lives in Interface\AddOns\CherrysKit\GlobalBank\Helper.
# Collects every character's Global Bank snapshot from
#   Documents\Runes of Magic\<Name>\SaveVariables.lua   (written by the game at logout)
# into Interface\GlobalBankHelper\GlobalBankDatabase.lua, which the Global Bank addon reads in game,
# and GlobalBank.json next to it for tools outside the game.
# That folder is outside CherrysKit, so the kit never contains anyone's characters and can be shared.
# Imports game saves; acknowledged AAH transport lines are backed up and removed safely.
# No admin rights, no internet.
# Copyright (C) Cherry. GPL v2 (see LICENSE.txt in Cherry's Kit).
#
#   -Watch            the helper window ("Start Global Bank helper.bat"): updates the database a few
#                     seconds after any character logs out, says what changed, and takes commands
#                     (type help). It works only while the window is open. Only one runs at a time.
#                     While it runs it writes GlobalBankHelperBeat.lua every 30 seconds, so the
#                     addon can tell.
#   -Command "<cmd>"  run one command and exit, e.g. -Command "get goldtotal" (for other tools)
#   (no switch)       update the database once
# -ReplyFile is how the extension's local host runs a command when no helper is running: the answer goes
# to that file as JSON instead of the screen.
param([string]$SaveFolder = "", [switch]$Watch, [string]$Command = "", [ValidateSet(0, 1)][int]$Heartbeat = 1, [switch]$SkipAuctions, [switch]$Auto,
    [string]$RequestId = "", [string]$ReplyFile = "", [string]$ConfirmToken = "")

$ErrorActionPreference = "Stop"

# A clear name for Task Manager and the taskbar when this run has its own console window.
$originalTitle = $null
try { $originalTitle = [Console]::Title; [Console]::Title = "Cherrys Global Bank Helper" } catch { }

# Keep diagnostics available even when loading a dependency or starting the watcher fails.
# Never include source text or expanded command arguments: those can contain private payloads.
function Protect-HelperErrorText([string]$text, [int]$MaxLength = 240) {
    $text = $text -replace '(?i)https?://[^\s"''<>]+', '[URL redacted]'
    $text = $text -replace '(?i)(?:AAHB1:|bearer\s+)[A-Za-z0-9+/=_ .-]+', '[token redacted]'
    $text = $text -replace '(?i)(token|password|authorization|cookie|secret)\s*[:=]\s*[^\s,;]+', '$1=[redacted]'
    $text = $text -replace '[\{\[].*', '[payload redacted]'
    $text = $text -replace '[A-Za-z0-9+/=_-]{64,}', '[long value redacted]'
    $text = $text -replace '[\r\n]+', ' '
    if ($text.Length -gt $MaxLength) { $text = $text.Substring(0, $MaxLength) + '...' }
    return $text
}

function Write-HelperError($record, [string]$context, [switch]$Fatal) {
    try {
        $target = $errorLog
        if (-not $target) {
            $parent = Get-Item -LiteralPath $PSScriptRoot
            while ($parent -and $parent.Name -ine 'AddOns') { $parent = $parent.Parent }
            if (-not $parent) { return }
            $folder = Join-Path $parent.Parent.FullName 'GlobalBankHelper'
            [void][IO.Directory]::CreateDirectory($folder)
            $target = Join-Path $folder 'GlobalBankHelper-errors.log'
        }
        $kind = if ($Fatal) { 'FATAL' } else { 'ERROR' }
        $details = @((Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz') + "  $kind  $context")
        $details += 'Exception: ' + $record.Exception.GetType().FullName + ' (HResult ' + $record.Exception.HResult + ')'
        $details += 'Message: ' + (Protect-HelperErrorText $record.Exception.Message)
        $details += 'ScriptStackTrace: ' + (Protect-HelperErrorText $record.ScriptStackTrace 8000)
        $invocation = $record.InvocationInfo
        if ($invocation) {
            $details += 'InvocationInfo: ' + $invocation.ScriptName + ':' + $invocation.ScriptLineNumber + ':' + $invocation.OffsetInLine
        }
        # An error that repeats for weeks: only the newest half of the file stays
        if ([IO.File]::Exists($target) -and (New-Object IO.FileInfo($target)).Length -gt 1MB) {
            $old = [IO.File]::ReadAllText($target)
            [IO.File]::WriteAllText($target, $old.Substring($old.IndexOf("`n", [int]($old.Length / 2)) + 1), (New-Object Text.UTF8Encoding($false)))
        }
        [IO.File]::AppendAllText($target, ($details -join "`r`n") + "`r`n`r`n", (New-Object Text.UTF8Encoding($false)))
    } catch { }
}

trap {
    Write-HelperError $_ 'Unexpected helper exit' -Fatal
    try { if ($script:AAHWorker) { Stop-Job $script:AAHWorker; Remove-Job $script:AAHWorker -Force } } catch { }
    Write-Host 'Global Bank helper stopped after an unexpected error.' -ForegroundColor Red
    Write-Host 'Details: Interface\GlobalBankHelper\GlobalBankHelper-errors.log. Correct the cause, then start the helper again.' -ForegroundColor Yellow
    exit 1
}

if ($SaveFolder -eq "") {
    $SaveFolder = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "Runes of Magic"
}

# Interface is the folder that holds AddOns; the data goes to Interface\GlobalBankHelper.
$interface = $null
$dir = Get-Item -LiteralPath $PSScriptRoot
while ($dir) {
    if ($dir.Name -ieq "AddOns") { $interface = $dir.Parent.FullName; break }
    $dir = $dir.Parent
}
if (-not $interface) {
    Write-Host "This script must stay in Interface\AddOns\CherrysKit\GlobalBank\Helper inside your Runes of Magic folder."
    exit 1
}
$data = Join-Path $interface "GlobalBankHelper"
if (-not (Test-Path -LiteralPath $data)) {
    New-Item -ItemType Directory -Path $data | Out-Null
}
$out = Join-Path $data "GlobalBankDatabase.lua"
$beat = Join-Path $data "GlobalBankHelperBeat.lua"
$extensionBeat = Join-Path $data "GlobalBankExtensionBeat.txt"
$log = Join-Path $data "GlobalBankHelper.log"
$errorLog = Join-Path $data "GlobalBankHelper-errors.log"
$json = Join-Path $data "GlobalBank.json"
$tipsFile = Join-Path $data "GlobalBankTips.txt"
$mailFile = Join-Path $data "GlobalBankMail.txt"
$rewards = Join-Path $data "DailyRewards.json"
$links = Join-Path $data "CharacterLinks.json"
$excludedPath = Join-Path $data "ExcludedCharacters.json"
$transfersFile = Join-Path $data "Transfers.json"
if (-not (Test-Path -LiteralPath $links)) {
    [System.IO.File]::WriteAllText($links, '{"schemaVersion":1,"accounts":[],"characters":[]}', (New-Object System.Text.UTF8Encoding($false)))
}
# Older versions could start a hidden copy with Windows through this shortcut.
$startupFolder = [Environment]::GetFolderPath("Startup")
$oldShortcut = if ($startupFolder) { Join-Path $startupFolder "Global Bank helper.lnk" } else { $null }

$pattern = [regex]'(?m)^GlobalBank_Char = ("(?:[^"\\\r\n]|\\.)*")\s*$'
$removedPattern = [regex]'(?m)^GlobalBank_Removed = "((?:[^"\\\r\n]|\\.)*)"\s*$'
$notesPattern = [regex]'(?m)^GlobalBank_Notes = "((?:[^"\\\r\n]|\\.)*)"\s*$'
$othersPattern = [regex]'(?m)^GlobalBank_Others = "((?:[^"\\\r\n]|\\.)*)"\s*$'
$tipsPattern = [regex]'(?m)^GlobalBank_Tips = "((?:[^"\\\r\n]|\\.)*)"\s*$'
$mailPattern = [regex]'(?m)^GlobalBank_Mail = "((?:[^"\\\r\n]|\\.)*)"\s*$'

$script:Excluded = @{}
$script:Entries = @{}      # character key -> @{ name; folder; saved; s }, as in the database file
$script:ByKey = @{}        # character key -> character object
$script:Notes = @{}        # name -> @{ v; t }: notes (and the window size, "*size") as in the database
$script:Chars = @()        # character objects sorted by name
$script:Marks = @{ away = @{}; moved = @{}; late = @{} }   # server transfers, as in the database (Read-GBDatabaseMarks)
$script:Gone = @{}         # key of one that moved to another server -> the mail it had sent lately
$script:JsonKept = @{}     # character key -> its part of GlobalBank.json, for as long as nothing about it changes
$script:JsonDue = $false   # GlobalBank.json isn't what the database says: it must be written again
$script:GBLive = [bool]$Watch
$script:ConsoleHeartbeat = ($Heartbeat -eq 1)
$script:StartedAt = Get-Date
$script:NextConsoleBeat = (Get-Date).AddSeconds(30)
$script:AAHPendingPaths = @{}
$script:AAHMaintenancePending = $false
$script:AAHWorker = $null
$script:AAHWorkerFailed = $false
$script:AAHWorkerInbox = Join-Path $data ('.AAH-worker-' + $PID + '.json')
$script:BusySaves = @{}    # folder -> $true: save files the last update couldn't read; their entries stay until they can be
$script:SaveStamps = @{}   # folder -> write time and size of the save file the database was last built from

. (Join-Path $PSScriptRoot "GlobalBank-Data.ps1")
. (Join-Path $PSScriptRoot "AAH-Cache.ps1")
. (Join-Path $PSScriptRoot "GlobalBank-Backups.ps1")
. (Join-Path $PSScriptRoot "GlobalBank-Bridge.ps1")
. (Join-Path $PSScriptRoot "GlobalBank-Commands.ps1")
. (Join-Path $PSScriptRoot "GlobalBank-Console.ps1")

###########################################################################
# Output

# Disk liveness is independent of the optional console heartbeat. Cache work invokes this
# callback during long operations; it must not touch the prompt or throw into that work.
function Write-Beat {
    $tmp = $beat + '.' + $PID + '.tmp'
    try {
        $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        $capability = if ($script:AAHCacheProtocol -eq 1) { "GlobalBank_AAHCacheProtocol = 1`r`n" } else { "" }
        [IO.File]::WriteAllText($tmp, "GlobalBank_HelperBeat = $now`r`n$capability", (New-Object Text.UTF8Encoding($false)))
        # Use the same replace-and-retry approach as the character database. A null
        # File.Replace backup path fails in Windows PowerShell and leaves stale beats.
        Move-Item -LiteralPath $tmp -Destination $beat -Force -ErrorAction Stop
    } catch {
        # A game reader may hold the file briefly. The next pulse retries without interrupting work.
    } finally {
        try { if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } } catch { }
    }
}
# For work that may take a while: a beat every ten seconds keeps the game from calling the helper stopped.
function Send-WorkPulse {
    if (-not $Watch -or [DateTime]::UtcNow -lt $script:NextWorkBeat) { return }
    $script:NextWorkBeat = [DateTime]::UtcNow.AddSeconds(10)
    Write-Beat
}
if ($Watch) {
    $script:AAHProgressPulse = { param([string]$stage) Write-Beat }
    $script:GBWorkPulse = { Send-WorkPulse }
}

function Show-Heartbeat {
    if (-not $script:ConsoleHeartbeat -or (Get-Date) -lt $script:NextConsoleBeat) { return }
    $script:NextConsoleBeat = (Get-Date).AddSeconds(30)
    Write-GBHeartbeatLine ("alive | {0} | watching for saves" -f (Format-GBCount $script:Chars.Count 'character'))
}

function Invoke-HelperMaintenance([scriptblock]$Report = { param($message) Write-Log $message }) {
    # Each maintenance job gets its own catch so one failure cannot stop the watcher or its peers.
    try { Invoke-AAHCleanupRetries }
    catch { Write-HelperError $_ 'AAH cleanup retries'; & $Report 'AAH cleanup deferred; see GlobalBankHelper-errors.log.' }
    # They're kept for two days, so there's no hurry to look through every character's folder again
    if ([DateTime]::UtcNow -ge $script:NextBackupSweep) {
        $script:NextBackupSweep = [DateTime]::UtcNow.AddHours(1)
        try { Remove-AAHExpiredBackups $SaveFolder }
        catch { Write-HelperError $_ 'AAH expired backups'; & $Report 'AAH backup maintenance deferred; see GlobalBankHelper-errors.log.' }
    }
    try { Import-AAHBroadOutbox -File '' -Text '' -DataFolder $data -SaveFolder $SaveFolder }
    catch { Write-HelperError $_ 'AAH cache maintenance'; & $Report 'AAH cache maintenance deferred; see GlobalBankHelper-errors.log.' }
}

# Auction imports run in exactly one background process, passing paths rather than player
# payloads through the job system. Commands, character saves and liveness remain on this thread.
function Get-HelperCacheMutexName {
    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes([IO.Path]::GetFullPath($data).TrimEnd('\').ToLowerInvariant())
        $suffix = [BitConverter]::ToString($hash.ComputeHash($bytes)).Replace('-', '').Substring(0, 24)
        return 'Local\CherrysKitAAHCache-' + $suffix
    } finally { $hash.Dispose() }
}

function Update-AAHWorker {
    if ($script:AAHWorkerFailed) { return }
    if ($script:AAHWorker) {
        try {
            foreach ($notice in @(Receive-Job $script:AAHWorker -ErrorAction Stop)) {
                if ($notice.HelperWorkerNotice) { Write-Log $notice.HelperWorkerNotice }
            }
            if ($script:AAHWorker.State -notin @('Running', 'NotStarted', 'Blocked')) { throw 'Auction worker stopped unexpectedly.' }
        } catch {
            $script:AAHWorkerFailed = $true
            Write-HelperError $_ 'Auction worker exit'
            Write-Log 'Auction worker stopped; see GlobalBankHelper-errors.log. Restart the helper after correcting the cause.'
            return
        }
    }
    if (-not $script:AAHPendingPaths.Count -and -not $script:AAHMaintenancePending) { return }
    if (-not $script:AAHWorker) {
    $protectDefinition = 'function Protect-HelperErrorText { ' + ${function:Protect-HelperErrorText}.ToString() + ' }'
    $errorDefinition = 'function Write-HelperError { ' + ${function:Write-HelperError}.ToString() + ' }'
    $maintenanceDefinition = 'function Invoke-HelperMaintenance { ' + ${function:Invoke-HelperMaintenance}.ToString() + ' }'
    $script:AAHWorker = Start-Job -ArgumentList (Join-Path $PSScriptRoot 'AAH-Cache.ps1'), $SaveFolder, $data, $errorLog, $script:AAHWorkerInbox, $protectDefinition, $errorDefinition, $maintenanceDefinition, (Get-HelperCacheMutexName) -ScriptBlock {
        param($cacheScript, $saveRoot, $dataFolder, $errorLog, $inbox, $protectDefinition, $errorDefinition, $maintenanceDefinition, $lockName)
        $ErrorActionPreference = 'Stop'
        Invoke-Expression $protectDefinition
        Invoke-Expression $errorDefinition
        Invoke-Expression $maintenanceDefinition
        $data = $dataFolder
        $SaveFolder = $saveRoot
        $cacheLock = New-Object Threading.Mutex($false, $lockName)
        $locked = $false
        try {
            try { $locked = $cacheLock.WaitOne(30000) } catch [Threading.AbandonedMutexException] { $locked = $true }
            if (-not $locked) { throw 'Auction cache is busy in another helper process.' }
            . $cacheScript
            # Keep cache cleanup retries alive between batches. This is the only cache consumer.
            while ($true) {
            if (-not [IO.File]::Exists($inbox)) { Start-Sleep -Milliseconds 100; continue }
            $batch = [IO.File]::ReadAllText($inbox) | ConvertFrom-Json
            [IO.File]::Delete($inbox)
            foreach ($path in $batch.paths) {
                try {
                    $text = [IO.File]::ReadAllText($path, $script:AAHLatin1)
                    Import-AAHBroadOutbox -File $path -Text $text -DataFolder $dataFolder -SaveFolder $saveRoot
                } catch {
                    Write-HelperError $_ 'Auction worker character import'
                    [pscustomobject]@{ HelperWorkerNotice = 'Auction cache import deferred; see GlobalBankHelper-errors.log.' }
                }
            }
            if ($batch.maintenance) {
                Invoke-HelperMaintenance { param($message) [pscustomobject]@{ HelperWorkerNotice = $message } }
            }
            }
        } catch {
            Write-HelperError $_ 'Fatal auction worker failure' -Fatal
            throw 'Auction worker failed. See GlobalBankHelper-errors.log.'
        } finally {
            if ($locked) { $cacheLock.ReleaseMutex() }
            $cacheLock.Dispose()
        }
    }
    }
    # One published batch plus one coalesced pending set bounds the queue. An atomic rename
    # gives the worker either the complete JSON of paths or no batch; no payload is serialized.
    if ([IO.File]::Exists($script:AAHWorkerInbox)) { return }
    $batch = @{ paths = @($script:AAHPendingPaths.Keys); maintenance = $script:AAHMaintenancePending } | ConvertTo-Json -Compress
    $tmp = $script:AAHWorkerInbox + '.tmp'
    try {
        [IO.File]::WriteAllText($tmp, $batch, (New-Object Text.UTF8Encoding($false)))
        [IO.File]::Move($tmp, $script:AAHWorkerInbox)
        $script:AAHPendingPaths = @{}
        $script:AAHMaintenancePending = $false
    } catch { Write-HelperError $_ 'Queue auction worker batch' }
}

function Stop-AAHWorker {
    if ($script:AAHWorker) {
        Stop-Job $script:AAHWorker -ErrorAction SilentlyContinue
        Remove-Job $script:AAHWorker -Force -ErrorAction SilentlyContinue
        $script:AAHWorker = $null
    }
    foreach ($path in @($script:AAHWorkerInbox, ($script:AAHWorkerInbox + '.tmp'))) {
        try { if ($path -and [IO.File]::Exists($path)) { [IO.File]::Delete($path) } } catch { }
    }
}

function Import-CharacterAAH([string]$file, [string]$text) {
    if ($Watch) { $script:AAHPendingPaths[$file] = $true; return }
    # The extension's page: a backlog can take minutes, and it waits in the save file for the helper window.
    if ($SkipAuctions) { return }
    $cacheLock = New-Object Threading.Mutex($false, (Get-HelperCacheMutexName))
    $locked = $false
    try {
        try { $locked = $cacheLock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked = $true }
        if (-not $locked) { Write-Log 'Auction cache is busy; its running helper will handle pending imports.'; return }
        Import-AAHBroadOutbox -File $file -Text $text -DataFolder $data -SaveFolder $SaveFolder
    } finally {
        if ($locked) { $cacheLock.ReleaseMutex() }
        $cacheLock.Dispose()
    }
}

function Write-Log([string]$text, [string]$kind = 'notice', [string]$tone = 'info', [string]$character = '', [bool]$dataChanged = $false) {
    Add-LogLines @($text)
    Send-GBEvent $kind $text $tone $character $dataChanged
}

# The newest 200 lines stay. All that's new goes in with one read and one write.
function Add-LogLines([string[]]$texts) {
    if (-not $texts.Count) { return }
    $now = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    try {
        $utf8 = New-Object Text.UTF8Encoding($false, $true)
        $lines = New-Object 'System.Collections.Generic.List[string]'
        if ([IO.File]::Exists($log)) {
            # One from before Global Bank 1.6.16 is in the PC's own code page
            try { $lines.AddRange([IO.File]::ReadAllLines($log, $utf8)) }
            catch { $lines.Clear(); $lines.AddRange([IO.File]::ReadAllLines($log, [Text.Encoding]::Default)) }
        }
        foreach ($text in $texts) { $lines.Add("$now  $text") }
        if ($lines.Count -gt 200) { $lines.RemoveRange(0, $lines.Count - 200) }
        [IO.File]::WriteAllLines($log, $lines, $utf8)
    } catch { }
}

###########################################################################
# Collecting the save files

# One pass over every character folder. A file that can't be read right now (a game window is
# writing it) keeps that character's entry from the previous database, and goes on the busy list
# that the helper window reads again until it can. Returns the new entries, or $null when the
# database couldn't be written.
# Exclusions live only in Interface\GlobalBankHelper, never in the addon package.
function Read-Exclusions {
    $result = @{}
    if (-not (Test-Path -LiteralPath $excludedPath)) { return $result }
    $doc = [IO.File]::ReadAllText($excludedPath, (New-Object System.Text.UTF8Encoding($false, $true))) | ConvertFrom-Json -ErrorAction Stop
    if ($doc.schemaVersion -ne 1 -or $null -eq $doc.names -or $doc.names -isnot [array]) { throw 'Invalid ExcludedCharacters.json; tracking stopped to protect your exclusions.' }
    foreach ($name in $doc.names) {
        if ($name -isnot [string] -or -not $name.Trim() -or $name -match '[\x00-\x1f]' -or $name.Length -gt 100) { throw 'Invalid excluded character name; tracking stopped.' }
        $result[$name] = $true
    }
    return $result
}

function Save-Exclusions($names) {
    $doc = @{schemaVersion = 1; names = @($names.Keys | Sort-Object)}
    $tmp = "$excludedPath.tmp"
    [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $doc -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
    Move-GBFile $tmp $excludedPath
}

function Is-Excluded([string]$name) { return $script:Excluded.ContainsKey($name) }

# A save file is opened letting others read, write or replace it meanwhile, so the helper doesn't stand
# in the way of a game window saving. It counts as read whole when its write time and size are the same
# before and after.
$script:GBSaveShare = [IO.FileShare]'ReadWrite, Delete'

# A save file's write time and size, or '' when there is none.
function Get-GBSaveStamp([string]$file) {
    try {
        $info = New-Object IO.FileInfo($file)
        if (-not $info.Exists) { return '' }
        return "$($info.LastWriteTimeUtc.Ticks):$($info.Length)"
    } catch { return '' }
}

# True while the game is likely still writing a file: written in the last 2 seconds. Only the helper
# window waits for that, since it reads busy files again; a one-off update reads what's there.
function Test-GBSaveFresh([string]$file) {
    try {
        $age = ([DateTime]::UtcNow - (New-Object IO.FileInfo($file)).LastWriteTimeUtc).TotalSeconds
        return ($age -ge 0 -and $age -lt 2)
    } catch { return $false }
}

# The whole save file and its stamp, or $null when it's busy: missing, being written, or locked.
function Read-GBSaveText([string]$file) {
    $before = Get-GBSaveStamp $file
    if (-not $before -or ($Watch -and (Test-GBSaveFresh $file))) { return $null }
    try {
        $stream = New-Object IO.FileStream($file, [IO.FileMode]::Open, [IO.FileAccess]::Read, $script:GBSaveShare)
        try {
            $reader = New-Object IO.StreamReader($stream, $script:latin1, $true)
            $text = $reader.ReadToEnd()
            $reader.Dispose()
        } finally { $stream.Dispose() }
    } catch { return $null }
    if ((Get-GBSaveStamp $file) -ne $before) { return $null }
    return @{ text = $text; stamp = $before }
}

# True when a busy save file could be read now. A folder that's gone counts too: the next update drops it.
function Test-GBSaveReady([string]$folder) {
    $dir = Get-Item -LiteralPath (Join-Path $SaveFolder $folder) -ErrorAction SilentlyContinue
    if (-not $dir) { return $true }
    $file = Join-Path $dir.FullName 'SaveVariables.lua'
    if (-not (Get-GBSaveStamp $file) -or (Test-GBSaveFresh $file)) { return $false }
    try {
        (New-Object IO.FileStream($file, [IO.FileMode]::Open, [IO.FileAccess]::Read, $script:GBSaveShare)).Dispose()
        return $true
    } catch { return $false }
}

# Character folders whose save file isn't the one the database was built from: a logout the file
# watcher missed (Windows drops its events when too many come at once). Busy ones wait for their retry.
function Get-GBUnreadSaves {
    $unread = New-Object 'System.Collections.Generic.List[string]'
    foreach ($dir in @(Get-ChildItem -LiteralPath $SaveFolder -Directory -ErrorAction SilentlyContinue)) {
        $name = $dir.Name
        if ($script:BusySaves.ContainsKey($name) -or (Is-Excluded $name)) { continue }
        $stamp = Get-GBSaveStamp (Join-Path $dir.FullName 'SaveVariables.lua')
        if ($stamp -and $script:SaveStamps[$name] -ne $stamp) { $unread.Add($name) }
    }
    return $unread.ToArray()
}

# What an update says about save files it couldn't read, and about busy ones it has read since.
function Get-GBBusyText($names, [bool]$freed) {
    $one = ($names.Count -eq 1)
    $what = if ($one) { "$($names[0])'s save file" } else { "$($names.Count) save files ($($names -join ', '))" }
    $it = if ($one) { 'it' } else { 'them' }
    if ($freed) { return "Read $what now that the game is done with $it." }
    $stays = if ($one) { 'Its last entry stays' } else { 'Their last entries stay' }
    $later = if ($Watch) { "the helper reads $it as soon as the game is done" } else { "the next update reads $it" }
    return "Couldn't read $what yet: the game is still writing $it. $stays, and $later."
}

# True when the database was read and written. Anything else a call prints is not the answer.
function Invoke-UpdateChecked($loggedOut) {
    $result = @(Invoke-Update $loggedOut $false)
    return ($result.Count -gt 0 -and $result[-1] -eq $true)
}

function Update-Database {
    if (-not (Test-Path -LiteralPath $SaveFolder)) {
        Write-Log "Can't find the game's save folder: $SaveFolder (start the script with -SaveFolder ""<folder>"")"
        return $null
    }
    $previous = Read-GBDatabaseEntries $out
    $previousByFolder = @{}
    foreach ($old in $previous.Values) { $previousByFolder[$old.folder] = @($previousByFolder[$old.folder]) + @($old) | Where-Object { $_ } }
    # Read from each save below; a busy file keeps the tooltips and mail it had.
    $tips = Read-GBTips $tipsFile
    $mails = Read-GBTips $mailFile
    # Notes: the highest version of each name wins (versions only grow), a tie goes to the newest
    # save file. The database's own notes are the starting point, so a busy file loses nothing.
    $notes = @{}
    $prevNotes = Read-GBDatabaseNotes $out
    $prevMarks = Read-GBDatabaseMarks $out
    foreach ($key in $prevNotes.Keys) { $notes[$key] = @{ v = $prevNotes[$key].v; t = $prevNotes[$key].t; time = [DateTime]::MinValue } }
    $found = New-Object 'System.Collections.Generic.List[object]'
    $removed = @{}   # name -> newest removed snapshot date, from every character's "Remove entry"
    $busy = @{}      # folder -> $true: couldn't be read this time
    $stamps = @{}    # folder -> stamp of the save file read
    $imported = $false
    foreach ($folder in Get-ChildItem -LiteralPath $SaveFolder -Directory | Sort-Object Name) {
        Send-WorkPulse
        if (Is-Excluded $folder.Name) { continue }
        $file = Join-Path $folder.FullName "SaveVariables.lua"
        $known = @($previousByFolder[$folder.Name] | Where-Object { $_ })
        # No file and nothing known: a character folder without saves yet. With something known, the
        # game may be replacing the file right now, so it waits as busy.
        if (-not (Test-Path -LiteralPath $file) -and -not $known.Count) { continue }
        $entry = $null
        $folderEntries = @{}
        $read = Read-GBSaveText $file
        if ($read) { $stamps[$folder.Name] = $read.stamp } else { $busy[$folder.Name] = $true }
        if ($read) {
        try {
            $text = $read.text
            # A one-shot character edit must not rebuild the unrelated auction cache.
            if (-not $script:GBSkipCacheImport -and $text.Contains('AAH_BroadOutbox')) {
                $imported = $true
                try { Import-CharacterAAH $file $text }
                catch { Write-HelperError $_ 'AAH character cache import'; Write-Log "AAH cache import deferred for $($folder.Name); see GlobalBankHelper-errors.log." }
            }
            $m = $pattern.Match($text)
            if ($m.Success -and $m.Groups[1].Value.StartsWith('"GB1~', [StringComparison]::Ordinal)) {
                $saved = Get-GBStamp (Get-Item -LiteralPath $file).LastWriteTime
                $s = $m.Groups[1].Value.Substring(1, $m.Groups[1].Value.Length - 2)
                $key = Get-GBKey $s
                $entry = @{ name = $key; folder = $folder.Name; saved = $saved; s = $s; played = $true }
                $folderEntries[$key] = $entry
            }
            # The same name on other servers shares this save file
            $o = $othersPattern.Match($text)
            if ($o.Success) {
                foreach ($s in [regex]::Split($o.Groups[1].Value, '`(?=GB1~)')) {
                    if (-not $s.StartsWith('GB1~', [StringComparison]::Ordinal)) { continue }
                    $key = Get-GBKey $s
                    if ($folderEntries.ContainsKey($key)) { continue }
                    $when = Get-GBHeader $s
                    $undated = $false
                    $late = $false
                    $saved = if ($previous.ContainsKey($key) -and [string]::Equals($previous[$key].s, $s)) { $late = $previous[$key].late; $previous[$key].saved }
                        elseif ($when.Count -gt 8 -and $when[8] -match '^\d{4}-\d\d-\d\d ') { $when[8] }
                        else { $late = $true; $undated = -not $previous.ContainsKey($key); Get-GBStamp (Get-Item -LiteralPath $file).LastWriteTime }
                    $folderEntries[$key] = @{ name = $key; folder = $folder.Name; saved = $saved; s = $s; undated = $undated; late = $late }
                }
            }
            # A save file's tooltips are always those of the character in GlobalBank_Char, and so is its mail: the
            # mailbox when it was last open, and what it sent. Neither is in the snapshot, so GlobalBank.json is told here.
            if ($entry) {
                foreach ($part in @(@($tips, $tipsPattern), @($mails, $mailPattern))) {
                    $new = $part[1].Match($text).Groups[1].Value
                    if (-not [string]::Equals([string]$part[0][$entry.name], $new)) {
                        if ($script:JsonKept) { $script:JsonKept.Remove($entry.name) }
                        $script:JsonDue = $true
                    }
                    if ($new) { $part[0][$entry.name] = $new } else { $part[0].Remove($entry.name) }
                }
            }
            $n = $notesPattern.Match($text)
            if ($n.Success) {
                $time = (Get-Item -LiteralPath $file).LastWriteTimeUtc
                $theirs = ConvertFrom-GBNotes $n.Groups[1].Value
                foreach ($key in $theirs.Keys) {
                    $have = $notes[$key]
                    $v = $theirs[$key].v
                    if (-not $have -or $v -gt $have.v -or ($v -eq $have.v -and $time -gt $have.time)) {
                        $notes[$key] = @{ v = $v; t = $theirs[$key].t; time = $time }
                    }
                }
            }
            $r = $removedPattern.Match($text)
            if ($r.Success) {
                foreach ($rec in $r.Groups[1].Value.Split([char]'`')) {
                    $f = $rec.Split([char]'~')
                    if ($f[0] -and ($f.Count -gt 1)) {
                        $who = ConvertTo-GBText $f[0]
                        $stamp = ConvertTo-GBStamp $f[1]
                        if (-not $removed.ContainsKey($who) -or [string]::CompareOrdinal($stamp, $removed[$who]) -gt 0) {
                            $removed[$who] = $stamp
                        }
                    }
                }
            }
        } catch { Write-HelperError $_ 'Read character snapshot' }
        }
        # What's known from before stays: this name on another server, and everything when this file is busy.
        # One saved before servers were recorded gives way to a save that says which server it's on.
        foreach ($old in $known) {
            if ($folderEntries.ContainsKey($old.name)) { continue }
            if ($old.name -ceq $old.folder -and $folderEntries.Count) { continue }
            $folderEntries[$old.name] = $old
        }
        foreach ($key in @($folderEntries.Keys | Sort-Object)) {
            $name = ConvertTo-GBText (Get-GBHeader $folderEntries[$key].s)[1]
            if ($name -and -not (Is-Excluded $name)) { $found.Add($folderEntries[$key]) }
        }
    }
    # The helper window's worker also takes ended auctions out of the cache. A one-off update does that here, once.
    if (-not $imported -and -not $Watch -and -not $script:GBSkipCacheImport) {
        try { Import-CharacterAAH '' '' } catch { Write-HelperError $_ 'AAH cache maintenance' }
    }
    # One entry per character. A copy in another character's save file (switching characters keeps the
    # game's Lua state, so one character's data could ride along in the next one's file) never outranks
    # the character's own file or what the database had from it, and otherwise the newest save wins.
    $best = @{}
    foreach ($e in $found) {
        $have = $best[$e.name]
        if (-not $have) { $best[$e.name] = $e; continue }
        $eOwn = ($e.folder -eq (ConvertTo-GBText (Get-GBHeader $e.s)[1]))
        $haveOwn = ($have.folder -eq (ConvertTo-GBText (Get-GBHeader $have.s)[1]))
        if (($eOwn -and -not $haveOwn) -or ($eOwn -eq $haveOwn -and [string]::CompareOrdinal($e.saved, $have.saved) -gt 0)) { $best[$e.name] = $e }
    }
    $unique = New-Object 'System.Collections.Generic.List[object]'
    foreach ($e in $found) { if ([object]::ReferenceEquals($best[$e.name], $e)) { $unique.Add($e) } }
    # Leave out snapshots someone removed in game, unless the character has saved a newer one since. One that doesn't say
    # when it was made is newer only when the database already has it: its file's time is that of another server's character.
    # The same goes for what a character saved before a server transfer. It's there under its new name.
    $entries = New-Object 'System.Collections.Generic.List[object]'
    $marks = Get-GBTransferMarks $best (Read-GBTransfers $transfersFile) $prevMarks
    $ghosts = @{}
    foreach ($e in $unique) {
        $gone = Test-GBMoved $e $marks $best
        if ($gone) { $ghosts[$e.name] = $e }
        foreach ($who in $e.name, $e.folder) {
            if ($removed.ContainsKey($who) -and ($e.undated -or [string]::CompareOrdinal($e.saved, $removed[$who]) -le 0)) { $gone = $true }
        }
        if (-not $gone) { $entries.Add($e) }
    }
    $here = @{}
    foreach ($e in $entries) { $here[$e.name] = $true; if ($e.late) { $marks.late[$e.name] = $true } }
    foreach ($key in @($marks.away.Keys)) { if (-not $here.ContainsKey($key)) { $marks.away.Remove($key) } }
    # Its note goes along, once: when the new name has none, and never had
    foreach ($key in @($ghosts.Keys | Sort-Object)) {
        $to = $marks.moved[$key].to
        $old = $notes[(ConvertTo-GBRaw $key)]
        if (-not $old) { $old = $notes[(ConvertTo-GBRaw $ghosts[$key].folder)] }
        if (-not $old -or -not $old.t -or -not $here.ContainsKey($to)) { continue }
        $toRaw = ConvertTo-GBRaw $to
        if ($notes.ContainsKey($toRaw) -or $notes.ContainsKey((ConvertTo-GBRaw $best[$to].folder))) { continue }
        $notes[$toRaw] = @{ v = 1; t = $old.t; time = [DateTime]::MinValue }
    }
    foreach ($key in @($notes.Keys)) { if (Is-Excluded (ConvertTo-GBText $key)) { $notes.Remove($key) } }
    # Only characters still in the database, and never in it: the game has no use for them.
    $keptTips = @{}
    foreach ($e in $entries) { if ($tips.ContainsKey($e.name)) { $keptTips[$e.name] = $tips[$e.name] } }
    try { Write-GBTips $keptTips $tipsFile } catch { Write-HelperError $_ 'Write game tooltips' }
    $keptMail = @{}
    foreach ($e in $entries) { if ($mails.ContainsKey($e.name)) { $keptMail[$e.name] = $mails[$e.name] } }
    $sentBefore = Get-GBGoneMail $mails $marks $here
    foreach ($key in $sentBefore.Keys) { $keptMail[$key] = $sentBefore[$key] }
    try { Write-GBTips $keptMail $mailFile } catch { Write-HelperError $_ 'Write mail' }
    $made = Get-GBStamp (Get-Date)
    $lines = @(
        "-- Written by the Global Bank helper on $made. It replaces this file whenever a character logs out.",
        "GlobalBank_Import = {",
        "  made = ""$made"","
    ) + @(if ($notes.Count) { "  notes = ""$(ConvertTo-GBNotesLine $notes)""," }) + @(ConvertTo-GBMarksLines $marks) + @(foreach ($e in $entries) { "  { saved = ""$($e.saved)"", s = ""$($e.s)"" }," }) + @("}")
    $tmp = "$out.tmp"
    [System.IO.File]::WriteAllText($tmp, ($lines -join "`r`n") + "`r`n", $script:latin1)
    # Swap the new file in; a game window reading the old one at that moment just means a retry.
    for ($try = 1; $try -le 10; $try++) {
        try {
            Move-GBFile $tmp $out
            # Only now are these saves in the database, so only now do they count as read.
            $newlyBusy = @($busy.Keys | Where-Object { -not $script:BusySaves.ContainsKey($_) } | Sort-Object)
            $freed = @($script:BusySaves.Keys | Where-Object { -not $busy.ContainsKey($_) } | Sort-Object)
            $script:BusySaves = $busy
            foreach ($key in $stamps.Keys) { $script:SaveStamps[$key] = $stamps[$key] }
            if ($newlyBusy.Count) { Write-Log (Get-GBBusyText $newlyBusy $false) }
            if ($freed.Count) { Write-Log (Get-GBBusyText $freed $true) 'notice' 'muted' }
            $script:WrittenNotes = $notes
            $script:WrittenMarks = $marks
            $script:Gone = $sentBefore
            return ,$entries
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    $later = if ($Watch) { 'the update runs again in a few seconds' } else { 'run the update again' }
    Write-Log "Couldn't replace $out (in use); nothing read was lost, and $later."
    return $null
}

# The mail that those who moved to another server had sent lately: key -> its records
function Get-GBGoneMail($mails, $marks, $here) {
    $gone = @{}
    foreach ($key in $marks.moved.Keys) {
        if ($here.ContainsKey($key) -or -not $mails.ContainsKey($key)) { continue }
        $lately = Get-GBSentLately $mails[$key]
        if ($lately) { $gone[$key] = $lately }
    }
    return $gone
}

function Write-Json {
    try {
        Export-GBJson $script:Chars $json (Get-GBStamp (Get-Date)) $script:JsonKept $script:Gone
        $script:JsonDue = $false
        $script:JsonFailed = $false
        return $true
    } catch {
        # The helper window tries again every 30 seconds, and says so once
        $script:JsonDue = $true
        Write-HelperError $_ 'Export character JSON'
        if (-not $script:JsonFailed) { Write-Log "Couldn't write $json; see GlobalBankHelper-errors.log." 'notice' 'error' }
        $script:JsonFailed = $true
        return $false
    }
}

function Load-Model {
    $script:Entries = Read-GBDatabaseEntries $out
    $script:ByKey = @{}
    foreach ($key in @($script:Entries.Keys)) {
        Send-WorkPulse
        $c = ConvertFrom-GBSnapshot $script:Entries[$key].s $script:Entries[$key].saved $script:Entries[$key].late
        if ((Is-Excluded $key) -or ($c -and (Is-Excluded $c.Name))) { $script:Entries.Remove($key) }
        elseif ($c) { $script:ByKey[$key] = $c }
    }
    $script:Chars = @($script:ByKey.Values | Sort-Object Name, Key)
    $script:Notes = Read-GBDatabaseNotes $out
    Set-GBNotes $script:Chars $script:Notes
    $script:Marks = Read-GBDatabaseMarks $out
    $script:Gone = if ($script:Marks.moved.Count) { Get-GBGoneMail (Read-GBTips $mailFile) $script:Marks $script:ByKey } else { @{} }
}

# Those whose items are at hand: not the ones that wait for a server transfer, or for their first login after it
function Get-GBShown { return @(foreach ($c in $script:Chars) { if (-not $script:Marks.away.ContainsKey($c.Key)) { $c } }) }

# "3 in transfer left out", or ''
function Get-GBAwayText { return $(if ($script:Marks.away.Count) { "$($script:Marks.away.Count) in transfer left out" } else { '' }) }

function Describe-Character($c) {
    $text = "$($c.Name) (level $($c.Level)"
    if ($c.Class) { $text += " $($c.Class)" }
    return $text + "): $(Format-GBGold $c.Gold) gold, $(Format-GBCount $c.Items 'item')"
}

function Say-Tracking {
    $away = Get-GBAwayText
    $text = "Tracking $(Format-GBCount $script:Chars.Count 'character'), $(Format-GBGold (Get-GBGoldTotal (Get-GBShown))) gold in total$(if ($away) { ", $away" })."
    # A command that asked for it answers with it; otherwise it follows the changes it sums up.
    if ($script:GBResult) { Add-GBMessage $text 'gold' } else { Send-GBEvent 'updated' $text 'gold' }
}

# What's different between two snapshots of one character, for when its level, gold and number of items are the same.
# '' when it only logged out: the times are new in every snapshot.
function Get-GBChangeText([string]$old, [string]$new) {
    $words = @{ B = 'items moved or swapped'; K = 'items moved or swapped'; E = 'equipment changed'; W = 'equipment changed'
        M = 'currencies changed'; C = 'classes changed'; T = 'classes changed'; P = 'mailbox changed'; F = 'moved here from another server' }
    $sides = foreach ($snapshot in $old, $new) {
        $kinds = @{}
        foreach ($record in $snapshot.Split([char]'`')) {
            $end = $record.IndexOf([char]'~')
            $kind = if ($end -ge 0) { $record.Substring(0, $end) } else { $record }
            # Since when it's known on its server: nothing about it is new
            if ($kind -ceq 'A') { continue }
            # The ninth field of the header and the sixth of the mailbox are when it was made
            if ($kind -ceq 'GB1') { $record = @($record.Split([char]'~') | Select-Object -First 8) -join '~' }
            elseif ($kind -ceq 'P') { $record = @($record.Split([char]'~') | Select-Object -First 5) -join '~' }
            if (-not $kinds.ContainsKey($kind)) { $kinds[$kind] = New-Object System.Text.StringBuilder }
            [void]$kinds[$kind].Append($record).Append('`')
        }
        $kinds
    }
    $found = @(foreach ($kind in @(@($sides[0].Keys) + @($sides[1].Keys) | Sort-Object -Unique)) {
        if (-not [string]::Equals([string]$sides[0][$kind], [string]$sides[1][$kind])) { if ($words[$kind]) { $words[$kind] } else { 'details changed' } }
    })
    return @($found | Sort-Object -Unique) -join ', '
}

# "Ann (Gaia), Bob (Gaia) and 12 more"
function Get-GBNameList($names) {
    $names = @($names | Where-Object { $_ } | Sort-Object)
    if ($names.Count -le 6) { return $names -join ', ' }
    return "$(@($names | Select-Object -First 5) -join ', ') and $($names.Count - 5) more"
}

# Takes the entries Update-Database wrote, says what changed and rewrites GlobalBank.json.
# $loggedOut: folder names whose save file changed, so an unchanged logout is reported too.
# $always: print the character count even when nothing changed.
function Sync-Model($entries, $loggedOut, [bool]$always) {
    $wasEmpty = ($script:Entries.Count -eq 0)
    $newEntries = @{}
    $newByKey = @{}
    $messages = New-Object 'System.Collections.Generic.List[object]'
    $added = 0
    $changed = $false
    foreach ($e in $entries) {
        $newEntries[$e.name] = $e
        $oldEntry = $script:Entries[$e.name]
        $oldChar = $script:ByKey[$e.name]
        # The one in the file that was just written; its copies from other servers in there are no news
        $saved = $loggedOut -and $e.played -and $loggedOut.ContainsKey($e.folder)
        if ($oldEntry -and $oldChar -and [string]::Equals($oldEntry.s, $e.s)) {
            $newTime = $oldChar.Saved -cne $e.saved -or $oldChar.Undated -ne [bool]$e.late
            if ($newTime) { $oldChar.Saved = $e.saved; $oldChar.Undated = [bool]$e.late; $script:JsonDue = $true }
            $newByKey[$e.name] = $oldChar
            if ($saved) { $messages.Add(@{ text = "$($oldChar.Name) saved; nothing changed."; character = $oldChar.Name; tone = 'muted'; changed = $newTime }) }
            continue
        }
        $c = ConvertFrom-GBSnapshot $e.s $e.saved ([bool]$e.late)
        if (-not $c) { continue }
        $newByKey[$e.name] = $c
        $script:JsonDue = $true
        if (-not $oldChar) {
            $changed = $true
            $added++
            $messages.Add(@{ text = "Added " + (Describe-Character $c); character = $c.Name; tone = 'ok'; changed = $true })
            continue
        }
        $parts = @()
        if ($oldChar.Level -ne $c.Level) { $parts += "level $($oldChar.Level) -> $($c.Level)" }
        if ($oldChar.Gold -ne $c.Gold) {
            $diff = $c.Gold - $oldChar.Gold
            $sign = if ($diff -gt 0) { "+" } else { "-" }
            $parts += "gold $(Format-GBGold $oldChar.Gold) -> $(Format-GBGold $c.Gold) ($sign$(Format-GBGold ([math]::Abs($diff))))"
        }
        if ($oldChar.Items -ne $c.Items) { $parts += "items $($oldChar.Items) -> $($c.Items)" }
        if (-not $oldChar.BankSeen -and $c.BankSeen) { $parts += "bank added" }
        if ($parts.Count -eq 0) {
            $what = Get-GBChangeText $oldEntry.s $e.s
            if (-not $what) {
                if ($saved) { $messages.Add(@{ text = "$($c.Name) saved; nothing changed."; character = $c.Name; tone = 'muted'; changed = $true }) }
                continue
            }
            $parts += $what
        }
        $changed = $true
        $messages.Add(@{ text = "Updated $($c.Name): " + ($parts -join ", "); character = $c.Name; tone = 'info'; changed = $true })
    }
    $marks = if ($script:WrittenMarks) { $script:WrittenMarks } else { $script:Marks }
    foreach ($key in $script:Entries.Keys) {
        if (-not $newEntries.ContainsKey($key)) {
            $changed = $true
            $name = if ($script:ByKey[$key]) { $script:ByKey[$key].Name } else { $key }
            if ($marks.moved.ContainsKey($key)) {
                $messages.Add(@{ text = "$key is $($marks.moved[$key].to) now, so its old copy is out of Global Bank."; character = $name; tone = 'ok'; changed = $true })
                continue
            }
            $why = if ($script:ByKey[$key] -and (Is-Excluded $script:ByKey[$key].Name)) { 'erased here' } else { 'removed in game' }
            $messages.Add(@{ text = "Removed $name ($why)"; character = $name; tone = 'warn'; changed = $true })
        }
    }
    # Who waits for a server transfer now, and who doesn't any more
    $sets = @{ start = @{}; stop = @{} }
    foreach ($key in $marks.away.Keys) { if (-not $script:Marks.away.ContainsKey($key)) { $sets.start[$marks.away[$key].to] = @($sets.start[$marks.away[$key].to]) + @($key) } }
    foreach ($key in $script:Marks.away.Keys) { if (-not $marks.away.ContainsKey($key) -and $newEntries.ContainsKey($key)) { $sets.stop[''] = @($sets.stop['']) + @($key) } }
    foreach ($to in @($sets.start.Keys | Sort-Object)) {
        $messages.Add(@{ text = "In transfer to ${to}, so left out of the lists until the first login there: $(Get-GBNameList $sets.start[$to])."; character = ''; tone = 'info'; changed = $true })
    }
    if ($sets.stop.Count) { $messages.Add(@{ text = "No longer in transfer, so back in the lists: $(Get-GBNameList $sets.stop[''])."; character = ''; tone = 'info'; changed = $true }) }
    $script:Marks = $marks
    $script:WrittenMarks = $null
    # Notes written on any character since the last update.
    $newNotes = if ($script:WrittenNotes) { $script:WrittenNotes } else { $script:Notes }
    foreach ($key in $newNotes.Keys) {
        if ($key.StartsWith("*")) { continue }
        $old = $script:Notes[$key]
        if ($old -and $old.t -ceq $newNotes[$key].t) { continue }
        if (-not $old -and -not $newNotes[$key].t) { continue }
        $changed = $true
        $text = ConvertTo-GBText $newNotes[$key].t
        $messages.Add(@{ text = $(if ($text) { "Note for $(ConvertTo-GBText $key): $text" } else { "Note for $(ConvertTo-GBText $key) cleared" }); character = (ConvertTo-GBText $key); tone = 'info'; changed = $true })
    }
    $script:Notes = $newNotes
    $script:WrittenNotes = $null
    $script:Entries = $newEntries
    $script:ByKey = $newByKey
    $script:Chars = @($newByKey.Values | Sort-Object Name, Key)
    Set-GBNotes $script:Chars $script:Notes
    if ($changed -or $script:JsonDue -or -not (Test-Path -LiteralPath $json)) { [void](Write-Json) }
    Update-GBFeedModel
    if ($wasEmpty -and $added -gt 5) {
        Write-Log "Found $added characters." 'loaded' 'ok' '' $true
    } else {
        Add-LogLines @(foreach ($m in $messages) { $m.text })
        foreach ($m in $messages) { Send-GBEvent 'updated' $m.text $m.tone $m.character $m.changed }
    }
    if ($always -or $changed -or $messages.Count) { Say-Tracking }
}

# True when the database was read and written.
function Invoke-Update($loggedOut, [bool]$always) {
    $entries = Update-Database
    if ($null -eq $entries) { return $false }
    Sync-Model $entries $loggedOut $always
    return $true
}

###########################################################################
# Commands live in GlobalBank-Commands.ps1

# The daily reward resets at 00:00 in Germany, which is a different hour elsewhere.
function Get-LastDailyReset {
    $germany = [TimeZoneInfo]::FindSystemTimeZoneById('W. Europe Standard Time')
    $today = [DateTime]::SpecifyKind([TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow, $germany).Date, 'Unspecified')
    return New-Object DateTimeOffset($today, $germany.GetUtcOffset($today))
}

function Test-GBAutoStartChosen {
    return (Read-GBSharedText (Join-Path $data 'GlobalBankAutoStart.txt')) -eq 'on'
}

function Read-GBHeartbeatChoice {
    switch (Read-GBSharedText (Join-Path $data 'TerminalHeartbeat.txt')) { 'on' { return $true } 'off' { return $false } }
    return $null
}

function Save-GBHeartbeatChoice {
    try { Write-GBAtomicText (Join-Path $data 'TerminalHeartbeat.txt') $(if ($script:ConsoleHeartbeat) { 'on' } else { 'off' }) }
    catch { Write-HelperError $_ 'Save heartbeat choice' }
}

function Update-GBFeedModel {
    if (-not $script:GBFeed) { return }
    Set-GBFeedState @{ characters = $script:Chars.Count; gold = (Get-GBGoldTotal (Get-GBShown)); lastScan = (Format-GBUtc ([DateTime]::UtcNow))
        names = @($script:Chars | ForEach-Object { [string]$_.Label } | Sort-Object -Unique); excluded = @($script:Excluded.Keys | Sort-Object | ForEach-Object { [string]$_ }) }
}

# Script callers get the same text and exit as before; "exit" comes back so the window's loop can stop.
function Invoke-GBCommand([string]$line) {
    $envelope = Invoke-GBCommandLine $line '' $(if ($script:GBLive) { 'native' } else { 'script' })
    Write-GBEnvelope $envelope
    if ($script:GBStopRequested) { return 'exit' }
}

###########################################################################
# Start

try { $script:Excluded = Read-Exclusions } catch { Write-Host "Cannot read the local exclusion list; helper stopped. $($_.Exception.Message)" -ForegroundColor Red; exit 1 }

Initialize-GBConsole

if ($ReplyFile) {
    # The extension's local host, with no helper to ask. Only the answer leaves here.
    $script:GBSkipCacheImport = $true
    Load-Model
    $envelope = Invoke-GBCommandLine $Command $RequestId 'web' $ConfirmToken
    Write-GBAtomicText $ReplyFile (ConvertTo-GBEnvelopeJson $envelope)
    exit 0
}

if ($Command) {
    # A running helper answers for itself, so its model can't go stale and status means it.
    $running = Get-GBHelperState $data
    if ($running.bridged) {
        $parsed = ConvertTo-GBParsedCommand $Command
        if (@('help', 'surface', 'none') -notcontains $parsed.scope -and -not $parsed.error) {
            $reply = Invoke-GBRouted $PSScriptRoot $data (New-GBRequestId) $parsed $Command '' $running 'script'
            if ($reply -is [string]) { $reply = $reply | ConvertFrom-Json }
            Write-GBRecords $reply.records
            exit 0
        }
    }
    $script:GBSkipCacheImport = (@('note', 'erase', 'unban') -contains (ConvertTo-GBParsedCommand $Command).id)
    Load-Model
    Invoke-GBCommand $Command | Out-Null
    exit 0
}

if (-not $Watch) {
    Load-Model
    [void](Invoke-Update $null $true)
    Write-GBRecords @(@{ kind = 'message'; tone = 'muted'; text = 'In game, open the Global Bank window (or press Refresh) to see them.' })
    exit 0
}

# Older versions could run a hidden copy that started with Windows. The helper now runs only while
# its window is open, so that copy and its shortcut are removed.
if ($oldShortcut -and (Test-Path -LiteralPath $oldShortcut)) {
    Remove-Item -LiteralPath $oldShortcut -Force -ErrorAction SilentlyContinue
    Write-Host "Removed the old ""start with Windows"" shortcut: the helper now runs only while this window is open."
}
try {
    $hidden = @(Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe' OR Name = 'pwsh.exe'" |
        Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like "*GlobalBank-Update.ps1*-Watch*" -and $_.CommandLine -like "*-WindowStyle Hidden*" })
    foreach ($p in $hidden) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    if ($hidden.Count) {
        Write-Host "Stopped a hidden helper left over from an older version."
        Start-Sleep -Seconds 1
    }
} catch { }

# The pre-kit helper used to live in this data folder; nothing here runs it. Clear the leftovers,
# and the worker inbox files of helpers that were force-stopped long ago.
foreach ($legacy in 'GlobalBank-Update.ps1', 'GlobalBank-Update.bat', 'Start Global Bank helper.bat',
    'Turn on automatic updates.bat', 'Turn off automatic updates.bat', 'README.txt') {
    $leftover = Join-Path $data $legacy
    if (Test-Path -LiteralPath $leftover -PathType Leaf) { Remove-Item -LiteralPath $leftover -Force -ErrorAction SilentlyContinue }
}
Get-ChildItem -LiteralPath $data -Filter '.AAH-worker-*.json' -File -ErrorAction SilentlyContinue |
    Where-Object { (Get-Date) - $_.LastWriteTime -gt [TimeSpan]::FromDays(1) } |
    Remove-Item -Force -ErrorAction SilentlyContinue

# One helper window per Windows user.
$handover = $false
$mutex = New-Object System.Threading.Mutex($false, "Local\CherrysKitGlobalBankHelper")
$owned = $false
try { $owned = $mutex.WaitOne(3000) } catch [System.Threading.AbandonedMutexException] { $owned = $true }
if (-not $owned) {
    Write-Host "The Global Bank helper is already running in another window. Use that one."
    exit 2
}

try {
# Heartbeat text: a choice made for this run wins, then the last one the player made.
if (-not $PSBoundParameters.ContainsKey('Heartbeat')) {
    $chosen = Read-GBHeartbeatChoice
    if ($null -ne $chosen) { $script:ConsoleHeartbeat = $chosen }
}
Write-GBLines @(
    @{ spans = @(@{ t = 'GLOBAL BANK'; tone = 'gold' }, @{ t = "  Cherry's Kit helper"; tone = 'muted' }) }
    @{ spans = @(@{ t = 'Keep this window open while you play. Type exit to stop.'; tone = 'info' }) }
    @{ spans = @(@{ t = "Private character data: $data"; tone = 'muted' }) }
    @{ spans = @(@{ t = "Don't share that folder; CherrysKit itself is safe to share."; tone = 'muted' }) }
)
$hiddenWindow = $false
try { $hiddenWindow = ($Auto -and (Get-Process -Id $PID).MainWindowHandle -eq [IntPtr]::Zero) } catch { }
Start-GBFeed $data ([bool]$Auto) $hiddenWindow ([bool]$script:ConsoleHeartbeat)
Write-GBFeed
Write-Beat
$nextBeat = (Get-Date).AddSeconds(30)
$nextBridgeCheck = Get-Date
$nextBridgeTidy = (Get-Date).AddMinutes(1)
Update-GBTitle
Write-GBRecords @(@{ kind = 'message'; tone = 'muted'; text = "Loading saved characters$($script:GBEllipsis)" })
Add-GBFeedEvent 'loaded' "Loading saved characters$($script:GBEllipsis)" 'muted' '' $false
Write-GBFeed
$watcher = New-Object System.IO.FileSystemWatcher($SaveFolder, "SaveVariables.lua")
$watcher.IncludeSubdirectories = $true
$watcher.NotifyFilter = [System.IO.NotifyFilters]"LastWrite, FileName, Size"
# Events queue up while an update runs, so no logout is missed. Watching starts before the first read for the same reason.
foreach ($kind in "Changed", "Created", "Renamed") {
    Register-ObjectEvent -InputObject $watcher -EventName $kind -SourceIdentifier "GlobalBank$kind" | Out-Null
}
$watcher.EnableRaisingEvents = $true
Load-Model
$startupRead = $false
try { $startupRead = Invoke-UpdateChecked $null }
catch { Write-HelperError $_ 'Character database update'; Write-Log 'Update failed; see GlobalBankHelper-errors.log. Trying again in a few seconds.' 'notice' 'error' }
[void](Write-Json)
Update-GBFeedModel
Set-GBFeedState @{ state = 'watching' }
$readyText = "Global Bank is ready. $(Format-GBCount $script:Chars.Count 'character') loaded, $(Format-GBGold (Get-GBGoldTotal (Get-GBShown))) gold$(if ($script:Marks.away.Count) { ", $(Get-GBAwayText)" }). Watching for saves."
Write-Log "Watching $SaveFolder" 'notice' 'muted'
Write-Log $readyText 'loaded' 'gold'
Write-GBRecords (Get-GBBannerRecords)
Write-GBFeed
$rewardStamp = if (Test-Path -LiteralPath $rewards) { (Get-Item -LiteralPath $rewards).LastWriteTimeUtc.Ticks } else { 0 }
$linkStamp = (Get-Item -LiteralPath $links).LastWriteTimeUtc.Ticks
$transferStamp = Get-GBSaveStamp $transfersFile
$nextRewardCheck = (Get-Date).AddSeconds(1)
$nextStopCheck = (Get-Date).AddSeconds(2)
$nextAutoCheck = (Get-Date).AddSeconds(15)
$autoStop = Join-Path $data 'GlobalBankHelperAuto.stop'

$root = (Get-Item -LiteralPath $SaveFolder).FullName.TrimEnd("\")
# Nothing is dropped: a failed update runs again with the same logouts, later each time (up to a minute),
# busy save files are tried again until they can be read, and every 30 seconds the save files are
# checked against the ones the database was built from, for any logout the file watcher missed.
$due = if ($startupRead) { $null } else { (Get-Date).AddSeconds(3) }
$failures = if ($startupRead) { 0 } else { 1 }
$busyCheck = $null
$busyDelay = 2
$nextSweep = (Get-Date).AddSeconds(30)
$loggedOut = @{}
# At the start, and a little after any save: the game writes several files for each logout.
$backupsDue = Get-Date
$backupsLate = $false
$damagedMacros = ''

$canType = $true
try { [void][Console]::KeyAvailable }
catch { Write-HelperError $_ 'Console commands unavailable'; $canType = $false; Write-Log 'Console input is unavailable. Open Start Global Bank helper.bat in a normal terminal window to type commands.' }
if ($canType) { Show-Prompt }

# What the page sent, on this same loop: it can't overlap a save being read.
$bridgeHandler = {
    param($request, $id)
    $origin = [string]$request.origin
    $envelope = Invoke-GBCommandLine ([string]$request.command) $id $origin $(if ($request.kind -eq 'confirm') { [string]$request.token } else { '' })
    if ($envelope.commandId -and @('mutation', 'session') -contains (Get-GBCommandEntry $envelope.commandId).scope -and $origin -eq 'web') {
        # The page has just shown its own answer, so it skips this line; the window shows it.
        Send-GBEvent 'notice' "From the browser: $(if ($request.kind -eq 'confirm') { 'erase confirmed' } else { [string]$request.command })" 'muted' '' $false 'browser'
    }
    return ConvertTo-GBEnvelopeJson $envelope
}

while ($true) {
    if ($canType) {
        try { Read-GBConsoleKeys }
        catch {
            Write-HelperError $_ 'Console input unavailable'
            $canType = $false
            $script:PromptShown = $false
        }
    }
    if ((Get-Date) -ge $nextBridgeCheck) {
        $nextBridgeCheck = (Get-Date).AddMilliseconds(150)
        Invoke-GBBridgeInbox $bridgeHandler
    }
    if ($script:GBStopRequested) { exit 0 }
    # A Stop from Chrome lands within two seconds; the liveness pair runs every fifteen.
    if ((Get-Date) -ge $nextStopCheck) {
        $nextStopCheck = (Get-Date).AddSeconds(2)
        if (Test-Path -LiteralPath $autoStop) {
            $why = ''
            try { $why = [IO.File]::ReadAllText($autoStop).Trim() } catch { }
            Remove-Item -LiteralPath $autoStop -Force -ErrorAction SilentlyContinue
            # Automatic mode was turned on while this window ran: the background helper takes over once this one has let go.
            if ($why -eq 'handover' -and -not $Auto) {
                Send-GBEvent 'notice' 'Helper moved to the background.' 'warn'
                $handover = $true
                break
            }
            Send-GBEvent 'notice' 'Stopped from Chrome.' 'warn'
            exit 0
        }
    }
    # Started by the extension: it ends when Chrome, or the extension's heartbeat, goes away.
    if ($Auto -and (Get-Date) -ge $nextAutoCheck) {
        $nextAutoCheck = (Get-Date).AddSeconds(15)
        if (-not (Get-Process -Name chrome -ErrorAction SilentlyContinue)) { exit 0 }
        $mark = Get-Item -LiteralPath $extensionBeat -ErrorAction SilentlyContinue
        if (-not $mark -or ((Get-Date).ToUniversalTime() - $mark.LastWriteTimeUtc).TotalSeconds -gt 180) { exit 0 }
    }
    foreach ($e in @(Get-Event -ErrorAction SilentlyContinue)) {
        $path = $e.SourceEventArgs.FullPath
        Remove-Event -EventIdentifier $e.EventIdentifier -ErrorAction SilentlyContinue
        if (-not $path) { continue }
        $parent = (Split-Path -Parent $path).TrimEnd("\")
        $backupsDue = (Get-Date).AddSeconds(5)
        # Character files only (Documents\Runes of Magic\<Name>\SaveVariables.lua), not the shared one.
        if ($parent -ne $root) {
            $loggedOut[(Split-Path -Leaf $parent)] = $true
            # Wait until the save files stop changing (several windows logging out together).
            $due = (Get-Date).AddSeconds(3)
        }
    }
    if ((Get-Date) -ge $nextRewardCheck) {
        $nextRewardCheck = (Get-Date).AddSeconds(1)
        try {
        $stamp = if (Test-Path -LiteralPath $rewards) { (Get-Item -LiteralPath $rewards).LastWriteTimeUtc.Ticks } else { 0 }
        $newLinkStamp = if (Test-Path -LiteralPath $links) { (Get-Item -LiteralPath $links).LastWriteTimeUtc.Ticks } else { 0 }
        if ($stamp -ne $rewardStamp -or $newLinkStamp -ne $linkStamp) { [void](Write-Json); $rewardStamp = $stamp; $linkStamp = $newLinkStamp }
        # Chrome wrote down a transfer: who is left out, and which copies are old, may have changed
        $newTransferStamp = Get-GBSaveStamp $transfersFile
        if ($newTransferStamp -ne $transferStamp) { $transferStamp = $newTransferStamp; if (-not $due) { $due = Get-Date } }
        } catch { Write-HelperError $_ 'Daily reward sidecar refresh'; Write-Log 'Daily reward refresh deferred; see GlobalBankHelper-errors.log.' }
    }
    if ((Get-Date) -ge $nextBeat) {
        Write-Beat
        if ($script:JsonDue) { [void](Write-Json) }
        $script:AAHMaintenancePending = $true
        Show-Heartbeat
        if ($script:GBFeed) { $script:GBFeed.dirty = $true }
        $nextBeat = (Get-Date).AddSeconds(30)
    }
    if ((Get-Date) -ge $nextBridgeTidy) {
        $nextBridgeTidy = (Get-Date).AddMinutes(1)
        Clear-GBBridgeLeftovers
    }
    if ((Get-Date) -ge $nextSweep) {
        $nextSweep = (Get-Date).AddSeconds(30)
        if (-not $due) {
            try { foreach ($missed in @(Get-GBUnreadSaves)) { $loggedOut[$missed] = $true; $due = Get-Date } }
            catch { Write-HelperError $_ 'Save file check' }
        }
    }
    if ($script:BusySaves.Count) {
        if (-not $busyCheck) { $busyDelay = 2; $busyCheck = (Get-Date).AddSeconds($busyDelay) }
        elseif ((Get-Date) -ge $busyCheck) {
            $ready = $false
            foreach ($folderName in @($script:BusySaves.Keys)) { if (Test-GBSaveReady $folderName) { $ready = $true; break } }
            if ($ready) { $busyDelay = 2; if (-not $due) { $due = Get-Date } }
            else { $busyDelay = [Math]::Min(60, $busyDelay * 2) }
            $busyCheck = (Get-Date).AddSeconds($busyDelay)
        }
    } else { $busyCheck = $null }
    if ($due -and (Get-Date) -ge $due) {
        $due = $null
        $names = $loggedOut
        $loggedOut = @{}
        $done = $false
        try { $done = Invoke-UpdateChecked $names }
        catch {
            Write-HelperError $_ 'Character database update'
            if (-not $failures) { Write-Log 'Update failed; see GlobalBankHelper-errors.log. Trying again in a few seconds.' 'notice' 'error' }
        }
        if ($done) { $failures = 0 }
        else {
            foreach ($retryName in $names.Keys) { $loggedOut[$retryName] = $true }
            $failures++
            $due = (Get-Date).AddSeconds([Math]::Min(60, 3 * [Math]::Pow(2, $failures - 1)))
        }
    }
    if ($backupsDue -and (Get-Date) -ge $backupsDue) {
        $backupsDue = $null
        $backupError = $null
        try {
            [void](Update-Backups $SaveFolder $data)
            $backupError = $script:BackupError
            if (($script:BackupDamaged -join ', ') -cne $damagedMacros) {
                $damagedMacros = $script:BackupDamaged -join ', '
                if ($damagedMacros) { Write-Log "The macro file of $damagedMacros is damaged, so its backup stays as it is. You can put it back on the Macros page in Chrome." 'notice' 'warn' }
            }
        } catch { $backupError = $_ }
        # A file in use, mostly: the others are done, and this one is tried again in a minute
        if ($backupError) {
            $backupsDue = (Get-Date).AddMinutes(1)
            if (-not $backupsLate) { Write-HelperError $backupError 'Save file backups'; Write-Log 'Some backups have to wait; see GlobalBankHelper-errors.log. The helper tries again every minute.' }
        }
        $backupsLate = [bool]$backupError
    }
    Update-AAHWorker
    Update-GBConsole
    Write-GBFeed
    Start-Sleep -Milliseconds 100
}
} finally {
    Stop-AAHWorker
    Set-GBFeedState @{ state = 'stopped' }
    Write-GBFeed
    if ($null -ne $originalTitle) { try { [Console]::Title = $originalTitle } catch { } }
    if ($watcher) { $watcher.Dispose() }
    foreach ($kind in 'Changed', 'Created', 'Renamed') {
        Unregister-Event -SourceIdentifier "GlobalBank$kind" -ErrorAction SilentlyContinue
    }
    if ($owned) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
if ($handover) {
    Write-Host ''
    Write-Host 'Helper moved to the background. Close this window.' -ForegroundColor Yellow
    Write-Host 'To bring back the terminal view: in the Chrome extension, turn "Run automatically while Chrome is open" off, then press "Start helper".' -ForegroundColor Gray
    Write-Host ''
    Write-Host 'Press any key to close.' -ForegroundColor DarkGray
    try { [void][Console]::ReadKey($true) } catch { Start-Sleep -Seconds 60 }
    exit 0
}
