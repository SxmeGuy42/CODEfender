---
inclusion: always
---

### **Tech – technologický stack projektu**



#### **Vývojové prostředí**

* **Kiro IDE** – primární prostředí pro vývoj, správu steering files a spec-driven generování desktopové aplikace.
* **Git** – verzování projektu (steering soubory, kód aplikace, testovací sada).



#### **Agent (jádro analýzy)**

* **Kiro agent** – samotnou analýzu provádí Kiro, ne knihovna třetí strany. Žádný vlastní orchestrační kód (LangChain/LangGraph) ani API klíče od Anthropic/OpenAI se nepoužívají.
* **`kiro-cli acp`** – Kiro běží jako ACP agent (Agent Client Protocol) spuštěný jako podproces. Komunikace probíhá přes JSON-RPC 2.0 na stdin/stdout.
* **`.kiro/agents/codefender.json`** – definice custom agenta `codefender`: povolené nástroje, permissions a odkaz na steering files. Aplikace spouští `kiro-cli acp --agent codefender`.
* **Steering files v `.kiro/steering/`** – řídí chování agenta (postup, znalostní báze, formát výstupu, persona). Agent je načítá automaticky při startu session.



#### **Desktopové rozhraní (frontend)**

* **PySide6 (Qt 6)** – nativní desktopová aplikace, žádný webový server ani prohlížeč.
* **`codefender/app.py`** – vstupní bod GUI: chatovací okno, vstup textu, vložení souboru, výběr modelu, přizpůsobení vzhledu.
* **`codefender/crt_overlay.py`** – překryvný widget nad chatem: vignette (radial gradient) + scan-line efekt kopírující tvar CRT přes clip path.
* **`codefender/ui_theme.py`** – 4 barevné palety (Fosforová zelená / Amber / Ledová modrá / Vintage bílá), `build_qss()` / `build_chat_css()` skládají QSS pro aktuální paletu a velikost fontu (10-22 px).
* **`QTextBrowser.setMarkdown()`** – renderování reportů včetně tabulek nálezů podle `output-format.md`.
* **Qt Style Sheets (QSS)** – vzhled aplikace (retro CRT terminál: béžový rám, tmavá obrazovka, fosforový monospace text).
* **Přizpůsobení vzhledu** – popup `SettingsDialog` (barva CRT, velikost písma, síla vignette) s live preview.
* **Práce s reportem** – tlačítka `KOPÍROVAT` (poslední odpověď do schránky) a `EXPORT` (celá konverzace do `.txt`/`.md`).
* **Drag & drop** – přetažením souboru/složky do okna se přílohy načtou.
* **Okno ÚČET** (`codefender/account_dialog.py` + `codefender/kiro_setup.py`) – instalace Kiro CLI (oficiální MSI ověřené SHA-256) a přihlášení přes `kiro-cli login` bez terminálu.
* **Ikona** – kreslená kódem v `codefender/app_icon.py`, pro `.exe` ji `scripts/build_assets.py` převede na `.ico` (Pillow).
* Aplikace se spouští jako `CODEfender.exe` (PyInstaller, `scripts/build-exe.ps1`), ze zdrojáků příkazem `py run.py`.



#### **LLM / model**

* **AI volí uživatel v hlavičce aplikace:** `Kiro (cloud)` nebo `Lokální (offline)`. Společné rozhraní je v `codefender/backend.py`.
* Model **volí uživatel v aplikaci** z rozbalovacího seznamu; u Kira se seznam načítá dynamicky z ACP session.
* Přepnutí modelu se u Kira provádí ACP metodou `session/set_model` – bez zásahu do kódu nebo konfigurace.
* Přístup k modelům zajišťuje Kiro (přihlášení přes `kiro-cli`), aplikace nespravuje žádné API klíče. Kiro nemá veřejné API pro modely, proto je `kiro-cli` nutnou součástí i v `.exe` verzi.



#### **Lokální (offline) režim**

* **llama.cpp `llama-server`** (Windows build s Vulkanem, umí i CPU) běží jako podproces aplikace jen na `127.0.0.1` s náhodným API klíčem. Spouští se s aplikací / přepnutím AI a končí s ní (Windows Job Object ho ukončí i při pádu).
* **Modely GGUF** (Qwen3.5 4B/9B/2B – licence Apache 2.0) a runtime jsou v `codefender/local/manifest.json` připnuté na verzi a SHA-256; stahují se jednou v okně **MODELY** do `%LOCALAPPDATA%\CODEfender\local`.
* **Analýza:** ručně psané statické signatury (`codefender/local/signatures.py`, `rules.py`) → model ověří kandidáty a doplní nálezy (výstup vynucený JSON schématem) → nález bez doslovné citace kódu se zahodí → report skládá aplikace přesně podle `output-format.md` (`codefender/local/report.py`).
* **Znalostní báze:** lokální model dostává výtah z `vulnerabilities-db.md` i `agent-vulnerabilities-db.md`, takže využívá i slabiny, které doplnil Kiro. Do databází nezapisuje.
* Lokální režim je méně spolehlivý než Kiro; nálezy jsou orientační.



#### **Statická analýza (SAST nástroje) podle jazyka**

|**JAZYK**|**NÁSTROJ**|
|-|-|
|Python|Bandit, Safety CLI (kontrola závislostí)|
|PHP|PHP\_CodeSniffer + phpcs-security-audit|
|JavaScript/TypeScript|ESLint + eslint-plugin-security, eslint-plugin-no-secrets|
|C/C++|Cppcheck, Flawfinder|
|Víceúčelové (všechny jazyky)|Semgrep|



* Node.js + npm jsou nutné pro běh ESLint toolchainu (JavaScript analýza).
* Nástroje spouští agent přes `shell` nad dočasně uloženým analyzovaným souborem; jejich výstup (JSON/text) agent interpretuje v kontextu celého kódu.
* Povolené shell příkazy jsou omezené whitelistem v `permissions` agenta – jiné příkazy jsou blokované.



#### **Instalace závislostí (orientační)**

```bash
# Kiro CLI (Windows 11, PowerShell) – poskytuje agenta
irm 'https://cli.kiro.dev/install.ps1' | iex

# Python závislosti (GUI + SAST nástroje)
pip install PySide6 bandit semgrep

# ESLint toolchain pro JavaScript/TypeScript
npm install --save-dev eslint eslint-plugin-security eslint-plugin-no-secrets

# Cppcheck a Flawfinder instalovat jako systémový balíček nebo přes správce balíčků
```



#### **Testovací prostředí**

* **`codefender/test_cases/vulnerable/`** – kódy s úmyslně vloženými chybami.
* **`codefender/test_cases/clean/`** – kódy bez chyb, pro ověření míry falešných poplachů.
* Výstupy testování se generují dočasně (skripty `_diag_*.py` → `_*_out.txt` v root), ne do trvalé složky.



#### **Omezení a předpoklady**

* Celý systém běží lokálně, bez závislosti na cloudovém nasazení (kromě inference modelů zajištěné Kirem; v lokálním režimu ani té).
* Provoz nevyžaduje Docker ani Kubernetes – jde o jednoduchý lokální Python runtime + `kiro-cli`, případně `llama-server`.
* Analýza je omezena na staticky analyzovatelný kód (žádné dynamické spouštění nahraného souboru z bezpečnostních důvodů).
* Agent nemá povolený zápis do souborů (`fs_write` je blokovaný) – opravený kód dodává jako text v chatu. Nové slabiny jen navrhuje blokem ` ```codefender-kb `, do `agent-vulnerabilities-db.md` je po potvrzení uživatelem zapisuje aplikace (`codefender/knowledge.py`).
