# Lab only, for a disposable Windows machine: applies the look, loads the mod, starts the bar and takes a screenshot.
param([string]$Src, [string]$Out)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
New-Item -ItemType Directory -Force "$env:ProgramData\WinRust", "$env:APPDATA\WinRust\mods", $Out | Out-Null
Copy-Item "$here\market-desk.themes.txt" "$env:ProgramData\WinRust\themes.txt"
$f = (Get-Content "$here\market-desk.themes.txt" -Raw).TrimEnd("`n").Split("`t")
Set-Content "$env:ProgramData\WinRust\style.txt" $f[1] -NoNewline
Set-Content "$env:ProgramData\WinRust\bar-opacity.txt" $f[2] -NoNewline
Set-Content "$env:ProgramData\WinRust\colors.txt" $f[3] -NoNewline
Copy-Item "$here\market-sessions.rhai" "$env:APPDATA\WinRust\mods\"

function Shot($name) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save("$Out\$name.png"); $g.Dispose(); $bmp.Dispose()
    Write-Host "XC screenshot $name $($b.Width)x$($b.Height)"
}
try { Set-DisplayResolution -Width 1600 -Height 900 -Force } catch { Write-Host "XC resolution unchanged: $_" }
Shot 'before'
$launcher = Start-Process "$Src\plugins\rust-search\target\release\rs-launcher.exe" -PassThru
Start-Sleep 20
Write-Host "XC launcher running=$(-not $launcher.HasExited)"
if (Test-Path "$env:LOCALAPPDATA\WinRust\widgets.txt") { Get-Content "$env:LOCALAPPDATA\WinRust\widgets.txt" | ForEach-Object { Write-Host "XC widgets.txt: $_" } } else { Write-Host 'XC no widgets.txt' }
$bar = Start-Process "$Src\target\release\topbar.exe" -PassThru
Start-Sleep 25
Write-Host "XC topbar running=$(-not $bar.HasExited)"
Shot 'desk'
Get-Process topbar, rs-launcher -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("XC mem {0} workingSetMB={1:N1} privateMB={2:N1}" -f $_.Name, ($_.WorkingSet64/1MB), ($_.PrivateMemorySize64/1MB)) }
Get-ChildItem "$env:ProgramData\WinRust" | ForEach-Object { Write-Host "XC ProgramData: $($_.Name)" }
Get-Process topbar, rs-launcher, reshell -ErrorAction SilentlyContinue | Stop-Process -Force
