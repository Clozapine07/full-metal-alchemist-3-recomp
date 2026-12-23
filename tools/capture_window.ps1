# Captures the primary screen to a PNG. Used to read the runtime's own debug UI
# while the recompiled game is spinning, since that panel reports RPC/PC state.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\capture_window.ps1 -Out shot.png
param(
    [string]$Out = "shot.png"
)

Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms

$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$gfx = [System.Drawing.Graphics]::FromImage($bmp)
$gfx.CopyFromScreen($bounds.X, $bounds.Y, 0, 0, $bmp.Size)
$path = Join-Path (Split-Path -Parent $PSScriptRoot) $Out
$bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
$gfx.Dispose()
$bmp.Dispose()
"saved=$path bytes=$((Get-Item $path).Length)"
