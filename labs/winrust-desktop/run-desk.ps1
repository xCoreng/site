# Lab only, for a disposable Windows machine: applies the look, loads the mod, starts WinRust programs and takes screenshots.
param([string]$Src, [string]$Out)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$bin = "$Src\target\release"
New-Item -ItemType Directory -Force "$env:ProgramData\WinRust", "$env:APPDATA\WinRust\mods", $Out | Out-Null
$shell = New-Object -ComObject Shell.Application
Remove-Item "$env:ProgramData\WinRust\side.txt" -ErrorAction SilentlyContinue  # a previous run leaves the bar on the left
function Stop-WinRust { Get-Process topbar, rs-launcher, rs-launcher-stock, rs-launcher-labpatched, reshell, rust-explorer, rtaskmgr-win32 -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 3 }
function Shot($name) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save("$Out\$name.png"); $g.Dispose(); $bmp.Dispose()
    Write-Host "XC screenshot $name $($b.Width)x$($b.Height)"
}
function Style($s) { Set-Content "$env:ProgramData\WinRust\style.txt" $s -NoNewline }
function Bar($name, $wait = 15) { $null = Start-Process "$bin\topbar.exe" -PassThru; Start-Sleep $wait; $shell.MinimizeAll(); Start-Sleep 3; Shot $name }
try { Set-DisplayResolution -Width 1600 -Height 900 -Force } catch { Write-Host "XC resolution unchanged: $_" }
$shell.MinimizeAll(); Start-Sleep 3

Get-Process | Where-Object { $_.MainWindowTitle -eq 'System Properties' } | ForEach-Object { Write-Host "XC closing dialog of $($_.Name)"; Stop-Process -Id $_.Id -Force }
Start-Sleep 2
# 1. the bar as it comes
Bar 'default' 20
Stop-WinRust

# 2. built-in styles
foreach ($s in 'terminal', 'dock', 'ruby', 'sakura', 'lagoon', 'win11-light', 'win98', 'oxid', 'caelestia') { Style $s; Bar "style-$s"; Stop-WinRust }

# 3. the custom Focus Desk look with the mod
Copy-Item "$here\focus-desk.themes.txt" "$env:ProgramData\WinRust\themes.txt"
$f = (Get-Content "$here\focus-desk.themes.txt" -Raw).TrimEnd("`r", "`n").Split("`t")
Style $f[1]
Set-Content "$env:ProgramData\WinRust\bar-opacity.txt" $f[2] -NoNewline
Set-Content "$env:ProgramData\WinRust\colors.txt" $f[3] -NoNewline
Copy-Item "$here\focus-desk.rhai" "$env:APPDATA\WinRust\mods\"
function Widgets { if (Test-Path "$env:LOCALAPPDATA\WinRust\widgets.txt") { Get-Content "$env:LOCALAPPDATA\WinRust\widgets.txt" } }
$null = Start-Process "$Src\rs-launcher-stock.exe" -PassThru; Start-Sleep 20
Write-Host "XC elevated launcher widgets=[$(Widgets)]"
Stop-WinRust
# LAB ONLY: the runner has no non-administrator desktop session, so this copy has the elevation guard removed.
# Never do this on a real machine.
$null = Start-Process "$Src\rs-launcher-labpatched.exe" -PassThru; Start-Sleep 25
Write-Host "XC patched launcher widgets=[$(Widgets)]"
Get-Content "$env:APPDATA\WinRust\mods\logs\focus-desk.log" -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "XC mod log: $_" }
Bar 'desk' 20

# 4. programs, with the custom look
$demo = "$env:USERPROFILE\WinRustDemo"
New-Item -ItemType Directory -Force "$demo\Projects", "$demo\Photos", "$demo\Reports" | Out-Null
'Meeting notes' | Set-Content "$demo\notes.txt"; 'a,b' | Set-Content "$demo\budget.csv"; '# Read me' | Set-Content "$demo\README.md"
$null = Start-Process "$bin\rust-explorer.exe" -ArgumentList "`"$demo`"" -PassThru; Start-Sleep 12
Shot 'explorer'
Get-Process rust-explorer -ErrorAction SilentlyContinue | Stop-Process -Force
$null = Start-Process "$bin\rtaskmgr-win32.exe" -PassThru; Start-Sleep 20
Shot 'taskmanager'
Get-Process rtaskmgr-win32 -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 3

# 5. the search card (Alt+Space), with a calculation typed into it
Add-Type -Namespace Xc -Name K -MemberDefinition '[DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, System.UIntPtr extra);'
[Xc.K]::keybd_event(0x12,0,0,[UIntPtr]::Zero); [Xc.K]::keybd_event(0x20,0,0,[UIntPtr]::Zero); [Xc.K]::keybd_event(0x20,0,2,[UIntPtr]::Zero); [Xc.K]::keybd_event(0x12,0,2,[UIntPtr]::Zero); Start-Sleep 5
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait('1250*12'); Start-Sleep 4
Shot 'search'
[System.Windows.Forms.SendKeys]::SendWait('{ESC}'); Start-Sleep 2
Get-Process topbar, rs-launcher-labpatched -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("XC mem {0} workingSetMB={1:N1}" -f $_.Name, ($_.WorkingSet64/1MB)) }
Stop-WinRust

# 6. the same look with the bar on the left edge
Style 'terminal'; Set-Content "$env:ProgramData\WinRust\side.txt" 'left' -NoNewline
Bar 'left' 20
Stop-WinRust
