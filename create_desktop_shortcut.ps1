# Create Windows Desktop Shortcut for Friday ERP
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$IconPath = Join-Path $ProjectRoot "assets\icons\application.ico"
$IconGenScript = Join-Path $ProjectRoot "scripts\generate_icon.py"
$LauncherScript = Join-Path $ProjectRoot "scripts\launch_erp.py"

# 1. Detect Python executable (prefer pythonw.exe for clean GUI launch)
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    $PythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $PythonCmd) {
    throw "Python was not found in PATH."
}
$PythonExe = $PythonCmd.Source
$PythonDir = Split-Path -Parent $PythonExe
$PythonWExe = Join-Path $PythonDir "pythonw.exe"
$TargetExe = if (Test-Path $PythonWExe) { $PythonWExe } else { $PythonExe }

# 2. Ensure icon exists and is valid
if (-not (Test-Path $IconPath)) {
    Write-Output "Generating icon at $IconPath ..."
    & $PythonExe $IconGenScript
}
if (-not (Test-Path $IconPath)) {
    throw "Icon file not found at $IconPath"
}
if (-not (Test-Path $LauncherScript)) {
    throw "Launcher script not found at $LauncherScript"
}

# 3. Detect actual Windows Desktop path (including redirected / OneDrive folders)
$DesktopPath = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
if (-not $DesktopPath -or -not (Test-Path $DesktopPath)) {
    $RegDesktop = (Get-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" -Name "Desktop" -ErrorAction SilentlyContinue).Desktop
    if ($RegDesktop) {
        $DesktopPath = [Environment]::ExpandEnvironmentVariables($RegDesktop)
    }
}
if (-not $DesktopPath -or -not (Test-Path $DesktopPath)) {
    throw "Could not locate Windows Desktop directory."
}

$ShortcutName = "Friday ERP.lnk"
$ShortcutPath = Join-Path $DesktopPath $ShortcutName
$LegacyShortcutPath = Join-Path $DesktopPath "ERP System.lnk"
if (Test-Path $LegacyShortcutPath) {
    Remove-Item $LegacyShortcutPath -Force -ErrorAction SilentlyContinue
}

# 4. Create the .lnk shortcut via WScript.Shell
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetExe
$Shortcut.Arguments = "`"$LauncherScript`""
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.IconLocation = "$IconPath,0"
$Shortcut.Description = "Friday ERP - Enterprise Resource Planning System"
$Shortcut.WindowStyle = 7
$Shortcut.Save()

# 5. Physical verification of the created shortcut
if (-not (Test-Path $ShortcutPath)) {
    throw "Shortcut creation failed: $ShortcutPath does not exist."
}
$Verify = $WshShell.CreateShortcut($ShortcutPath)
if (-not (Test-Path $Verify.TargetPath)) {
    throw "Shortcut target invalid: $($Verify.TargetPath)"
}
if (-not (Test-Path $Verify.WorkingDirectory)) {
    throw "Shortcut working directory invalid: $($Verify.WorkingDirectory)"
}
$VerifyIcon = ($Verify.IconLocation -split ",")[0]
if (-not (Test-Path $VerifyIcon)) {
    throw "Shortcut icon invalid: $VerifyIcon"
}

Write-Output "SHORTCUT_CREATED=$ShortcutPath"
Write-Output "SHORTCUT_TARGET=$($Verify.TargetPath)"
Write-Output "SHORTCUT_ARGS=$($Verify.Arguments)"
Write-Output "SHORTCUT_WORKDIR=$($Verify.WorkingDirectory)"
Write-Output "SHORTCUT_ICON=$($Verify.IconLocation)"
