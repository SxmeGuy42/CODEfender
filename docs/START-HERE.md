# 📖 CODEfender – návod krok za krokem

CODEfender je desktopová aplikace pro bezpečnostní analýzu kódu. Analýzu provádí **Kiro agent** řízený steering files.

---

## 1️⃣ Předpoklady

| Co | Proč | Kontrola |
|----|------|----------|
| Windows 10/11 | platforma aplikace | – |
| Python 3.11+ | běh aplikace | `py --version` |
| Kiro CLI | poskytuje agenta | `kiro-cli --version` |
| Node.js + npm | ESLint pro JS/TS (volitelné) | `npm --version` |

---

## 2️⃣ Instalace Kiro CLI

Kiro CLI je jádro celé aplikace – bez něj nefunguje agent.

**Windows 11 (PowerShell):**

```powershell
irm 'https://cli.kiro.dev/install.ps1' | iex
```

Ověření:

```powershell
kiro-cli --version
```

---

## 3️⃣ Přihlášení

Bez přihlášení agent nedokáže volat model (aplikace to pozná a upozorní).

```powershell
kiro-cli login
```

Otevře se prohlížeč. Po dokončení zkontroluj:

```powershell
kiro-cli whoami
```

Očekávaný výstup je informace o účtu. Pokud vypíše `Not logged in`, přihlášení neproběhlo.

---

## 4️⃣ Instalace závislostí aplikace

```powershell
.\scripts\install.ps1
```

Skript nainstaluje:
- **PySide6** – GUI framework
- **Bandit, Semgrep** – SAST nástroje pro agenta
- **ESLint toolchain** – pokud je dostupné npm

Ruční varianta:

```powershell
py -m pip install -r requirements.txt
npm install
```

---

## 5️⃣ Spuštění

```powershell
py run.py
```

nebo

```powershell
.\scripts\run-app.ps1
```

nebo v Kiro IDE: `F5` → `🛡️ Run CODEfender (desktop)`

---

## 6️⃣ Použití aplikace

### Rozložení okna

```
┌──────────────────────────────────────────────────────┐
│ CODEfender                    Model: [▼]   [stav]    │
├──────────────────────────────────────────────────────┤
│                                                      │
│   chat s agentem (report nálezů, vysvětlení)         │
│                                                      │
├──────────────────────────────────────────────────────┤
│ 📎 Příloha: sql_injection_01.py (42 řádků)           │
├──────────────────────────────────────────────────────┤
│   vstupní pole pro kód / dotaz                       │
├──────────────────────────────────────────────────────┤
│ [PŘILOŽIT SOUBOR]        [PŘERUŠIT] [ANALYZOVAT]     │
└──────────────────────────────────────────────────────┘
```

### Postup

1. **Vyber model** v rozbalovacím seznamu vpravo nahoře
2. **Zadej kód** jednou ze dvou cest:
   - napiš/vlož ho do vstupního pole (`Ctrl+V`)
   - klikni `PŘILOŽIT SOUBOR` a vyber soubor (max 1 MB, textový UTF-8)
3. **Odešli** – `Enter` nebo tlačítko `ANALYZOVAT`
4. **Přečti report** – nálezy jsou v tabulce podle závažnosti:

   | Symbol | Závažnost |
   |--------|-----------|
   | 🔴 | Kritická |
   | 🟠 | Vysoká |
   | 🟡 | Střední |
   | 🟢 | Nízká |

5. **Zjisti detaily** – napiš ID nálezu (např. `2`), agent ho rozepíše
6. **Vyžádej opravu** – agent pošle opravený kód (nikdy needituje soubory sám)

### Klávesové zkratky

| Klávesa | Akce |
|---------|------|
| `Enter` | odeslat |
| `Shift+Enter` | nový řádek |
| `Ctrl+V` | vložit kód |

---

## 7️⃣ Vyzkoušej na testovacích souborech

**Má najít chyby:**

```
codefender/test_cases/vulnerable/python/sql_injection_01.py
codefender/test_cases/vulnerable/python/command_injection_01.py
codefender/test_cases/vulnerable/php/xss_01.php
codefender/test_cases/vulnerable/javascript/xss_01.js
codefender/test_cases/vulnerable/cpp/buffer_overflow_01.cpp
```

**Nemá nic najít** (kontrola falešných poplachů):

```
codefender/test_cases/clean/python/secure_db_01.py
codefender/test_cases/clean/php/secure_db_01.php
codefender/test_cases/clean/javascript/secure_dom_01.js
codefender/test_cases/clean/cpp/secure_string_01.cpp
```

---

## 8️⃣ Změna chování agenta

Chování agenta určují **steering files** v `.kiro/steering/`. Editace se projeví při dalším spuštění aplikace.

| Soubor | Co ovlivňuje |
|--------|--------------|
| `behaviour-persona.md` | tón komunikace, zákazy, přiznávání nejistoty |
| `workflow-postup.md` | pořadí kroků analýzy |
| `vulnerabilities-db.md` | katalog slabin a jejich řešení |
| `output-format.md` | přesná struktura reportu |
| `product.md` | účel, podporované jazyky, omezení |

Práva agenta (nástroje, permissions) se nastavují v `.kiro/agents/codefender.json`.

---

## ❓ Časté problémy

### `kiro-cli nebyl nalezen`

Není nainstalované Kiro CLI, nebo není v `PATH`. Aplikace ho hledá i na:
- `%LOCALAPPDATA%\kiro-cli\kiro-cli.exe`
- `%USERPROFILE%\.local\bin\kiro-cli.exe`

### `Kiro CLI není přihlášené`

```powershell
kiro-cli login
```

### `Chyba při analýze: Internal error`

Téměř vždy chybějící přihlášení. Zkontroluj `kiro-cli whoami`, případně log:

```
%TEMP%\kiro-log\logs\kiro-chat.log
```

Hledej `NoToken` – to potvrzuje problém s přihlášením.

### Seznam modelů obsahuje jen 2 položky

Bez přihlášení Kiro nestáhne skutečný seznam modelů a použije fallback. Po přihlášení se seznam doplní.

### `Chybí PySide6`

```powershell
py -m pip install -r requirements.txt
```

### Agent žádá o povolení nástroje

Aplikace zobrazí dialog. Povolené jsou předem jen SAST nástroje; cokoli jiného musíš potvrdit ručně. Zamítnutí je bezpečná volba.
