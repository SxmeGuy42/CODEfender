#!/usr/bin/env pwsh
# CODEfender - Instalace závislostí

Write-Host "📦 CODEfender - Instalace závislostí" -ForegroundColor Cyan
Write-Host ""

# Přejdi do hlavního adresáře projektu
Set-Location (Split-Path $PSScriptRoot -Parent)

# Kontrola Python
Write-Host "🔍 Kontroluji Python..." -ForegroundColor Gray
$pythonVersion = py --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "   ✅ Python je nainstalován: $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "   ❌ Python není nainstalován!" -ForegroundColor Red
    Write-Host "   Stáhni Python z: https://www.python.org/downloads/" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "📥 Instaluji Python balíčky..." -ForegroundColor Cyan
py -m pip install --upgrade pip
py -m pip install -r requirements.txt

Write-Host ""
Write-Host "📥 Instaluji Node.js balíčky..." -ForegroundColor Cyan
npm install

Write-Host ""
Write-Host "✅ Instalace dokončena!" -ForegroundColor Green
Write-Host ""
Write-Host "Další kroky:" -ForegroundColor Cyan
Write-Host "1. Edituj agent/graph.py a vlož svůj API klíč" -ForegroundColor White
Write-Host "2. Spusť: .\scripts\run-server.ps1" -ForegroundColor White
Write-Host ""
