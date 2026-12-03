---
inclusion: always
---

### **Structure – struktura repozitáře**



#### **Přehled adresářové struktury**



CODEfender/
│
├── .kiro/                           # ⚙️ Konfigurace Kiro agenta (jádro CODEfenderu)
│   ├── steering/                    # 📋 Pravidla řídící chování agenta
│   │   ├── product.md               # Účel a cíl agenta
│   │   ├── tech.md                  # Technologický stack
│   │   ├── structure.md             # Tento soubor
│   │   ├── behaviour-persona.md     # Styl komunikace
│   │   ├── workflow-postup.md       # Postup analýzy
│   │   ├── vulnerabilities-db.md    # Katalog slabin
│   │   ├── agent-vulnerabilities-db.md # Nové slabiny navržené agentem (zapisuje aplikace)
│   │   └── output-format.md         # Formát výstupu
│   └── agents/
│       └── codefender.json          # Definice custom agenta `codefender`
│
├── codefender/                      # 🖥️ Desktopová aplikace (GUI klient)
│   ├── __init__.py                  # Verze aplikace (`__version__`)
│   ├── acp_client.py                # ACP klient – komunikace s `kiro-cli acp`
│   ├── backend.py                   # Společné rozhraní AI: Kiro / lokální model
│   ├── knowledge.py                 # Čtení znalostní báze, ověřený zápis nových slabin
│   ├── settings.py                  # Nastavení (zvolená AI, lokální model, zařízení)
│   ├── app.py                       # PySide6 GUI – chat, soubor, AI, model, settings
│   ├── account_dialog.py            # Okno ÚČET – instalace Kiro CLI, přihlášení
│   ├── local_dialog.py              # Okno MODELY – runtime a modely lokálního režimu
│   ├── kiro_setup.py                # Instalace MSI, kiro-cli login/logout bez terminálu
│   ├── local/                       # Lokální (offline) režim
│   │   ├── manifest.json            # Připnutý llama.cpp a modely (URL + SHA-256)
│   │   ├── runtime.py               # Stažení a ověření runtime/modelů
│   │   ├── server.py                # llama-server jako podproces (127.0.0.1, API klíč)
│   │   ├── signatures.py            # Ručně psané statické signatury
│   │   ├── rules.py                 # Spouštění signatur a detektorů
│   │   ├── pipeline.py              # Ověření modelem, vysvětlení, opravený kód
│   │   ├── report.py                # Report přesně podle output-format.md
│   │   └── backend.py               # LocalBackend – řízení konverzace
│   ├── paths.py                     # Cesty pro vývoj i .exe verzi
│   ├── app_icon.py                  # Ikona aplikace kreslená kódem
│   ├── ui_theme.py                  # 4 barevné palety, build_qss/build_chat_css
│   ├── crt_overlay.py               # CRT overlay – vignette + scan-line efekt
│   ├── test_cases/                  # Testovací soubory
│   │   ├── vulnerable/              # Zranitelné kódy
│   │   │   ├── python/
│   │   │   ├── php/
│   │   │   ├── javascript/
│   │   │   ├── cpp/
│   │   │   └── sql/
│   │   └── clean/                   # Bezpečné kódy
│   │       ├── python/
│   │       ├── php/
│   │       ├── javascript/
│   │       ├── cpp/
│   │       └── sql/
│
├── docs/                            # 📚 Dokumentace projektu
│   ├── PROJECT-STRUCTURE.md
│   └── ACP-COMMUNICATION.md
│
├── scripts/                         # 🔧 Pomocné skripty
│   ├── install.ps1                  # Instalace Python závislostí
│   ├── build-exe.ps1                # Sestavení CODEfender.exe + ZIP
│   └── build_assets.py              # Ikona .ico + informace o verzi pro .exe
│
├── LICENSE                          # Licence MIT
├── codefender.spec                  # PyInstaller konfigurace .exe
├── run.py                           # ▶️ Hlavní spouštěcí skript aplikace
├── .gitignore
├── requirements.txt                 # 📦 Python závislosti
└── requirements-build.txt           # 📦 Nástroje pro sestavení .exe



