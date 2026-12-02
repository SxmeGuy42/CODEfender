# 🛡️ CODEfender

AI agent pro bezpečnostní analýzu kódu – detekuje SQL injection, XSS, command injection, buffer overflow a další zranitelnosti.

---

## 🚀 Instalace

### Hotová aplikace (doporučeno)

1. Stáhni `CODEfender-<verze>-win64.zip` z [Releases](../../releases) a rozbal ho kamkoli.
2. Spusť `CODEfender.exe`. Python ani terminál nejsou potřeba.
3. Při prvním spuštění se otevře okno **ÚČET**:
   - **NAINSTALOVAT KIRO CLI** – aplikace stáhne oficiální instalátor z kiro.dev (asi 350 MB), ověří jeho SHA-256 a nainstaluje ho bez administrátorských práv,
   - **PŘIHLÁSIT SE V PROHLÍŽEČI** – otevře přihlašovací stránku Kiro (GitHub, Google, AWS Builder ID nebo organizace); účet zdarma se dá založit tamtéž,
   - když se prohlížeč po přihlášení nevrátí do aplikace, použij **PŘIHLÁSIT KÓDEM** – aplikace ukáže jednorázový kód k potvrzení v prohlížeči.

Okno **ÚČET** jde otevřít kdykoli z hlavičky aplikace (jiný účet, odhlášení).

> Windows může u nepodepsané `.exe` zobrazit SmartScreen „Systém Windows ochránil váš počítač“. Pokračuj přes **Další informace → Přesto spustit**.

### Ze zdrojáků (vývoj)

```powershell
py -m pip install -r requirements.txt
py run.py
```

Kiro CLI i přihlášení vyřeší stejné okno **ÚČET**.

### Sestavení `.exe`

```powershell
.\scripts\build-exe.ps1             # dist\CODEfender\CODEfender.exe + dist\CODEfender-<verze>-win64.zip
.\scripts\build-exe.ps1 -Shortcut   # navíc zástupce na ploše
```

Skript doinstaluje nástroje z `requirements-build.txt` (PyInstaller, Pillow) a ikonu vygeneruje z kódu (`codefender/app_icon.py`).

### Proč je pořád potřeba Kiro CLI?

Kiro nenabízí veřejné API pro přístup k modelům. API klíč (`KIRO_API_KEY`) existuje jen pro headless režim Kiro CLI, je dostupný jen v placených tarifech a CLI stejně vyžaduje. CODEfender proto Kiro CLI instaluje a přihlašuje sám, uživatel s ním do styku nepřijde.

---

## 📋 Požadavky

- **Windows 10/11 (x64)**
- **Kiro účet** – založíš ho při prvním přihlášení (free tier)
- **Kiro CLI** – nainstaluje ho aplikace
- **Python 3.11+** – jen pro běh ze zdrojáků a sestavení `.exe`
- **SAST nástroje** (bandit, semgrep, eslint, cppcheck) – volitelné; agent je použije, když jsou nainstalované, do `.exe` se nepřibalují

---

## 🎯 Co detekuje?

| Jazyk | Zranitelnosti |
|-------|---------------|
| **Python** | SQL injection, command injection, slabé hashování hesel, hardcoded secrets |
| **PHP** | SQL injection, XSS, RCE, file inclusion, type juggling |
| **JavaScript/TS** | XSS, NoSQL injection, prototype pollution, ReDoS |
| **C/C++** | Buffer overflow, use-after-free, memory leaks, null pointer dereference |
| **SQL** | SQL injection, nadměrná oprávnění, blind injection |

---

## 🏗️ Jak to funguje?

```
Desktopová aplikace (PySide6, CODEfender.exe)
    ↓ spustí subprocess
Kiro CLI agent (kiro-cli acp --agent codefender)
    ↓ komunikace přes JSON-RPC 2.0
LLM model přes Kiro (Claude, GPT…)
    ↓ volá tools
SAST nástroje (bandit, semgrep, eslint, cppcheck)
```

**Agent je řízen steering files** (`.kiro/steering/*.md`) – editovatelná pravidla v češtině:
- `behaviour-persona.md` – tón komunikace, zásady
- `workflow-postup.md` – 7 kroků analýzy
- `vulnerabilities-db.md` – katalog CWE pro každý jazyk
- `output-format.md` – přesná struktura reportu

---

## 🧪 Testování

Projekt obsahuje testovací soubory pro ověření funkčnosti:

**Zranitelné kódy** (agent by měl najít chyby):
- `codefender/test_cases/vulnerable/python/sql_injection_01.py`
- `codefender/test_cases/vulnerable/php/xss_01.php`
- `codefender/test_cases/vulnerable/javascript/nosql_injection_01.js`
- `codefender/test_cases/vulnerable/cpp/buffer_overflow_01.cpp`

