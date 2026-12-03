# 🛡️ CODEfender

AI agent pro bezpečnostní analýzu kódu – detekuje SQL injection, XSS, command injection, buffer overflow a další zranitelnosti.

Analýzu dělá buď **agent Kiro v cloudu** (nejpřesnější), nebo **lokální model přímo na počítači** – ten funguje i bez internetu, je ale méně spolehlivý. Přepíná se v hlavičce aplikace (**AI:**).

---

## 🚀 Instalace

### Hotová aplikace (doporučeno)

1. Stáhni `CODEfender-<verze>-win64.zip` z [Releases](../../releases) a rozbal ho kamkoli. Dokud tam žádný ZIP není, sestav si ho sám (viz Sestavení `.exe` níže).
2. Spusť `CODEfender.exe`. Python ani terminál nejsou potřeba.
3. Při prvním spuštění (výchozí AI je Kiro) se otevře okno **ÚČET**:
   - **NAINSTALOVAT KIRO CLI** – aplikace stáhne oficiální instalátor z kiro.dev (asi 350 MB), ověří jeho SHA-256 a nainstaluje ho bez administrátorských práv,
   - **PŘIHLÁSIT SE V PROHLÍŽEČI** – otevře přihlašovací stránku Kiro (GitHub, Google, AWS Builder ID nebo organizace); účet zdarma se dá založit tamtéž,
   - když se prohlížeč po přihlášení nevrátí do aplikace, použij **PŘIHLÁSIT KÓDEM** – aplikace ukáže jednorázový kód k potvrzení v prohlížeči.

Okno **ÚČET** jde otevřít kdykoli z hlavičky aplikace (jiný účet, odhlášení). Kdo chce jen lokální režim bez účtu, okno zavře a v hlavičce přepne AI (viz Lokální režim).

> Windows může u nepodepsané `.exe` zobrazit SmartScreen „Systém Windows ochránil váš počítač“. Pokračuj přes **Další informace → Přesto spustit**.

### Ze zdrojáků (vývoj)

```powershell
py -m pip install -r requirements.txt
py run.py
```

Závislosti nainstaluje i `.\scripts\install.ps1`. Kiro CLI a přihlášení vyřeší stejné okno **ÚČET**.

### Sestavení `.exe`

```powershell
.\scripts\build-exe.ps1             # dist\CODEfender\CODEfender.exe + dist\CODEfender-<verze>-win64.zip
.\scripts\build-exe.ps1 -Shortcut   # navíc zástupce na ploše
```

Skript doinstaluje nástroje z `requirements-build.txt` (PyInstaller, Pillow) a ikonu vygeneruje z kódu (`codefender/app_icon.py`).

### Proč je pořád potřeba Kiro CLI?

Kiro nenabízí veřejné API pro přístup k modelům. API klíč (`KIRO_API_KEY`) existuje jen pro headless režim Kiro CLI, je dostupný jen v placených tarifech a CLI stejně vyžaduje. CODEfender proto Kiro CLI instaluje a přihlašuje sám, uživatel s ním do styku nepřijde. Bez Kiro CLI i bez účtu funguje lokální režim (viz níže).

---

## 💻 Lokální (offline) režim

1. V hlavičce přepni **AI:** na **Lokální (offline)**.
2. Při prvním použití se otevře okno **MODELY**: stáhni runtime **llama.cpp** (asi 40 MB) a model. Obojí je v `codefender/local/manifest.json` připnuté na konkrétní verzi a před použitím se ověří SHA-256. Přerušené stahování příště naváže.
3. **POUŽÍT** – aplikace spustí `llama-server` a model načte do grafiky (Vulkan), při chybě na procesor. První načtení nového modelu může trvat až minutu.

Od té chvíle analýza nepotřebuje internet ani účet. Server se spouští s aplikací (nebo přepnutím AI) a končí s ní.

