# 📂 Struktura projektu a tok dat

## Adresářová struktura

```
CODEfender/
├── .kiro/                          # Konfigurace Kiro agenta = jádro CODEfenderu
│   ├── steering/                   #   pravidla řídící agenta (inclusion: always)
│   │   ├── product.md
│   │   ├── tech.md
│   │   ├── structure.md
│   │   ├── behaviour-persona.md
│   │   ├── workflow-postup.md
│   │   ├── vulnerabilities-db.md
│   │   ├── agent-vulnerabilities-db.md  # nové slabiny od agenta (zapisuje aplikace)
│   │   └── output-format.md
│   └── agents/
│       └── codefender.json         #   nástroje, permissions, welcomeMessage
│
├── codefender/                     # Desktopová aplikace
│   ├── __init__.py                 #   __version__
│   ├── app.py                      #   PySide6 okno, chat, volba AI a modelu, settings
│   ├── backend.py                  #   společné rozhraní AI: KiroBackend / LocalBackend
│   ├── knowledge.py                #   parser znalostní báze, ověřený zápis nových slabin
│   ├── settings.py                 #   settings.json (zvolená AI, lokální model, zařízení)
│   ├── account_dialog.py           #   okno ÚČET – instalace Kiro CLI, přihlášení
│   ├── local_dialog.py             #   okno MODELY – runtime a modely lokálního režimu
│   ├── kiro_setup.py               #   instalace MSI, kiro-cli login/logout bez terminálu
│   ├── acp_client.py               #   JSON-RPC klient pro kiro-cli acp
│   ├── local/                      #   lokální (offline) režim
│   │   ├── manifest.json           #     llama.cpp + modely připnuté na verzi a SHA-256
│   │   ├── runtime.py              #     stažení (navazování, SHA-256), import .gguf, GPU
│   │   ├── server.py               #     llama-server: 127.0.0.1, API klíč, Job Object
│   │   ├── signatures.py           #     ručně psané statické signatury
│   │   ├── rules.py                #     maskování komentářů, signatury, detektory
│   │   ├── pipeline.py             #     ověření modelem (JSON schéma), vysvětlení, oprava
│   │   ├── report.py               #     report přesně podle output-format.md
│   │   └── backend.py              #     LocalBackend – řízení konverzace
│   ├── paths.py                    #   cesty pro vývoj i .exe (%LOCALAPPDATA%\CODEfender)
│   ├── app_icon.py                 #   ikona aplikace kreslená kódem
│   ├── ui_theme.py                 #   QSS styl + 4 palety (green/amber/blue/white)
│   ├── crt_overlay.py              #   overlay widget (vignette + scan-line efekt)
│   └── test_cases/
│       ├── vulnerable/{python,php,javascript,cpp,sql}/
│       └── clean/{python,php,javascript,cpp,sql}/
│
├── docs/
│   ├── PROJECT-STRUCTURE.md        #   tento soubor
│   └── ACP-COMMUNICATION.md
│
├── scripts/
│   ├── install.ps1                 #   závislosti pro běh ze zdrojáků
│   ├── build-exe.ps1               #   sestavení CODEfender.exe + ZIP
│   └── build_assets.py             #   ikona .ico + informace o verzi pro .exe
│
├── LICENSE                         # licence MIT
├── codefender.spec                 # PyInstaller konfigurace .exe
├── run.py                          # spouštěč aplikace
├── requirements.txt                # PySide6 + SAST nástroje Bandit a Semgrep
└── requirements-build.txt          # PyInstaller + Pillow (jen pro sestavení)
```

---

## Spuštění aplikace

```
 start (CODEfender.exe nebo py run.py)
    │
    ├─ .exe: zkopíruje přibalené .kiro/ do %LOCALAPPDATA%\CODEfender\workspace
    │        (jen když se obsah změnil; existující agent-vulnerabilities-db.md zůstává)
    ▼
 najde kiro-cli? ── ne ──► okno ÚČET → NAINSTALOVAT KIRO CLI
    │ ano                          (manifest → MSI → SHA-256 → msiexec /passive)
    ▼
 kiro-cli whoami OK? ── ne ──► okno ÚČET → PŘIHLÁSIT SE (kiro-cli login → prohlížeč)
    │ ano                                  nebo PŘIHLÁSIT KÓDEM (device flow)
    ▼
 kiro-cli acp --agent codefender → initialize → session/new → chat
```

Agent se spouští až s přihlášeným účtem, jinak by první analýza skončila nejasným `Internal error`. Po přihlášení nebo odhlášení v okně ÚČET se proces `kiro-cli acp` spustí znovu.

Při volbě **AI: Lokální (offline)** se Kiro vůbec nekontroluje:

```
 je stažený runtime llama.cpp a model? ── ne ──► okno MODELY → STÁHNOUT RUNTIME / MODEL
    │ ano                                        (manifest → URL připnutá na commit → SHA-256)
    ▼
 llama-server --model … --host 127.0.0.1 --port <volný> --api-key <náhodný> --reasoning off
    │  grafika (Vulkan), při chybě znovu na CPU (--device none)
    ▼
 /health = 200 → zahřívací požadavek → chat
```

