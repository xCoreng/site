# Lab only, for a disposable Windows machine: applies the look, loads the mod, starts the bar and takes a screenshot.
param([string]$Src, [string]$Out)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$bin = "$Src\target\release\topbar.exe"
$rs = "$Src\plugins\rust-search\target\release\rs-launcher.exe"
New-Item -ItemType Directory -Force "$env:ProgramData\WinRust", "$env:APPDATA\WinRust\mods", $Out | Out-Null
function Stop-WinRust { Get-Process topbar, rs-launcher, rs-launcher-labpatched, reshell -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 3 }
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
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 3
Shot 'before'

# 1. the bar as it comes
$null = Start-Process $bin -PassThru; Start-Sleep 20
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 3
Shot 'default'
Stop-WinRust

# 2. the Market Desk look
Copy-Item "$here\market-desk.themes.txt" "$env:ProgramData\WinRust\themes.txt"
$f = (Get-Content "$here\market-desk.themes.txt" -Raw).TrimEnd("`n").Split("`t")
Set-Content "$env:ProgramData\WinRust\style.txt" $f[1] -NoNewline
Set-Content "$env:ProgramData\WinRust\bar-opacity.txt" $f[2] -NoNewline
Set-Content "$env:ProgramData\WinRust\colors.txt" $f[3] -NoNewline
Copy-Item "$here\market-sessions.rhai" "$env:APPDATA\WinRust\mods\"

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')
Write-Host "XC this shell is administrator=$admin"
function Widgets { if (Test-Path "$env:LOCALAPPDATA\WinRust\widgets.txt") { Get-Content "$env:LOCALAPPDATA\WinRust\widgets.txt" } }

# 2a. launcher started with administrator rights: WinRust is expected to skip every mod
$null = Start-Process $rs -PassThru; Start-Sleep 20
Write-Host "XC elevated launcher widgets=[$(Widgets)]"
Stop-WinRust

# 2b. LAB ONLY: the runner has no non-administrator desktop session, so a second copy of the launcher was built with
#     the elevation guard removed. Never do this on a real machine.
New-Item -ItemType Directory -Force "$env:APPDATA\WinRust\mods\settings" | Out-Null
Set-Content "$env:APPDATA\WinRust\mods\settings\market-sessions.ini" 'test_now = 2027-01-04 11:30'
$null = Start-Process "$Src\rs-launcher-labpatched.exe" -PassThru; Start-Sleep 30
Write-Host "XC patched launcher widgets=[$(Widgets)]"
Get-ChildItem "$env:APPDATA\WinRust\mods" -Recurse -File | ForEach-Object { Write-Host "XC mods file: $($_.Name)" }
Get-Content "$env:APPDATA\WinRust\mods\logs\market-sessions.log" -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "XC mod log: $_" }
$null = Start-Process $bin -PassThru; Start-Sleep 25
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 3
Shot 'desk'
Get-Process topbar, rs-launcher -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("XC mem {0} workingSetMB={1:N1} privateMB={2:N1}" -f $_.Name, ($_.WorkingSet64/1MB), ($_.PrivateMemorySize64/1MB)) }
Write-Host "XC runner clock=$(Get-Date -Format 'yyyy-MM-dd HH:mm') zone=$((Get-TimeZone).Id)"
Stop-WinRust

# 3. the same look with the bar on the left edge
Set-Content "$env:ProgramData\WinRust\style.txt" 'terminal' -NoNewline
Set-Content "$env:ProgramData\WinRust\side.txt" 'left' -NoNewline
$null = Start-Process $bin -PassThru; Start-Sleep 20
Shot 'left'
Stop-WinRust
