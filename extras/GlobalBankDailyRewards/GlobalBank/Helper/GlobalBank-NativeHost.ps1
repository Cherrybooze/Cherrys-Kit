# Chrome native messaging host. Accepts confirmed rewards and fixed local queries, and the page's own backup and addons requests; never receives shop URLs.
# Stdout carries only length-prefixed JSON frames: nothing here may print, and helper scripts run in their own process.
# A terminal-* message, and one for a big file, keep this process open for more of them, until Chrome closes the port (or, for a one-shot
# message, stdin).
# Each message also writes Windows' time for the game's addons (CherrysClock), which have no clock of their own.
$ErrorActionPreference = 'Stop'
$inputStream = [Console]::OpenStandardInput()
$outputStream = [Console]::OpenStandardOutput()
$utf8 = New-Object System.Text.UTF8Encoding($false, $true)
. (Join-Path $PSScriptRoot 'GlobalBank-Bridge.ps1')
function Read-Bytes([int]$length) {
    $buffer = New-Object byte[] $length
    $offset = 0
    while ($offset -lt $length) {
        $read = $inputStream.Read($buffer, $offset, $length - $offset)
        if ($read -le 0) { throw 'Incomplete native message' }
        $offset += $read
    }
    return ,$buffer
}
# Raised with every change the extension has to know about. Below 6 it asks for an update; from 7 on, one connection answers
# for all the parts of a big file, which older ones needed a process each for.
$BridgeVersion = 7
function Send-Frame([string]$text) {
    $bytes = $utf8.GetBytes($text)
    # Chrome ends the connection on anything over 1 MB, so the page gets a reason rather than a dead port.
    if ($bytes.Length -gt 1048576) { $bytes = $utf8.GetBytes((ConvertTo-Json -InputObject @{ok=$false;outcome='bridge';error='That answer was too large to send.';records=@();bridge=$BridgeVersion} -Compress)) }
    $length = [BitConverter]::GetBytes([int]$bytes.Length)
    $outputStream.Write($length, 0, 4)
    $outputStream.Write($bytes, 0, $bytes.Length)
    $outputStream.Flush()
}
function Send-Response($value) {
    if ($value -is [hashtable]) { $value.bridge = $BridgeVersion }
    Send-Frame (ConvertTo-Json -InputObject $value -Compress -Depth 12)
}
# Null when the other side has closed cleanly between messages.
function Read-NativeMessage {
    $head = New-Object byte[] 4
    $first = $inputStream.Read($head, 0, 4)
    if ($first -le 0) { return $null }
    $offset = $first
    while ($offset -lt 4) {
        $read = $inputStream.Read($head, $offset, 4 - $offset)
        if ($read -le 0) { throw 'Incomplete native message' }
        $offset += $read
    }
    $length = [BitConverter]::ToInt32($head, 0)
    # The largest is the encrypted accounts file (gf-save): the extension sends up to 16 MiB of text.
    if ($length -lt 2 -or $length -gt 16842752) { throw 'Invalid message length' }
    return $utf8.GetString((Read-Bytes $length)) | ConvertFrom-Json
}
function Get-HelperDataDirectory {
    $dir = Get-Item -LiteralPath $PSScriptRoot
    while ($dir -and $dir.Name -ine 'AddOns') { $dir = $dir.Parent }
    if (-not $dir) { throw 'Install this helper inside Interface\AddOns first' }
    return Join-Path $dir.Parent.FullName 'GlobalBankHelper'
}
function Get-LastCollected {
    $path = Join-Path (Get-HelperDataDirectory) 'DailyRewards.json'
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    $jsonText = [System.IO.File]::ReadAllText($path, $utf8)
    # PowerShell 7.5 can otherwise turn ISO strings into DateTime values.
    if ((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')) { $prior = $jsonText | ConvertFrom-Json -DateKind String }
    else { $prior = $jsonText | ConvertFrom-Json }
    if ($prior.schemaVersion -ne 1 -or $null -eq $prior.records) { throw 'Unsupported reward data format' }
    $latest = $null
    $latestTime = [DateTimeOffset]::MinValue
    foreach ($record in @($prior.records)) {
        $stamp = [string]$record.collectedAt
        $parsed = [DateTimeOffset]::MinValue
        # Older or incomplete records cannot establish a collection time.
        if (-not ([string]$record.name).Trim() -or $stamp -notmatch '^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$' -or
            -not [DateTimeOffset]::TryParse($stamp, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::None, [ref]$parsed)) { continue }
        if ($parsed -gt $latestTime) {
            $latestTime = $parsed
            $latest = @{name=[string]$record.name;server=[string]$record.server;collectedAt=$parsed.UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)}
        }
    }
    return $latest
}
# The game's GetTickCount() is this same counter, so it carries the time on until Windows restarts.
function Write-ClockStamp {
    try {
        $utc = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        $zone = [int][TimeZoneInfo]::Local.GetUtcOffset([DateTime]::Now).TotalSeconds
        $text = "return {utc = $utc, tick = $([Environment]::TickCount), offset = $zone}`r`n"
        [System.IO.File]::WriteAllText((Join-Path (Get-HelperDataDirectory) 'CherrysClockStamp.lua'), $text, [Text.Encoding]::ASCII)
    } catch { }
}
# What the extension's automatic-start checkbox says, for the helper's exit message. Only Chrome knows otherwise.
function Write-AutoStartChoice($value) {
    if ($value -isnot [bool]) { return }
    try {
        $path = Join-Path (Get-HelperDataDirectory) 'GlobalBankAutoStart.txt'
        $text = if ($value) { 'on' } else { 'off' }
        if ((Read-GBSharedText $path) -cne $text) { Write-GBAtomicText $path $text }
    } catch { }
}
# The helper watches this file: while the extension keeps talking, it keeps running.
function Write-ExtensionBeat {
    try {
        $path = Join-Path (Get-HelperDataDirectory) 'GlobalBankExtensionBeat.txt'
        if (Test-Path -LiteralPath $path) { [IO.File]::SetLastWriteTimeUtc($path, [DateTime]::UtcNow) }
        else { [System.IO.File]::WriteAllText($path, ([DateTime]::UtcNow.ToString('o')), [Text.Encoding]::ASCII) }
    } catch { }
}
# Which version of a Chrome's transfer list is in the helper's folder: '' for none, and nothing when that can't be read now
function Get-TransferStamp($list) {
    if ($list -isnot [string] -or $list -cnotmatch '^[a-z0-9]{8,40}$') { return '' }
    $path = Join-Path (Get-HelperDataDirectory) 'Transfers.json'
    if (-not (Test-Path -LiteralPath $path)) { return '' }
    $text = Read-GBSharedText $path
    if ($null -eq $text) { return $null }
    if ($text -cmatch ('"list":"' + $list + '","stamp":"([a-z0-9-]*)"')) { return $Matches[1] }
    return ''
}
function Send-TerminalAnswer($message, [string]$data) {
    $answer = switch ([string]$message.type) {
        'terminal-command' { Invoke-GBTerminalCommand $PSScriptRoot $data ([string]$message.requestId) $message.command }
        'terminal-confirm' { Invoke-GBTerminalConfirm $PSScriptRoot $data ([string]$message.requestId) $message.token $message.answer }
        'terminal-feed' { Get-GBTerminalFeed $data $message.session $message.after $message.max }
        'terminal-catalogue' { Get-GBTerminalCatalogue $data }
        default { throw 'Unknown terminal message.' }
    }
    if ($answer -is [string]) { Send-Frame $answer } else { Send-Response $answer }
}
try {
    $message = Read-NativeMessage
    if ($null -eq $message) { throw 'Incomplete native message' }
    Write-ClockStamp
    Write-ExtensionBeat
    if (([string]$message.type) -like 'terminal-*') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Commands.ps1')
        $data = Get-HelperDataDirectory
        while ($null -ne $message) {
            # One bad request answers for itself and doesn't end the port.
            try { Send-TerminalAnswer $message $data }
            catch { Send-Response @{ok=$false;outcome='bridge';error=$_.Exception.Message;records=@();requestId=[string]$message.requestId} }
            $message = Read-NativeMessage
        }
        exit 0
    }
    if ($message.type -eq 'clock') {
        Write-AutoStartChoice $message.autoHelper
        $answer = @{ok=$true}
        if ($message.transfers) { $answer.transfers = Get-TransferStamp $message.transfers }
        Send-Response $answer
        # Automatic mode: a helper that isn't running (a window closed, or one was open when the toggle went on) starts
        # again within the minute. The mutex check is cheap; the rest only runs when nothing holds it.
        if ($message.autoHelper -eq $true) {
            try {
                $running = $false
                try { $existing = [System.Threading.Mutex]::OpenExisting('Local\CherrysKitGlobalBankHelper'); $running = $true; $existing.Dispose() } catch [System.Threading.WaitHandleCannotBeOpenedException] { }
                if (-not $running) {
                    . (Join-Path $PSScriptRoot 'GlobalBank-Control.ps1')
                    $null = Start-ControlHelperAuto (Get-HelperDataDirectory) ($message.showWindow -eq $true)
                }
            } catch { }
        }
        # Chrome is open but the helper window may not be: a save still reaches the backups and the macro library.
        try {
            . (Join-Path $PSScriptRoot 'GlobalBank-Backups.ps1')
            Update-BackupsIfSaved (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Runes of Magic') (Get-HelperDataDirectory)
        } catch { }
        exit 0
    }
    # The transfers this Chrome knows of, for the helper: only names, servers, times and what became of them.
    if ($message.type -eq 'transfers') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Data.ps1')
        Save-GBTransferList (Join-Path (Get-HelperDataDirectory) 'Transfers.json') ([string]$message.list) ([string]$message.stamp) $message.transfers
        Send-Response @{ok=$true}
        exit 0
    }
    # "Cascade game windows" on the page or popup: arranges the game windows open right now, with their choices.
    # The first time, Windows asks for permission to make the task that can move a game started as administrator.
    if ($message.type -eq 'windows-cascade') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Windows.ps1')
        $null = Write-GBCascadeSettings (Get-HelperDataDirectory) $message.cascade
        $answer = Invoke-GBCascade (Get-HelperDataDirectory)
        $answer.ok = $true
        Send-Response $answer
        exit 0
    }
    # The Display list beside the cascade options.
    if ($message.type -eq 'windows-monitors') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Windows.ps1')
        Send-Response @{ ok = $true; monitors = (Get-GBMonitors) }
        exit 0
    }
    if ($message.type -eq 'helper-status' -or $message.type -eq 'helper-start') {
        $running = $false
        try { $existing = [System.Threading.Mutex]::OpenExisting('Local\CherrysKitGlobalBankHelper'); $running = $true; $existing.Dispose() } catch [System.Threading.WaitHandleCannotBeOpenedException] { }
        if ($message.type -eq 'helper-start' -and -not $running) {
            $helper = Join-Path $PSScriptRoot 'GlobalBank-Update.ps1'
            if (-not (Test-Path -LiteralPath $helper)) { throw 'Global Bank helper was not found' }
            Start-Process -FilePath 'powershell.exe' -ArgumentList ('-NoLogo -NoProfile -ExecutionPolicy Bypass -File "{0}" -Watch' -f $helper) -WindowStyle Normal
            Send-Response @{ok=$true;running=$false;starting=$true}
        } else {
            $response = @{ok=$true;running=$running;starting=$false;lastCollected=$null;since=$null;auto=$false}
            $state = Get-GBHelperState (Get-HelperDataDirectory)
            $response.state = $state.state
            $response.stopping = $state.stopping
            if ($state.bridged) {
                $response.since = $state.since
                $response.auto = $state.auto
                $response.hidden = $state.hidden
            } elseif ($running) {
                $process = Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe' OR Name = 'pwsh.exe'" |
                    Where-Object { $_.CommandLine -like '*GlobalBank-Update.ps1*-Watch*' } | Select-Object -First 1
                if ($process) {
                    $response.since = $process.CreationDate.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
                    $response.auto = $process.CommandLine -like '*-Auto*'
                }
            }
            try { $response.lastCollected = Get-LastCollected } catch { $response.rewardError = $_.Exception.Message }
            Send-Response $response
        }
        exit 0
    }
    if ($message.type -eq 'helper-info' -or $message.type -eq 'helper-auto-start' -or $message.type -eq 'helper-auto-stop' -or $message.type -eq 'helper-stop') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Control.ps1')
        $data = Get-HelperDataDirectory
        $info = switch ($message.type) {
            'helper-info' { Get-ControlHelperInfo $data }
            'helper-auto-start' { Start-ControlHelperAuto $data ([bool]$message.showWindow) }
            'helper-stop' { Stop-ControlHelper $data }
            default { Stop-ControlHelperAuto $data }
        }
        $info.ok = $true
        Send-Response $info
        exit 0
    }
    if ($message.type -eq 'gf-save' -or $message.type -eq 'gf-delete') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Control.ps1')
        $data = Get-HelperDataDirectory
        if ($message.type -eq 'gf-save') { Save-ControlAccountsFile $data ([string]$message.text) }
        # One that's in use fails, so that the page can say it's still there
        else { [IO.File]::Delete((Join-Path $data 'GameforgeAccounts.json')) }
        Send-Response @{ok=$true}
        exit 0
    }
    # The big files, in parts, and the item icons, some at a time: one process for all the page asks on this connection.
    $partTypes = @('bank-data', 'gf-load', 'backup-overview', 'bank-icons')
    if ($partTypes -contains [string]$message.type) {
        . (Join-Path $PSScriptRoot 'GlobalBank-Control.ps1')
        $data = Get-HelperDataDirectory
        while ($null -ne $message) {
            try {
                if ($message.type -eq 'backup-overview' -and -not $script:BackupUtf8) { . (Join-Path $PSScriptRoot 'GlobalBank-Backups.ps1') }
                $answer = switch ([string]$message.type) {
                    'bank-data' { Get-ControlBankFile $data ([int]$message.offset) }
                    'gf-load' { Get-ControlAccountsFile $data ([int]$message.offset) }
                    'backup-overview' { Invoke-BackupMessage $message $data }
                    'bank-icons' { Get-ControlIcons (Split-Path -Parent $data) @($message.names) }
                    default { throw 'Unknown request for a file.' }
                }
                $answer.ok = $true
            } catch { $answer = @{ok=$false;error=$_.Exception.Message} }
            Send-Response $answer
            $message = Read-NativeMessage
        }
        exit 0
    }
    if ($message.type -eq 'bank-command') {
        $data = Get-HelperDataDirectory
        if ($message.command -isnot [string]) { throw 'Invalid command.' }
        # The older route, same commands: the records come back as text too, and ok only says the bridge answered.
        . (Join-Path $PSScriptRoot 'GlobalBank-Commands.ps1')
        $answer = Invoke-GBTerminalCommand $PSScriptRoot $data '' $message.command
        if ($answer -is [string]) { $answer = $answer | ConvertFrom-Json }
        Send-Response @{ok=$true;output=(ConvertTo-GBPlainText $answer.records);result=$answer}
        exit 0
    }
    if (([string]$message.type) -match '^(backup|macro)-') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Backups.ps1')
        $answer = if ($message.type -like 'backup-*') { Invoke-BackupMessage $message (Get-HelperDataDirectory) } else { Invoke-MacroMessage $message (Get-HelperDataDirectory) }
        $answer.ok = $true
        Send-Response $answer
        exit 0
    }
    # The Addons page: list, check GitHub, install in a window of its own, offload, restore, delete.
    if (([string]$message.type) -like 'addons-*') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Addons.ps1')
        $answer = Invoke-AddonsMessage $message
        $answer.ok = $true
        Send-Response $answer
        exit 0
    }
    if ($message.type -eq 'auction-query') {
        . (Join-Path $PSScriptRoot 'GlobalBank-Control.ps1')
        $data = Get-HelperDataDirectory
            if ($message.search -isnot [string] -or $message.realm -isnot [string]) { throw 'Invalid auction search.' }
            if ($message.pageOptions) {
                $opts = $message.pageOptions
                foreach ($field in @('sort','order','stat','minimum','maximum')) { if ($opts.$field -isnot [string] -or $opts.$field.Length -gt 40) { throw 'Invalid auction options.' } }
                $offset = 0
                if (-not [int]::TryParse([string]$opts.offset, [ref]$offset)) { throw 'Invalid auction page.' }
                $page = Get-ControlAuctionPage $data $message.search $message.realm $opts.sort $opts.order $opts.stat $opts.minimum $opts.maximum $offset
                Send-Response @{ok=$true;page=$page}
                exit 0
            }
            $output = Get-ControlAuctionQuery $data $message.search $message.realm
        Send-Response @{ok=$true;output=$output}
        exit 0
    }
    $name = [string]$message.name
    $server = [string]$message.server
    $day = 0
    if ($message.type -ne 'record' -or -not $name.Trim() -or $name.Length -gt 80 -or
        -not $server.Trim() -or $server.Length -gt 120 -or
        -not [int]::TryParse([string]$message.day, [ref]$day) -or $day -lt 1 -or $day -gt 28) { throw 'Invalid reward record' }
    $data = Get-HelperDataDirectory
    . (Join-Path $PSScriptRoot 'GlobalBank-Data.ps1')
    $database = Join-Path $data 'GlobalBankDatabase.lua'
    if (-not (Test-Path -LiteralPath $database)) { throw 'Run the Global Bank helper first to create character snapshots' }
    $entries = Read-GBDatabaseEntries $database
    $found = @(foreach ($entry in $entries.Values) { if ($entry.folder -ieq $name) { ConvertFrom-GBSnapshot $entry.s $entry.saved } })
    # The same name on several servers: the one on this shop's server
    $shop = Get-GBServerKey $server
    if ($found.Count -gt 1) { $found = @($found | Where-Object { (Get-GBServerKey $_.Server) -ceq $shop }) }
    if ($found.Count -ne 1) { throw 'Global Bank has no saved character with this name on this server; log in and out with it, then update the helper' }
    if ($found[0].Level -lt 100 -and @($found[0].Classes | Where-Object { $_.Level -ge 100 }).Count -eq 0) { throw 'The saved character level is below 100; update its snapshot first' }
    $path = Join-Path $data 'DailyRewards.json'
    $mutex = New-Object System.Threading.Mutex($false, 'Local\CherrysKitDailyRewards')
    $locked = $false
    try {
        try { $locked = $mutex.WaitOne(5000) } catch [System.Threading.AbandonedMutexException] { $locked = $true }
        if (-not $locked) { throw 'Reward data is busy; retry by reopening the daily page' }
        $records = @()
        if (Test-Path -LiteralPath $path) {
            $prior = [System.IO.File]::ReadAllText($path, $utf8) | ConvertFrom-Json
            if ($prior.schemaVersion -ne 1 -or $null -eq $prior.records) { throw 'Unsupported reward data format' }
            $records = @($prior.records | Where-Object { -not ($_.name -ieq $name -and (Get-GBServerKey ([string]$_.server)) -ceq $shop) })
        }
        $records += [pscustomobject]@{name=$found[0].Name;server=$server;day=$day;collectedAt=[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)}
        $document = [ordered]@{schemaVersion=1;records=@($records)}
        $tmp = "$path.$PID.tmp"
        [System.IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $document -Depth 8), $utf8)
        Move-GBFile $tmp $path
    } finally {
        if ($locked) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
    Send-Response @{ok=$true}
} catch {
    Send-Response @{ok=$false;error=$_.Exception.Message}
}
