\---

inclusion: always

\---



### **Structure – struktura repozitáře**



#### **Přehled adresářové struktury**



CODEfender/
├── .kiro/
│   ├── steering/
│   │   ├── product.md               # cíl agenta, pro koho je určen
│   │   ├── tech.md                  # technologický stack
│   │   ├── structure.md             # tento soubor
│   │   ├── vulnerabilities-db.md    # znalostní báze slabin a řešení
│   │   ├── workflow-postup.md       # postup analýzy kódu
│   │   ├── behaviour-persona.md     # chování a styl komunikace agenta
│   │   └── output-format.md         # struktura finálního výstupu
│   ├── specs/
│   │   └── security-web-agent/
│   │       ├── requirements.md      # požadavky na webovou appku
│   │       ├── design.md            # technický návrh appky
│   │       └── tasks.md             # rozpad na implementační úkoly
│   └── hooks/                       # (prázdné)
├── app_gradio.py                    # Gradio UI – vstupní bod appky
├── agent/
│   ├── graph.py                     # LangGraph – definice stavového grafu
│   ├── state.py                     # definice stavu agenta
│   ├── steering_loader.py           # načítání steering files
│   └── tools/
│       ├── static_analysis.py       # volání Bandit/Semgrep/ESLint/Cppcheck
│       └── llm_review.py            # kontextová LLM analýza nálezů
├── test_cases/
│   ├── vulnerable/                  # kódy s úmyslně vloženými chybami
│   │   ├── python/
│   │   ├── php/
│   │   ├── javascript/
│   │   ├── cpp/
│   │   └── sql/
│   └── clean/                       # kódy bez chyb (kontrola false positive)
│       ├── python/
│       ├── php/
│       ├── javascript/
│       ├── cpp/
│       └── sql/
├── results/                         # (prázdné - pro budoucí metriky)
├── scripts/
│   ├── install.ps1                  # instalace závislostí
│   └── run-server.ps1               # spuštění serveru
├── docs/
│   ├── START-HERE.md                # úvodní návod
│   ├── SETUP.md                     # rychlý setup
│   ├── CHANGELOG.md                 # historie změn
│   ├── PROJECT-STRUCTURE.md         # organizace souborů
│   ├── STEERING-INTEGRATION.md      # integrace steering files
│   ├── STEERING-FILES-SUMMARY.md    # průvodce steering files
│   └── DATA-FLOW.md                 # diagram toku dat
├── .env                             # API klíče (NIKDY se necommituje)
├── .gitignore
├── requirements.txt                 # Python závislosti
└── package.json                     # Node.js závislosti (ESLint toolchain)



#### **Konvence pojmenování**

* Soubory a složky v `agent/` a `test\\\_cases/` se pojmenovávají v angličtině, malými písmeny se pomlčkou (`kebab-case`), např. `static-analysis.py` se v Pythonu obvykle píše jako `static\\\_analysis.py` (snake\_case dle PEP8).
* Steering soubory mají vždy popisný název odpovídající jejich obsahu (`vulnerabilities-db.md`, ne `rules1.md`).
* Testovací soubory v `test\\\_cases/vulnerable/` obsahují v názvu typ chyby, např. `sql\\\_injection\\\_01.py`, `xss\\\_reflected\\\_01.js`.



#### **Kde se ukládají výstupy**

* Finální reporty a metriky testování patří do `results/`.
* Dočasně nahrané soubory ke kontrole se ukládají do systémového temp adresáře a po analýze se mažou – nikdy se neukládají trvale do repozitáře.



#### **Vztah mezi steering soubory a kódem**

* `product.md`, `tech.md`, `structure.md` popisují projekt jako celek a načítají se vždy (`inclusion: always`).
* `vulnerabilities-db.md`, `workflow-postup.md`, `behaviour-persona.md`, `output-format.md` řídí konkrétní chování agenta při analýze a jsou rovněž nastaveny na `always`, protože platí pro každou konverzaci.
* Steering files se načítají pomocí `agent/steering_loader.py` a tvoří system prompt pro LLM.
* Specy v `.kiro/specs/` se týkají výhradně vývoje samotné webové appky (Gradio UI), ne chování bezpečnostního agenta při analýze kódu.



#### **Pravidla pro rozšiřování struktury**

* Nový SAST nástroj se přidává jako samostatný modul do `agent/tools/`, nikdy se nemíchá do `graph.py`.
* Nový programovací jazyk k analýze vyžaduje: rozšíření `vulnerabilities-db.md`, přidání testovacích souborů do `test\\\_cases/` a případně nového nástroje do `tech.md` a `agent/tools/`.

