#requires -Version 5.1
<#
.SYNOPSIS
Repeatable verification runs for the Full Metal Alchemist 3 PS2 recompilation.

.DESCRIPTION
Wraps tools\run_game.ps1 with log parsing, configurable PASS/FAIL criteria and a
JSON/text report. Commands:

  smoke                     Base-env 20 s run (all PS2X_* env vars stripped)
  recipe                    Feature-env run with optional early stop on tick/marker
  load-state <path>         Run with PS2X_LOAD_STATE=<path> and verify restore markers
  grep <log> <pat> [<pat>..]  Line-based regex match report over an existing log
  assert <log> -Pattern <pat> [-NotPattern <pat>]  Required/forbidden regex checks

Exit codes: 0 = PASS, 1 = check failed, 2 = usage / launch error.

.EXAMPLE
powershell -File tools\verify_harness.ps1 smoke

.EXAMPLE
powershell -File tools\verify_harness.ps1 recipe -EnvFile tools\verify_recipes\recipe_3d.json -Seconds 120 -UntilTick 200000 -ExpectHandler 0x166360 -MinP1 1

.EXAMPLE
powershell -File tools\verify_harness.ps1 load-state C:\Users\me\AppData\Local\Temp\opencode\savestate_3d_v2.bin -Seconds 20 -ExpectHandler 0x166360

.EXAMPLE
powershell -File tools\verify_harness.ps1 grep run1.out "loadfile" "missing-target" -NotPattern "LOAD FAIL"

.NOTES
Only ever kills the runner process it started itself; never touches other
ps2EntryRunner instances unless -WaitIdle is requested (which only waits).
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Command = "help",
    [Parameter(Position = 1)][string]$Target = "",
    [Parameter(Position = 2, ValueFromRemainingArguments = $true)][string[]]$Rest = @(),

    # Run control
    [int]$Seconds = 0,
    [string]$Tag = "",
    [string]$Exe = "",
    [string]$WorkDir = "",
    [string]$ElfArg = "SLPM_660.73",
    [object]$Env = $null,
    [string]$EnvFile = "",
    [switch]$KeepLogs,
    [switch]$WaitIdle,
    [int]$WaitTimeoutSeconds = 300,

    # PASS criteria (defaults are per-command; -1 means "use command default")
    [int]$MinLoadfile = -1,
    [int]$MaxMissingTarget = 0,
    [int]$MinTick = -1,
    [string[]]$ExpectHandler = @(),
    [int]$MinP1 = -1,
    [int]$MinP2 = -1,
    [string[]]$ExpectPattern = @(),
    [switch]$IgnoreErrorLines,
    [switch]$AllowEarlyExit,
    [int]$MinPatchApplied = -1,

    # Early stop (recipe; inline runner path, same defaults as run_game.ps1)
    [int]$UntilTick = 0,
    [string]$UntilPattern = "",

    # grep / assert
    [switch]$Any,
    [int]$MinCount = 1,
    [switch]$IgnoreCase,
    [string[]]$Pattern = @(),
    [string[]]$NotPattern = @(),

    # Report
    [string]$ReportPath = "",
    [ValidateSet("json", "text", "both")][string]$Format = "json",
    [switch]$NoReport
)

$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------
$scriptRoot = Split-Path -Parent $PSScriptRoot
$runGameScript = Join-Path $PSScriptRoot "run_game.ps1"
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssfffZ")
$verifyStartUtc = (Get-Date).ToUniversalTime()
$verifyClock = [System.Diagnostics.Stopwatch]::StartNew()

function Resolve-RepoOrCwdPath {
    param([string]$Path, [string]$Root)
    if (-not $Path) { return "" }
    if ([System.IO.Path]::IsPathRooted($Path)) {
        if (Test-Path -LiteralPath $Path) { return (Resolve-Path -LiteralPath $Path).ProviderPath }
        return $Path
    }
    if (Test-Path -LiteralPath $Path) { return (Resolve-Path -LiteralPath $Path).ProviderPath }
    $candidate = Join-Path $Root $Path
    if (Test-Path -LiteralPath $candidate) { return (Resolve-Path -LiteralPath $candidate).ProviderPath }
    return (Join-Path $Root $Path)
}

if (-not $Exe) {
    $Exe = Join-Path $scriptRoot "build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe"
} else {
    $Exe = Resolve-RepoOrCwdPath -Path $Exe -Root $scriptRoot
}
if (-not $WorkDir) {
    $WorkDir = Join-Path $scriptRoot "game"
} else {
    $WorkDir = Resolve-RepoOrCwdPath -Path $WorkDir -Root $scriptRoot
}

# ---------------------------------------------------------------------------
# Regex bank (compiled once; logs can be tens of MB)
# ---------------------------------------------------------------------------
$RxOptions = [System.Text.RegularExpressions.RegexOptions]::Compiled
$rxRunTick    = [regex]::new('\[run:tick\]\s+tick=(\d+)', $RxOptions)
$rxTickP1P2   = [regex]::new('\[run:tick\][^\r\n\[]*?\bp1=(\d+)[^\r\n\[]*?\bp2=(\d+)', $RxOptions)
$rxTickAny    = [regex]::new('\btick=(\d+)', $RxOptions)
$rxLoadfile   = [regex]::new("\[IOP\] loadfile '([^']+)'", $RxOptions)
$rxMissing    = [regex]::new('missing-target', $RxOptions)
$rxHandler    = [regex]::new('\bhandler=(0x[0-9a-fA-F]+)', $RxOptions)
$rxPatchApply = [regex]::new('\[patch\] applied (\d+) patches', $RxOptions)
$rxPatchVerify = [regex]::new('\[patch\] verify tick=(\d+) count=(\d+)', $RxOptions)
$rxPatchMismatch = [regex]::new('\[patch\] verify addr=[^\r\n\[]*match=0\b', $RxOptions)
$rxPatchErr   = [regex]::new('\[patch\] (?:cannot open patch file|line \d+:)', $RxOptions)
$rxStateLoad  = [regex]::new('\[savestate\] load file=(.+?) ok=(\d+)', $RxOptions)
$rxBlobBytes  = [regex]::new('\[savestate\] load file=.*?blob_bytes=(\d+)', $RxOptions)
$rxStateRestored = [regex]::new('\[savestate\] load restored tick=(\d+)', $RxOptions)
$rxStateSaved = [regex]::new('\[savestate\] saved path=', $RxOptions)
$rxUpscaler   = [regex]::new('\[present\] upscaler=(\S+)', $RxOptions)
$rxRenderScale = [regex]::new('\[rs\] render scale=(\d+)', $RxOptions)
$rxAudioRate  = [regex]::new('audio_rate=(\d+)', $RxOptions)
$rxTextPatch  = [regex]::new('\[text-patch\]', $RxOptions)
$rxMc         = [regex]::new('\[MC\]', $RxOptions)

