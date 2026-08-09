# CODEfender - vytvoří zástupce (.lnk) pro spuštění desktopové aplikace
#
# Zástupce spouští `pythonw.exe run.py` (bez konzolového okna, protože
# CODEfender je GUI aplikace) a umístí se na plochu uživatele.

$ProjectRoot = Split-Path $PSScriptRoot -Parent
$RunScript = Join-Path $ProjectRoot "run.py"

# Najdi pythonw.exe (spuštění bez konzole) - stejný Python, kterým se
# spouští `py`/`python`, jen bez konzolového okna
$pythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pythonExe) {
    $pythonExe = (Get-Command py -ErrorAction SilentlyContinue).Source
}
if (-not $pythonExe) {
    Write-Host "Python nebyl nalezen v PATH. Zástupce nelze vytvořit." -ForegroundColor Red
    exit 1
}

$pythonwExe = Join-Path (Split-Path $pythonExe) "pythonw.exe"
if (-not (Test-Path $pythonwExe)) {
    Write-Host "pythonw.exe nebyl nalezen, použije se python.exe (s konzolí)." -ForegroundColor Yellow
    $pythonwExe = $pythonExe
}

$DesktopPath = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopPath "CODEfender.lnk"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $pythonwExe
$Shortcut.Arguments = "`"$RunScript`""
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.Description = "CODEfender - bezpecnostni analyza kodu"
$Shortcut.IconLocation = "$pythonwExe,0"
$Shortcut.Save()

Write-Host "Zástupce vytvořen: $ShortcutPath" -ForegroundColor Green
Write-Host "Cíl: $pythonwExe `"$RunScript`"" -ForegroundColor Gray