Zvolená AI, model a zařízení se pamatují v `%LOCALAPPDATA%\CODEfender\settings.json`. Server končí se zavřením okna nebo přepnutím AI; proces je v Windows Job Objectu, takže ho systém ukončí i při pádu aplikace.

---

## Zabalená aplikace (.exe)

| | Ze zdrojáků | `CODEfender.exe` |
|---|---|---|
| Spuštění | `py run.py` | dvojklik, Python není potřeba |
| Pracovní adresář agenta (`cwd` pro kiro-cli) | kořen repozitáře | `%LOCALAPPDATA%\CODEfender\workspace` |
| Pravidla agenta | `.kiro/` v repozitáři | kopie přibalených `.kiro/agents` a `.kiro/steering` |
| Výchozí složka pro soubory a export | repozitář | Dokumenty |
| Log | konzole | `%LOCALAPPDATA%\CODEfender\codefender.log` |
| Lokální režim (runtime, modely, log serveru) | `%LOCALAPPDATA%\CODEfender\local` | `%LOCALAPPDATA%\CODEfender\local` |

Sestavení: `.\scripts\build-exe.ps1` (PyInstaller, onedir, bez konzole, bez UPX). Výsledek je `dist\CODEfender\` + `dist\CODEfender-<verze>-win64.zip`. Kopie `.kiro/` mimo instalační složku je nutná, protože PyInstaller rozbaluje data do složky jen pro čtení a aplikace do `agent-vulnerabilities-db.md` zapisuje nové slabiny. Runtime llama.cpp ani modely se do `.exe` nepřibalují (desítky MB až GB) – stahují se v okně MODELY.

---

## Tok dat při analýze (režim Kiro)

```
 uživatel
    │  napíše kód / přiloží soubor, vybere AI a model
    ▼
┌─────────────────────────────────────────┐
│ codefender/app.py + backend.py          │
│  · KiroBackend sestaví ContentBlocky    │
│  · vlákno na pozadí, GUI neblokuje      │
└────────────────┬────────────────────────┘
                 │ session/prompt
                 ▼
┌─────────────────────────────────────────┐
│ codefender/acp_client.py                │
│  · JSON-RPC 2.0, newline-delimited      │
│  · stdin/stdout podprocesu              │
└────────────────┬────────────────────────┘
                 │ kiro-cli acp --agent codefender
                 ▼