# Error / crash line detector. Deliberately narrow: markers emitted by the
# runtime for real failures plus standard crash signatures.
$rxErrorLine = [regex]::new(
    '(\[guest-branch:missing-target\]' +
    '|\[savestate\]\s+(?:LOAD FAIL|SAVE FAIL|SELFTEST FAIL|bad blob header|section tag mismatch|resumed game thread (?:exception|unknown exception)|EeScheduler: [^\r\n\[]*failed|GSCpuBackend: capture was not quiesced)' +
    '|\[patch\]\s+(?:cannot open patch file|line \d+:|verify addr=[^\r\n\[]*match=0\b)' +
    '|(?i:\b(?:fatal error|fatal:|panic|segmentation fault|access violation|0xc0000005|unhandled exception|std::terminate|terminate called|assertion failed|stack overflow|bad_alloc|abort\(\) has been called)\b)' +
    '|(?i:^ERROR:)' +
    '|\[error\])',
    ([System.Text.RegularExpressions.RegexOptions]::Compiled -bor [System.Text.RegularExpressions.RegexOptions]::IgnoreCase))

function Normalize-HexValue {
    param([string]$Text)
    $t = $Text.Trim()
    if ($t -match '^(?i)(?:0x)?([0-9a-f]+)$') {
        try { return '0x' + ([Convert]::ToInt64($Matches[1], 16)).ToString('x') } catch { return $t.ToLowerInvariant() }
    }
    return $t.ToLowerInvariant()
}

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
function Write-Utf8File {
    param([string]$Path, [string]$Text)
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { $null = New-Item -ItemType Directory -Path $dir -Force }
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Read-FileSharedText {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return "" }
    try {
        $fs = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
        try {
            $sr = New-Object System.IO.StreamReader($fs, [System.Text.Encoding]::UTF8)
            try { return $sr.ReadToEnd() } finally { $sr.Dispose() }
        } finally { $fs.Dispose() }
    } catch {
        return ""
    }
}

function Convert-EnvInputToMap {
    param($EnvObject, [string]$EnvFile, [string]$Root)
    $map = [ordered]@{}
    if ($EnvFile) {
        $p = Resolve-RepoOrCwdPath -Path $EnvFile -Root $Root
        if (-not (Test-Path -LiteralPath $p)) { throw "env file not found: $EnvFile" }
        $raw = Get-Content -LiteralPath $p -Raw
        $obj = $raw | ConvertFrom-Json
        if ($obj -isnot [System.Management.Automation.PSCustomObject]) { throw "env file must be a JSON object: $p" }
        foreach ($prop in $obj.PSObject.Properties) { $map[$prop.Name] = [string]$prop.Value }
    }
    if ($null -ne $EnvObject) {
        if ($EnvObject -is [string]) {
            $s = ([string]$EnvObject).Trim()
            if (-not $s) { }
            elseif ($s.StartsWith("{")) {
                $obj = $s | ConvertFrom-Json
                foreach ($prop in $obj.PSObject.Properties) { $map[$prop.Name] = [string]$prop.Value }
            } else {
                foreach ($pair in ($s -split '[;,]')) {
                    $t = $pair.Trim()
                    if (-not $t) { continue }
                    $i = $t.IndexOf('=')
                    if ($i -lt 1) { throw "invalid -Env entry '$t' (expected KEY=VALUE)" }
                    $map[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1)
                }
            }
        } elseif ($EnvObject -is [System.Collections.IDictionary]) {
            foreach ($k in $EnvObject.Keys) { $map[[string]$k] = [string]$EnvObject[$k] }
        } else {
            foreach ($prop in $EnvObject.PSObject.Properties) { $map[$prop.Name] = [string]$prop.Value }
        }
    }
    $pathVars = @('PS2X_PAD_SCRIPT_FILE', 'PS2X_LOAD_STATE', 'PS2X_SAVE_STATE_PATH', 'PS2X_PATCH_FILE')
    foreach ($k in @($map.Keys)) {
        if ($k -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw "invalid environment variable name: $k" }
        $val = [string]$map[$k]
        if (($pathVars -contains $k) -and $val -and -not [System.IO.Path]::IsPathRooted($val)) {
            $candRepo = Join-Path $Root $val
            if (Test-Path -LiteralPath $candRepo) { $map[$k] = (Resolve-Path -LiteralPath $candRepo).ProviderPath }
            elseif (Test-Path -LiteralPath $val) { $map[$k] = (Resolve-Path -LiteralPath $val).ProviderPath }
        }
    }
    return $map
}

function Get-PreExistingPs2xEnvNames {
    $names = @()
    foreach ($e in (Get-ChildItem Env: | Where-Object { $_.Name -like 'PS2X_*' })) { $names += $e.Name }
    return $names
}

function Invoke-WithIsolatedGameEnv {
    param([System.Collections.IDictionary]$Map, [scriptblock]$Action)
    $saved = @{}
    foreach ($e in @(Get-ChildItem Env: | Where-Object { $_.Name -like 'PS2X_*' })) {
        $saved[$e.Name] = $e.Value
        [Environment]::SetEnvironmentVariable($e.Name, $null, 'Process')
    }
    try {
        if ($null -ne $Map) {
            foreach ($k in $Map.Keys) {
                $v = [string]$Map[$k]
                if ($v -eq "") { [Environment]::SetEnvironmentVariable($k, $null, 'Process') }
                else { [Environment]::SetEnvironmentVariable($k, $v, 'Process') }
            }
        }
        return (& $Action)
    } finally {
        foreach ($e in @(Get-ChildItem Env: | Where-Object { $_.Name -like 'PS2X_*' })) {
            [Environment]::SetEnvironmentVariable($e.Name, $null, 'Process')
        }
        foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], 'Process') }
    }
}

function Wait-ForIdleProcesses {
    param([int]$TimeoutSeconds)
    $names = @('ps2EntryRunner', 'cl', 'ninja', 'link')
    $deadline = (Get-Date).AddSeconds([Math]::Max(1, $TimeoutSeconds))
    while ($true) {
        $busy = @(Get-Process -Name $names -ErrorAction SilentlyContinue)
        if ($busy.Count -eq 0) { return $true }
        if ((Get-Date) -ge $deadline) {
            $ids = ($busy | ForEach-Object { "$($_.Name):$($_.Id)" }) -join ', '
            throw "busy: build/runner processes still active after ${TimeoutSeconds}s ($ids)"
        }
        Start-Sleep -Milliseconds 500
    }
}

