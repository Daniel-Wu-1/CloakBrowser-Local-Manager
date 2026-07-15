$ErrorActionPreference = "Stop"
$Base = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $Base ".venv\Scripts\python.exe"

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
}

Refresh-Path

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "Python not found. Installing Python 3.12 with winget..."
        winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
        Refresh-Path
    } else {
        throw "Python was not found and winget is unavailable. Install Python 3.12 first."
    }
}

if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "Creating local Python virtual environment..."
    python -m venv (Join-Path $Base ".venv")
}

Write-Host "Installing or updating CloakBrowser dependencies..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install "cloakbrowser[geoip,serve]"

Write-Host "Ensuring the CloakBrowser binary is installed..."
& $VenvPython -m cloakbrowser install

$Desktop = [Environment]::GetFolderPath("Desktop")
$Shell = New-Object -ComObject WScript.Shell
$Chrome = Join-Path $env:USERPROFILE ".cloakbrowser\chromium-146.0.7680.177.5\chrome.exe"
$Icon = $Chrome + ",0"
if (-not (Test-Path -LiteralPath $Chrome)) {
    $Icon = "shell32.dll,220"
}

$Shortcuts = @(
    @{ Name = "CloakBrowser Manager.lnk"; Target = Join-Path $Base "manager_panel.cmd"; Args = ""; Desc = "Open CloakBrowser manager panel" },
    @{ Name = "CloakBrowser - New Window.lnk"; Target = Join-Path $Base "new_profile.cmd"; Args = ""; Desc = "Create a new CloakBrowser profile" },
    @{ Name = "CloakBrowser - Delete Window.lnk"; Target = Join-Path $Base "delete_profile.cmd"; Args = ""; Desc = "Delete a CloakBrowser profile" }
)

foreach ($item in $Shortcuts) {
    $Path = Join-Path $Desktop $item.Name
    $Shortcut = $Shell.CreateShortcut($Path)
    $Shortcut.TargetPath = $item.Target
    $Shortcut.Arguments = $item.Args
    $Shortcut.WorkingDirectory = $Base
    $Shortcut.Description = $item.Desc
    $Shortcut.IconLocation = $Icon
    $Shortcut.Save()
}

$ProfilesDir = Join-Path $Base "profiles"
if (Test-Path -LiteralPath $ProfilesDir) {
    Get-ChildItem -LiteralPath $ProfilesDir -Directory | ForEach-Object {
        $ConfigPath = Join-Path $_.FullName "config.json"
        if (Test-Path -LiteralPath $ConfigPath) {
            $Config = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $Name = $Config.display_name
            $Id = $Config.profile_id
            $Path = Join-Path $Desktop ("CloakBrowser - " + $Name + ".lnk")
            $Shortcut = $Shell.CreateShortcut($Path)
            $Shortcut.TargetPath = Join-Path $Base "open_profile.cmd"
            $Shortcut.Arguments = $Id
            $Shortcut.WorkingDirectory = $Base
            $Shortcut.Description = "Open CloakBrowser profile: " + $Name
            $Shortcut.IconLocation = $Icon
            $Shortcut.Save()
        }
    }
}

Write-Host "Setup complete. Desktop shortcuts have been created or updated."
