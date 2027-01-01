# Run a child executable with a deadline and uniquely named log directory.
# The runner stops only its direct child, not the entire descendant process tree.
# -Arguments is a raw Windows command line; quote paths containing spaces as needed.
# Only explicitly selected environment flags are recorded. Do not select secrets.
# -RecordArguments opt-in may store sensitive arguments; leave off unless safe.
# -HashExe records the SHA-256 before launch; it does not lock the executable.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [string]$Arguments = '',
    [string]$WorkDir = '',
    [string]$OutputRoot = (Join-Path ([System.IO.Path]::GetTempPath()) 'isolated-runs'),
    [ValidateRange(1, 86400)][int]$Seconds = 45,
    [string]$Label = '',
    [string]$Revision = '',
    [string[]]$CaptureEnv = @(),
    [switch]$HashExe,
    [switch]$RecordArguments
)
$ErrorActionPreference = 'Stop'
$exePath = (Resolve-Path -LiteralPath $Exe).ProviderPath
if (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) { throw 'Exe must be a file' }
if (-not $WorkDir) { $WorkDir = Split-Path -Parent $exePath }
$workPath = (Resolve-Path -LiteralPath $WorkDir).ProviderPath
if (-not (Test-Path -LiteralPath $workPath -PathType Container)) { throw 'WorkDir must be a directory' }
$envFlags = [ordered]@{}
foreach ($name in $CaptureEnv) {
    if ($name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw "Invalid environment variable name: $name" }
    if ($name -match '(?i)SECRET|TOKEN|PASSWORD|CREDENTIAL|API_?KEY|PRIVATE_?KEY') { throw "Refusing to record a potentially sensitive environment variable: $name" }
    $envFlags[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
$exeInfo = Get-Item -LiteralPath $exePath
$exeHash = if ($HashExe) { (Get-FileHash -LiteralPath $exePath -Algorithm SHA256).Hash.ToLowerInvariant() } else { $null }
$null = New-Item -ItemType Directory -Path $OutputRoot -Force
$logDir = Join-Path (Resolve-Path -LiteralPath $OutputRoot).ProviderPath (('{0:yyyyMMddTHHmmssfffZ}-{1}' -f [DateTime]::UtcNow, [Guid]::NewGuid().ToString('N')))
$null = New-Item -ItemType Directory -Path $logDir
$stdout = Join-Path $logDir 'stdout.log'
$stderr = Join-Path $logDir 'stderr.log'
Write-Host "run_directory=$logDir"
$start = [DateTime]::UtcNow
$clock = [Diagnostics.Stopwatch]::StartNew()
$process = $null
$timedOut = $false
$exitCode = $null
$status = 'launch_failed'
try {
    $opts = @{FilePath=$exePath; WorkingDirectory=$workPath; RedirectStandardOutput=$stdout; RedirectStandardError=$stderr; PassThru=$true; WindowStyle='Hidden'}
    if ($Arguments.Length -gt 0) { $opts.ArgumentList = $Arguments }
    $process = Start-Process @opts
    # Keep the native handle open so Windows PowerShell retains the exit code.
    $null = $process.Handle
    if (-not $process.WaitForExit($Seconds * 1000)) {
        $timedOut = $true
        $status = 'timeout'
        try { $process.Kill() } catch [System.InvalidOperationException] { if (-not $process.HasExited) { throw } }
        if (-not $process.WaitForExit(5000)) { throw 'Child failed to terminate after timeout' }
    } else { $status = 'exited' }
    $exitCode = $process.ExitCode
    if ($null -eq $exitCode) { throw 'Child exit code could not be retrieved' }
} finally {
    if ($null -ne $process) { $process.Dispose() }
    $clock.Stop()
    $result = [ordered]@{
        schema_version=2; label=$Label; revision=$Revision; status=$status; timed_out=$timedOut
        child_exit_code=$exitCode; timeout_seconds=$Seconds; started_utc=$start.ToString('o')
        elapsed_ms=$clock.ElapsedMilliseconds; executable=$exePath; executable_sha256=$exeHash
        executable_size_bytes=$exeInfo.Length; executable_last_write_utc=$exeInfo.LastWriteTimeUtc.ToString('o')
        working_directory=$workPath; selected_environment=$envFlags; stdout=$stdout; stderr=$stderr
    }
    if ($RecordArguments) { $result['arguments'] = $Arguments }
    $result | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $logDir 'result.json') -Encoding UTF8
    Write-Host "status=$status child_exit_code=$exitCode"
}
if ($timedOut) { exit 124 }
exit $exitCode