# ---------------------------------------------------------------------------
# Log parser
# ---------------------------------------------------------------------------
function Parse-RunLogs {
    param(
        [string]$OutPath,
        [string]$ErrPath,
        [string[]]$CustomPatterns = @(),
        [switch]$CustomIgnoreCase
    )

    $state = [ordered]@{
        tick = [int64]0
        tick_last = [int64]0
        tick_any = [int64]0
        out_lines = 0
        err_lines = 0
        loadfile_count = 0
        loadfiles = @()
        missing_target_count = 0
        handlers = @{}
        handler_events = 0
        p1_max = 0
        p2_max = 0
        p1_last = 0
        p2_last = 0
        patch_applied = 0
        patch_applied_events = 0
        patch_verify_count = 0
        patch_verify_tick = 0
        patch_verify_mismatch = 0
        patch_errors = 0
        text_patch_count = 0
        present_upscaler = ""
        render_scale = ""
        audio_rate = 0
        mc_count = 0
        savestate_load_ok = -1
        savestate_blob_bytes = 0
        savestate_restored_tick = -1
        savestate_saved = $false
        error_count = 0
        error_lines = @()
        error_lines_truncated = $false
        custom_matches = @()
    }
    $loadfileSeen = New-Object System.Collections.Generic.HashSet[string]
    $loadfilesList = New-Object System.Collections.ArrayList
    $errorList = New-Object System.Collections.ArrayList
    $customCounts = @()
    $customSamples = @()
    $customRx = @()
    $customOpts = [System.Text.RegularExpressions.RegexOptions]::Compiled
    if ($CustomIgnoreCase) { $customOpts = $customOpts -bor [System.Text.RegularExpressions.RegexOptions]::IgnoreCase }
    foreach ($cp in $CustomPatterns) {
        $customCounts += 0
        $customSamples += ""
        $customRx += [regex]::new($cp, $customOpts)
    }

    $files = @(@{ name = 'out'; path = $OutPath }, @{ name = 'err'; path = $ErrPath })
    foreach ($f in $files) {
        if (-not (Test-Path -LiteralPath $f.path)) { continue }
        $fs = $null; $sr = $null
        try {
            $fs = New-Object System.IO.FileStream($f.path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
            $sr = New-Object System.IO.StreamReader($fs, [System.Text.Encoding]::UTF8)
            while ($null -ne ($line = $sr.ReadLine())) {
                if ($f.name -eq 'out') { $state.out_lines++ } else { $state.err_lines++ }

                if ($line.IndexOf('[run:tick]') -ge 0) {
                    foreach ($m in $rxRunTick.Matches($line)) {
                        $t = [int64]$m.Groups[1].Value
                        if ($t -gt $state.tick) { $state.tick = $t }
                        $state.tick_last = $t
                    }
                    foreach ($m in $rxTickP1P2.Matches($line)) {
                        $p1 = [int64]$m.Groups[1].Value
                        $p2 = [int64]$m.Groups[2].Value
                        if ($p1 -gt $state.p1_max) { $state.p1_max = $p1 }
                        if ($p2 -gt $state.p2_max) { $state.p2_max = $p2 }
                        $state.p1_last = $p1
                        $state.p2_last = $p2
                    }
                }
                if ($state.tick -eq 0 -or $line.IndexOf('tick=') -ge 0) {
                    foreach ($m in $rxTickAny.Matches($line)) {
                        $t = [int64]$m.Groups[1].Value
                        if ($t -gt $state.tick_any) { $state.tick_any = $t }
                    }
                }
                if ($line.IndexOf('loadfile') -ge 0) {
                    foreach ($m in $rxLoadfile.Matches($line)) {
                        $state.loadfile_count++
                        $mod = $m.Groups[1].Value
                        if ($loadfileSeen.Add($mod)) { [void]$loadfilesList.Add($mod) }
                    }
                }
                if ($line.IndexOf('missing-target') -ge 0) {
                    $state.missing_target_count += $rxMissing.Matches($line).Count
                }
                if ($line.IndexOf('handler=') -ge 0) {
                    foreach ($m in $rxHandler.Matches($line)) {
                        $h = Normalize-HexValue $m.Groups[1].Value
                        $state.handlers[$h] = 1 + [int]$state.handlers[$h]
                        $state.handler_events++
                    }
                }
                if ($line.IndexOf('[patch]') -ge 0) {
                    foreach ($m in $rxPatchApply.Matches($line)) {
                        $state.patch_applied += [int]$m.Groups[1].Value
                        $state.patch_applied_events++
                    }
                    foreach ($m in $rxPatchVerify.Matches($line)) {
                        $state.patch_verify_count += [int]$m.Groups[2].Value
                        $state.patch_verify_tick = [int64]$m.Groups[1].Value
                    }
                    $state.patch_verify_mismatch += $rxPatchMismatch.Matches($line).Count
                    $state.patch_errors += $rxPatchErr.Matches($line).Count
                }
                if ($line.IndexOf('[text-patch]') -ge 0) { $state.text_patch_count += $rxTextPatch.Matches($line).Count }
                if ($line.IndexOf('[present]') -ge 0) {
                    $m = $rxUpscaler.Match($line)
                    if ($m.Success) { $state.present_upscaler = $m.Groups[1].Value }
                }
                if ($line.IndexOf('[rs]') -ge 0) {
                    $m = $rxRenderScale.Match($line)
                    if ($m.Success) { $state.render_scale = $m.Groups[1].Value }
                }
                if ($line.IndexOf('audio_rate=') -ge 0) {
                    $ms = $rxAudioRate.Matches($line)
                    if ($ms.Count -gt 0) { $state.audio_rate = [int]$ms[$ms.Count - 1].Groups[1].Value }
                }
                if ($line.IndexOf('[MC]') -ge 0) { $state.mc_count += $rxMc.Matches($line).Count }
                if ($line.IndexOf('[savestate]') -ge 0) {
                    foreach ($m in $rxStateLoad.Matches($line)) {
                        $state.savestate_load_ok = [int]$m.Groups[2].Value
                    }
                    $mb = $rxBlobBytes.Match($line)
                    if ($mb.Success) { $state.savestate_blob_bytes = [int64]$mb.Groups[1].Value }
                    $m = $rxStateRestored.Match($line)
                    if ($m.Success) { $state.savestate_restored_tick = [int64]$m.Groups[1].Value }
                    if ($rxStateSaved.IsMatch($line)) { $state.savestate_saved = $true }
                }

                if ($rxErrorLine.IsMatch($line)) {
                    $state.error_count++
                    if ($errorList.Count -lt 50) {
                        $text = $line.Trim()
                        if ($text.Length -gt 240) { $text = $text.Substring(0, 240) + "..." }
                        [void]$errorList.Add("$($f.name): $text")
                    } else {
                        $state.error_lines_truncated = $true
                    }
                }

                for ($i = 0; $i -lt $customRx.Count; $i++) {
                    $c = $customRx[$i].Matches($line).Count
                    if ($c -gt 0) {
                        $customCounts[$i] = [int]$customCounts[$i] + $c
                        if ($null -eq $customSamples[$i]) {
                            $text = $line.Trim()
                            if ($text.Length -gt 200) { $text = $text.Substring(0, 200) + "..." }
                            $customSamples[$i] = "$($f.name): $text"
                        }
                    }
                }
            }
        } finally {
            if ($null -ne $sr) { $sr.Dispose() }
            elseif ($null -ne $fs) { $fs.Dispose() }
        }
    }

    if ($state.tick -eq 0 -and $state.tick_any -gt 0) { $state.tick = $state.tick_any }
    $state.loadfiles = @($loadfilesList)
    $state.error_lines = @($errorList)
    $customReport = @()
    for ($i = 0; $i -lt $CustomPatterns.Count; $i++) {
        $customReport += [ordered]@{
            pattern = $CustomPatterns[$i]
            count = [int]$customCounts[$i]
            sample = [string]$customSamples[$i]
        }
    }
    $state.custom_matches = $customReport
    return $state
}

# ---------------------------------------------------------------------------
# Runner functions
# ---------------------------------------------------------------------------
function Invoke-ViaRunGameScript {
    param([int]$RunSeconds, [string]$RunTag, [string]$RunExe, [string]$RunWorkDir, [string]$RunElfArg)
    if (-not (Test-Path -LiteralPath $runGameScript)) { throw "tools\run_game.ps1 not found: $runGameScript" }
    $psExe = (Get-Process -Id $PID).Path
    $rgArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $runGameScript,
        '-Seconds', [string]$RunSeconds, '-Tag', $RunTag, '-Exe', $RunExe, '-ElfArg', $RunElfArg, '-WorkDir', $RunWorkDir)
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $output = & $psExe @rgArgs 2>&1 | Out-String
    $clock.Stop()
    $exitedEarly = $false
    $exitCode = 'unknown'
    $m = [regex]::Match($output, 'exited_early=(\w+)\s+exit_code=(\S*)')
    if ($m.Success) {
        $exitedEarly = ($m.Groups[1].Value -eq 'True')
        $exitCode = $m.Groups[2].Value
        if (-not $exitCode) { $exitCode = 'unknown' }
    } elseif ($LASTEXITCODE -ne $null -and $LASTEXITCODE -ne 0) {
        $exitedEarly = $true
        $exitCode = [string]$LASTEXITCODE
    }
    return [ordered]@{
        exited_early = $exitedEarly
        exit_code = $exitCode
        stop_reason = $(if ($exitedEarly) { 'exited' } else { 'timeout' })
        elapsed_ms = $clock.ElapsedMilliseconds
        used_run_game_ps1 = $true
        launcher_output = $output
    }
}

