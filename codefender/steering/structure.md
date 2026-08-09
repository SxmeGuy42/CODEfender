---

inclusion: always

---



### **Structure – struktura repozitáře**



#### **Přehled adresářové struktury**



CODEfender/
│
├── codefender/                      # 🤖 CODEfender aplikace
│   ├── agent/                       # Logika AI agenta
│   │   ├── graph.py                 # LangGraph orchestrace
│   │   ├── state.py                 # Stavový model
│   │   ├── steering_loader.py       # Načítání steering files
│   │   └── tools/
│   │       ├── static_analysis.py   # SAST nástroje
│   │       └── llm_review.py        # LLM analýza
│   ├── steering/                    # 📋 Instrukce pro agenta
│   │   ├── product.md               # Účel a cíl agenta
│   │   ├── tech.md                  # Technologický stack
│   │   ├── structure.md             # Tento soubor
│   │   ├── behaviour-persona.md     # Styl komunikace
│   │   ├── workflow-postup.md       # Postup analýzy
│   │   ├── vulnerabilities-db.md    # Katalog slabin
│   │   └── output-format.md         # Formát výstupu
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
│   ├── results/                     # Výstupy testování (prázdné)
│   └── app_gradio.py                # Gradio UI – vstupní bod
│
├── docs/                            # 📚 Dokumentace projektu
│   ├── START-HERE.md
│   ├── SETUP.md
│   ├── CHANGELOG.md
│   ├── PROJECT-STRUCTURE.md
│   ├── STEERING-INTEGRATION.md
│   ├── STEERING-FILES-SUMMARY.md
│   ├── DATA-FLOW.md
│   ├── KIRO-FILES-UPDATE.md
│   ├── PROJECT-REORGANIZATION.md
│   ├── REORGANIZATION-SUMMARY.md
│   └── specs/                       # Specifikace (pro vývojáře)
│       └── security-web-agent/
│           ├── requirements.md
│           ├── design.md
│           └── tasks.md
│
├── kiro/                            # ⚙️ Konfigurace Kiro IDE
│   ├── README.md
│   ├── hooks/                       # Kiro IDE hooks
│   └── agents/                      # Custom Kiro agents
│
├── scripts/                         # 🔧 Pomocné skripty
│   ├── install.ps1
│   └── run-server.ps1
│
├── .env                             # 🔒 API klíče (necommituje se)
├── .gitignore
├── requirements.txt                 # 📦 Python závislosti
├── package.json                     # 📦 Node.js závislosti
├── run.py                           # ▶️ Hlavní spouštěcí skript
└── README.md                        # 📖 Hlavní dokumentace



#### **Konvence pojmenování**

* Top-level složky se pojmenovávají malými písmeny (`codefender`, `steering`, `kiro`, `docs`)
* Soubory v `codefender/agent/` používají `snake_case.py` (Python PEP8)
* Steering soubory mají vždy popisný název (`vulnerabilities-db.md`, ne `rules1.md`)
* Testovací soubory obsahují typ chyby v názvu (`sql_injection_01.py`)



#### **Kde se ukládají výstupy**

* Finální reporty a metriky testování patří do `codefender/results/`
* Dočasně nahrané soubory se ukládají do systémového temp adresáře a po analýze se mažou



#### **Vztah mezi složkami**

**`codefender/steering/`**
- Obsahuje instrukce pro CODEfender agenta
- Načítá se automaticky při každé analýze přes `steering_loader.py`
- Editace = okamžitá změna chování agenta

**`codefender/agent/`**
- Implementace AI agenta (LangGraph)
- Načítá steering files z `codefender/steering/`
- Orchestrace analýzy a tool-calling

**`codefender/app_gradio.py`**
- Webové rozhraní (Gradio)
- Komunikuje s agentem
- Spouští se přes `run.py` v root

**`docs/`**
- Dokumentace pro vývojáře a uživatele
- Neovlivňuje runtime chování
- Obsahuje specs v `docs/specs/`

**`kiro/`**
- Konfigurace Kiro IDE
- NEOVLIVŇUJE CODEfender agenta
- Pouze pro Kiro IDE features



#### **Pravidla pro rozšiřování struktury**

* Nový SAST nástroj → `codefender/agent/tools/`
* Nový jazyk → rozšíření `codefender/steering/vulnerabilities-db.md` + testovací soubory
* Změna chování agenta → editace příslušného souboru v `codefender/steering/`
* Kiro IDE hook → `kiro/hooks/`
* Dokumentace → `docs/`
