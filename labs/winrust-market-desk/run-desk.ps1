# Lab only, for a disposable Windows machine: applies the look, loads the mod, starts the bar and takes a screenshot.
param([string]$Src, [string]$Out)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$bin = "$Src\target\release\topbar.exe"
$rs = "$Src\plugins\rust-search\target\release\rs-launcher.exe"
New-Item -ItemType Directory -Force "$env:ProgramData\WinRust", "$env:APPDATA\WinRust\mods", $Out | Out-Null
function Stop-WinRust { Get-Process topbar, rs-launcher, reshell -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 3 }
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

# 2b. launcher started by a standard (non-administrator) account created only for this run
$pw = 'Xc!' + [guid]::NewGuid().ToString('N').Substring(0, 12)
New-LocalUser -Name xclab -Password (ConvertTo-SecureString $pw -AsPlainText -Force) | Out-Null
Add-LocalGroupMember -Group Users -Member xclab
$cred = New-Object Management.Automation.PSCredential("$env:COMPUTERNAME\xclab", (ConvertTo-SecureString $pw -AsPlainText -Force))
# the account needs a profile, and a copy of the two binaries and the mod that it can read
$shared = "$env:PUBLIC\xclab"; New-Item -ItemType Directory -Force $shared | Out-Null
Copy-Item $rs, "$here\market-sessions.rhai" $shared
Start-Process cmd.exe -Credential $cred -LoadUserProfile -WorkingDirectory $shared -ArgumentList "/c mkdir %APPDATA%\WinRust\mods & copy /y market-sessions.rhai %APPDATA%\WinRust\mods\" -Wait
Start-Process "$shared\rs-launcher.exe" -Credential $cred -LoadUserProfile -WorkingDirectory $shared
Start-Sleep 30
$theirs = "C:\Users\xclab\AppData\Local\WinRust\widgets.txt"
Write-Host "XC standard-user launcher running=$([bool](Get-Process rs-launcher -ErrorAction SilentlyContinue)) widgets file=$(Test-Path $theirs)"
if (Test-Path $theirs) {
    Get-Content $theirs | ForEach-Object { Write-Host "XC standard-user widgets.txt: $_" }
    # the bar belongs to the desktop account, so hand it the line the launcher wrote
    New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\WinRust" | Out-Null
    Copy-Item $theirs "$env:LOCALAPPDATA\WinRust\widgets.txt"
}
$null = Start-Process $bin -PassThru; Start-Sleep 25
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 3
Shot 'desk'
Get-Process topbar, rs-launcher -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("XC mem {0} workingSetMB={1:N1} privateMB={2:N1}" -f $_.Name, ($_.WorkingSet64/1MB), ($_.PrivateMemorySize64/1MB)) }
Write-Host "XC runner clock=$(Get-Date -Format 'yyyy-MM-dd HH:mm') zone=$((Get-TimeZone).Id)"
Stop-WinRust
Remove-LocalUser -Name xclab

# 3. the same look with the bar on the left edge
Set-Content "$env:ProgramData\WinRust\style.txt" 'terminal' -NoNewline
Set-Content "$env:ProgramData\WinRust\side.txt" 'left' -NoNewline
$null = Start-Process $bin -PassThru; Start-Sleep 20
Shot 'left'
Stop-WinRust