function Invoke-InlineRunner {
    param(
        [int]$RunSeconds, [string]$RunTag, [string]$RunExe, [string]$RunWorkDir, [string]$RunElfArg,
        [int]$StopAtTick, [string]$StopPattern
    )
    $outPath = Join-Path $scriptRoot "$RunTag.out"
    $errPath = Join-Path $scriptRoot "$RunTag.err"
    Remove-Item -LiteralPath $outPath, $errPath -ErrorAction SilentlyContinue
    $proc = Start-Process -FilePath $RunExe -ArgumentList $RunElfArg -WorkingDirectory $RunWorkDir `
        -RedirectStandardOutput $outPath -RedirectStandardError $errPath -PassThru
    $stopRx = $null
    if ($StopPattern) { $stopRx = [regex]::new($StopPattern) }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $exitedEarly = $false
    $stopReason = 'timeout'
    $posOut = 0L
    $posErr = 0L
    $acc = New-Object System.Text.StringBuilder
    try {
        while ($true) {
            if ($proc.HasExited) { $exitedEarly = $true; $stopReason = 'exited'; break }
            $chunkOut = Read-AppendedText -Path $outPath -Position ([ref]$posOut)
            $chunkErr = Read-AppendedText -Path $errPath -Position ([ref]$posErr)
            if ($chunkOut) { [void]$acc.Append($chunkOut) }
            if ($chunkErr) { [void]$acc.Append($chunkErr) }
            $text = $acc.ToString()
            if ($StopAtTick -gt 0) {
                $ms = $rxRunTick.Matches($text)
                if ($ms.Count -gt 0) {
                    $lastTick = [int64]$ms[$ms.Count - 1].Groups[1].Value
                    if ($lastTick -ge $StopAtTick) { $stopReason = 'until_tick'; break }
                }
            }
            if ($null -ne $stopRx) {
                if ($stopRx.IsMatch($text)) { $stopReason = 'until_pattern'; break }
            }
            if ($clock.Elapsed.TotalSeconds -ge $RunSeconds) { $stopReason = 'timeout'; break }
            Start-Sleep -Milliseconds 250
        }
    } finally {
        if (-not $proc.HasExited) {
            try { $proc.Kill() } catch [System.InvalidOperationException] { }
            try { [void]$proc.WaitForExit(5000) } catch { }
        } else {
            try { [void]$proc.WaitForExit(1000) } catch { }
        }
    }
    $clock.Stop()
    $exitCode = 'killed'
    if ($exitedEarly) {
        try { $exitCode = [string]$proc.ExitCode } catch { $exitCode = 'unknown' }
    }
    try { $proc.Dispose() } catch { }
    return [ordered]@{
        exited_early = $exitedEarly
        exit_code = $exitCode
        stop_reason = $stopReason
        elapsed_ms = $clock.ElapsedMilliseconds
        used_run_game_ps1 = $false
    }
}

function Read-AppendedText {
    param([string]$Path, [ref]$Position)
    if (-not (Test-Path -LiteralPath $Path)) { return "" }
    try {
        $fs = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
        try {
            $len = $fs.Length
            if ($len -le $Position.Value) { return "" }
            [void]$fs.Seek($Position.Value, [System.IO.SeekOrigin]::Begin)
            $count = [int]($len - $Position.Value)
            $buf = New-Object byte[] $count
            $total = 0
            while ($total -lt $count) {
                $n = $fs.Read($buf, $total, $count - $total)
                if ($n -le 0) { break }
                $total += $n
            }
            $Position.Value = $Position.Value + $total
            return [System.Text.Encoding]::UTF8.GetString($buf, 0, $total)
        } finally { $fs.Dispose() }
    } catch {
        return ""
    }
}

# ---------------------------------------------------------------------------
# Checks / report helpers
# ---------------------------------------------------------------------------
function New-Check {
    param([string]$Name, [bool]$Pass, [string]$Expected, [string]$Actual, [string]$Detail = "")
    return [ordered]@{ name = $Name; pass = $Pass; expected = $Expected; actual = $Actual; detail = $Detail }
}

function Format-MetricsText {
    param($Metrics)
    $lines = @()
    $lines += "  tick                : $($Metrics.tick) (last=$($Metrics.tick_last))"
    $lines += "  loadfile_count      : $($Metrics.loadfile_count) [" + (@($Metrics.loadfiles) -join ', ') + "]"
    $lines += "  missing_target      : $($Metrics.missing_target_count)"
    $hdesc = @()
    foreach ($h in @($Metrics.handlers)) { $hdesc += "$($h.handler) x$($h.count)" }
    $lines += "  handlers            : " + $(if ($hdesc.Count) { $hdesc -join ', ' } else { '(none)' })
    $lines += "  p1_max / p2_max     : $($Metrics.p1_max) / $($Metrics.p2_max) (last $($Metrics.p1_last) / $($Metrics.p2_last))"
    $lines += "  patch_applied       : $($Metrics.patch_applied) (events=$($Metrics.patch_applied_events), verify_count=$($Metrics.patch_verify_count), mismatch=$($Metrics.patch_verify_mismatch), errors=$($Metrics.patch_errors))"
    $lines += "  savestate_load_ok   : $($Metrics.savestate_load_ok), restored_tick=$($Metrics.savestate_restored_tick), blob_bytes=$($Metrics.savestate_blob_bytes)"
    $lines += "  error_lines         : $($Metrics.error_count)"
    if ($Metrics.present_upscaler) { $lines += "  present_upscaler    : $($Metrics.present_upscaler)" }
    if ($Metrics.render_scale) { $lines += "  render_scale        : $($Metrics.render_scale)" }
    if ($Metrics.audio_rate) { $lines += "  audio_rate          : $($Metrics.audio_rate)" }
    if ($Metrics.text_patch_count) { $lines += "  text_patch_count    : $($Metrics.text_patch_count)" }
    if ($Metrics.mc_count) { $lines += "  mc_count            : $($Metrics.mc_count)" }
    return $lines
}

function Build-TextReport {
    param($Report)
    $lines = @()
    $lines += "verify_harness report"
    $lines += "====================="
    $lines += "command   : $($Report.command)"
    $lines += "result    : $($Report.result) ($($Report.checks_passed)/$($Report.checks_total) checks)"
    $lines += "started   : $($Report.started_utc)"
    $lines += "duration  : $([math]::Round($Report.duration_ms / 1000.0, 2)) s"
    if ($Report.Contains('exe')) { $lines += "exe       : $($Report.exe)" }
    if ($Report.Contains('run')) {
        $lines += "run       : exited_early=$($Report.run.exited_early) exit_code=$($Report.run.exit_code) stop_reason=$($Report.run.stop_reason) elapsed_ms=$($Report.run.elapsed_ms) via_run_game=$($Report.run.used_run_game_ps1)"
    }
    if ($Report.Contains('env') -and $Report.env.Count -gt 0) {
        $envPairs = @()
        foreach ($k in $Report.env.Keys) { $envPairs += "$k=$($Report.env[$k])" }
        $lines += "env       : $($envPairs -join '; ')"
    }
    if ($Report.Contains('logs')) {
        $lines += "logs      : out=$($Report.logs.out) err=$($Report.logs.err) kept=$($Report.logs.kept)"
    }
    if ($Report.Contains('savestate_blob') -and $null -ne $Report.savestate_blob) {
        $b = $Report.savestate_blob
        $lines += "state blob: path=$($b.path) bytes=$($b.bytes) magic=$($b.magic) header_version=$($b.header_version) tick=$($b.tick)"
    }
    if ($Report.Contains('metrics') -and $null -ne $Report.metrics) {
        $lines += "metrics   :"
        $lines += Format-MetricsText -Metrics $Report.metrics
        foreach ($cm in @($Report.metrics.custom_matches)) {
            $lines += "  pattern '$($cm.pattern)' : $($cm.count)"
        }
        if ($Report.metrics.error_lines.Count -gt 0) {
            $lines += "error lines (first $($Report.metrics.error_lines.Count)):"
            foreach ($el in $Report.metrics.error_lines) { $lines += "  $el" }
        }
    }
    $lines += "checks    :"
    foreach ($c in $Report.checks) {
        $tag = if ($c.pass) { "PASS" } else { "FAIL" }
        $detail = if ($c.detail) { " ($($c.detail))" } else { "" }
        $lines += "  [$tag] $($c.name): expected=$($c.expected) actual=$($c.actual)$detail"
    }
    $lines += "result    : $($Report.result)"
    return ($lines -join "`r`n")
}

function Write-VerifyReport {
    param($Report, [string]$Format, [string]$ReportPath)
    $written = @()
    if ($NoReport) { return $written }
    $fmt = $Format
    $basePath = $ReportPath
    if (-not $basePath) {
        if ($fmt -eq 'text') { $basePath = Join-Path $env:TEMP 'verify_report.txt' }
        else { $basePath = Join-Path $env:TEMP 'verify_report.json' }
    }
    if ($fmt -eq 'json' -or $fmt -eq 'both') {
        $jsonPath = $basePath
        if ($fmt -eq 'both' -and $jsonPath.ToLowerInvariant().EndsWith('.txt')) {
            $jsonPath = [System.IO.Path]::ChangeExtension($jsonPath, '.json')
        }
        Write-Utf8File -Path $jsonPath -Text ($Report | ConvertTo-Json -Depth 10)
        $written += $jsonPath
    }
    if ($fmt -eq 'text' -or $fmt -eq 'both') {
        $textPath = $basePath
        if ($fmt -eq 'both') {
            if ($textPath.ToLowerInvariant().EndsWith('.json')) { $textPath = [System.IO.Path]::ChangeExtension($textPath, '.txt') }
            elseif (-not $textPath.ToLowerInvariant().EndsWith('.txt')) { $textPath = $textPath + '.txt' }
        }
        Write-Utf8File -Path $textPath -Text (Build-TextReport -Report $Report)
        $written += $textPath
    }
    return $written
}

function New-BaseReport {
    param([string]$Cmd)
    return [ordered]@{
        schema = 1
        tool = "tools/verify_harness.ps1"
        command = $Cmd
        started_utc = $verifyStartUtc.ToString("o")
        duration_ms = 0
        repo_root = $scriptRoot
        result = "FAIL"
        checks_passed = 0
        checks_total = 0
        checks = @()
    }
}

function Complete-Report {
    param($Report, $Checks)
    $Report.checks = @($Checks)
    $passed = 0
    foreach ($c in $Report.checks) { if ($c.pass) { $passed++ } }
    $Report.checks_passed = $passed
    $Report.checks_total = @($Report.checks).Count
    $Report.result = if ($passed -eq $Report.checks_total -and $Report.checks_total -gt 0) { "PASS" } else { "FAIL" }
    $verifyClock.Stop()
    $Report.duration_ms = $verifyClock.ElapsedMilliseconds
    return $Report
}

function Show-Checks {
    param($Report)
    foreach ($c in $Report.checks) {
        $tag = if ($c.pass) { "PASS" } else { "FAIL" }
        $detail = if ($c.detail) { " ($($c.detail))" } else { "" }
        Write-Host ("  [{0}] {1}: expected={2} actual={3}{4}" -f $tag, $c.name, $c.expected, $c.actual, $detail)
    }
}

function Get-Sha256OrEmpty {
    param([string]$Path)
    try {
        if (Test-Path -LiteralPath $Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
    } catch { }
    return ""
}

function Read-SavestateHeaderInfo {
    param([string]$Path)
    $info = [ordered]@{ path = $Path; bytes = 0; magic = ""; header_version = -1; header_size = 0; tick = -1; looks_legacy_v1 = $false }
    try {
        $fi = Get-Item -LiteralPath $Path -ErrorAction Stop
        $info.bytes = $fi.Length
        if ($fi.Length -ge 56) {
            $fs = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
            try {
                $buf = New-Object byte[] 56
                $read = $fs.Read($buf, 0, 56)
                if ($read -ge 56) {
                    $info.magic = [System.Text.Encoding]::ASCII.GetString($buf, 0, 8)
                    $info.header_version = [int][BitConverter]::ToUInt32($buf, 8)
                    $info.header_size = [int][BitConverter]::ToUInt32($buf, 12)
                    $info.tick = [int64][BitConverter]::ToUInt64($buf, 48)
                    if ($info.magic -eq 'PS2XSNP1' -and $info.header_version -lt 2) { $info.looks_legacy_v1 = $true }
                }
            } finally { $fs.Dispose() }
        }
    } catch { }
    return $info
}

# ---------------------------------------------------------------------------
# Command: help
# ---------------------------------------------------------------------------
$usage = @"
tools\verify_harness.ps1 - repeatable verification checks

USAGE
  powershell -File tools\verify_harness.ps1 smoke [-Seconds 20] [-Tag name] [-Exe path] [-WorkDir path]
  powershell -File tools\verify_harness.ps1 recipe [-EnvFile env.json] [-Env @{K='V'} | -Env 'K=V;K2=V2']
      [-Seconds 120] [-UntilTick N] [-UntilPattern regex]
      [-ExpectHandler 0x166360] [-MinP1 N] [-MinP2 N] [-ExpectPattern regex]
      [-MinPatchApplied N] [-MinLoadfile N] [-MinTick N] [-MaxMissingTarget N]
  powershell -File tools\verify_harness.ps1 load-state <state.bin> [-Seconds 20] [-EnvFile env.json]
      [-ExpectHandler 0x166360] [-ExpectPattern regex] [-MinP1 N] [-MinP2 N]
  powershell -File tools\verify_harness.ps1 grep <log> <pattern> [<pattern>...] [-Any] [-MinCount N] [-IgnoreCase]
  powershell -File tools\verify_harness.ps1 assert <log> -Pattern <regex> [-NotPattern <regex>] [-MinCount N]

COMMON
  -ReportPath <file>   Report output path (default: %TEMP%\verify_report.json; .txt for -Format text)
  -Format json|text|both (default json)
  -KeepLogs            Keep <Tag>.out/.err in the repo root (default: harness deletes its own tag logs)
  -WaitIdle            Wait for other ps2EntryRunner/cl/ninja/link processes before launching (never kills them)
  -IgnoreErrorLines    Do not fail on detected crash/error lines (for diagnostics)
  -AllowEarlyExit      Treat early exit with code 0 as acceptable

EXIT CODES
  0 PASS, 1 check failed, 2 usage or launch error
"@

if ($Command -eq "help" -or $Command -eq "-h" -or $Command -eq "--help") {
    Write-Host $usage
    exit 0
}

# ---------------------------------------------------------------------------
# Command: grep / assert (existing log scanning)
# ---------------------------------------------------------------------------
if ($Command -eq "grep" -or $Command -eq "assert") {
    $logPath = $Target
    if (-not $logPath) { Write-Host "usage: verify_harness.ps1 $Command <log> <patterns>"; exit 2 }
    $resolved = Resolve-RepoOrCwdPath -Path $logPath -Root (Get-Location).Path
    if (-not (Test-Path -LiteralPath $resolved)) {
        $resolved2 = Resolve-RepoOrCwdPath -Path $logPath -Root $scriptRoot
        if (Test-Path -LiteralPath $resolved2) { $resolved = $resolved2 }
    }
    $report = New-BaseReport -Cmd $Command
    $checks = @()
    if (-not (Test-Path -LiteralPath $resolved)) {
        $checks += New-Check -Name "log_exists" -Pass $false -Expected "file exists" -Actual $logPath
        $report.log = $resolved
        $report = Complete-Report -Report $report -Checks $checks
        Show-Checks -Report $report
        $written = Write-VerifyReport -Report $report -Format $Format -ReportPath $ReportPath
        foreach ($w in $written) { Write-Host "[verify] report: $w" }
        Write-Host "VERIFY FAIL"
        exit 1
    }
    $patterns = @()
    foreach ($p in @($Pattern) + @($Rest)) { if ($p) { $patterns += $p } }
    if ($patterns.Count -eq 0) { Write-Host "usage: verify_harness.ps1 $Command <log> <patterns>"; exit 2 }
    $notPatterns = @($NotPattern | Where-Object { $_ })
    $opts = [System.Text.RegularExpressions.RegexOptions]::Compiled
    if ($IgnoreCase) { $opts = $opts -bor [System.Text.RegularExpressions.RegexOptions]::IgnoreCase }
    $rxList = @()
    $counts = @()
    $samples = @()
    try {
        foreach ($p in $patterns) { $rxList += [regex]::new($p, $opts); $counts += 0; $samples += "" }
        $notRx = @()
        foreach ($p in $notPatterns) { $notRx += [regex]::new($p, $opts) }
        $notCounts = @()
        foreach ($p in $notPatterns) { $notCounts += 0 }
        $fs = New-Object System.IO.FileStream($resolved, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
        try {
            $sr = New-Object System.IO.StreamReader($fs, [System.Text.Encoding]::UTF8)
            try {
                $lineNo = 0
                while ($null -ne ($line = $sr.ReadLine())) {
                    $lineNo++
                    for ($i = 0; $i -lt $rxList.Count; $i++) {
                        $c = $rxList[$i].Matches($line).Count
                        if ($c -gt 0) {
                            $counts[$i] = [int]$counts[$i] + $c
                            if (-not $samples[$i]) {
                                $t = $line.Trim(); if ($t.Length -gt 200) { $t = $t.Substring(0, 200) + "..." }
                                $samples[$i] = "line ${lineNo}: $t"
                            }
                        }
                    }
                    for ($i = 0; $i -lt $notRx.Count; $i++) {
                        if ($notRx[$i].IsMatch($line)) { $notCounts[$i] = [int]$notCounts[$i] + 1 }
                    }
                }
            } finally { $sr.Dispose() }
        } finally { $fs.Dispose() }
    } catch {
        Write-Host "ERROR: invalid pattern or unreadable log: $($_.Exception.Message)"
        exit 2
    }

    $patternRows = @()
    for ($i = 0; $i -lt $patterns.Count; $i++) {
        $patternRows += [ordered]@{ pattern = $patterns[$i]; count = [int]$counts[$i]; sample = [string]$samples[$i] }
    }
    $notRows = @()
    for ($i = 0; $i -lt $notPatterns.Count; $i++) {
        $notRows += [ordered]@{ pattern = $notPatterns[$i]; count = [int]$notCounts[$i] }
    }
    $report.log = $resolved
    $report.patterns = $patternRows
    $report.not_patterns = $notRows
    $report.min_count = $MinCount

    if ($notPatterns.Count -gt 0) {
        for ($i = 0; $i -lt $notPatterns.Count; $i++) {
            $ok = ([int]$notCounts[$i] -eq 0)
            $checks += New-Check -Name "not_pattern[$($notPatterns[$i])]" -Pass $ok -Expected "count=0" -Actual "count=$($notCounts[$i])"
        }
    }
    if ($Any) {
        $maxCount = 0
        foreach ($c in $counts) { if ([int]$c -gt $maxCount) { $maxCount = [int]$c } }
        $checks += New-Check -Name "any_pattern" -Pass ($maxCount -ge $MinCount) -Expected "any count>=$MinCount" -Actual "max_count=$maxCount"
    } else {
        for ($i = 0; $i -lt $patterns.Count; $i++) {
            $checks += New-Check -Name "pattern[$($patterns[$i])]" -Pass ([int]$counts[$i] -ge $MinCount) -Expected "count>=$MinCount" -Actual "count=$($counts[$i])"
        }
    }

    $report = Complete-Report -Report $report -Checks $checks
    Write-Host "[verify] $Command log=$resolved"
    foreach ($row in $patternRows) {
        Write-Host ("  pattern '{0}': count={1}" -f $row.pattern, $row.count)
        if ($row.sample) { Write-Host "    $($row.sample)" }
    }
    foreach ($row in $notRows) { Write-Host ("  not-pattern '{0}': count={1}" -f $row.pattern, $row.count) }
    Show-Checks -Report $report
    $written = Write-VerifyReport -Report $report -Format $Format -ReportPath $ReportPath
    foreach ($w in $written) { Write-Host "[verify] report: $w" }
    Write-Host ("VERIFY {0}" -f $report.result)
    if ($report.result -eq "PASS") { exit 0 } else { exit 1 }
}

if ($Command -ne "smoke" -and $Command -ne "recipe" -and $Command -ne "load-state") {
    Write-Host "unknown command '$Command'`n"
    Write-Host $usage
    exit 2
}

