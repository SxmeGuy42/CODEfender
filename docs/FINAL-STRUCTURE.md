# Finální struktura projektu CODEfender v3.1

## Přehled změn

Projekt byl kompletně reorganizován do čisté struktury s jasným oddělením komponent.

## Finální struktura

```
CODEfender/
├── codefender/               # 🤖 CODEfender aplikace (kompletní)
│   ├── agent/                #    AI agent (LangGraph)
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── steering_loader.py
│   │   └── tools/
│   ├── steering/             # 📋 Instrukce pro agenta
│   │   ├── product.md
│   │   ├── tech.md
│   │   ├── structure.md
│   │   ├── behaviour-persona.md
│   │   ├── workflow-postup.md
│   │   ├── vulnerabilities-db.md
│   │   └── output-format.md
│   ├── test_cases/           #    Testovací soubory (vulnerable + clean)
│   ├── results/              #    Výstupy analýz
│   └── app_gradio.py         #    Webové rozhraní (Gradio)
├── docs/                     # 📚 Dokumentace projektu
│   ├── START-HERE.md
│   ├── SETUP.md
│   ├── CHANGELOG.md
│   └── specs/                #    Specifikace pro vývojáře
├── kiro/                     # ⚙️ Kiro IDE konfigurace
│   ├── README.md
│   ├── hooks/
│   └── agents/
├── scripts/                  # 🔧 Pomocné skripty
│   ├── install.ps1
│   └── run-server.ps1
├── run.py                    # ▶️ Hlavní spouštěcí skript
├── .env                      # 🔒 API klíče
├── .gitignore
├── requirements.txt          # 📦 Python závislosti
├── package.json              # 📦 Node.js závislosti
└── README.md                 # 📖 Hlavní dokumentace
```

## Klíčové body

### 1. **codefender/** - Kompletní aplikace
- **Vše pohromadě:** agent, steering, test_cases, results, UI
- **Samostatná jednotka:** lze zkopírovat a distribuovat jako celek
- **Logická struktura:** všechno co patří k aplikaci je uvnitř

### 2. **codefender/steering/** - Součást aplikace
- **Proč uvnitř?** Logicky patří k CODEfender agentovi
- **Snadná distribuce:** steering files jsou součástí aplikace
- **Čistší root:** méně top-level složek

### 3. **kiro/** - Viditelná Kiro IDE složka
- **Jasně oddělená** od CODEfender aplikace
- **NEOVLIVŇUJE** chování CODEfender agenta
- Pouze konfigurace Kiro IDE

### 4. **docs/** - Dokumentace
- Všechna dokumentace na jednom místě
- `specs/` pro vývojářské specifikace

### 5. **run.py** - Hlavní vstupní bod
- Spouští Gradio server
- Přidává `codefender/` do Python path
- Jednotný způsob spuštění

## Porovnání verzí

| Aspekt | v3.0 | v3.1 |
|--------|------|------|
| Steering files | `steering/` (top-level) | `codefender/steering/` |
| Důvod | Viditelnost | Logická součást aplikace |
| Loader cesta | `parent.parent.parent / "steering"` | `parent.parent / "steering"` |
| Root složky | 8 top-level složek | 6 top-level složek |

## Cesta k souborům

### Pro vývojáře:
```python
# Načtení steering files (v codefender/agent/steering_loader.py)
from pathlib import Path
steering_dir = Path(__file__).parent.parent / "steering"
# = codefender/steering/
```

### Pro uživatele:
```powershell
# Spuštění aplikace
python run.py

# Editace chování agenta
notepad codefender\steering\behaviour-persona.md
```

## Výhody finální struktury

✅ **Logická organizace** - Steering jako součást aplikace  
✅ **Čistší root** - Méně top-level složek  
✅ **Snadná distribuce** - Celá `codefender/` složka = kompletní app  
✅ **Přehlednost** - Jasně vidět, že steering patří k CODEfender  
✅ **Samostatnost** - `codefender/` je uzavřená jednotka  

## Verze změn

- **v1.0** - Chainlit, `.kiro/steering/`
- **v2.0** - Přechod na Gradio
- **v2.1** - Integrace steering files
- **v2.2** - Reorganizace `.kiro/steering/` → `config/steering/`
- **v3.0** - Top-level struktura (`steering/` na top-level)
- **v3.1** - Steering do `codefender/steering/` (tento dokument)

## Další kroky

Pro kompletní informace viz:
- [README.md](../README.md) - Hlavní dokumentace
- [CHANGELOG.md](CHANGELOG.md) - Historie všech změn
- [STEERING-INTEGRATION.md](STEERING-INTEGRATION.md) - Jak fungují steering files
