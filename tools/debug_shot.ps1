# Boots the game, focuses the raylib window by title (not by process), optionally
# sends keys, and captures the screen twice so a stalled PC can be compared.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\debug_shot.ps1 -Out a.png -Out2 b.png
param(
    [int]$SettleSeconds = 10,
    [int]$GapSeconds = 5,
    [string]$Out = "shot_a.png",
    [string]$Out2 = "shot_b.png",
    [string]$Exe = "",
    [string]$WorkDir = "",
    [string]$ElfArg = "SLPM_660.73",
    [string]$TitleMatch = "PS2-Recomp",
    [string[]]$Keys = @("{F1}"),
    [int]$ClickX = 0,
    [int]$ClickY = 0
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $Exe) { $Exe = Join-Path $root "build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe" }
if (-not $WorkDir) { $WorkDir = Join-Path $root "game" }
if (-not (Test-Path $Exe)) { throw "E: exe not found: $Exe" }

Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class WinFocus {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lp);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr SetFocus(IntPtr h);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
    public static void Click(int x, int y) {
        SetCursorPos(x, y);
        System.Threading.Thread.Sleep(150);
        mouse_event(0x0002, 0, 0, 0, UIntPtr.Zero);
        System.Threading.Thread.Sleep(60);
        mouse_event(0x0004, 0, 0, 0, UIntPtr.Zero);
    }    public static IntPtr Find(uint pid, string match) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr lp) {
            uint wpid; GetWindowThreadProcessId(h, out wpid);
            if (wpid != pid) return true;
            StringBuilder sb = new StringBuilder(512);
            GetWindowText(h, sb, 512);
            string t = sb.ToString();
            if (IsWindowVisible(h) && t.IndexOf(match, StringComparison.OrdinalIgnoreCase) >= 0) {
                found = h; return false;
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@

function Capture([string]$name) {
    $bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
    $gfx = [System.Drawing.Graphics]::FromImage($bmp)
    $gfx.CopyFromScreen($bounds.X, $bounds.Y, 0, 0, $bmp.Size)
    $path = Join-Path $root $name
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $gfx.Dispose(); $bmp.Dispose()
    return $path
}

$p = Start-Process -FilePath $Exe -ArgumentList $ElfArg -WorkingDirectory $WorkDir -PassThru
Start-Sleep -Seconds $SettleSeconds

$h = [WinFocus]::Find([uint32]$p.Id, $TitleMatch)
if ($h -eq [IntPtr]::Zero) { throw "E: window matching '$TitleMatch' not found for pid $($p.Id)" }
[void][WinFocus]::BringWindowToTop($h)
[void][WinFocus]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 500
[void][WinFocus]::SetFocus($h)

$shell = New-Object -ComObject WScript.Shell
foreach ($k in $Keys) { $shell.SendKeys($k); Start-Sleep -Milliseconds 300 }
if ($ClickX -gt 0 -and $ClickY -gt 0) { [WinFocus]::Click($ClickX, $ClickY); Start-Sleep -Milliseconds 600 }
Start-Sleep -Seconds 2

$a = Capture $Out
Start-Sleep -Seconds $GapSeconds
$b = Capture $Out2

if (-not $p.HasExited) { $p.Kill(); Start-Sleep -Seconds 2 }
"hwnd=$h shot_a=$a shot_b=$b"
