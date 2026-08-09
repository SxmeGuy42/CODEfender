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
│   ├── app.py                       # PySide6 GUI – chat, soubor, výběr modelu
│   ├── ui_theme.py                  # QSS styl (retro CRT terminál)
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
│   └── results/                     # Výstupy testování a metriky
│
├── docs/                            # 📚 Dokumentace projektu
│   └── specs/                       # Specifikace (pro vývojáře)
│
├── scripts/                         # 🔧 Pomocné skripty
│   ├── install.ps1
│   └── run-app.ps1
│
├── run.py                           # ▶️ Hlavní spouštěcí skript aplikace
├── .gitignore
├── requirements.txt                 # 📦 Python závislosti
├── package.json                     # 📦 Node.js závislosti (ESLint toolchain)
└── README.md                        # 📖 Hlavní dokumentace



#### **Konvence pojmenování**

* Top-level složky se pojmenovávají malými písmeny (`codefender`, `docs`, `scripts`)
* Soubory v `codefender/` používají `snake_case.py` (Python PEP8)
* Steering soubory mají vždy popisný název (`vulnerabilities-db.md`, ne `rules1.md`)
* Testovací soubory obsahují typ chyby v názvu (`sql_injection_01.py`)



#### **Kde se ukládají výstupy**

* Finální reporty a metriky testování patří do `codefender/results/`
* Analyzovaný vložený text se ukládá do systémového temp adresáře a po analýze se maže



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
* Kiro hook → `.kiro/hooks/`
* Dokumentace → `docs/`