| Model | Velikost | Doporučeno pro |
|-------|----------|----------------|
| Qwen3.5 4B (Q4_K_M) – výchozí | 2,8 GB | grafika se 4 GB, nebo jen procesor |
| Qwen3.5 9B (Q4_K_M) – nejpřesnější | 5,3 GB | grafika s 8 GB a víc |
| Qwen3.5 2B (Q4_K_M) | 1,2 GB | slabší počítače |

Všechny modely mají licenci Apache 2.0. Na testovacích souborech jsou ověřené Qwen3.5 4B a 9B, 2B zatím ne. Jiný model GGUF jde přidat tlačítkem **IMPORTOVAT .GGUF**, bez záruky, že zvládne výstup podle JSON schématu. Data leží v `%LOCALAPPDATA%\CODEfender\local`.

**Jak lokální režim analyzuje:** ručně psané statické signatury najdou kandidáty → model je s výtahem ze znalostní báze (`vulnerabilities-db.md` + `agent-vulnerabilities-db.md`) potvrdí nebo zamítne a doplní další nálezy → nález, který doslovně necituje kód, se zahodí → report složí aplikace přesně podle `output-format.md`. Navazující zprávy fungují stejně jako u Kira: číslo nálezu = vysvětlení, `ano` = opravený soubor.

---

## 📋 Požadavky

