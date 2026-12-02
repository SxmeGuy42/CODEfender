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
│   │   └── output-format.md         # Formát výstupu
│   ├── agents/
│   │   └── codefender.json          # Definice custom agenta `codefender`
│   └── hooks/                       # Kiro hooks (volitelné)
│
├── codefender/                      # 🖥️ Desktopová aplikace (GUI klient)
│   ├── acp_client.py                # ACP klient – komunikace s `kiro-cli acp`
│   ├── app.py                       # PySide6 GUI – chat, soubor, model, settings
│   ├── account_dialog.py            # Okno ÚČET – instalace Kiro CLI, přihlášení
│   ├── kiro_setup.py                # Instalace MSI, kiro-cli login/logout bez terminálu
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
│   ├── run-app.ps1                  # Spuštění ze zdrojáků
│   ├── build-exe.ps1                # Sestavení CODEfender.exe + ZIP
│   └── build_assets.py              # Ikona .ico + informace o verzi pro .exe
│
├── codefender.spec                  # PyInstaller konfigurace .exe
├── run.py                           # ▶️ Hlavní spouštěcí skript aplikace
├── .gitignore
├── requirements.txt                 # 📦 Python závislosti
├── requirements-build.txt           # 📦 Nástroje pro sestavení .exe
└── package.json                     # 📦 Node.js závislosti (ESLint toolchain)



#### **Konvence pojmenování**

* Top-level složky se pojmenovávají malými písmeny (`codefender`, `docs`, `scripts`)
* Soubory v `codefender/` používají `snake_case.py` (Python PEP8)
* Steering soubory mají vždy popisný název (`vulnerabilities-db.md`, ne `rules1.md`)
* Testovací soubory obsahují typ chyby v názvu (`sql_injection_01.py`)



#### **Kde se ukládají výstupy**

* Reporty agenta se zobrazují přímo v GUI chatu – nejsou trvale ukládané.
* Analyzovaný vložený text/soubory se dočasně zpracovávají v paměti nebo systémovém temp adresáři agenta.
* Výstupy testování (pokud se provádí) se generují dočasně a nejsou součástí běžného použití aplikace.



#### **Vztah mezi složkami**

**`.kiro/steering/`**
- Obsahuje pravidla, kterými se agent řídí při každé analýze
- Načítá je Kiro agent automaticky při startu ACP session
- Editace = okamžitá změna chování agenta při další session

**`.kiro/agents/codefender.json`**
- Definuje agenta `codefender`: povolené nástroje, permissions, odkaz na steering
- Aplikace ho aktivuje parametrem `--agent codefender`

**`codefender/`**
- Desktopový klient (GUI). Neobsahuje logiku analýzy – tu provádí Kiro agent
- `acp_client.py` je jediné místo komunikace s `kiro-cli`

**`docs/`**
- Dokumentace pro vývojáře a uživatele
- Neovlivňuje runtime chování agenta



#### **Pravidla pro rozšiřování struktury**

* Nový SAST nástroj → přidat do whitelistu `permissions` v `.kiro/agents/codefender.json` + zmínit v `.kiro/steering/tech.md`
* Nový jazyk → rozšíření `.kiro/steering/vulnerabilities-db.md` + testovací soubory v `codefender/test_cases/`
* Změna chování agenta → editace příslušného souboru v `.kiro/steering/`
* Změna GUI → `codefender/app.py`, styl v `codefender/ui_theme.py`
* Nová barevná paleta → přidat záznam do `THEMES` dict v `codefender/ui_theme.py`
* CRT efekt → `codefender/crt_overlay.py`
* Instalace / přihlášení Kiro CLI → `codefender/kiro_setup.py`, okno v `codefender/account_dialog.py`
* Ikona → `codefender/app_icon.py`, sestavení `.exe` → `scripts/build-exe.ps1` + `codefender.spec`
* Kiro hook → `.kiro/hooks/`
* Dokumentace → `docs/`
