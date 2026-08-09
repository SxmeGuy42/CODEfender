# ⚡ Rychlý start CODEfender

## 1. Nainstaluj závislosti
```powershell
pip install -r requirements.txt
npm install
```

## 2. Vlož API klíč
Edituj `agent/graph.py` (řádek ~20):
```python
ANTHROPIC_API_KEY = "sk-ant-tvůj-klíč"
```

**Kde získat klíč:**
- Anthropic Claude: https://console.anthropic.com/
- OpenAI GPT: https://platform.openai.com/

## 3. Spusť server
```powershell
.\run-server.ps1
```
nebo
```powershell
chainlit run app.py -w
```

## 4. Otevři prohlížeč
http://localhost:8000

---

## 🚀 Spuštění z Kiro IDE

1. **Stiskni `F5`**
2. Vyber: `🛡️ Run CODEfender Server`

nebo

1. V terminálu spusť: `.\run-server.ps1`
2. Otevři: http://localhost:8080

---

Hotovo! 🎉
