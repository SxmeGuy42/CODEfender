# CODEfender - Spouštěcí skript
# Spustí Gradio webový server

Write-Host "🛡️  CODEfender - Bezpečnostní analýza kódu" -ForegroundColor Cyan
Write-Host "=" * 50
Write-Host ""

# Zkontroluj Python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "❌ Python není nainstalován nebo není v PATH" -ForegroundColor Red
    exit 1
}

# Spusť aplikaci
Write-Host "▶️  Spouštím server..." -ForegroundColor Green
python run.py