# ---------------------------------------------------------------------------
# Run commands: preflight
# ---------------------------------------------------------------------------
if ($Seconds -le 0) {
    $Seconds = if ($Command -eq "recipe") { 120 } else { 20 }
}
if ($MinTick -lt 0) { $MinTick = 1 }
if (-not $Tag) { $Tag = "verify_${Command}_${stamp}_$PID" }

try {
    if (-not (Test-Path -LiteralPath $Exe)) { throw "exe not found: $Exe" }
    if (-not (Test-Path -LiteralPath $WorkDir)) { throw "workDir not found: $WorkDir" }
    if ($Command -eq "smoke" -and ($EnvFile -or $null -ne $Env)) {
        throw "smoke runs with the base environment; pass -Env/-EnvFile to recipe or load-state instead"
    }
    $envMap = Convert-EnvInputToMap -EnvObject $Env -EnvFile $EnvFile -Root $scriptRoot
    foreach ($p in @($ExpectPattern) + @($UntilPattern) + @($Pattern) + @($NotPattern)) {
        if ($p) { $null = [regex]::new([string]$p) }
    }
} catch {
    Write-Host "ERROR: $($_.Exception.Message)"
    exit 2
}

if ($Command -eq "load-state") {
    if (-not $Target) { Write-Host "load-state requires a savestate path: verify_harness.ps1 load-state <path>"; exit 2 }
    $Target = Resolve-RepoOrCwdPath -Path $Target -Root (Get-Location).Path
    if (-not (Test-Path -LiteralPath $Target)) {
        $alt = Resolve-RepoOrCwdPath -Path $Target -Root $scriptRoot
        if (Test-Path -LiteralPath $alt) { $Target = $alt }
    }
}

