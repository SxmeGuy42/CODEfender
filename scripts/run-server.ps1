#!/usr/bin/env pwsh
# CODEfender - Spouštění serveru s Gradio

Write-Host "🛡️  CODEfender - Spouštím server..." -ForegroundColor Cyan
Write-Host ""
Write-Host "🌐 Server bude dostupný na: http://localhost:8080" -ForegroundColor Green
Write-Host "🛑 Pro zastavení stiskni Ctrl+C" -ForegroundColor Gray
Write-Host ""

# Přejdi do hlavního adresáře projektu
Set-Location (Split-Path $PSScriptRoot -Parent)

# Spuštění Gradio aplikace
py app_gradio.py
