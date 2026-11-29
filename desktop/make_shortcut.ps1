# Puts a "Referee cards" shortcut on the Desktop that opens the desktop app.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File desktop\make_shortcut.ps1
# The shortcut starts the project's own Python without a console window (pythonw.exe),
# so it needs `uv sync` to have been run once (it creates the .venv folder).
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $pythonw)) { throw "No $pythonw yet: run 'uv sync' in $root first." }
$icon = Join-Path $root 'desktop\referees.ico'
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Referee cards.lnk'

$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($link)
$s.TargetPath = $pythonw
$s.Arguments = '-m referees.desktop'
$s.WorkingDirectory = $root
$s.Description = 'Referee card stats, picks and EuroLeague figures'
if (Test-Path $icon) { $s.IconLocation = "$icon,0" }
$s.Save()
"Shortcut saved: $link"