if ($WaitIdle) {
    try {
        [void](Wait-ForIdleProcesses -TimeoutSeconds $WaitTimeoutSeconds)
    } catch {
        Write-Host "ERROR: $($_.Exception.Message)"
        exit 2
    }
}

# Defaults per command
if ($MinLoadfile -lt 0) { $MinLoadfile = if ($Command -eq "load-state") { 0 } else { 9 } }
$blobInfo = $null
if ($Command -eq "load-state") {
    $blobInfo = Read-SavestateHeaderInfo -Path $Target
    $envMap['PS2X_LOAD_STATE'] = $Target   # explicit argument wins over Env
}

# ---------------------------------------------------------------------------
# Execute run
# ---------------------------------------------------------------------------
$outPath = Join-Path $scriptRoot "$Tag.out"
$errPath = Join-Path $scriptRoot "$Tag.err"
$clearedEnvNames = @(Get-PreExistingPs2xEnvNames)
$runResult = $null
$checks = @()
$report = New-BaseReport -Cmd $Command
$report.exe = $Exe
$report.exe_sha256 = Get-Sha256OrEmpty -Path $Exe
$report.work_dir = $WorkDir
$report.tag = $Tag
$report.seconds_requested = $Seconds
$report.env = $envMap
$report.cleared_ps2x_env = $clearedEnvNames
if ($null -ne $blobInfo) { $report.savestate_blob = $blobInfo }