- **Windows 10/11 (x64)**
- **Kiro účet** – jen pro režim Kiro; založíš ho při prvním přihlášení (free tier)
- **Kiro CLI** – jen pro režim Kiro, nainstaluje ho aplikace
- **Lokální režim** – volitelný; 1,2–5,3 GB na disku podle modelu, doporučená grafika s podporou Vulkan (jinak běží na procesoru)
- **Python 3.11+** – jen pro běh ze zdrojáků a sestavení `.exe`
- **SAST nástroje** – volitelné, jen pro režim Kiro: bandit a semgrep nainstaluje `requirements.txt`, cppcheck a flawfinder je potřeba doinstalovat ručně; do `.exe` se nepřibalují (podrobnosti v `.kiro/steering/tech.md`)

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
SAST nástroje (bandit, semgrep, cppcheck, flawfinder)
```

V lokálním režimu místo Kiro CLI běží `llama-server` (llama.cpp) s modelem GGUF jen na `127.0.0.1`, s náhodným API klíčem.

**Agent je řízen steering files** (`.kiro/steering/*.md`) – editovatelná pravidla v češtině:
- `behaviour-persona.md` – tón komunikace, zásady
- `workflow-postup.md` – 7 kroků analýzy
- `vulnerabilities-db.md` – katalog CWE pro každý jazyk
- `agent-vulnerabilities-db.md` – nové slabiny, které agent během analýz objevil
- `output-format.md` – přesná struktura reportu

### Zápis nových slabin

Když Kiro najde slabinu, která ve znalostní bázi chybí, přidá na konec odpovědi strojový blok ` ```codefender-kb ` s JSON návrhem. Aplikace blok v chatu nezobrazí, ověří ho (jazyk, CWE, délky, duplicity v obou databázích), zeptá se na potvrzení a teprve potom ho zapíše do `agent-vulnerabilities-db.md` pod správný jazyk s dalším číslem a značkou `[NOVÁ - datum]`. Agent sám do souborů nezapisuje – k zápisu by ho jinak mohl navést i text v analyzovaném kódu.

---

## 🧪 Testování

V `codefender/test_cases/` je 8 souborů s úmyslně vloženými chybami (`vulnerable/`) a 8 bezpečných protějšků (`clean/`) pro kontrolu falešných poplachů:

| Jazyk | Zranitelné | Bezpečné |
|-------|------------|----------|
| Python | `sql_injection_01.py`, `command_injection_01.py` | `secure_db_01.py`, `secure_subprocess_01.py` |
| PHP | `sql_injection_01.php`, `xss_01.php` | `secure_db_01.php`, `secure_output_01.php` |
| JavaScript | `nosql_injection_01.js`, `xss_01.js` | `secure_api_01.js`, `secure_dom_01.js` |
| C++ | `buffer_overflow_01.cpp` | `secure_string_01.cpp` |
| SQL | `sql_injection_01.sql` | `secure_queries_01.sql` |

Lokální režim je na nich ověřený s modely Qwen3.5 4B i 9B: u všech 8 zranitelných souborů hlásil nálezy, u 8 bezpečných žádný falešný poplach.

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
- `AI:` – Kiro (cloud) nebo Lokální (offline)
- `ANALYZOVAT` – spustit analýzu
- `PŘERUŠIT` – zastavit probíhající analýzu
- `KOPÍROVAT` – zkopírovat poslední odpověď do schránky
- `EXPORT` – uložit celou konverzaci do .txt/.md souboru
- `ÚČET` – instalace Kiro CLI, přihlášení a odhlášení (režim Kiro)
- `MODELY` – stažení runtime a modelů, volba grafika/CPU (lokální režim)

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
- Nové slabiny od agenta zapisuje aplikace do `agent-vulnerabilities-db.md`; po kontrole je ručně přesuň do `vulnerabilities-db.md`

V `.exe` verzi se pravidla kopírují do `%LOCALAPPDATA%\CODEfender\workspace\.kiro` – trvalé změny dělej v repozitáři a aplikaci znovu sestav. Výjimkou je `agent-vulnerabilities-db.md`: existující kopie se při aktualizaci nepřepisuje, aby nezmizely zapsané slabiny.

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

**❌ Lokální model nejde spustit**
- MODELY → ZAŘÍZENÍ → `Jen procesor (CPU)` (ovladač grafiky bez Vulkanu)
- Log serveru: `%LOCALAPPDATA%\CODEfender\local\llama-server.log`

**❌ Lokální analýza je pomalá**
- Na procesoru je to normální; menší model (Qwen3.5 2B) nebo grafika pomůže

---

## 📝 Struktura projektu

```
CODEfender/
├── .kiro/                    # Konfigurace agenta
│   ├── agents/codefender.json
│   └── steering/*.md
├── codefender/               # Zdrojový kód
│   ├── app.py                # GUI
│   ├── backend.py            # Společné rozhraní AI (Kiro / lokální model)
│   ├── knowledge.py          # Znalostní báze: čtení, ověřený zápis nových slabin
│   ├── settings.py           # Nastavení (zvolená AI, model, zařízení)
│   ├── account_dialog.py     # Okno ÚČET (instalace Kiro CLI, přihlášení)
│   ├── local_dialog.py       # Okno MODELY (lokální režim)
│   ├── local/                # Lokální režim: llama.cpp, signatury, report
│   ├── kiro_setup.py         # Instalace a přihlášení Kiro CLI bez terminálu
│   ├── acp_client.py         # Komunikace s Kiro CLI
│   ├── paths.py              # Cesty pro vývoj i .exe verzi
│   ├── app_icon.py           # Ikona aplikace (kreslená kódem)
│   ├── ui_theme.py           # 4 barevné palety
│   ├── crt_overlay.py        # CRT efekty
│   └── test_cases/           # Testovací soubory
├── docs/                     # Dokumentace
├── scripts/                  # Instalace závislostí, sestavení .exe
├── LICENSE                   # Licence MIT
├── codefender.spec           # PyInstaller konfigurace .exe
├── run.py                    # Spouštěč
├── requirements.txt          # Python závislosti
└── requirements-build.txt    # Nástroje pro sestavení .exe
```

---

## 📝 Licence

Akademický prototyp vytvořený pro dlouhodobou práci, zdrojový kód pod licencí MIT (viz [LICENSE](LICENSE)). Lokální modely mají vlastní licenci (Apache 2.0), llama.cpp je pod MIT.

---

## 🔗 Odkazy

- **Kiro CLI:** https://kiro.dev/cli/
- **Kiro registrace:** https://kiro.dev/
- **Agent Client Protocol:** https://agentclientprotocol.com/
- **llama.cpp:** https://github.com/ggml-org/llama.cpp