┌─────────────────────────────────────────┐
│ Kiro agent                              │
│  1. načte .kiro/steering/*.md           │
│  2. identifikuje jazyk (workflow krok 1)│
│  3. mapuje vstupy (krok 2)              │
│  4. kontroluje kategorie (krok 3)       │
│     volitelně SAST přes shell           │
│  5. ověří nálezy (krok 4)               │
│  6. složí report dle output-format.md   │
└────────────────┬────────────────────────┘
                 │ session/update (AgentMessageChunk)
                 ▼
┌─────────────────────────────────────────┐
│ app.py                                  │
│  · streamuje text do chatu (throttle)   │
│  · skryje bloky codefender-kb           │
│  · QTextBrowser.setMarkdown()           │
│    → renderuje tabulku nálezů           │
└────────────────┬────────────────────────┘
                 ▼
             report v okně
```

### Lokální režim

```
 přiložené soubory / vložený kód
    ▼
 rules.py      komentáře zamaskované → signatury + detektory → kandidáti (řádek, typ, CWE)
    ▼
 pipeline.py   prompt: kód s čísly řádků + výtah z obou znalostních bází + kandidáti
               → llama-server, výstup svázaný JSON schématem
               → kandidát potvrzen / zamítnut, nové nálezy jen s doslovnou citací kódu
    ▼
 report.py     souhrn, počty, hodnocení rizika, tabulka, otázka – přesně dle output-format.md
```

Navazující zprávy: číslo nálezu (`1`, `2 a 3`, `vše`) → vysvětlení (typ problému, řešení ze znalostní báze, postup od modelu); `ano` nebo „pošli opravený kód“ → opravená verze souboru; jiný text → odpověď modelu. Když model selže, report vznikne jen ze signatur a řekne to.

### Nové slabiny od agenta Kiro

```
 odpověď agenta … ```codefender-kb {"language": …, "name": …, "cwe": …}```
    ▼
 app.py        blok se v chatu nezobrazí (ani rozepsaný během streamování), nejde do exportu
    ▼
 knowledge.py  JSON → kontrola jazyka, CWE, délek a markdownu → duplicita v obou databázích?
    ▼
 dialog        uživatel zápis potvrdí (ZAPSAT / NEZAPISOVAT)
    ▼
 knowledge.py  zápis pod sekci jazyka, další číslo, [NOVÁ - datum], atomicky (tmp + replace)
    ▼
 chat          📝 Nová slabina zapsána do `agent-vulnerabilities-db.md` ➟ Název (CWE)
```

Agent sám nezapisuje: Kiro CLI nemá nástroj omezitelný na jeden soubor a k zápisu by ho mohl navést i text v analyzovaném kódu (prompt injection → otrávená znalostní báze).

---

## ACP metody, které klient používá

| Metoda | Kdy | Poznámka |
|--------|-----|----------|
| `initialize` | při startu | vyjednání capabilities, získání `authMethods` |
| `session/new` | po initialize | vrací `sessionId` a seznam modelů |
| `session/prompt` | odeslání vstupu | pole se jmenuje `prompt` (ne `content`) |
| `session/set_config_option` | přepnutí modelu | standardní ACP cesta (`category: model`) |
| `session/set_model` | přepnutí modelu | fallback pro starší kiro-cli (2.x) |
| `session/cancel` | tlačítko PŘERUŠIT | notifikace, bez odpovědi |

### Požadavky, které klient obsluhuje

| Metoda od agenta | Reakce klienta |
|------------------|----------------|
| `fs/read_text_file` | přečte soubor a vrátí obsah |
| `fs/write_text_file` | **odmítne** (zápis není povolen) |
| `session/request_permission` | zobrazí dialog uživateli |

### Notifikace, které klient zpracovává

| `sessionUpdate` | Zpracování |
|-----------------|------------|
| `agent_message_chunk` | přidá text do chatu |
| `agent_thought_chunk` | ignoruje (interní uvažování se v reportu neuvádí) |
| `tool_call` / `tool_call_update` | zobrazí ve stavové liště |
| `config_option_update` | aktualizuje seznam modelů |
| `turn_end` | dokončí zprávu |

---

## Kompatibilita verzí

`acp_client.py` podporuje dvě cesty výběru modelu, protože ACP standard se mění:

- **Novější (standard):** `session/new` vrátí `configOptions` s položkou `category: "model"`; změna přes `session/set_config_option`
- **Starší (kiro-cli 2.x):** `session/new` vrátí `models`; změna přes `session/set_model`

Klient nejdřív zkusí `configOptions`, jinak spadne na legacy variantu. Ověřeno proti **kiro-cli 2.16.2**, které používá legacy cestu. Okno ÚČET instaluje aktuální verzi z manifestu Kiro (v době psaní řada 3.x), s tou ověřené není.

Podobně `resource` ContentBlock se posílá jen když agent hlásí `promptCapabilities.embeddedContext: true`. kiro-cli 2.16.2 ho nepodporuje, proto se obsah souboru vkládá do textového bloku.

---

## Bezpečnostní hranice

| Vrstva | Omezení |
|--------|---------|
| ACP capabilities | klient neinzeruje `fs.writeTextFile` ani `terminal` |
| Nástroje agenta | čtení souborů (`fs_read`) a shell omezený na SAST nástroje z allowlistu; zápis (`fs_write`) agent nemá |
| Denylist | `rm`, `del`, `Remove-Item`, `sudo`, `curl`, `wget`, `Invoke-WebRequest`, `git push` |
| Nepovolené příkazy | vyžádají potvrzení uživatele dialogem |
| Velikost vstupu | max 1 MB na soubor, jen textový UTF-8 |
| Znalostní báze | zapisuje jen aplikace, po ověření návrhu a potvrzení uživatelem |
| Lokální server | jen `127.0.0.1`, náhodný port, náhodný API klíč na každé spuštění, bez web UI |
| Stahování | URL z manifestu (jen github.com/ggml-org a huggingface.co), ověření SHA-256, ochrana proti Zip Slip |

Analyzovaný kód se **nespouští** – jde o statickou analýzu.

---

## Uživatelské rozhraní (GUI)

Kromě chatu a přílohy má okno několik doplňkových prvků:

| Prvek | Kde | Účel |
|-------|-----|------|
| `AI:` | hlavička | volba backendu Kiro (cloud) / Lokální (offline), pamatuje se v `settings.json` |
| `Model:` | hlavička | model Kira, nebo jeden ze stažených lokálních modelů |
| `ÚČET` / `MODELY` | hlavička | podle zvolené AI: účet Kiro, nebo runtime a modely lokálního režimu |
| Ikona ⚙ | pravý horní roh | otevře popup `Přizpůsobení` (barva CRT, velikost písma 10-22 px, síla vignette 0-100 %) |
| 💳 kredity | vedle status baru | jen režim Kiro: kumulativní spotřeba za session z `_kiro.dev/metadata` |
| `KOPÍROVAT` | tlačítková lišta | poslední odpověď agenta → schránka |
| `EXPORT` | tlačítková lišta | celá konverzace → `.txt` / `.md` s časovým razítkem |
| CRT overlay | přes chat browser | vignette (radial gradient) + scan lines, clip path kopíruje `border-radius` |
| Animovaný spinner | status bar | `[|] [/] [-] [\]` během analýzy, 100 ms interval |
| Drag & drop | celé okno | přetažením souboru/složky se přílohy načtou |

Vzhled řídí `codefender/ui_theme.py` (build_qss/build_chat_css) + `codefender/crt_overlay.py`. Přepnutí tématu za běhu volá `MainWindow.apply_theme()`, přebuduje QSS.
