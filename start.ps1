# CODEfender - Spouštěcí skript
# Tento skript zkontroluje závislosti a spustí aplikaci

Write-Host "🛡️  CODEfender - Bezpečnostní analýza kódu" -ForegroundColor Cyan
Write-Host ""

# Kontrola .env souboru
if (-not (Test-Path ".env")) {
    Write-Host "⚠️  Soubor .env neexistuje!" -ForegroundColor Yellow
    Write-Host "   Zkopíruji .env.example jako .env..." -ForegroundColor Gray
    Copy-Item .env.example .env
    Write-Host "   ✅ Soubor .env vytvořen" -ForegroundColor Green
    Write-Host "   ⚠️  DŮLEŽITÉ: Edituj .env a přidej svůj API klíč!" -ForegroundColor Yellow
    Write-Host ""
    pause
}

# Kontrola Python závislostí
Write-Host "📦 Kontrola Python závislostí..." -ForegroundColor Gray
$pipList = pip list 2>&1
if ($pipList -notmatch "chainlit") {
    Write-Host "⚠️  Chainlit není nainstalován, instaluji závislosti..." -ForegroundColor Yellow
    pip install -r requirements.txt
    Write-Host "   ✅ Python závislosti nainstalovány" -ForegroundColor Green
} else {
    Write-Host "   ✅ Python závislosti OK" -ForegroundColor Green
}

# Kontrola Node.js závislostí
Write-Host "📦 Kontrola Node.js závislostí..." -ForegroundColor Gray
if (-not (Test-Path "node_modules")) {
    Write-Host "⚠️  Node modules neexistují, instaluji..." -ForegroundColor Yellow
    npm install
    Write-Host "   ✅ Node.js závislosti nainstalovány" -ForegroundColor Green
} else {
    Write-Host "   ✅ Node.js závislosti OK" -ForegroundColor Green
}

Write-Host ""
Write-Host "🚀 Spouštím CODEfender..." -ForegroundColor Green
Write-Host "   Aplikace bude dostupná na: http://localhost:8000" -ForegroundColor Cyan
Write-Host "   Stiskni Ctrl+C pro zastavení" -ForegroundColor Gray
Write-Host ""

# Spuštění aplikace
chainlit run app.py -w