$useInline = ($UntilTick -gt 0 -or $UntilPattern)

if ($Command -eq "load-state" -and -not (Test-Path -LiteralPath $Target)) {
    $checks += New-Check -Name "state_file_exists" -Pass $false -Expected "file exists" -Actual $Target
    $report.logs = [ordered]@{ out = $outPath; err = $errPath; kept = $false }
    $report = Complete-Report -Report $report -Checks $checks
    Write-Host ("[verify] load-state state file not found: {0}" -f $Target)
    Show-Checks -Report $report
    $written = Write-VerifyReport -Report $report -Format $Format -ReportPath $ReportPath
    foreach ($w in $written) { Write-Host "[verify] report: $w" }
    Write-Host ("VERIFY {0} ({1}/{2} checks)" -f $report.result, $report.checks_passed, $report.checks_total)
    exit 1
}

try {
    $runResult = Invoke-WithIsolatedGameEnv -Map $envMap -Action {
        if ($useInline) {
            Invoke-InlineRunner -RunSeconds $Seconds -RunTag $Tag -RunExe $Exe -RunWorkDir $WorkDir -RunElfArg $ElfArg -StopAtTick $UntilTick -StopPattern $UntilPattern
        } else {
            Invoke-ViaRunGameScript -RunSeconds $Seconds -RunTag $Tag -RunExe $Exe -RunWorkDir $WorkDir -RunElfArg $ElfArg
        }
    }
} catch {
    Write-Host "ERROR: launch failed: $($_.Exception.Message)"
    exit 2
}

# ---------------------------------------------------------------------------
# Parse logs and evaluate checks
# ---------------------------------------------------------------------------
$customPatterns = @()
foreach ($ep in @($ExpectPattern | Where-Object { $_ })) { $customPatterns += $ep }
if ($UntilPattern -and ($customPatterns -notcontains $UntilPattern)) { $customPatterns += $UntilPattern }
$metrics = Parse-RunLogs -OutPath $outPath -ErrPath $errPath -CustomPatterns $customPatterns
$handlersSorted = @()
$handlerKeys = @($metrics.handlers.Keys | Sort-Object)
foreach ($hk in $handlerKeys) {
    $handlersSorted += [ordered]@{ handler = $hk; count = [int]$metrics.handlers[$hk] }
}
$metrics.handlers = $handlersSorted
$report.metrics = $metrics
$report.run = $runResult
$report.logs = [ordered]@{ out = $outPath; err = $errPath; kept = [bool]$KeepLogs }
$report.until_tick = $UntilTick
$report.until_pattern = $UntilPattern