**Bezpečné kódy** (kontrola false positive):
- `codefender/test_cases/clean/python/secure_db_01.py`
- `codefender/test_cases/clean/php/secure_output_01.php`
- `codefender/test_cases/clean/javascript/secure_dom_01.js`

---

## 📚 Dokumentace

- **[docs/PROJECT-STRUCTURE.md](docs/PROJECT-STRUCTURE.md)** – struktura projektu, tok dat, zabalená aplikace
- **[docs/ACP-COMMUNICATION.md](docs/ACP-COMMUNICATION.md)** – jak funguje propojení s Kiro CLI a přihlášení

---

## ⚙️ Ovládání aplikace

### Přiložení kódu (4 způsoby)
1. **Vložit text** – Ctrl+V do vstupního pole
2. **Přiložit soubor** – tlačítko `PŘILOŽIT SOUBORY` → vyber soubor(y)
3. **Přiložit složku** – tlačítko `PŘILOŽIT SOUBORY` → vyber složku (rekurzivně načte .py, .php, .js, .cpp, .sql)
4. **Drag & drop** – přetáhni soubor/složku myší do okna

### Klávesové zkratky
- `Enter` – odeslat analýzu
- `Shift+Enter` – nový řádek
- `Ctrl+V` – vložit kód

### Tlačítka
- `ANALYZOVAT` – spustit analýzu
- `PŘERUŠIT` – zastavit probíhající analýzu
- `KOPÍROVAT` – zkopírovat poslední odpověď do schránky
- `EXPORT` – uložit celou konverzaci do .txt/.md souboru
- `ÚČET` – instalace Kiro CLI, přihlášení a odhlášení

### Přizpůsobení (⚙ ikona)
- **Barva CRT** – 4 palety (fosforová zelená, amber, ledová modrá, vintage bílá)
- **Velikost písma** – 10-22 px
- **Síla zakřivení** – 0-100 % (vignette efekt)

---

## 🔧 Pokročilé

### Úprava chování agenta
Edituj soubory v `.kiro/steering/`:
- Změň tón komunikace → `behaviour-persona.md`
- Přidej nový typ zranitelnosti → `vulnerabilities-db.md`
- Uprav formát výstupu → `output-format.md`

V `.exe` verzi se pravidla kopírují do `%LOCALAPPDATA%\CODEfender\workspace\.kiro` – trvalé změny dělej v repozitáři a aplikaci znovu sestav.

### Ruční instalace Kiro CLI (záložní cesta)
```powershell
irm 'https://cli.kiro.dev/install.ps1' | iex
kiro-cli login
kiro-cli whoami   # ověření
```

### Časté problémy

**❌ `Nepřihlášeno · klikni na ÚČET`**
- ÚČET → `PŘIHLÁSIT SE V PROHLÍŽEČI`

**❌ Prohlížeč se po přihlášení nevrátí do aplikace**
- ÚČET → vyber poskytovatele → `PŘIHLÁSIT KÓDEM` a potvrď kód v prohlížeči

**❌ Instalace Kiro CLI z aplikace selhala**
- Nainstaluj ho ručně (viz výše) a aplikaci spusť znovu

**❌ `Chyba při analýze: Internal error`**
- Většinou vypršelo přihlášení → ÚČET → přihlas se znovu
- Log Kiro CLI: `%TEMP%\kiro-log\logs\kiro-chat.log` (hledej `NoToken`)

**❌ `.exe` se nespustí nebo spadne**
- Log aplikace: `%LOCALAPPDATA%\CODEfender\codefender.log`

---

## 📝 Struktura projektu

```
CODEfender/
├── .kiro/                    # Konfigurace agenta
│   ├── agents/codefender.json
│   └── steering/*.md
├── codefender/               # Zdrojový kód
│   ├── app.py                # GUI
│   ├── account_dialog.py     # Okno ÚČET (instalace Kiro CLI, přihlášení)
│   ├── kiro_setup.py         # Instalace a přihlášení Kiro CLI bez terminálu
│   ├── acp_client.py         # Komunikace s Kiro CLI
│   ├── paths.py              # Cesty pro vývoj i .exe verzi
│   ├── app_icon.py           # Ikona aplikace (kreslená kódem)
│   ├── ui_theme.py           # 4 barevné palety
│   ├── crt_overlay.py        # CRT efekty
│   └── test_cases/           # Testovací soubory
├── docs/                     # Dokumentace
├── scripts/                  # Instalace, spuštění, sestavení .exe
├── codefender.spec           # PyInstaller konfigurace .exe
├── run.py                    # Spouštěč
├── requirements.txt          # Python závislosti
├── requirements-build.txt    # Nástroje pro sestavení .exe
└── package.json              # Node.js závislosti
```

---

## 📝 Licence

Akademický prototyp vytvořený pro dlouhodobou práci.

---

## 🔗 Odkazy

- **Kiro CLI:** https://kiro.dev/cli/
- **Kiro registrace:** https://kiro.dev/
- **Agent Client Protocol:** https://agentclientprotocol.com/
