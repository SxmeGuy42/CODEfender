# 🔄 Propojení CODEfender GUI s Kiro CLI

Stručné vysvětlení, jak aplikace komunikuje s Kiro agentem (AI: Kiro). Lokální režim ACP nepoužívá, s `llama-server` mluví přes HTTP na `127.0.0.1` (viz [PROJECT-STRUCTURE.md](PROJECT-STRUCTURE.md)).

---

## Základní princip

```
Desktopová aplikace (PySide6)
    ↓ spustí subprocess
kiro-cli acp --agent codefender
    ↓ komunikace přes
JSON-RPC 2.0 (stdin/stdout)
    ↓ agent načte
.kiro/agents/codefender.json + steering files
    ↓ volá
LLM model (Claude/GPT/...)
```

---

## Jak to funguje krok za krokem

### 1. Spuštění
Aplikace spustí `kiro-cli` jako subprocess (skrytý na pozadí):
```python
subprocess.Popen([
    "kiro-cli", "acp", "--agent", "codefender"
], stdin=PIPE, stdout=PIPE, stderr=PIPE)
```

### 2. Handshake
Aplikace řekne Kiro, co umí:
- ✅ Umím číst soubory
- ❌ Neumím zapisovat
- ❌ Nemám terminál

### 3. Vytvoření session
Kiro vrátí:
- `sessionId` – ID konverzace
- Seznam dostupných modelů → naplní dropdown v GUI

### 4. Odeslání kódu
Uživatel vloží kód → `KiroBackend` (`codefender/backend.py`) sestaví prompt a aplikace pošle JSON zprávu:
```json
{
  "method": "session/prompt",
  "params": {
    "sessionId": "abc-123",
    "prompt": [{"type": "text", "text": "Analyzuj tento kód: ..."}]
  }
}
```

### 5. Streaming odpovědi
Kiro posílá report po malých kouscích (chunks):
```json
{"type": "agent_message_chunk", "text": "*Analyzovaný soubor* [python]\n\n"}
{"type": "agent_message_chunk", "text": "🔴 Kritická ➟ [1]\n"}
{"type": "turn_end", "stopReason": "end_turn"}
```
Každý chunk se hned zobrazí v chatu. Výjimkou je blok ` ```codefender-kb ` s návrhem nové slabiny: aplikace ho skryje (i rozepsaný) a zpracuje až po konci tahu (krok 7).

### 6. Tool calls (pokud agent potřebuje SAST nástroj)
Agent: "Chci spustit `bandit`"
- Whitelist v `.kiro/agents/codefender.json` → automaticky povoleno
- Ostatní příkazy → zobrazí se dialog uživateli

### 7. Návrh nové slabiny
Agent sám do souborů nezapisuje. Slabinu, která ve znalostní bázi chybí, pošle jako JSON v bloku ` ```codefender-kb ` na konci odpovědi. Aplikace návrh ověří (`codefender/knowledge.py`: jazyk, CWE, délky, duplicity v obou databázích), zeptá se uživatele a po potvrzení ho zapíše do `agent-vulnerabilities-db.md`.

---

## Bezpečnost

**Co je zakázáno:**
- Zápis do souborů (`fs/write_text_file`); do `agent-vulnerabilities-db.md` zapisuje aplikace, ne agent
- Přístup k terminálu
- Destruktivní příkazy (`rm`, `git push`, `curl`)

**Co je povoleno:**
- Čtení souborů z workspace
- SAST nástroje z allowlistu: `bandit`, `semgrep`, `cppcheck`, `flawfinder`

---

## Threading

- **Main thread** = GUI (okno, chat, tlačítka)
- **Background thread** = čte zprávy od Kiro CLI
- **Propojení** = Qt signály (thread-safe)

Proč? Protože čtení z `stdout` blokuje → kdyby to bylo v main threadu, GUI by zamrzlo.

---

## Přihlášení a instalace Kiro CLI

ACP umí přihlášení přes metodu `authenticate`, ale kiro-cli ji nepodporuje:

- `initialize` vrátí v `authMethods` jen `kiro-login` s textem „Run 'kiro-cli login' in terminal“
- volání `authenticate` skončí chybou `Method not found` (ověřeno na kiro-cli 2.16.2)

Aplikace proto při startu zkontroluje `kiro-cli whoami` a když přihlášení chybí, otevře okno **ÚČET** (`account_dialog.py`, logika v `kiro_setup.py`):

| Akce | Co se spustí |
|------|--------------|
| PŘIHLÁSIT SE V PROHLÍŽEČI | `kiro-cli login` – otevře přihlašovací portál Kiro v prohlížeči |
| PŘIHLÁSIT KÓDEM | `kiro-cli login --social github --use-device-flow` (Google, Builder ID obdobně) – aplikace z výstupu vytáhne kód `ABCD-EFGH` a zobrazí ho |
| ODHLÁSIT | `kiro-cli logout` |
| NAINSTALOVAT KIRO CLI | stáhne `manifest.json` z `prod.download.cli.kiro.dev`, MSI balík, ověří SHA-256 a spustí `msiexec /i … /passive` |

Po přihlášení se spustí nový proces `kiro-cli acp`, aby si načetl nové přihlašovací údaje.

---

## Kde jsou logy

- **Kiro CLI:** `%TEMP%\kiro-log\logs\kiro-chat.log`
- **Stderr aplikace:** ring buffer v `AcpClient` (40 řádků)
- **`.exe` verze:** `%LOCALAPPDATA%\CODEfender\codefender.log`

---

## Soubory

| Soubor | Účel |
|--------|------|
| `codefender/acp_client.py` | Komunikace s Kiro CLI |
| `codefender/backend.py` | `KiroBackend`: sestavení promptu, obal nad `AcpClient` |
| `codefender/knowledge.py` | Ověření a zápis návrhů nových slabin (bloky `codefender-kb`) |
| `codefender/kiro_setup.py` | Instalace, přihlášení a odhlášení Kiro CLI |
| `codefender/account_dialog.py` | Okno ÚČET |
| `.kiro/agents/codefender.json` | Konfigurace agenta (nástroje, permissions) |
| `.kiro/steering/*.md` | Pravidla chování agenta |

---

*JSON-RPC komunikace = každá zpráva je jeden řádek JSON. Aplikace posílá příkazy na stdin, Kiro odpovídá na stdout.*