# Process / crash checks
$earlyOk = (-not $runResult.exited_early) -or ($AllowEarlyExit -and ([string]$runResult.exit_code -eq "0"))
$checks += New-Check -Name "no_early_exit" -Pass $earlyOk `
    -Expected $(if ($AllowEarlyExit) { "runs to stop or exits 0" } else { "runs to stop (exited_early=false)" }) `
    -Actual ("exited_early=$($runResult.exited_early) exit_code=$($runResult.exit_code) stop=$($runResult.stop_reason)")

if (-not $IgnoreErrorLines) {
    $errPass = ($metrics.error_count -eq 0)
    $errDetail = ""
    if (-not $errPass -and $metrics.error_lines.Count -gt 0) { $errDetail = "first: $($metrics.error_lines[0])" }
    $checks += New-Check -Name "no_crash_or_error_lines" -Pass $errPass -Expected "error_lines=0" -Actual "error_lines=$($metrics.error_count)" -Detail $errDetail
}

# Common boot/execution checks
$checks += New-Check -Name "missing_target==0" -Pass ($metrics.missing_target_count -le $MaxMissingTarget) `
    -Expected "<=$MaxMissingTarget" -Actual "$($metrics.missing_target_count)"
$checks += New-Check -Name "loadfile_count>=$MinLoadfile" -Pass ($metrics.loadfile_count -ge $MinLoadfile) `
    -Expected ">=$MinLoadfile" -Actual "$($metrics.loadfile_count)"
$checks += New-Check -Name "tick>=$MinTick" -Pass ($metrics.tick -ge $MinTick) -Expected ">=$MinTick" -Actual "$($metrics.tick)"

if ($Command -eq "smoke") {
    # Base smoke is fully described by the common checks above.
}

if ($Command -eq "recipe" -or $Command -eq "load-state") {
    if ($UntilTick -gt 0) {
        $checks += New-Check -Name "reached_until_tick" -Pass ($metrics.tick -ge $UntilTick) -Expected ">=$UntilTick" -Actual "$($metrics.tick)"
    }
    if ($UntilPattern) {
        $m = $metrics.custom_matches | Where-Object { $_.pattern -eq $UntilPattern } | Select-Object -First 1
        $cnt = if ($m) { [int]$m.count } else { 0 }
        $checks += New-Check -Name "reached_until_pattern" -Pass ($cnt -ge 1) -Expected ">=1" -Actual "$cnt" -Detail $UntilPattern
    }
    foreach ($eh in @($ExpectHandler | Where-Object { $_ })) {
        $norm = Normalize-HexValue $eh
        $seen = $metrics.handlers | Where-Object { $_.handler -eq $norm } | Select-Object -First 1
        $cnt = if ($seen) { [int]$seen.count } else { 0 }
        $checks += New-Check -Name "handler_seen[$norm]" -Pass ($cnt -ge 1) -Expected ">=1" -Actual "$cnt"
    }
    if ($MinP1 -ge 0) {
        $checks += New-Check -Name "p1>=$MinP1" -Pass ($metrics.p1_max -ge $MinP1) -Expected ">=$MinP1" -Actual "$($metrics.p1_max)"
    }
    if ($MinP2 -ge 0) {
        $checks += New-Check -Name "p2>=$MinP2" -Pass ($metrics.p2_max -ge $MinP2) -Expected ">=$MinP2" -Actual "$($metrics.p2_max)"
    }
    foreach ($ep in @($ExpectPattern | Where-Object { $_ })) {
        $row = $metrics.custom_matches | Where-Object { $_.pattern -eq $ep } | Select-Object -First 1
        $cnt = if ($row) { [int]$row.count } else { 0 }
        $checks += New-Check -Name "expect_pattern[$ep]" -Pass ($cnt -ge 1) -Expected ">=1" -Actual "$cnt"
    }
    if ($MinPatchApplied -ge 0) {
        $checks += New-Check -Name "patch_applied>=$MinPatchApplied" -Pass ($metrics.patch_applied -ge $MinPatchApplied) -Expected ">=$MinPatchApplied" -Actual "$($metrics.patch_applied)"
    }
}

if ($Command -eq "load-state") {
    $checks += New-Check -Name "state_file_exists" -Pass (Test-Path -LiteralPath $Target) -Expected "file exists" -Actual $Target
    $loadDetail = ""
    if ($blobInfo -and $blobInfo.looks_legacy_v1) { $loadDetail = "legacy v1 header: current runtime expects blob v2 (header version 2)" }
    $checks += New-Check -Name "savestate_load_ok" -Pass ($metrics.savestate_load_ok -eq 1) `
        -Expected "[savestate] load file=... ok=1" -Actual "ok=$($metrics.savestate_load_ok)" -Detail $loadDetail
    $checks += New-Check -Name "savestate_restored_tick" -Pass ($metrics.savestate_restored_tick -gt 0) `
        -Expected "load restored tick>0" -Actual "$($metrics.savestate_restored_tick)"
}

# Keep logs / cleanup own tag only
if (-not $KeepLogs) {
    Remove-Item -LiteralPath $outPath, $errPath -ErrorAction SilentlyContinue
    $report.logs.kept = $false
}

$report = Complete-Report -Report $report -Checks $checks

# Console summary
Write-Host ("[verify] {0} tag={1} seconds={2} exe={3}" -f $Command, $Tag, $Seconds, $Exe)
if ($blobInfo) {
    Write-Host ("[verify] state blob magic={0} header_version={1} bytes={2} tick={3}{4}" -f $blobInfo.magic, $blobInfo.header_version, $blobInfo.bytes, $blobInfo.tick, $(if ($blobInfo.looks_legacy_v1) { " (LEGACY v1 header; current runtime expects blob v2 / header version 2)" } else { "" }))
}
if ($runResult.exited_early) {
    Write-Host ("[verify] process exited before stop: exit_code={0} after {1} ms" -f $runResult.exit_code, $runResult.elapsed_ms)
}
Write-Host ("[verify] tick={0} loadfile={1} missing-target={2} p1_max={3} p2_max={4} handlers={5} errors={6}" -f `
    $metrics.tick, $metrics.loadfile_count, $metrics.missing_target_count, $metrics.p1_max, $metrics.p2_max, `
    $(if ($handlersSorted.Count) { ($handlersSorted | ForEach-Object { "$($_.handler)x$($_.count)" }) -join ',' } else { "none" }), $metrics.error_count)
foreach ($el in @($metrics.error_lines | Select-Object -First 5)) { Write-Host "  error: $el" }
Show-Checks -Report $report
$written = Write-VerifyReport -Report $report -Format $Format -ReportPath $ReportPath
foreach ($w in $written) { Write-Host "[verify] report: $w" }
Write-Host ("VERIFY {0} ({1}/{2} checks)" -f $report.result, $report.checks_passed, $report.checks_total)
if ($report.result -eq "PASS") { exit 0 } else { exit 1 }
