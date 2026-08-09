# ⚙️ Rychlý setup

Pro zkušené uživatele. Detailní návod je v [START-HERE.md](START-HERE.md).

```powershell
# Kiro CLI (agent) – Windows 11
irm 'https://cli.kiro.dev/install.ps1' | iex
kiro-cli login
kiro-cli whoami          # musí vypsat účet, ne "Not logged in"

# Python + Node závislosti
py -m pip install -r requirements.txt
npm install              # volitelné, ESLint pro JS/TS

# Spuštění
py run.py
```

---

## Co je kde

| Cesta | Účel |
|-------|------|
| `.kiro/steering/*.md` | pravidla agenta (chování, postup, formát) |
| `.kiro/agents/codefender.json` | nástroje a permissions agenta |
| `codefender/app.py` | GUI (PySide6) |
| `codefender/acp_client.py` | ACP klient pro `kiro-cli` |
| `codefender/ui_theme.py` | QSS styl |
| `run.py` | spouštěč |

---

## Ověření bez GUI

Kontrola, že agent běží a nabízí modely:

```powershell
kiro-cli whoami
kiro-cli acp --help
```

---

## Poznámky

- Aplikace **nepoužívá žádné API klíče** – inference jde přes přihlášené `kiro-cli`.
- Agent nemá povolený zápis do souborů (`fs_write` = deny).
- `shell` je povolený jen pro SAST nástroje; ostatní příkazy se musí potvrdit.
- Log agenta: `%TEMP%\kiro-log\logs\kiro-chat.log`
