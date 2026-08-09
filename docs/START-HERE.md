# 🚀 START GUIDE - CODEfender

## Krok 1: Instalace (POUZE POPRVÉ)

Otevři terminál v Kiro (`Ctrl + `` ` ) a spusť:

```powershell
.\scripts\install.ps1
```

**Nebo manuálně:**
```powershell
py -m pip install gradio langchain langgraph langchain-anthropic langchain-openai bandit semgrep requests bcrypt
npm install
```

---

## Krok 2: Nastav API klíč

1. Otevři soubor: `agent/graph.py`
2. Najdi řádek ~20
3. Vlož svůj klíč:

```python
ANTHROPIC_API_KEY = "sk-ant-tvůj-klíč-zde"
```

**Kde získat klíč:**
- Anthropic Claude: https://console.anthropic.com/settings/keys
- OpenAI GPT: https://platform.openai.com/api-keys

---

## 2. Spusť server

### Varianta A: PowerShell skript (doporučeno)
```powershell
.\scripts\run-server.ps1
```

### Varianta B: Přímo přes Python
```powershell
py app_gradio.py
```

### Varianta C: Přes Kiro F5
1. Stiskni `F5`
2. Vyber: `🛡️ Run CODEfender Server`

---

## Krok 4: Použij aplikaci

Otevře se http://localhost:8080

1. Nahraj soubor s kódem (📎 tlačítko)
2. Agent provede analýzu
3. Zobrazí se report s nálezy
4. Napiš číslo nálezu pro vysvětlení

---

## ❓ Problémy?

### "Python was not found"
- Nainstaluj Python: https://www.python.org/downloads/
- Při instalaci zaškrtni "Add Python to PATH"

### "No module named gradio"
- Spusť: `.\scripts\install.ps1`
- Nebo: `py -m pip install gradio`

### "API klíč není nastaven"
- Edituj `agent/graph.py` a vlož svůj klíč na řádek ~20

### Server nejde zastavit
- Stiskni `Ctrl+C` v terminálu
- Nebo zavři okno terminálu

---

## 📝 Testování

Vyzkoušej na testovacích souborech:
- `test_cases/vulnerable/python/sql_injection_01.py` (s chybami)
- `test_cases/clean/python/secure_db_01.py` (bez chyb)

---

**Hotovo!** 🎉