#### **Konvence pojmenování**

* Top-level složky se pojmenovávají malými písmeny (`codefender`, `docs`, `scripts`)
* Soubory v `codefender/` používají `snake_case.py` (Python PEP8)
* Steering soubory mají vždy popisný název (`vulnerabilities-db.md`, ne `rules1.md`)
* Testovací soubory obsahují typ chyby v názvu (`sql_injection_01.py`)



#### **Kde se ukládají výstupy**

* Reporty se zobrazují přímo v GUI chatu, trvale se uloží jen přes `EXPORT` (`.txt`/`.md`).
* Aplikace analyzovaný kód neukládá na disk; v režimu Kiro ho posílá ke zpracování do Kiro.
* Nové slabiny potvrzené uživatelem → `agent-vulnerabilities-db.md` (v `.exe` verzi v `%LOCALAPPDATA%\CODEfender\workspace\.kiro\steering\`).
* Nastavení (zvolená AI, lokální model, zařízení) → `%LOCALAPPDATA%\CODEfender\settings.json`.
* Lokální režim (runtime llama.cpp, modely, log serveru) → `%LOCALAPPDATA%\CODEfender\local\`.
* Log `.exe` verze → `%LOCALAPPDATA%\CODEfender\codefender.log`.
* Výstupy testování se do repozitáře neukládají.



#### **Vztah mezi složkami**

**`.kiro/steering/`**
- Obsahuje pravidla, kterými se agent řídí při každé analýze
- Načítá je Kiro agent automaticky při startu ACP session
- Lokální režim z nich čte znalostní bázi (`vulnerabilities-db.md`, `agent-vulnerabilities-db.md`)
- Editace = změna chování agenta při další session (v `.exe` verzi až po novém sestavení)

**`.kiro/agents/codefender.json`**
- Definuje agenta `codefender`: povolené nástroje, permissions, odkaz na steering
- Aplikace ho aktivuje parametrem `--agent codefender`

**`codefender/`**
- Desktopový klient (GUI). V režimu Kiro analýzu provádí Kiro agent, aplikace jen zobrazuje
- `acp_client.py` je jediné místo komunikace s `kiro-cli`
- `knowledge.py` je jediné místo, které zapisuje do `agent-vulnerabilities-db.md` (po potvrzení uživatelem)

**`codefender/local/`**
- Lokální režim: llama.cpp server, signatury, report skládaný aplikací
- Ze znalostní báze jen čte

**`docs/`**
- Dokumentace pro vývojáře a uživatele
- Neovlivňuje runtime chování agenta



#### **Pravidla pro rozšiřování struktury**

* Nový SAST nástroj → přidat do `toolsSettings.execute_bash.allowedCommands` v `.kiro/agents/codefender.json` + zmínit v `.kiro/steering/tech.md`
* Nový jazyk → rozšíření `.kiro/steering/vulnerabilities-db.md` + testovací soubory v `codefender/test_cases/`
* Změna chování agenta → editace příslušného souboru v `.kiro/steering/`
* Změna GUI → `codefender/app.py`, styl v `codefender/ui_theme.py`
* Nová barevná paleta → přidat záznam do `THEMES` dict v `codefender/ui_theme.py`
* CRT efekt → `codefender/crt_overlay.py`
* Instalace / přihlášení Kiro CLI → `codefender/kiro_setup.py`, okno v `codefender/account_dialog.py`
* Nový lokální model nebo verze llama.cpp → `codefender/local/manifest.json` (URL připnutá na commit + SHA-256)
* Nová statická signatura lokálního režimu → `codefender/local/signatures.py` (+ ověřit na `test_cases`)
* Ikona → `codefender/app_icon.py`, sestavení `.exe` → `scripts/build-exe.ps1` + `codefender.spec`
* Kiro hook → `.kiro/hooks/`
* Dokumentace → `docs/`
