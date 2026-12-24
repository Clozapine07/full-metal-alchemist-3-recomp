# Runs the recompiled game for N seconds, captures stdout/stderr, kills it, and
# summarizes the result. Read-only with respect to the build tree.
#
#   powershell -File tools\run_game.ps1 [-Seconds 45] [-Tag run2] [-Exe path]
#   powershell -File tools\run_game.ps1 -StockMips     # opt into the older
#                                                      # stock-MIPS export build
#
# The default target is build\game_r5900 (the R5900 / EmotionEngine export), which
# is the only build whose dispatch table covers the entry preamble. build\game was
# produced from the rejected stock-MIPS export and still dies on the 0x10008C jump.
param(
    [int]$Seconds = 45,
    [string]$Tag = "run",
    [string]$Exe = "",
    [string]$ElfArg = "SLPM_660.73",
    [string]$WorkDir = "",
    [switch]$StockMips
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$defaultBuild = if ($StockMips) { "build\game" } else { "build\game_r5900" }
if (-not $Exe) { $Exe = Join-Path $root "$defaultBuild\ps2x_build\ps2xRuntime\ps2EntryRunner.exe" }
if (-not $WorkDir) { $WorkDir = Join-Path $root "game" }
if (-not (Test-Path $Exe)) { throw "E: exe not found: $Exe" }

$out = Join-Path $root "$Tag.out"
$err = Join-Path $root "$Tag.err"
Remove-Item $out, $err -ErrorAction SilentlyContinue

$p = Start-Process -FilePath $Exe -ArgumentList $ElfArg -WorkingDirectory $WorkDir `
    -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
Start-Sleep -Seconds $Seconds
$exitedEarly = $p.HasExited
if (-not $exitedEarly) { $p.Kill(); Start-Sleep -Seconds 2 }

"exited_early=$exitedEarly exit_code=$(if ($exitedEarly) { $p.ExitCode } else { 'killed' })"
"stdout=$out lines=$((Get-Content $out -ErrorAction SilentlyContinue).Count)"
"stderr=$err lines=$((Get-Content $err -ErrorAction SilentlyContinue).Count)"
"--- stderr ---"
Get-Content $err -ErrorAction SilentlyContinue
"--- stdout tail ---"
Get-Content $out -ErrorAction SilentlyContinue | Select-Object -Last 20
