<#
  Sestavi CODEfender jako samostatnou Windows aplikaci - Python ani knihovny
  pak na cilovem pocitaci nejsou potreba.

  Vystup:
    dist\CODEfender\CODEfender.exe        aplikace (celou slozku jde zkopirovat kamkoli)
    dist\CODEfender-<verze>-win64.zip     stejna slozka zabalena pro GitHub Releases

  Pouziti:
    .\scripts\build-exe.ps1               sestavi aplikaci a ZIP
    .\scripts\build-exe.ps1 -Shortcut     navic vytvori zastupce na plose na sestavenou .exe

  Pozn.: skript je zamerne bez diakritiky - Windows PowerShell 5.1 cte soubory
  bez BOM jako ANSI a ceske znaky by rozbily parsovani.
#>
param(
    [switch]$Shortcut
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Find-Python {
    foreach ($candidate in @("py", "python")) {
        if (Get-Command $candidate -ErrorAction SilentlyContinue) { return $candidate }
    }
    throw "Python nebyl nalezen (je potreba jen pro sestaveni, ne pro spusteni aplikace)."
}

function Invoke-Native([string]$Title, [scriptblock]$Command) {
    Write-Host "==> $Title" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Title selhalo (exit $LASTEXITCODE)." }
}

$python = Find-Python

Invoke-Native "Instaluji nastroje pro sestaveni (requirements-build.txt)" {
    & $python -m pip install --disable-pip-version-check -q -r requirements-build.txt
}
Invoke-Native "Generuji ikonu a informace o verzi" {
    & $python scripts\build_assets.py
}
Invoke-Native "Sestavuji aplikaci (PyInstaller)" {
    & $python -m PyInstaller --noconfirm --clean --log-level WARN codefender.spec
}

$appDir = Join-Path $Root "dist\CODEfender"
$exe = Join-Path $appDir "CODEfender.exe"
if (-not (Test-Path $exe)) { throw "Sestaveni neskoncilo souborem $exe." }

$version = (& $python -c "import codefender; print(codefender.__version__)").Trim()
$zip = Join-Path $Root "dist\CODEfender-$version-win64.zip"
Write-Host "==> Balim $([IO.Path]::GetFileName($zip))" -ForegroundColor Cyan
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $appDir -DestinationPath $zip -CompressionLevel Optimal

if ($Shortcut) {
    $desktop = [Environment]::GetFolderPath("Desktop")
    $link = Join-Path $desktop "CODEfender.lnk"
    $shell = New-Object -ComObject WScript.Shell
    $item = $shell.CreateShortcut($link)
    $item.TargetPath = $exe
    $item.WorkingDirectory = $appDir
    $item.IconLocation = "$exe,0"
    $item.Description = "CODEfender - bezpecnostni analyza kodu"
    $item.Save()
    Write-Host "Zastupce na plose: $link" -ForegroundColor Green
}

$sizeMb = [math]::Round((Get-ChildItem $appDir -Recurse | Measure-Object Length -Sum).Sum / 1MB)
Write-Host ""
Write-Host "Hotovo:" -ForegroundColor Green
Write-Host "  aplikace  $exe  [$sizeMb MB]"
Write-Host "  ZIP       $zip"
